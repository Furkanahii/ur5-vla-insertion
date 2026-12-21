#!/bin/bash -l
#SBATCH --job-name=friction-reference
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=00:15:00
#SBATCH --output=friction-%A_%a.log
set -euo pipefail
root=/scratch/$USER/vla-hpc/ur5-pilot/.runtime
project=$SLURM_SUBMIT_DIR
index=$SLURM_ARRAY_TASK_ID
hz=$((120*(index+1)))
run="$project/runs/${SLURM_ARRAY_JOB_ID}_$index"
mkdir -p "$project/runs"
mkdir "$run"
cp "$project/friction_reference.py" "$run/"
(cd "$run" && sha256sum friction_reference.py > source.sha256)
scratch=$(mktemp -d "${SLURM_TMPDIR:-${TMPDIR:-/tmp}}/ur5-friction-$SLURM_JOB_ID.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
mkdir "$scratch"/{home,cache,data,logs}
set +u
module load singularity/4.3.2
set -u
gpu_args=()
if [[ -n ${CUDA_VISIBLE_DEVICES:-} ]]; then gpu_args=(--env "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"); fi
singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env PYTHONUNBUFFERED=1 "${gpu_args[@]}" \
 --home "$scratch/home:/root" --bind "$scratch/cache:/isaac-sim/kit/cache" \
 --bind "$scratch/data:/isaac-sim/kit/data" --bind "$scratch/logs:/isaac-sim/kit/logs" \
 --bind "$run:/reference" --pwd /workspace/isaaclab "$root/isaac-lab-2.3.0-amd64.sif" \
 /workspace/isaaclab/isaaclab.sh -p /reference/friction_reference.py --headless --hz "$hz" --output /reference
python3 - "$run/summary.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    result = json.load(stream)
if not result['passed']:
    raise SystemExit("Force reference acceptance failed; inspect summary.json")
PY
