#!/bin/bash -l
#SBATCH --job-name=ur5-haptic-w6
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:25:00
#SBATCH --output=matrix-%A_%a.log
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
read -r x y speed offset offset_y turn repeat < <(python3 - "$SLURM_ARRAY_TASK_ID" <<'PYCODE'
import json,sys
p=json.load(open(__import__('os').environ.get('MATRIX_FILE','matrix.json')))[int(sys.argv[1])]
print(*(p[k] for k in ('x','y','speed','offset','offset_y','turn','repeat')))
PYCODE
)
export ANGLE_ISOLATE_RUNTIME=1
exec bash ./job.slurm hold_tilt "$x" "$y" "$speed" "$offset" "$turn" "$repeat" 0 "$offset_y"
