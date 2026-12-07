#!/bin/bash -l
#SBATCH --job-name=ur5-gravity-lab
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=live-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
[[ ${ACCEPT_EULA:-} == Y ]]
runtime="${VLA_PROJECT_ROOT:-$PWD/..}/ur5-pilot/.runtime"
lab="$PWD/sessions/${SLURM_JOB_ID:?}"
mkdir -p "$lab"/{data,logs}
chmod 700 "$lab"
set +u
module load singularity/4.3.2
set -u
temp_runtime=$(mktemp -d "${SLURM_TMPDIR:-${TMPDIR:-/tmp}}/ur5-gravity-$SLURM_JOB_ID.XXXXXXXX")
trap 'rm -rf -- "$temp_runtime"' EXIT
mkdir -p "$temp_runtime"/{home,kit-cache}
rsync -a --exclude='/Documents/Kit/shared/screenshots' "$runtime/home/" "$temp_runtime/home/"
cp -a "$runtime/kit-cache/." "$temp_runtime/kit-cache/"
singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
  --env "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}" --env PYTHONPATH=/pilot-code \
  --home "$temp_runtime/home:/root" --bind "$temp_runtime/kit-cache:/isaac-sim/kit/cache" \
  --bind "$lab/data:/isaac-sim/kit/data" --bind "$lab/logs:/isaac-sim/kit/logs" \
  --bind "$lab:/session" --bind "$PWD/live_ur5.py:/lab/live_ur5.py:ro" \
  --bind "$PWD/pilot_scene.py:/lab/pilot_scene.py:ro" \
  --bind "$PWD/../ur5-pilot:/pilot-code:ro" --pwd /workspace/isaaclab \
  "$runtime/isaac-lab-2.3.0-amd64.sif" /workspace/isaaclab/isaaclab.sh -p /lab/live_ur5.py \
  --headless --enable_cameras --livestream 0 --output /session
