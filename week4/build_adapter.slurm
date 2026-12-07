#!/bin/bash -l
#SBATCH --job-name=ur5-data-adapter
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:20:00
#SBATCH --output=adapter-%j.log
set -euo pipefail
project=${SLURM_SUBMIT_DIR:?Submit from the week4 directory}
root=${VLA_PROJECT_ROOT:-$(cd "$project/.." && pwd)}
rigid=${RIGID_PROJECT:-$project/rigid-insertion}
array=${1:?Provide the completed 12-demonstration array ID}
[[ $array =~ ^[0-9]+$ ]] || exit 2
python="$root/.runtime/env/bin/python"
output="$project/builds/$SLURM_JOB_ID"
code="$root/.runtime/week4-adapter-code-$SLURM_JOB_ID"
mkdir -p "$code"
cp -R "$project/data-adapter" "$project/rigid-insertion" "$code/"
export PYTHONPATH="$code/data-adapter:$code/rigid-insertion:$root/.runtime/openvla-oft"
export HF_HOME="$root/.runtime/huggingface" HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false TF_CPP_MIN_LOG_LEVEL=2
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=2
export CUDA_VISIBLE_DEVICES="" PYTHONUNBUFFERED=1
runs=()
for index in {0..11}; do
 run="$rigid/runs/${array}_${index}"
 "$python" "$code/rigid-insertion/check_force_insertion.py" "$run"
 runs+=("$run")
done
"$python" "$code/data-adapter/build_dataset.py" --manifest "$code/rigid-insertion/pilot_manifest.json" --output "$output" "${runs[@]}"
checkpoint_ref="$HF_HOME/hub/models--moojink--openvla-7b-oft-finetuned-libero-10/refs/main"
checkpoint="$HF_HOME/hub/models--moojink--openvla-7b-oft-finetuned-libero-10/snapshots/$(cat "$checkpoint_ref")"
"$python" "$code/data-adapter/smoke_adapter.py" --dataset "$output" --checkpoint "$checkpoint" "${runs[@]}"
cp -R "$code" "$output/source"
(cd "$output/source" && find . -name '*.py' -type f -exec sha256sum {} +) > "$output/source.sha256"
printf 'UR5_ADAPTER_VERIFIED build=%s\n' "$SLURM_JOB_ID"
