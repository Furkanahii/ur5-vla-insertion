# Week 5–6: UR5 policy and contact data

Technical state on 21 December 2026. The original 7 December handoff is preserved. The current sources are based on the team's V2 campaign and 15 December contact reference.

## Verified outputs

| Evidence | Result |
|---|---|
| V2 demonstration campaign | 323 successful episodes (200 train, 25 validation, 50 test seen, 48 test unseen) |
| V2 TFDS build 2317182 | 48,773 observations, 48,450 actions, 28,600 train and 3,575 validation chunks verified, real processor/collator batch |
| Training 2317280, 2317281 and 2319595 | 5-step smoke, checkpoints at logged steps 200 and 2,000 complete |
| Phase-balanced development 2319950 / 2319951 | Real batch check passed; independent 5,000-step checkpoint, validation L1 0.15552 (957 batches) |
| Learned closed loop 2319520 / 2319596 / 2319952 | Each 150 control steps, 75 actual model queries; all three unsuccessful insertion |
| Contact matrix 2317282 and pilot 2317168 | 14 configurations × 3 repeats, 86,400 physics rows; analysis 2319530 |
| Flat friction references 2232040_0/1 | Six reference cases passed at 120 and 240 Hz |
| Direct point moment 2317283_0/1 | Failed both timestep checks: detailed normal contact data undercounted weight support |
| Dynamic wrench reference 2319594 | Ten known moving-load phases passed: maximum phase RMS error approximately 0.000035 N and 0.000228 N·m |
| Dynamic peg pilots 2319634–2319636 | External force reconstruction agrees with the independently read normal + tangential resultant; +20° peak reconstructed tip moment 0.08893 N·m |
| Extended dynamic contact matrix 2319706 / 2319707 / 2319867 | All 40 additional runs and two pilots complete, 86,400 rows, 16,779 contact rows, 59 CSV columns, plots generated; maximum force reconstruction residual 0.000741 N |
| Persistent archives 2319781 / 2319802 | Both complete with gzip, content listing and SHA256 verification |

The pose-dependent model does not receive the evaluator's hole pose or haptic values. The first checkpoint used the cached LIBERO-10 backbone, newly initialized continuous action/proprio heads, LoRA rank 16, batch 1, learning rate 0.0001, one camera, eight-action chunks, frozen V2 train statistics and an offline logger. The first checkpoint is at logged step 200 (history entries 0–200); validation L1 was 0.35888 over 974 batches in the configured time window. The independent 2,000-step training completed with validation L1 0.17019 over 944 batches. Both read the same frozen validation split; the time-limited windows differ in count. The 150-step rollout reached the opening plane with 25.69 mm final lateral error and 5.98° final tilt. On the independent validation case 0, the 2,000-step checkpoint completed 150 actions and 75 queries, with final lateral error 7.035 mm, tilt 4.958°, and depth -0.348 mm. The same-case expert reaches 20.027 mm. On the same validation case 0, the independent 5,000-step phase-balanced checkpoint had validation L1 0.15552 over 957 batches. Despite a smaller final lateral error (4.938 mm), the final tilt increased to 6.952° and depth was -0.485 mm. At step 30 the expert lateral error was 0.248 mm with depth -24.994 mm; the 2,000-step policy had 8.097 mm error and depth -13.235 mm; the 5,000-step policy had 7.376 mm error and depth -12.139 mm. Both learned policies descend before alignment. A lower action loss alone did not solve alignment. The 200-step probe used a different case, so the same-start comparison applies to the expert and later two policies only. The earlier clamp counter included the ignored tool channel, which was set to zero for the fixed tool; direct action log comparison confirms no six-dimensional motion clipping. A later runner counts fixed tool overrides separately.

## Paths and reproduction

The existing authorized VALAR account has the runtime root at `/scratch/hpc-mkaraman/vla-hpc`. The V2 raw demonstration campaign is `week5-work/week5/rigid-insertion` under that root. Its stored final summary identifies every selected raw episode. Copy this directory's corresponding source to a new working directory for future jobs, or use the deployed working paths below. Preserve the 15 December manifest and source.

| Item | VALAR path relative to the runtime root |
| --- | --- |
| V2 raw runs | `week5-work/week5/rigid-insertion/runs` |
| V2 manifest and selection | `week5-work/week5/rigid-insertion/manifest_v2.json`, `v2-night-production/final-summary.json` |
| V2 dataset | `haptic-dec21/v2-pipeline/builds/2317182` |
| Trained checkpoints | `haptic-dec21/v2-pipeline/training/{2317281,2319595,2319951}/checkpoints/ur5-v2-pilot-<job>` |
| Model rollouts | `haptic-dec21/v2-pipeline/policy-runs/{2319520,2319596,2319952}` |
| Haptic matrix | `haptic-dec21/haptic-study/runs`, `analysis-20261221` |
| Dynamic wrench | `haptic-dec21/dynamic-wrench/runs/2319594` |
| Dynamic contact | `haptic-dec21/haptic-dynamic/runs`, `analysis-20261221` |

