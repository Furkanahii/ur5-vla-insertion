#!/bin/bash -l
#SBATCH --job-name=rigid-v2
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:20:00
#SBATCH --output=rigid-v2-%A_%a.log
# Week 5 manifest v2 runner. The array index is the case index in the manifest.
#   validation: --array=0-2           (aligned / rim / filled physical controls)
#   dataset:    --array=0-322         (or a pilot list from select_cases.py)
#   replay:     --array=0-322 ... job.slurm replay SOURCE_ARRAY_ID
#   probe:      --array=$(python select_cases.py manifest_v2.json --probe) ... job.slurm probe
#               (camera probe: align phase only, rendered at 3x resolution; never a dataset episode)
# An expert that fails to insert exits 0 with EXPERT_FAILED in the log, so that
# FAILED in sacct always means an infrastructure or simulator problem.
set -euo pipefail
: "${SLURM_ARRAY_TASK_ID:?Submit as an array}"
[[ ${ACCEPT_EULA:-} == Y ]] || { echo 'Use --export=ALL,ACCEPT_EULA=Y' >&2; exit 1; }
mode=${1:-validation}
manifest_name=${MANIFEST:-manifest_v2.json}
[[ $manifest_name =~ ^[A-Za-z0-9._-]+\.json$ ]] || { echo 'MANIFEST must be a file name in this folder' >&2; exit 2; }
project=${SLURM_SUBMIT_DIR:?}
root=${VLA_PROJECT_ROOT:-/scratch/$USER/vla-hpc}
runtime="$root/ur5-pilot/.runtime"
image="$runtime/isaac-lab-2.3.0-amd64.sif"
python="$root/.runtime/env/bin/python"
test -s "$image"; test -x "$python"; test -s "$project/$manifest_name"
index=$SLURM_ARRAY_TASK_ID
id="${SLURM_ARRAY_JOB_ID}_${index}"
run="$project/runs/$id"
code="$runtime/rigid-v2-code-$id"
writable="$runtime/rigid-v2-$id"
# Never overwrite a completed or partial experiment.
mkdir -p "$project/runs"
mkdir "$run"
mkdir -p "$code" "$writable"/{data,logs} "$runtime/kit-cache" "$runtime/home/Documents/Kit/shared"
cp "$project/"*.py "$code/"
cp "$project/$manifest_name" "$code/manifest_v2.json"
(cd "$code" && sha256sum *.py *.json) > "$run/source.sha256"
printf '%s\n' 'docker://nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20' > "$run/container.txt"
args=()
case "$mode" in
  validation)
    scenarios=(aligned rim filled)
    (( index>=0 && index<3 )) || exit 2
    args=(--scenario "${scenarios[$index]}")
    ;;
  dataset|replay|probe)
    scenario_id=$(cd "$code" && "$python" -c '
import sys
from dataset_manifest import load_manifest
manifest,_=load_manifest("manifest_v2.json")
index=int(sys.argv[1])
if not 0<=index<len(manifest["cases"]): sys.exit("index outside manifest")
print(manifest["cases"][index]["id"])' "$index")
    args=(--manifest /task-code/manifest_v2.json --scenario-id "$scenario_id")
    if [[ $mode == probe ]]; then
      scale=${PROBE_SCALE:-3}
      [[ $scale =~ ^[1-4]$ ]] || { echo 'PROBE_SCALE must be 1-4' >&2; exit 2; }
      args+=(--probe-align-only --render-scale "$scale")
    fi
    if [[ $mode == replay ]]; then
      source_array=${2:?Pass the dataset array job ID}
      [[ $source_array =~ ^[0-9]+$ ]] || exit 2
      source_run="$project/runs/${source_array}_${index}"
      if ! "$python" -c 'import json,sys;sys.exit(0 if json.load(open(sys.argv[1]))["task_success"] else 1)' "$source_run/summary.json"; then
        echo "REPLAY_SKIPPED expert source ${source_array}_${index} did not insert"; exit 0
      fi
      "$python" "$code/check_force_insertion.py" "$source_run"
      args+=(--replay-run "/task/runs/${source_array}_${index}")
    fi
    ;;
  *) echo 'Mode must be validation, dataset, replay or probe' >&2;exit 2;;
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
set +e
timeout --signal=TERM --kill-after=30s 15m \
  singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
  "${gpu_args[@]}" --home "$runtime/home:/root" \
  --bind "$runtime/kit-cache:/isaac-sim/kit/cache" --bind "$writable/data:/isaac-sim/kit/data" \
  --bind "$writable/logs:/isaac-sim/kit/logs" --bind "$project:/task" --bind "$code:/task-code:ro" \
  --pwd /workspace/isaaclab "$image" /workspace/isaaclab/isaaclab.sh -p /task-code/run_insertion.py \
  --headless --enable_cameras --output "/task/runs/$id" "${args[@]}"
status=$?
set -e
if (( status != 0 )); then
  if [[ ( $mode == dataset || $mode == replay ) && -s "$run/summary.json" ]] && \
     "$python" -c 'import json,sys;sys.exit(0 if not json.load(open(sys.argv[1]))["task_success"] else 1)' "$run/summary.json"; then
    echo "EXPERT_FAILED $id: the run is kept and excluded from the dataset"
    exit 0
  fi
  echo "RUN_ERROR $id exit $status" >&2
  exit "$status"
fi
if [[ $mode == probe ]]; then
  test -s "$run/probe.json" || { echo "PROBE_MISSING $id" >&2; exit 1; }
  echo "PROBE_OK $id"
  exit 0
fi
"$python" "$code/check_force_insertion.py" "$run"
"$python" "$code/overlay_vectors.py" "$run"
