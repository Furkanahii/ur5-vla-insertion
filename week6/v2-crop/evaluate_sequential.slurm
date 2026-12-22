#!/bin/bash -l
#SBATCH --job-name=ur5-v2-val-seq
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=80G
#SBATCH --time=03:30:00
#SBATCH --output=val-seq-%j.log
# Closed-loop evaluation of one checkpoint on a range of VALIDATION cases inside one GPU allocation.
# Usage: sbatch ... evaluate_sequential.slurm TRAIN_DIR FIRST LAST
#   TRAIN_DIR: training run directory containing model/, checkpoints/ and optionally input_contract.json.
# Test splits stay held out. The crop recorded at training time is re-applied at inference.
set -euo pipefail
project="$SLURM_SUBMIT_DIR"
root=/scratch/$USER/vla-hpc
runtime="$root/ur5-pilot/.runtime"
python="$root/.runtime/env/bin/python"
train=$(readlink -f "${1:?training run directory}")
first=${2:?first validation index}
last=${3:?last validation index}
train_id=$(basename "$train")
# Latest-only runs save into ur5-v2-<mode>-<job>; runs keeping every checkpoint add --<step>_chkpt. Default: the last step.
# UR5_CHECKPOINT_STEP picks one step. UR5_EVAL_SPLIT=train is only for the memorization check.
step=${UR5_CHECKPOINT_STEP:-}
checkpoint=$(find "$train/checkpoints" -mindepth 1 -maxdepth 1 -type d -name "ur5-v2-*-$train_id--${step:-*}_chkpt" | sort -V | tail -1)
if [[ -z "$checkpoint" && -z "$step" ]]; then
  checkpoint=$(find "$train/checkpoints" -mindepth 1 -maxdepth 1 -type d -name "ur5-v2-*-$train_id" | head -1)
fi
[[ -n "$checkpoint" && -d "$checkpoint/lora_adapter" ]] || { echo "No usable checkpoint for training $train_id step ${step:-latest}" >&2; exit 1; }
split=${UR5_EVAL_SPLIT:-validation}
case "$split" in train|validation) ;; *) echo "Test splits stay held out" >&2; exit 2;; esac
dataset="$project/builds/2317182"
crop=""
[[ -s "$train/input_contract.json" ]] && crop=$("$python" -c "import json,sys;print(json.load(open(sys.argv[1]))['crop_box'])" "$train/input_contract.json")
export UR5_CROP_BOX="$crop"
out="$project/policy-runs/val-seq-$SLURM_JOB_ID"
mkdir -p "$out"
echo "train=$train checkpoint=$checkpoint crop='$crop' cases=$first..$last" | tee "$out/info.txt"
temp_runtime=$(mktemp -d "${SLURM_TMPDIR:-${TMPDIR:-/tmp}}/ur5-evalseq-$SLURM_JOB_ID.XXXXXXXX")
mkdir -p "$temp_runtime"/{home,kit-cache}
rsync -a --exclude='/Documents/Kit/shared/screenshots' "$runtime/home/" "$temp_runtime/home/"
cp -a "$runtime/kit-cache/." "$temp_runtime/kit-cache/"
server=""
cleanup() { [[ -n "$server" ]] && { kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; }; rm -rf -- "$temp_runtime"; }
trap cleanup EXIT
set +u; module load singularity/4.3.2; set -u
export HF_HOME="$root/.runtime/huggingface" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=2
for index in $(seq "$first" "$last"); do
  case_id=$("$python" - "$dataset/dataset_manifest.json" "$index" "$split" "${UR5_EVAL_CASES:-}" <<'PYCODE'
import sys,json
m=json.load(open(sys.argv[1]))
ids=[c['id'] for c in m['cases'] if c['split']==sys.argv[3]]
if sys.argv[4]:
  want=sys.argv[4].split(':');assert set(want)<=set(ids);ids=want
print(ids[int(sys.argv[2])])
PYCODE
)
  run="$out/$index"; mkdir -p "$run"/{source,exchange,data,logs}
  echo "case=$case_id split=$split index=$index train=$train_id crop=$crop" > "$run/case.txt"
  cp "$project/rigid-insertion/"*.py "$project/policy_server.py" "$project/data-adapter/crop.py" "$run/source/"
  cp "$dataset/dataset_manifest.json" "$run/source/manifest_v2.json"
  # run_policy.py refuses training scenarios; lift that only in this job's copy for the memorization check.
  if [[ "$split" == train ]]; then sed -i "s/not in ('validation','test_seen','test_unseen')/not in ('train','validation')/" "$run/source/run_policy.py"; grep -q "not in ('train','validation')" "$run/source/run_policy.py"; fi
  (cd "$run/source" && sha256sum *.py *.json) > "$run/source.sha256"
  PYTHONPATH="$run/source:$root/.runtime/openvla-oft" "$python" "$run/source/policy_server.py" --base "$train/model" --checkpoint "$checkpoint" \
     --dataset "$dataset" --run "$run" --exchange "$run/exchange" > "$run/policy-server.log" 2>&1 &
  server=$!
  for i in {1..180}; do
    [[ -s "$run/exchange/ready.json" ]] && break
    kill -0 "$server" 2>/dev/null || { tail -20 "$run/policy-server.log"; exit 1; }
    sleep 2
  done
  test -s "$run/exchange/ready.json"
  status=0
  timeout --signal=TERM --kill-after=30s 20m \
   singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
   --env "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}" --home "$temp_runtime/home:/root" \
   --bind "$temp_runtime/kit-cache:/isaac-sim/kit/cache" --bind "$run/data:/isaac-sim/kit/data" \
   --bind "$run/logs:/isaac-sim/kit/logs" --bind "$run:/results" --bind "$run/source:/task-code:ro" \
   --pwd /workspace/isaaclab "$runtime/isaac-lab-2.3.0-amd64.sif" /workspace/isaaclab/isaaclab.sh -p /task-code/run_policy.py \
   --headless --enable_cameras --manifest /task-code/manifest_v2.json --scenario-id "$case_id" \
   --policy-dir /results/exchange --policy-chunk-steps 2 --output /results > "$run/isaac.log" 2>&1 || status=$?
  touch "$run/exchange/stop"; kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; server=""
  "$python" - "$run" "$status" <<'PYCODE' || true
import sys,json
from pathlib import Path
p=Path(sys.argv[1]);s=json.loads((p/'summary.json').read_text()) if (p/'summary.json').exists() else None
print('CASE_DONE',p.name,'exit',sys.argv[2],json.dumps(None if s is None else {'success':s['task_success'],'queries':s['policy_query_count'],
      'lateral_mm':round(s['final_metrics']['tip_lateral_error_m']*1000,3),'tilt_deg':round(s['final_metrics']['axis_tilt_deg'],3),
      'depth_mm':round(s['final_metrics']['depth_m']*1000,3),'max_depth_mm':round(s['max_insertion_depth_m']*1000,3)}),flush=True)
PYCODE
done
echo VALIDATION_SEQUENCE_DONE "$out"
