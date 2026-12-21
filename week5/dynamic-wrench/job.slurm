#!/bin/bash -l
#SBATCH --job-name=dynamic-wrench
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:15:00
#SBATCH --output=dynamic-%j.log
set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch}"
[[ ${ACCEPT_EULA:-} == Y ]] || { echo 'Use --export=ALL,ACCEPT_EULA=Y' >&2; exit 1; }
project=${SLURM_SUBMIT_DIR:?}
root=${VLA_PROJECT_ROOT:-/scratch/$USER/vla-hpc}
runtime="$root/ur5-pilot/.runtime"
image="$runtime/isaac-lab-2.3.0-amd64.sif"
python="$root/.runtime/env/bin/python"
test -s "$image";test -x "$python"
run="$project/runs/$SLURM_JOB_ID"
code="$runtime/wrench-code-$SLURM_JOB_ID"
writable="$runtime/wrench-$SLURM_JOB_ID"
mkdir -p "$run" "$code" "$writable"/{data,logs} "$runtime/kit-cache" "$runtime/home/Documents/Kit/shared"
cp "$project/"*.py "$project/pilot_manifest.json" "$code/"
(cd "$code" && sha256sum *.py *.json) > "$run/source.sha256"
printf '%s\n' 'docker://nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20' > "$run/container.txt"
set +u
module load singularity/4.3.2
set -u
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
exec 8>"$runtime/kit-cache.lock"
flock 8
gpu_args=()
if [[ -n ${CUDA_VISIBLE_DEVICES:-} ]]; then gpu_args=(--env "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"); fi
cd "$project"
timeout --signal=TERM --kill-after=30s 12m \
  singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
  "${gpu_args[@]}" --home "$runtime/home:/root" \
  --bind "$runtime/kit-cache:/isaac-sim/kit/cache" --bind "$writable/data:/isaac-sim/kit/data" \
  --bind "$writable/logs:/isaac-sim/kit/logs" --bind "$project:/task" --bind "$code:/task-code:ro" \
  --pwd /workspace/isaaclab "$image" /workspace/isaaclab/isaaclab.sh -p /task-code/run_wrench_reference.py \
  --headless --enable_cameras --hz 120 --output "/task/runs/$SLURM_JOB_ID"
test -s "$run/summary.json"
