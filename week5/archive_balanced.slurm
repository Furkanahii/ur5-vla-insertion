#!/bin/bash -l
#SBATCH --job-name=ur5-balanced-archive
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=01:30:00
#SBATCH --output=balanced-archive-%j.log
set -euo pipefail
root=/scratch/$USER/vla-hpc/haptic-dec21
backup="$HOME/research-backups"
mkdir -p "$backup"
archive="$backup/ur5-balanced-2319951-$SLURM_JOB_ID.tar.gz"
cd "$root"
checkpoint=v2-pipeline/training/2319951/checkpoints/ur5-v2-pilot-2319951
run=v2-pipeline/policy-runs/2319952
test -s "$checkpoint/action_head--latest_checkpoint.pt"
test -s "$run/summary.json"
test -s v2-pipeline/training/2319951/metrics.json
tar --exclude='*/__pycache__' -czf "$archive.partial" \
    "$checkpoint" "$run" v2-pipeline/training/2319951/metrics.json \
    v2-pipeline/phase-check-2319950.json v2-pipeline/train-v2-2319951.log \
    v2-pipeline/train_v2.py v2-pipeline/train_v2.slurm v2-pipeline/data-adapter \
    haptic-dynamic/analysis-20261221/figures
gzip -t "$archive.partial"
tar -tzf "$archive.partial" > "$archive.contents.txt"
grep -q "$run/summary.json" "$archive.contents.txt"
grep -q "$checkpoint/action_head--latest_checkpoint.pt" "$archive.contents.txt"
mv "$archive.partial" "$archive"
sha256sum "$archive" > "$archive.sha256"
sha256sum -c "$archive.sha256"
printf 'BALANCED_ARCHIVE_VERIFIED %s\n' "$archive"
