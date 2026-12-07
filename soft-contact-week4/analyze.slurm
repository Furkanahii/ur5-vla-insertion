#!/bin/bash -l
#SBATCH --job-name=soft-hole-analysis
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:15:00
#SBATCH --output=analysis-%j.log
set -euo pipefail
project=${SLURM_SUBMIT_DIR:?}
array=${1:?Provide the completed 16-condition array ID}
python="$project/../.runtime/env/bin/python"
output="$project/studies/$SLURM_JOB_ID"
mkdir -p "$output/source"
cp "$project/"*.py "$project/planned_cases.json" "$output/source/"
(cd "$output/source" && sha256sum *.py *.json) > "$output/source.sha256"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$python" "$output/source/compare_study.py" --root "$project" --array "$array" --output "$output"
