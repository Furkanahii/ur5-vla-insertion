#!/bin/bash -l
#SBATCH --job-name=ur5-v2-tfds
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=48G
#SBATCH --time=03:00:00
#SBATCH --output=v2-tfds-%j.log
set -euo pipefail
project="$SLURM_SUBMIT_DIR"
root=/scratch/$USER/vla-hpc
source="$root/week5-work/week5/rigid-insertion"
python="$root/.runtime/env/bin/python"
export PYTHONPATH="$project/data-adapter:$project/rigid-insertion:$root/.runtime/openvla-oft"
export HF_HOME="$root/.runtime/huggingface" HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES="" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=2 TOKENIZERS_PARALLELISM=false
out="$project/builds/$SLURM_JOB_ID"
checkpoint="$HF_HOME/hub/models--moojink--openvla-7b-oft-finetuned-libero-10/snapshots/95220f9a3421a7ff12d4218e73d09ade830fa9a3"
mapfile -t runs < <("$python" - "$source" <<'PYCODE'
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
report=json.loads((root/'v2-night-production/final-summary.json').read_text())
assert report['all_scenarios_verified'] and report['expected']==323
assert len(report['cases'])==323
for case in report['cases']:
 assert case['task_success'] and case['outcome']=='verified_success'
 print(root/case['run'])
PYCODE
)
[[ ${#runs[@]} == 323 ]]
"$python" "$project/data-adapter/build_dataset.py" --manifest "$source/manifest_v2.json" --output "$out" "${runs[@]}"
"$python" "$project/data-adapter/smoke_adapter.py" --dataset "$out" --checkpoint "$checkpoint" "${runs[@]}"
printf 'V2_FULL_ADAPTER_VERIFIED %s\n' "$out"
