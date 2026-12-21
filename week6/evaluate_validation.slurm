#!/bin/bash -l
#SBATCH --job-name=ur5-v2-val-sweep
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=80G
#SBATCH --time=00:35:00
#SBATCH --output=val-sweep-%A_%a.log
set -euo pipefail
project="$SLURM_SUBMIT_DIR"
root=/scratch/$USER/vla-hpc
runtime="$root/ur5-pilot/.runtime"
python="$root/.runtime/env/bin/python"
train_id=${1:?Provide a completed training job ID}
split=${2:-validation}
index=${SLURM_ARRAY_TASK_ID:?Submit as an array over split indices}
[[ "$split" == validation ]] || { echo "Week 6 sweep is validation only; test splits stay held out"; exit 2; }
dataset="$project/builds/2317182"
train="$project/training/$train_id"
checkpoint="$train/checkpoints/ur5-v2-pilot-$train_id"
case_id=$("$python" - "$dataset/dataset_manifest.json" "$split" "$index" <<'PYCODE'
import sys,json
m=json.load(open(sys.argv[1])); split=sys.argv[2]
assert split in ('validation','test_seen','test_unseen')
print([c['id'] for c in m['cases'] if c['split']==split][int(sys.argv[3])])
PYCODE
)
run="$project/policy-runs/val-sweep-${SLURM_ARRAY_JOB_ID}/${index}"
mkdir -p "$run"/{source,exchange,data,logs}
cp "$project/rigid-insertion/"*.py "$run/source/"
cp "$dataset/dataset_manifest.json" "$run/source/manifest_v2.json"
cp "$project/policy_server.py" "$run/source/"
(cd "$run/source" && sha256sum *.py *.json) > "$run/source.sha256"
export PYTHONPATH="$run/source:$root/.runtime/openvla-oft"
export HF_HOME="$root/.runtime/huggingface" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
export TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=2
echo "case=$case_id split=$split index=$index train=$train_id" > "$run/case.txt"
"$python" "$run/source/policy_server.py" --base "$train/model" --checkpoint "$checkpoint" --dataset "$dataset" --run "$run" --exchange "$run/exchange" > "$run/policy-server.log" 2>&1 &
server=$!
cleanup() { touch "$run/exchange/stop"; kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; }
trap cleanup EXIT
for i in {1..180}; do
 [[ -s "$run/exchange/ready.json" ]] && break
 kill -0 "$server" 2>/dev/null || { tail -20 "$run/policy-server.log"; exit 1; }
 sleep 2
done
test -s "$run/exchange/ready.json"
set +u
module load singularity/4.3.2
set -u
nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv > "$run/gpu.csv"
# Isolated writable Kit cache/home per task so array tasks can run in parallel.
temp_runtime=$(mktemp -d "${SLURM_TMPDIR:-${TMPDIR:-/tmp}}/ur5-eval-$SLURM_JOB_ID.XXXXXXXX")
mkdir -p "$temp_runtime"/{home,kit-cache}
rsync -a --exclude='/Documents/Kit/shared/screenshots' "$runtime/home/" "$temp_runtime/home/"
cp -a "$runtime/kit-cache/." "$temp_runtime/kit-cache/"
cleanup() { touch "$run/exchange/stop"; kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; rm -rf -- "$temp_runtime"; }
timeout --signal=TERM --kill-after=30s 25m \
 singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
 --env "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}" --home "$temp_runtime/home:/root" \
 --bind "$temp_runtime/kit-cache:/isaac-sim/kit/cache" --bind "$run/data:/isaac-sim/kit/data" \
 --bind "$run/logs:/isaac-sim/kit/logs" --bind "$run:/results" --bind "$run/source:/task-code:ro" \
 --pwd /workspace/isaaclab "$runtime/isaac-lab-2.3.0-amd64.sif" /workspace/isaaclab/isaaclab.sh -p /task-code/run_policy.py \
 --headless --enable_cameras --manifest /task-code/manifest_v2.json --scenario-id "$case_id" \
 --policy-dir /results/exchange --policy-chunk-steps 2 --output /results
"$python" - "$run" <<'PYCODE'
import sys,json
from pathlib import Path
p=Path(sys.argv[1]);summary=json.loads((p/'summary.json').read_text());rows=[json.loads(l) for l in (p/'steps.jsonl').open()]
assert summary['model_used'] and summary['policy_query_count']>0 and len(rows)==150 and all('policy' in r for r in rows)
assert summary['policy_query_count']==len(list((p/'exchange').glob('response-*.json')))
episode=json.loads((p/'episode.json').read_text());assert not episode['eligible_for_insertion_dataset']
print('LEARNED_POLICY_EVALUATED',json.dumps(summary))
PYCODE