The V2 manifest SHA256 is over canonical JSON, not raw UTF-8 bytes: `118049668b99c3240c74d4ac5b4bbce7eafb0d52e9f24382c4764918784bc619`. The train-statistics file SHA256 is `62681bacd97311a17348ef7c076935340a4cc0409ba53412a8ddc95c24283ec9`. All four splits are preserved. Both test splits are excluded from fitting and training. Only validation is used for subsequent development. The seen-region initial offsets reach 10 mm and tilts 5°; unseen bands extend to 15 mm and 8°. The +10°/+20° haptic protocols are separate experiments, excluded from model training. The earlier seen-split case 0 was the initial learned-policy probe.

From the deployed V2 pipeline directory:

```bash
sbatch --partition=ai --account=ai --qos=ai build_v2.slurm
# The completed build ID is 2317182 in the existing environment.
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 train_v2.slurm 2317182 200 pilot
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 evaluate_policy.slurm 2317281 test_seen 0
# Phase-balanced development (use validation only for tuning).
sbatch --partition=ai --account=ai --qos=ai check_balanced.slurm
UR5_PHASE_BALANCED=1 sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 train_v2.slurm 2317182 5000 pilot
# After that training completes, substitute its job ID.
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 evaluate_policy.slurm 2319951 validation 0
```

The learned policy executes two of eight predicted actions, reobserves, then replans. Physics runs at 120 Hz and control at 20 Hz simulation time. Model inference executes on the host Python and the scene in the pinned Isaac container on the same GPU. Source snapshots and actual query/response logs are retained per run. Wall-clock inference and simulation time differ. No synthetic ground-truth action is substituted in the policy branch.

Research checkpoints remain on VALAR because they consist of large LoRA and head weights. Base weights and containers use their existing caches. The original V2 campaign and raw RGB are excluded from GitHub; this directory contains source, compact scientific data, reports and small reference videos.

## Haptic data

[Haptic interface and actual synchronized sample](HAPTIC_SCHEMA.md) documents the time/pose/velocity schema, tangent basis, reconstructed moment and model-input contract.

The 42-condition run set is a controlled pilot using fixed initial geometry, 0°, +10°, +20° X or 1 mm X offset, three descent speeds (2, 5, 10 mm/s), and two additional signed rotation commands at +10°/5 mm/s. Each configuration is repeated three times. The aligned reference succeeds for all nine repeats. With held tilt, the +10° trials reach about 8.5 mm and +20° about 4.1 mm; the 1 mm offset cases are blocked near the mouth. The 5 N guard latches measured pose at the next control step; it is not a hard force limit. Large transient forces exceeding 100 N for the 1 mm offset occur in the simulation. These are measured simulator values, not hardware force limits.

The normal + tangential resultant is a signed vector sum. At t=17.258333 s in 2232062, normal = (-4.55568, 0.34009, 4.28309) N and tangential = (4.50514, 0.28157, -4.23977) N. The norms are 6.262 and 6.193 N; the vector sum is (-0.05054, 0.62166, 0.04332) N with norm 0.62521 N. The ratio of the norms is 0.989, an apparent net ratio. The rigid material uses static/dynamic coefficients 0.4/0.3. Multi-contact normals and cancellation prevent interpreting that net ratio as a measured material coefficient. The dynamic matrix exports the chosen aggregate-normal tangent basis, both projected tangent components, the residual parallel to the normal, and a projected diagnostic ratio. Near-zero normal loads produce null ratios. All raw vectors are kept.

The detailed contact-point normal sum fails to reproduce the aggregated force in many samples. The known 1 kg plate reference reported about 9.81 N aggregated versus 4.905 N summed point normals in rest conditions. Therefore point-derived moment is diagnostic only.

The alternative Newton–Euler reconstruction starts from the measured parent-on-child joint wrench, peg mass/inertia, world-frame COM velocity, angular velocity, and gravity. The incoming joint wrench is transformed from the child frame, the inertia and gravity terms are removed, and the external moment is shifted to the measured peg tip. The known-load reference uses measured moving COM and rigid-body inertia with predeclared force RMS 0.1 N and moment RMS 0.01 N limits. The actual force resultant was independently checked against normal+friction in three contact/clear pilot runs; the maximum per-sample differences were below 0.00047 N. The reconstructed tip moment is a validated-known-load method applied to contact; independent true contact moment and real sensor calibration are still separate open checks. The completed dynamic matrix retains both reconstructed moment and earlier diagnostic point moment for comparison. Each of the 14 fixed configurations was repeated three times, with nearly identical deterministic outcomes. The full time series contains 86,400 rows (16,779 contact rows), 59 columns and a maximum reconstructed force residual of 0.000741 N. Across repeats at +10° and 5 mm/s the mean peak tip moment was 0.13064 N·m with no turning, 0.38947 N·m when the controller reduced tilt at 2°/s after contact, and 0.25301 N·m when increasing tilt at 2°/s. Mean maximum depths were 8.478, 13.101 and 7.354 mm respectively. These commanded angular rates are separate from the measured angular velocity time series. All nine centered zero-tilt repeats succeeded, whereas tilted and offset configurations remained blocked. The fixed-position and single tilt-axis study is a pilot, not full pose-space coverage.

