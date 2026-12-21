#!/bin/bash -l
#SBATCH --job-name=ur5-dynamic-contact
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:25:00
#SBATCH --output=angle-%j.log
set -euo pipefail
: "${SLURM_JOB_ID:?Submit with sbatch.}"
study=${SLURM_SUBMIT_DIR:?}
runtime=/scratch/hpc-mkaraman/vla-hpc/ur5-pilot/.runtime
image="$runtime/isaac-lab-2.3.0-amd64.sif"
[[ ${ACCEPT_EULA:-} == Y ]] || exit 1
protocol=${1:?prealign or hold_tilt}
x=${2:?rotation-vector X degrees}
y=${3:?rotation-vector Y degrees}
speed=${4:-4.5}
offset=${5:-0}
turn=${6:-0}
repeat=${7:-0}
live=${8:-0}
offset_y=${9:-0}
extra=()
[[ "$live" == 1 ]] && extra+=(--live-preview) || true
case "$protocol" in prealign|hold_tilt) ;; *) exit 2;; esac
test -s "$image"
run="$study/runs/$SLURM_JOB_ID"
code="$run/source"
writable="$run/runtime"
mkdir -p "$code" "$writable"/{data,logs}
cp "$study/src/"*.py "$study/src/pilot_manifest.json" "$code/"
(cd "$code" && sha256sum *.py *.json) > "$run/source.sha256"
printf '%s\n' 'docker://nvcr.io/nvidia/isaac-lab@sha256:f1eae1f847cc77e00738d919138d78dde9a12589da9a83b4909555a4abeddb20' > "$run/container.txt"
set +u
module load singularity/4.3.2
set -u
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$run/gpu.csv"
if [[ ${ANGLE_ISOLATE_RUNTIME:-0} == 1 ]]; then
    temp_runtime=$(mktemp -d "${SLURM_TMPDIR:-${TMPDIR:-/tmp}}/ur5-angle-$SLURM_JOB_ID.XXXXXXXX")
    trap 'rm -rf -- "$temp_runtime"' EXIT
    mkdir -p "$temp_runtime"/{home,kit-cache}
    rsync -a --exclude='/Documents/Kit/shared/screenshots' "$runtime/home/" "$temp_runtime/home/"
    cp -a "$runtime/kit-cache/." "$temp_runtime/kit-cache/"
    run_home="$temp_runtime/home"
    run_cache="$temp_runtime/kit-cache"
else
    exec 8>"$runtime/kit-cache.lock"
    flock 8
    run_home="$runtime/home"
    run_cache="$runtime/kit-cache"
fi
gpu_args=()
if [[ -n ${CUDA_VISIBLE_DEVICES:-} ]]; then gpu_args=(--env "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"); fi
timeout --signal=TERM --kill-after=30s 22m \
 singularity exec --nv --cleanenv --env ACCEPT_EULA=Y --env TERM=xterm --env PYTHONUNBUFFERED=1 \
 "${gpu_args[@]}" --home "$run_home:/root" \
 --bind "$run_cache:/isaac-sim/kit/cache" --bind "$writable/data:/isaac-sim/kit/data" \
 --bind "$writable/logs:/isaac-sim/kit/logs" --bind "$run:/results" --bind "$code:/task-code:ro" \
 --pwd /workspace/isaaclab "$image" /workspace/isaaclab/isaaclab.sh -p /task-code/run_insertion.py \
 --headless --enable_cameras --protocol "$protocol" --tilt-x-deg "$x" --tilt-y-deg "$y" --speed-mm-s "$speed" --contact-offset-x-mm "$offset" --contact-offset-y-mm "$offset_y" --turn-deg-s "$turn" --repeat "$repeat" "${extra[@]}" --output /results
python3 - "$run" <<'PY'
import json, math, sys
from pathlib import Path
run = Path(sys.argv[1])
rows = [json.loads(line) for line in (run/'physics_contact.jsonl').read_text().splitlines()]
summary = json.loads((run/'summary.json').read_text())
assert summary['measurement_completed'] and len(rows) == summary['physics_contact_samples']
def peak(key):
    return max(math.sqrt(sum(value*value for value in row[key])) for row in rows)
result = {
    'samples': len(rows),
    'normal_contact_steps': sum(row['hole_normal_contact_count'] > 0 for row in rows),
    'friction_anchor_steps': sum(row['hole_friction_anchor_count'] > 0 for row in rows),
    'normal_peak_n': peak('hole_normal_force_world_n'),
    'tangential_peak_n': peak('hole_tangential_force_world_n'),
    'guard_triggered': summary['guard_triggered'],
    'task_success': summary['task_success'],
    'external_force_resultant_rms_n':math.sqrt(sum(row['external_force_resultant_residual_n']**2 for row in rows)/len(rows)),
    'external_force_resultant_max_residual_n':max(row['external_force_resultant_residual_n'] for row in rows),
    'contact_external_force_rms_residual_n':math.sqrt(sum(row['external_force_resultant_residual_n']**2 for row in rows if row['hole_normal_contact_count']>0)/max(1,sum(row['hole_normal_contact_count']>0 for row in rows))),
    'peak_reconstructed_tip_torque_nm':peak('external_torque_tip_tcp_nm'),
    'reconstruction_calibrated_on_known_load':True,
    'independent_contact_torque_ground_truth':False,
}
assert result['samples'] > 0
(run/'force-components-summary.json').write_text(json.dumps(result, indent=2) + '\n')
print('FORCE_COMPONENTS_MEASURED', json.dumps(result))
PY
