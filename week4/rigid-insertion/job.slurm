#!/bin/bash -l
#SBATCH --job-name=rigid-force
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:15:00
#SBATCH --output=rigid-force-%A_%a.log
set -euo pipefail
: "${SLURM_ARRAY_TASK_ID:?Submit as an array}"
[[ ${ACCEPT_EULA:-} == Y ]] || { echo 'Use --export=ALL,ACCEPT_EULA=Y' >&2; exit 1; }
mode=${1:-validation}
project=${SLURM_SUBMIT_DIR:?}
root=${VLA_PROJECT_ROOT:-/scratch/$USER/vla-hpc}
runtime="$root/ur5-pilot/.runtime"
image="$runtime/isaac-lab-2.3.0-amd64.sif"
python="$root/.runtime/env/bin/python"
test -s "$image"; test -x "$python"
index=$SLURM_ARRAY_TASK_ID
id="${SLURM_ARRAY_JOB_ID}_${index}"
run="$project/runs/$id"
code="$runtime/rigid-force-code-$id"
writable="$runtime/rigid-force-$id"
# Never overwrite a completed or partial experiment.
mkdir -p "$project/runs"
mkdir "$run"
mkdir -p "$code" "$writable"/{data,logs} "$runtime/kit-cache" "$runtime/home/Documents/Kit/shared"
cp "$project/"*.py "$project/pilot_manifest.json" "$code/"
(cd "$code" && sha256sum *.py *.json) > "$run/source.sha256"
printf '%s\n' 'docker://nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20' > "$run/container.txt"
args=()
case "$mode" in
  validation)
    scenarios=(aligned rim filled)
    (( index>=0 && index<3 )) || exit 2
    args=(--scenario "${scenarios[$index]}")
    ;;
  dataset|replay)
    (( index>=0 && index<12 )) || exit 2
    scenario_id=$("$python" -c 'import json,sys;print(json.load(open(sys.argv[1]))["cases"][int(sys.argv[2])]["id"])' "$code/pilot_manifest.json" "$index")
    args=(--manifest /task-code/pilot_manifest.json --scenario-id "$scenario_id")
    if [[ $mode == replay ]]; then
      source_array=${2:?Pass the record array job ID}
      [[ $source_array =~ ^[0-9]+$ ]] || exit 2
      "$python" "$code/check_force_insertion.py" "$project/runs/${source_array}_${index}"
      args+=(--replay-run "/task/runs/${source_array}_${index}")
    fi
    ;;
  *) echo 'Mode must be validation, dataset or replay' >&2;exit 2;;
esac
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
  --pwd /workspace/isaaclab "$image" /workspace/isaaclab/isaaclab.sh -p /task-code/run_insertion.py \
  --headless --enable_cameras --output "/task/runs/$id" "${args[@]}"
"$python" "$code/check_force_insertion.py" "$run"
"$python" "$code/overlay_vectors.py" "$run"
