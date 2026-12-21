#!/bin/bash -l
#SBATCH --job-name=ur5-haptic-archive
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=03:00:00
#SBATCH --output=followup-archive-%j.log
set -euo pipefail
root=/scratch/$USER/vla-hpc/haptic-dec21
backup="$HOME/research-backups"
mkdir -p "$backup"
archive="$backup/ur5-haptic-and-training-$SLURM_JOB_ID.tar.gz"
test -s "$root/haptic-dynamic/analysis-20261221/matrix_results.json"
test -s "$root/v2-pipeline/training/2319595/checkpoints/ur5-v2-pilot-2319595/action_head--latest_checkpoint.pt"
test -s "$root/v2-pipeline/policy-runs/2319596/summary.json"
tar --exclude='*/runtime' --exclude='*/.runtime' --exclude='*/__pycache__' \
 -czf "$archive.partial" -C "$root" haptic-study haptic-dynamic dynamic-wrench torque-reference \
 v2-pipeline/training/2319595/checkpoints v2-pipeline/policy-runs/2319596
gzip -t "$archive.partial"
tar -tzf "$archive.partial" > "$archive.contents.txt"
grep -q 'analysis-20261221/matrix_results.json' "$archive.contents.txt"
grep -q 'v2-pipeline/policy-runs/2319596/summary.json' "$archive.contents.txt"
mv "$archive.partial" "$archive"
sha256sum "$archive" > "$archive.sha256"
sha256sum -c "$archive.sha256"
printf 'FOLLOWUP_ARCHIVE_VERIFIED %s\n' "$archive"
