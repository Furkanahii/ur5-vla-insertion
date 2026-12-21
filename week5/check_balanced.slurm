#!/bin/bash -l
#SBATCH --job-name=ur5-phase-check
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:25:00
#SBATCH --output=phase-check-%j.log
set -euo pipefail
project="$SLURM_SUBMIT_DIR"
root=/scratch/$USER/vla-hpc
export PYTHONPATH="$project/data-adapter:$project/rigid-insertion:$root/.runtime/openvla-oft"
export HF_HOME="$root/.runtime/huggingface" HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES="" PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=2
"$root/.runtime/env/bin/python" "$project/check_balanced.py" "$project/builds/2317182" \
 "$root/.runtime/huggingface/hub/models--moojink--openvla-7b-oft-finetuned-libero-10/snapshots/95220f9a3421a7ff12d4218e73d09ade830fa9a3" "$project/phase-check-$SLURM_JOB_ID.json"
