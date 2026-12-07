#!/bin/bash -l
#SBATCH --job-name=ur5-explore
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=explore-%j.log

set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch.}"
project=${SLURM_SUBMIT_DIR:?}
cd "$project"
runtime="${VLA_PROJECT_ROOT:-$project/..}/ur5-pilot/.runtime"
image="$runtime/isaac-lab-2.3.0-amd64.sif"
test -s "$image"
[[ ${ACCEPT_EULA:-} == Y ]] || { echo 'Set ACCEPT_EULA=Y after accepting the NVIDIA license.' >&2; exit 1; }
run="$project/sessions/$SLURM_JOB_ID"
mkdir -p "$run" "$run/data" "$run/logs" "$runtime/kit-cache" "$runtime/home/Documents/Kit/shared"
set +u
module load singularity/4.3.2
set -u
hostname -I > "$run/node-ip.txt"
hostname > "$run/node.txt"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
exec 8>"$runtime/kit-cache.lock"
flock 8
singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
    --env "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}" \
    --home "$runtime/home:/root" \
    --bind "$runtime/kit-cache:/isaac-sim/kit/cache" --bind "$run/data:/isaac-sim/kit/data" \
    --bind "$run/logs:/isaac-sim/kit/logs" --bind "$project:/explorer" \
    --bind "$project/../rigid-insertion:/task-code:ro" --bind "$project/../ur5-pilot:/pilot-code:ro" \
    --env PYTHONPATH=/task-code:/pilot-code \
    --pwd /workspace/isaaclab "$image" /workspace/isaaclab/isaaclab.sh -p /explorer/explore_ur5.py \
    --headless --enable_cameras --livestream 1 --output "/explorer/sessions/$SLURM_JOB_ID" \
    --kit_args="--/app/window/width=1280 --/app/window/height=720"
