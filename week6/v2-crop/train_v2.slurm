#!/bin/bash -l
#SBATCH --job-name=ur5-v2-crop-ft
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=train-v2-%j.log
set -euo pipefail
project="$SLURM_SUBMIT_DIR"
root=/scratch/$USER/vla-hpc
build=${1:?Provide V2 TFDS build job ID}
steps=${2:?Provide training steps}
mode=${3:?smoke or pilot}
dataset="$project/builds/$build"
python="$root/.runtime/env/bin/python"
export OFT_SOURCE="$root/.runtime/openvla-oft"
export PYTHONPATH="$project/data-adapter:$project/rigid-insertion:$OFT_SOURCE"
export HF_HOME="$root/.runtime/huggingface" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 WANDB_MODE=offline WANDB_SILENT=true
export PYTHONUNBUFFERED=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=2 TOKENIZERS_PARALLELISM=false
export TF_FORCE_GPU_ALLOW_GROWTH=true
"$python" - "$dataset" <<'PYCODE'
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
r=json.loads((p/'adapter_verification.json').read_text())
assert r['passed'] and r['tfds_observations_verified_pixel_for_pixel']==48773 and r['native_actions_verified']==48450
PYCODE
# The upstream trainer updates config/model helper files. Copy metadata into
# a job-local model directory and link only immutable large weight shards.
checkpoint="$HF_HOME/hub/models--moojink--openvla-7b-oft-finetuned-libero-10/snapshots/95220f9a3421a7ff12d4218e73d09ade830fa9a3"
run="$project/training/$SLURM_JOB_ID"
mkdir -p "$run/model" "$run/checkpoints"
batch=${UR5_BATCH:-1}; save=${UR5_SAVE_FREQ:-$steps}; decay=${UR5_DECAY_STEP:-100000}; latest=${UR5_SAVE_LATEST_ONLY:-true}
printf '{"crop_box": "%s", "phase_balanced": "%s", "batch_size": %s, "steps": %s, "lr_decay_step": %s, "overfit_episodes": %s}\n' \
 "${UR5_CROP_BOX:-}" "${UR5_PHASE_BALANCED:-0}" "$batch" "$steps" "$decay" "${UR5_OVERFIT_EPISODES:-0}" > "$run/input_contract.json"
"$python" - "$checkpoint" "$run/model" <<'PYCODE'
import shutil,sys,json
from pathlib import Path
source,dest=map(Path,sys.argv[1:])
index=json.loads((source/'model.safetensors.index.json').read_text())
shards=set(index['weight_map'].values())
for p in source.iterdir():
 if not p.is_file(): continue
 if p.name in shards: (dest/p.name).symlink_to(p.resolve())
 elif p.stat().st_size<20_000_000: shutil.copy2(p,dest/p.name)
assert all((dest/name).is_file() for name in shards)
PYCODE
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > "$run/gpu.csv"
# Initial controlled baseline: fresh continuous action/proprio heads, LoRA
# adaptation from the cached LIBERO model, one camera and 8-action chunks.
cd "$OFT_SOURCE"
"$python" -m torch.distributed.run --standalone --nnodes=1 --nproc-per-node=1 "$project/train_v2.py" \
 --vla_path "$run/model" --data_root_dir "$dataset" --dataset_name ur5_insertion_v2 \
 --run_root_dir "$run/checkpoints" --run_id_override "ur5-v2-$mode-$SLURM_JOB_ID" \
 --use_l1_regression true --use_diffusion false --use_proprio true --num_images_in_input 1 \
 --use_lora true --lora_rank 16 --merge_lora_during_training false --image_aug false \
 --batch_size "$batch" --grad_accumulation_steps 1 --learning_rate 0.0001 --num_steps_before_decay "$decay" --shuffle_buffer_size 128 \
 --max_steps "$steps" --save_freq "$save" --save_latest_checkpoint_only "$latest" \
 --use_val_set true --val_freq "$save" --val_time_limit "${UR5_VAL_SECONDS:-120}" --wandb_log_freq 1
printf 'UR5_V2_TRAINING_RETURNED %s\n' "$run"
