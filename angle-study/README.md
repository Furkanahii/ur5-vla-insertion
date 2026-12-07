# Larger-angle study

This isolated experiment preserves the historical 4° limit and dataset in the repository-root `rigid-insertion/` pilot.

All 34 completed condition videos are available in the [technical recording catalog](media/conditions/README.md), with checksums in `media/conditions/index.json`. Raw images remain in the VALAR archive.
It is not a trained VLA, a force-recovery controller, or a hardware experiment.

## Questions and sequence

1. Inspect the current fixed-joint tool mount against a real UR5 flange. It was calibrated to point down in the start pose; physical coaxial mounting remains unresolved.
2. Run **prealign 0°**, then **prealign +5° about X**. Check measured preparation error, geometry, camera, torques and full output before increasing angles.
3. Run **hold_tilt +5° about X**: same position path and speed, but keep orientation. Compare where contact starts. A raw normal-force guard latches the measured pose at the next 20 Hz step; it does not relieve existing force or guarantee a 5 N maximum. Maximum decision delay is 50 ms. Opposing normal forces may cancel.
4. Compare ±5°, ±10°, ±15° around both base X and Y axes with both protocols. On 25 November the sweep was extended to ±20°, after a +20° X prealignment pilot. The matrix contains 32 tilted conditions plus a 0° reference for each protocol. This is exploratory condition coverage, with one attempt per condition.
5. Separately design recovery: detect contact → retreat → change alignment → reapproach. Compare with the same starts without recovery. This is **not implemented** here. First validate force/contact measurements.

Each run starts with the tip 25 mm above the opening, no XY offset. Translational descent is 45 mm over 10 seconds. Preparatory rotation and prealignment are limited to 2°/s. Other geometry/camera/controller settings match the original pilot. Keeping translation fixed in paired A/B conditions isolates the effect of orientation strategy. Actual measured preparation must converge within 0.5 mm/0.15°. A setup raw net normal norm at or above the guard threshold aborts the run; subthreshold contact is not ruled out.

`physics_contact.jsonl` logs the raw **net normal vector** at each 120 Hz physics step during the recorded episode. It is not calibrated wrench data; friction, contact points and moments are absent. `steps.jsonl` remains 20 Hz and contains actual pose/depth/angle, phase, last normal vector and interval peak. Use actual measurement timestamps, not movie duration, for comparisons.

`hold_tilt` can complete a valid measurement while failing insertion. The existing ≤1° success criterion is retained: maintaining 5–15° cannot count as successful insertion merely because the shaft moves downward. `measurement_completed`, `task_success`, `guard_triggered` and `validation_passed` have different meanings. For held tilt, validation means the measurement loop completed without numerical/preparation/torque-limit failure; it is **not physical force validation**. All study episodes are explicitly excluded from training.

## Local verification

```sh
python3 prepare_runner.py
python3 -m unittest discover -s . -p 'test_*.py' -v
python3 -m py_compile src/*.py
bash -n job.slurm
```

The CPU tests verify rotations, axis signs, bounds, matched position paths, angular rate, and force-guard latching. They cannot validate Isaac articulation, collisions, force accuracy, rendering or GPU compatibility.

## VALAR execution after VPN access

Upload this folder as `/scratch/hpc-mkaraman/vla-hpc/angle-study` without altering other experiments. From that directory submit one pilot at a time:

```sh
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:tesla_t4:1 --export=ALL,ACCEPT_EULA=Y job.slurm prealign 0 0
```

The final arguments select the protocol and the signed X/Y rotation components, for example `prealign 20 0` or `hold_tilt 0 -20`. On 25 November, `sweep.slurm` was used with `matrix-05-to-15.tsv` and `matrix-20.tsv` in a separate VALAR expansion directory. It renders a run's video after checking its recorded data.

With the full run videos restored under `angle-study/runs`, export descriptively named video copies with `python3 angle-study/export_presentation.py` from the repository root. Its generated `sunum-videolari` directory stays local and ignored. The personal meeting viewer is outside this repository. See [results.json](results.json) for measured results and [planned_cases.json](planned_cases.json) for coverage. The [experiment media catalog](../week4/EXPERIMENT_MEDIA.md) links each named file and lists command, measured tilt, depth, force and outcome.

## Reporting and later data use

Record case ID, intended/measured initial orientation, axis/frame, actual initial tip-to-hole XYZ, initial gap, alignment-before-contact, first contact time/pose/angle, maximum depth, normal-force peak, guard time, success and failure reason. Plot tilt/depth/force on one time axis; show an overview and a close-up with X/Y/Z axes. A different camera angle is a different view of the same condition, not another experimental condition. A crop cannot reveal occluded geometry.

Before training: expand successful demonstrations; explicitly label failed/guarded runs; freeze a new train/validation/test manifest; fit normalization on train only; audit clipping; integrate the UR5 loader into training; verify action units/frame and closed-loop application. The existing pilot adapter is not already a complete training launcher.

## Skeptical interpretation

Small visually does not mean mechanically negligible. At 2.69 degrees, an axis held at that tilt shifts about 0.94 mm over a 20 mm depth. The central question is remaining tilt at contact. The 5/10/15-degree sweep is exploratory coverage, not a calibrated fit boundary. A later fine sweep at 0/1/2/3 degrees and refinement near contact onset is a separate experiment.

Counterexamples: preparation/IK failure does not prove bore jamming; low net force does not prove absence of local contact; completing a held-tilt episode does not prove successful insertion; zero-degree success alone does not validate force accuracy. Our fixed 5 N guard threshold is provisional, not optimized. Keep paired descent timing identical; do not attribute differences from the historical 5-second descent to angle alone.

## 22 November pilot results

0°, +5°, +10°, +15° X-axis prealignment completed insertion; +5° held-tilt triggered the provisional force guard and did not complete insertion. All five GPU jobs and their CPU record/video checks completed. See the current matrix and presentation guide above for the 25 November follow-up.
