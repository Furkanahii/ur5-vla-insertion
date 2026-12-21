#!/bin/bash -l
#SBATCH --job-name=ur5-gate
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=gate-%j.log
# Pass (exit 0) only if the policy memorized its few training episodes. The long training depends on this job (afterok).
# Usage: sbatch ... gate_overfit.slurm OVERFIT_JOB HOLE_BLIND_L1
#   HOLE_BLIND_L1: error of a predictor that never sees the hole, on the same episodes (check_overfit_episodes.py).
set -euo pipefail
job=${1:?memorization training job}; blind=${2:?hole-blind L1}
root=/scratch/$USER/vla-hpc; python="$root/.runtime/env/bin/python"; out="$SLURM_SUBMIT_DIR/training/$job/metrics.json"
"$python" "$root/haptic-dec21/v2-pipeline/extract_training_metrics.py" --wandb-dir "$root/.runtime/openvla-oft/wandb" --job "$job" --output "$out" | cut -c1-120
"$python" - "$out" "$blind" <<'PY'
import json, sys
h = json.load(open(sys.argv[1])); blind = float(sys.argv[2])
val = [(r['_step'], r['VLA Val/Loss']) for r in h if 'VLA Val/Loss' in r]; tr = [r['VLA Train/Loss'] for r in h if 'VLA Train/Loss' in r]
print('train loss per 250 steps', [round(sum(tr[i:i+250]) / len(tr[i:i+250]), 4) for i in range(0, len(tr), 250)])
ok = val[-1][1] < 0.5 * blind
print('L1 on the memorized episodes', val, 'hole-blind', blind, 'limit', 0.5 * blind, 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
PY
