#!/bin/bash -l
#SBATCH --job-name=soft-hole-refined
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:12:00
#SBATCH --output=soft-%A_%a.log
set -euo pipefail
study=${SLURM_SUBMIT_DIR:?}
runtime=/scratch/hpc-mkaraman/vla-hpc/ur5-pilot/.runtime
[[ ${ACCEPT_EULA:-} == Y ]] || exit 1
case_name=${1:-rim}
hz=${2:-120}
resolution=${3:-coarse}
repeat=${4:-0}
if [[ -n ${SLURM_ARRAY_TASK_ID:-} ]]; then
  index=$SLURM_ARRAY_TASK_ID
  case_name=clear
  if (( index % 2 == 1 )); then case_name=rim; fi
  hz=120
  if (( (index / 2) % 2 == 1 )); then hz=240; fi
  resolution=coarse
  if (( (index / 4) % 2 == 1 )); then resolution=fine; fi
  repeat=$((index / 8))
fi
run_id="${SLURM_ARRAY_JOB_ID:-$SLURM_JOB_ID}${SLURM_ARRAY_TASK_ID:+_$SLURM_ARRAY_TASK_ID}"
run="$study/runs/$run_id"
mkdir -p "$run/source" "$run/runtime/data" "$run/runtime/logs"
cp "$study/"*.py "$run/source/"
(cd "$run/source" && sha256sum *.py) > "$run/source.sha256"
module load singularity/4.3.2
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
printf '%s\n' 'docker://nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20' > "$run/container.txt"
private_home="$run/runtime/home"
private_cache="$run/runtime/kit-cache"
mkdir -p "$private_home" "$private_cache"
rsync -a --exclude='/Documents/Kit/shared/screenshots' "$runtime/home/" "$private_home/"
cp -a "$runtime/kit-cache/." "$private_cache/"
gpu_args=()
if [[ -n ${CUDA_VISIBLE_DEVICES:-} ]]; then gpu_args=(--env "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"); fi
timeout --signal=TERM --kill-after=30s 9m singularity exec --nv --cleanenv \
 --env ACCEPT_EULA=Y --env PYTHONUNBUFFERED=1 --env TERM=xterm "${gpu_args[@]}" \
 --home "$private_home:/root" --bind "$private_cache:/isaac-sim/kit/cache" \
 --bind "$run/runtime/data:/isaac-sim/kit/data" --bind "$run/runtime/logs:/isaac-sim/kit/logs" \
 --bind "$run:/results" --bind "$run/source:/task-code:ro" \
 --pwd /workspace/isaaclab "$runtime/isaac-lab-2.3.0-amd64.sif" \
 /workspace/isaaclab/isaaclab.sh -p /task-code/run_soft_contact.py \
 --headless --enable_cameras --case "$case_name" --hz "$hz" --resolution "$resolution" --repeat "$repeat" --output /results

test -s "$run/summary.json"
"$study/../.runtime/env/bin/python" "$run/source/analyze_run.py" "$run"
