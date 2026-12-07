#!/bin/bash -l
#SBATCH --job-name=ur5-handoff-check
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:20:00
#SBATCH --output=handoff-%j.log
set -euo pipefail
project=${SLURM_SUBMIT_DIR:?Submit from the clean checkout week4 directory}
root=${VLA_PROJECT_ROOT:-/scratch/$USER/vla-hpc}
dataset=${UR5_DATASET:-$root/week4-canonical/builds/2160626}
rigid=${RIGID_PROJECT:-$root/rigid-force-20261125}
set +u
module load git/2.9.5
set -u
export PYTHONUNBUFFERED=1
"$root/.runtime/env/bin/python" "$project/check_handoff.py" \
  --runtime-root "$root" --dataset "$dataset" --rigid-project "$rigid" \
  --output "$project/builds/handoff-$SLURM_JOB_ID"
