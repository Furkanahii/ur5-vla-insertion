#!/bin/bash -l
#SBATCH --job-name=ur5-v2-archive
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=03:00:00
#SBATCH --output=v2-archive-%j.log
set -euo pipefail
root=/scratch/$USER/vla-hpc
backup="$HOME/research-backups"
mkdir -p "$backup"
archive="$backup/ur5-v2-2317182-$SLURM_JOB_ID.tar.gz"
list=$(mktemp)
trap 'rm -f "$list"' EXIT
"$root/.runtime/env/bin/python" - "$root" > "$list" <<'PYCODE'
import json,sys
from pathlib import Path
root=Path(sys.argv[1])
raw=Path('week5-work/week5/rigid-insertion')
report=json.loads((root/raw/'v2-night-production/final-summary.json').read_text())
assert report['all_scenarios_verified'] and len(report['cases'])==323
for name in ['manifest_v2.json','v2-night-production/final-summary.json']:
 print(raw/name)
for case in report['cases']:
 assert case['outcome']=='verified_success'
 print(raw/case['run'])
for path in (
 'haptic-dec21/v2-pipeline/builds/2317182',
 'haptic-dec21/v2-pipeline/training/2317281/checkpoints',
 'haptic-dec21/v2-pipeline/training/2317281/metrics.json',
 'haptic-dec21/v2-pipeline/policy-runs/2319520',
 'haptic-dec21/v2-pipeline/rigid-insertion',
 'haptic-dec21/v2-pipeline/data-adapter',
 'haptic-dec21/v2-pipeline/train_v2.py',
 'haptic-dec21/v2-pipeline/train_v2.slurm',
 'haptic-dec21/v2-pipeline/policy_server.py',
 'haptic-dec21/v2-pipeline/evaluate_policy.slurm'):
 assert (root/path).exists(),path
 print(path)
PYCODE
tar --exclude='*/runtime' --exclude='*/.runtime' --exclude='*/__pycache__' -C "$root" -czf "$archive.partial" -T "$list"
gzip -t "$archive.partial"
tar -tzf "$archive.partial" > "$archive.contents.txt"
grep -q 'builds/2317182/adapter_verification.json' "$archive.contents.txt"
grep -q 'policy-runs/2319520/summary.json' "$archive.contents.txt"
grep -q 'lora_adapter/adapter_model.safetensors' "$archive.contents.txt"
mv "$archive.partial" "$archive"
sha256sum "$archive" > "$archive.sha256"
sha256sum -c "$archive.sha256"
printf 'V2_ARCHIVE_VERIFIED %s\n' "$archive"
