#!/bin/bash -l
#SBATCH --job-name=angle-audit-video
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:05:00
#SBATCH --output=postprocess-%j.log
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
run_id=${1:?GPU run ID}
[[ "$run_id" =~ ^[0-9]+$ ]] || exit 2
py=/scratch/hpc-mkaraman/vla-hpc/.runtime/env/bin/python
"$py" check_study.py "runs/$run_id"
ffmpeg=$("$py" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')
"$ffmpeg" -hide_banner -loglevel error -n -framerate 20 -i "runs/$run_id/rgb/%04d.png" \
 -c:v libx264 -threads 1 -pix_fmt yuv420p -crf 20 -movflags +faststart "runs/$run_id/study.mp4"
