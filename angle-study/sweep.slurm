#!/bin/bash -l
#SBATCH --job-name=ur5-angle-sweep
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:30:00
#SBATCH --output=sweep-%A_%a.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
case_list=${1:?Pass a TSV file with case, protocol, X degrees, Y degrees}
row=$(sed -n "$((SLURM_ARRAY_TASK_ID+1))p" "$case_list")
IFS=$'\t' read -r case_id protocol x y <<< "$row"
[[ -n "$case_id" && -n "$y" ]] || exit 2
mkdir -p "runs/$SLURM_JOB_ID"
printf '%s\n' "$case_id" > "runs/$SLURM_JOB_ID/case-id.txt"
export ANGLE_ISOLATE_RUNTIME=1
gpu_status=0
bash -l job.slurm "$protocol" "$x" "$y" || gpu_status=$?
if [[ -s "runs/$SLURM_JOB_ID/summary.json" ]]; then
    bash -l postprocess.slurm "$SLURM_JOB_ID"
fi
exit "$gpu_status"
