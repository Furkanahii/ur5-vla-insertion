#!/bin/bash -l
#SBATCH --job-name=ur5-angle-study
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:25:00
#SBATCH --output=angle-%j.log
set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch.}"
study=${SLURM_SUBMIT_DIR:?}
runtime=/scratch/hpc-mkaraman/vla-hpc/ur5-pilot/.runtime
image="$runtime/isaac-lab-2.3.0-amd64.sif"
[[ ${ACCEPT_EULA:-} == Y ]] || exit 1
protocol=${1:?prealign or hold_tilt}
x=${2:?rotation-vector X degrees}
y=${3:?rotation-vector Y degrees}
case "$protocol" in prealign|hold_tilt) ;; *) exit 2;; esac
test -s "$image"
run="$study/runs/$SLURM_JOB_ID"
code="$run/source"
writable="$run/runtime"
mkdir -p "$code" "$writable"/{data,logs}
cp "$study/src/"*.py "$study/src/pilot_manifest.json" "$code/"
(cd "$code" && sha256sum *.py *.json) > "$run/source.sha256"
printf '%s\n' 'docker://nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20' > "$run/container.txt"
set +u
module load singularity/4.3.2
set -u
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
if [[ ${ANGLE_ISOLATE_RUNTIME:-0} == 1 ]]; then
    temp_runtime=$(mktemp -d "${SLURM_TMPDIR:-${TMPDIR:-/tmp}}/ur5-angle-$SLURM_JOB_ID.XXXXXXXX")
    trap 'rm -rf -- "$temp_runtime"' EXIT
    mkdir -p "$temp_runtime"/{home,kit-cache}
    rsync -a --exclude='/Documents/Kit/shared/screenshots' "$runtime/home/" "$temp_runtime/home/"
    cp -a "$runtime/kit-cache/." "$temp_runtime/kit-cache/"
    run_home="$temp_runtime/home"
    run_cache="$temp_runtime/kit-cache"
else
    exec 8>"$runtime/kit-cache.lock"
    flock 8
    run_home="$runtime/home"
    run_cache="$runtime/kit-cache"
fi
gpu_args=()
if [[ -n ${CUDA_VISIBLE_DEVICES:-} ]]; then gpu_args=(--env "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"); fi
timeout --signal=TERM --kill-after=30s 22m \
 singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
 "${gpu_args[@]}" --home "$run_home:/root" \
 --bind "$run_cache:/isaac-sim/kit/cache" --bind "$writable/data:/isaac-sim/kit/data" \
 --bind "$writable/logs:/isaac-sim/kit/logs" --bind "$run:/results" --bind "$code:/task-code:ro" \
 --pwd /workspace/isaaclab "$image" /workspace/isaaclab/isaaclab.sh -p /task-code/run_insertion.py \
 --headless --enable_cameras --protocol "$protocol" --tilt-x-deg "$x" --tilt-y-deg "$y" --output /results
