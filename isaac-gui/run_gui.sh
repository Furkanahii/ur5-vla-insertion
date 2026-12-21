#!/bin/bash
# Start the full Isaac Sim editor inside an existing GPU allocation: srun --jobid=J --overlap bash run_gui.sh
set -eo pipefail
root=${VLA_PROJECT_ROOT:?}; here=$(cd "$(dirname "$0")" && pwd)
[[ ${ACCEPT_EULA:-} == Y ]] || { echo 'Set ACCEPT_EULA=Y after accepting the NVIDIA license.' >&2; exit 1; }
module load singularity/4.3.2
export SINGULARITY_TMPDIR=/tmp
sock=/tmp/isaac-gui-$USER-$SLURM_JOB_ID; mkdir -p -m 700 "$sock"; mkdir -p "$here"/{home,cache,data,logs}/
exec singularity exec --nv --cleanenv --env ACCEPT_EULA=Y,PYTHONUNBUFFERED=1,GUI_SOCKET=/gui-socket/s,OMNI_KIT_ACCEPT_EULA=YES \
  --home "$here/home:/root" --bind "$here/cache:/isaac-sim/kit/cache,$here/data:/isaac-sim/kit/data,$here/logs:/isaac-sim/kit/logs" \
  --bind "$here:/gui:ro,$sock:/gui-socket,$root/rigid-insertion:/task-code:ro,$root/ur5-pilot:/pilot-code:ro" \
  --pwd /isaac-sim "$root/ur5-pilot/.runtime/isaac-lab-2.3.0-amd64.sif" /isaac-sim/kit/kit /isaac-sim/apps/isaacsim.exp.full.kit \
  --no-window --/app/window/hideUi=false --/app/window/drawMouse=true --/app/window/width="${GUI_WIDTH:-1600}" --/app/window/height="${GUI_HEIGHT:-900}" \
  --/app/extensions/registryEnabled=0 --/telemetry/mode=off --exec /gui/gui_remote.py
