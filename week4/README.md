# Week 4 task and evidence

The original plan assigns weeks 3-4 to the rigid UR5 insertion scene, Cartesian expert, synchronized episode logging, replayable demonstrations, episode schema, OpenVLA adapter and a separate rigid-soft contact feasibility report.

Start from the [week 5 technical handoff](HANDOFF_WEEK5.md) for exact current VALAR paths, the clean-checkout data-loader check, backup recovery and the remaining training/policy implementation tasks. [Experiment recordings](EXPERIMENT_MEDIA.md) contain technical measurements and selected videos.

## Verified rigid pipeline

The 25 November source snapshot is in `rigid-insertion/`. It records raw normal contact and raw wrist reaction data in evaluation fields, and supports independent delta-action replay. `data-adapter/` contains the corresponding adapter that explicitly excludes replay runs from demonstration training.

| Validation | Source runs | Outcome |
| --- | --- | --- |
| Open, rim and filled-hole controls | 2100932_0 through 2100932_2 | Three expected outcomes passed |
| Scripted demonstrations | 2100963_0 through 2100963_11 | 12 successful episodes |
| Independent delta replay | 2101017_0 through 2101017_11 | 12 accepted replays |
| Adapter and artifact closeout | CPU build 2160583, 7 December | Pixel/action/chunk/batch, raw artifact and backup checks passed |

The split is 8 training, 2 validation and 2 test episodes. Training statistics use 1,200 transitions. The adapter checks 1,812 observations, 1,800 actions, 1,144 training chunks and 286 validation chunks. Test normalization clipping is recorded in the evidence directory. This small conversion pilot provides limited training coverage.

Current sources and the original dated pilot remain available for reproducing their respective datasets. The latest rigid runner uses the same task geometry and action convention. Each GPU run preserves its own source hash.

## Run the rigid scene

The existing VALAR runtime root can be set with `VLA_PROJECT_ROOT`. It contains the SIF under `ur5-pilot/.runtime` and host Python under `.runtime/env`. Copy `rigid-insertion/` into an isolated working directory, then submit the checks, dataset and replay sequentially. The commands below use the account's existing `ai` resources after acceptance of the NVIDIA EULA.

```bash
cd rigid-insertion
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --export=ALL,ACCEPT_EULA=Y --array=0-2%1 job.slurm validation

sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --export=ALL,ACCEPT_EULA=Y --array=0-11%1 job.slurm dataset

# Replace RECORD_ARRAY_JOB_ID with the completed dataset array ID.
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --export=ALL,ACCEPT_EULA=Y --array=0-11%1 job.slurm replay RECORD_ARRAY_JOB_ID
```

Inspect Slurm status, each run's `summary.json`, checker output and source hash before reusing a dataset. `check_matrix.py` validates a complete array. `overlay_vectors.py` writes separate diagnostics while preserving raw training images.

## Build and verify the adapter

From the `week4` directory, run `sbatch --partition=ai --account=ai --qos=ai build_adapter.slurm RECORD_ARRAY_JOB_ID` after the twelve demonstrations have completed. `VLA_PROJECT_ROOT` selects the existing runtime root and `RIGID_PROJECT` selects the directory containing the recorded runs when it differs from `week4/rigid-insertion`.

The CPU job checks every input run, snapshots its source, builds a new TFDS dataset and runs the real processor/collator smoke check using cached model metadata. Model fine-tuning is scheduled in the following project phase.

## Model inputs and force interpretation

The model observation consists of RGB, the written instruction and eight-dimensional proprioception. Seven-dimensional delta actions encode base-frame translation, left-multiplied rotation and a fixed tool value. Hole ground truth, expert targets and contact measurements are reserved for evaluation.

The raw normal vector is a vector sum of normal contact contributions. The raw wrist reaction includes gravity and dynamics. The current records retain `external_contact_wrench_validated=false`. Initial force references and raw wrist calibration evidence are historical checks under their recorded conditions.

## Rigid-soft feasibility and larger angles

The [explicit soft-hole experiment](../soft-contact-week4/README.md) contains the separate deformable scene and numerical comparison. Its current result and limitations are summarized in [the project status](../docs/STATUS_TR.md).

The [larger-angle study](../angle-study/README.md) contains 32 tilted conditions and two upright references. It compares prealignment against maintaining tilt with a raw-normal-force guard. The runs are excluded from training.

[7 December evidence](evidence/2026-12-07/) includes the current adapter, raw artifact, replay and backup recheck. [25 November evidence](evidence/2026-11-25/) preserves the earlier closeout. Human schema discussion with the team and advisor is recorded through the normal research review process.