The shared interface should preserve 120 Hz haptic samples before downsampling to the 20 Hz VLA control stream, with timestamp/pose/velocity, meaningful flags, and causal alignment to the previous control interval. Force normalization must be fitted on training only in any future force-conditioned model. The first trained model is RGB + language + proprio only.

## Technical recordings and data

- [First learned UR5 rollout (unsuccessful)](evidence/2026-12-21/UR5_OpenVLA_first_closed_loop_200steps.mp4)
- [2,000-step validation rollout (unsuccessful)](evidence/2026-12-21/UR5_OpenVLA_validation_2000steps.mp4)
- [5,000-step phase-balanced validation rollout (unsuccessful)](evidence/2026-12-21/UR5_OpenVLA_validation_5000steps.mp4)
- [Same-start expert vs both learned validation rollouts](evidence/2026-12-21/validation0_expert_vs_vla_2000_5000.png)
- [Validation L1 across training runs](evidence/2026-12-21/openvla_validation_loss_200_2000_5000.png)
- [+20° normal/tangential/resultant recording](evidence/2026-12-21/UR5_plus20_normal_tangent_resultant.mp4)
- [First training loss](evidence/2026-12-21/openvla_200_adim_kayip.png)
- [200 versus 2,000 logged training steps](evidence/2026-12-21/openvla_200_2000_kayip_karsilastirma.png)
- [Pose and speed comparisons](evidence/2026-12-21/hiz_poz_karsilastirmasi.png)
- [Time-aligned contact vectors](evidence/2026-12-21/temas_sonrasi_vektorler_20deg_5mms.png)
- [Angular velocity and contact comparison](evidence/2026-12-21/acisal_hiz_temasi_karsilastirma.png)
- [Reconstructed torque and force](evidence/2026-12-21/20deg_dinamik_tork_ve_kuvvet.png)
- [42-run original force study (gzip CSV)](evidence/2026-12-21/haptic-matrix-42-timeseries.csv.gz)
- [42-run dynamic force, pose, velocity, torque and ratio matrix (gzip CSV)](evidence/2026-12-21/dynamic-matrix-42-timeseries.csv.gz)
- [Dynamic matrix per-run/group results](evidence/2026-12-21/dynamic-matrix-42-results.json)
- [Dynamic torque and speed comparisons](evidence/2026-12-21/dynamic_torque_speed.png)
- [+20° force, moment and friction-ratio histories](evidence/2026-12-21/dynamic_20deg_torque_friction_history.png)

The `viewer/` implementation shows the measured X/Y/Z force components, arrows and time trace. Restore the actual 2232062 `rgb`, `steps.jsonl`, `physics_contact.jsonl`, and `config.json` to a local run directory. Run `python haptic-study/make_recording_view.py RUN_DIR VIEW_DIR`, copy `viewer/index.html` and `viewer/serve.py` to VIEW_DIR, then `python VIEW_DIR/serve.py`. Use the existing SSH control session with the local loopback-only viewer's live options when inspecting an active job. Original training RGB remains separate from annotated diagnostics.

## Current research boundary and handoff

All submitted V2 build, initial training, 2,000-step training, 5,000-step phase-balanced training, three policy rollouts, 42-run dynamic matrix, analysis and plot jobs completed. The phase-balanced CPU batch test drew 51 alignment, 38 insertion and 11 dwell chunks across 100 samples from the frozen training split; the batch action tensor was (2, 8, 7). The target distribution is 45/45/10; phase labels are used for sampling only. The 2,000- and 5,000-step checkpoint statistics files have identical SHA256 `7fc8bf85f0d69b6b09b55aefd3f15c0430f545ee18f8763f437a6fd0523ef5c2`. A broader validation evaluation and successful learned insertion are still open. Haptic features have not yet entered the visual policy. The next research comparison should measure alignment versus descent on frozen validation cases, preserve the held-out test splits, and calibrate any one-port wrench interface before training the haptic-conditioned model. Independent contact moment ground truth and real-robot validation are open.

The verified permanent archives are `~/research-backups/ur5-v2-2317182-2319781.tar.gz` (selected V2 raw runs, TFDS, first checkpoint and initial policy) and `~/research-backups/ur5-haptic-and-training-2319802.tar.gz` (force/moment studies, 2,000-step checkpoint and rollout). The 5,000-step checkpoint, rollout, source and metrics are being archived by job 2320986. Each archive script checks gzip integrity, required contents and SHA256 before reporting success. The GitHub evidence is sufficient to examine the results without the large weights and raw image files.

Source references: [Isaac Sim 5.1 contact data](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/python_scripting/environment_setup.html), [Isaac Lab 2.3 body COM state](https://isaac-sim.github.io/IsaacLab/v2.3.0/source/api/lab/isaaclab.assets.html), [OpenVLA-OFT](https://github.com/moojink/openvla-oft).
