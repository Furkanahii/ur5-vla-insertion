#!/bin/bash -l
#SBATCH --job-name=ur5-desktop
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=desktop-%j.log

set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch.}"
project=${SLURM_SUBMIT_DIR:?}
cd "$project"
runtime="${VLA_PROJECT_ROOT:-$project/..}/ur5-pilot/.runtime"
image="$runtime/isaac-lab-2.3.0-amd64.sif"
test -s "$image"
[[ ${ACCEPT_EULA:-} == Y ]] || { echo 'Set ACCEPT_EULA=Y after accepting the NVIDIA license.' >&2; exit 1; }
run="$project/sessions/$SLURM_JOB_ID"
mkdir -p "$run" "$run/data" "$run/logs" "$run/x11" "$runtime/kit-cache" "$runtime/home/Documents/Kit/shared"
set +u
module load singularity/4.3.2
set -u
hostname -I > "$run/node-ip.txt"
hostname > "$run/node.txt"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
exec 8>"$runtime/kit-cache.lock"
flock 8
umask 077
python3 - "$run/Xauthority" <<'PYAUTH'
import os,struct,sys
fields=[b'',b'77',b'MIT-MAGIC-COOKIE-1',os.urandom(16)]
with open(sys.argv[1],'wb') as f:
    f.write(struct.pack('!H',65535))
    for field in fields: f.write(struct.pack('!H',len(field))+field)
PYAUTH
cp "$project/.vnc-auth" "$run/vnc-auth"
singularity exec --nv --cleanenv --env DISPLAY=:77 --env "XAUTHORITY=/explorer/sessions/$SLURM_JOB_ID/Xauthority" --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
    --env "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-0}" \
    --home "$runtime/home:/root" \
    --bind "$runtime/kit-cache:/isaac-sim/kit/cache" --bind "$run/data:/isaac-sim/kit/data" \
    --bind "$run/logs:/isaac-sim/kit/logs" --bind "$project:/explorer" \
    --bind "$project/../rigid-insertion:/task-code:ro" --bind "$project/../ur5-pilot:/pilot-code:ro" \
    --env PYTHONPATH=/task-code:/pilot-code \
    --bind "$run/x11:/tmp/.X11-unix" --bind "$project/bin/xkbcomp:/usr/bin/xkbcomp:ro" --bind "$project/bin/xkb:/usr/share/X11/xkb:ro" \
    --env "EXPLORER_JOB=$SLURM_JOB_ID" --pwd /workspace/isaaclab "$image" bash /explorer/desktop-inside.sh
