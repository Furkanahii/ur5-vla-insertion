# UR5 vision-language-action insertion

A research project on adapting OpenVLA-OFT to peg-in-hole insertion using simulated UR5 demonstrations in NVIDIA Isaac Lab.

[![CPU checks](https://github.com/Furkanahii/ur5-vla-insertion/actions/workflows/cpu-checks.yml/badge.svg)](https://github.com/Furkanahii/ur5-vla-insertion/actions/workflows/cpu-checks.yml)

[Week 6 current research](week6/README.md) · [Week 5 pipeline](week5/README.md) · [Current status in Turkish](docs/STATUS_TR.md) · [Week 5 technical handoff](week4/HANDOFF_WEEK5.md) · [Week 4 pipeline](week4/README.md) · [Soft-contact feasibility](week4/SOFT_FEASIBILITY.md) · [HPC setup](HPC_SETUP.md) · [Episode schema](ur5-pilot/EPISODE_SCHEMA.md)

## Verified results

The [December 22 update](week6/README.md) records the expanded contact matrix, patch-wise friction and tip torque comparisons, two 25-case validation sweeps, and a four-case memorization diagnostic. The 36,000-step cropped model completed with 20/25 (80%) strict insertion success on the same 25 validation cases, validation L1 0.01544, and median final lateral error 0.44 mm. Both frozen test splits remain separate. The December 7 historical baseline below remains available. The [December 21 update](week5/README.md) includes the 323-episode V2 dataset, trained UR5 checkpoint, first learned closed-loop attempt, and 42-run force/pose/speed study.

| Component | Evidence and result |
| --- | --- |
| Pretrained VLA reference | OpenVLA-OFT with LIBERO-10 and Panda, one successful trial per task, 10 tasks |
| UR5 motion and gravity | Camera/action recording, Cartesian motion and delta replay, gravity-compensated sampled Z tracking error about 0.18 mm |
| Rigid insertion | 8 mm peg, 9.5 mm hole, 20 mm target depth, open/rim/filled physical controls |
| Demonstrations and replay | 12 expert episodes and 12 independent replays, frozen 8/2/2 data split |
| OpenVLA data adapter | 1,812 observations and 1,800 actions, train-only normalization, native processor/collator check, fresh dataset build verified |
| Larger-angle comparison | 32 tilted conditions and two upright references, prealignment versus held tilt with a force guard |
| Rigid-soft feasibility | 16 factorial conditions and five follow-ups completed, deformation measured, contact and numerical limits documented |

The UR5 demonstrations use a scripted controller with simulator ground truth. The pretrained VLA reference uses images and language to control Panda in LIBERO. On 21 December the 200-, 2,000- and 5,000-step UR5 fine-tuning runs and three learned closed-loop evaluations completed. None achieved insertion success. The 42-run dynamic haptic matrix also completed. Details and recordings are in the [week 5–6 update](week5/README.md).

The soft-contact feasibility gate remains open. Some aggressive contact conditions invert finite elements, repeated trajectories differ, and geometric penetration exceeds the selected review tolerance. Gentler contact preserves positive sampled element volumes in the tested follow-ups, with about 0.219 mm penetration against a 0.200 mm review tolerance. Force readout and material calibration remain open. [Measured soft-contact results](week4/SOFT_FEASIBILITY.md)

## Watch the experiments

![UR5 rigid insertion scene](audit/2026-11-15/angular-dataset/angular-scene.png)

| Recording | What to look for |
| --- | --- |
| [Pretrained VLA in LIBERO](audit/2026-11-15/libero-demo.mp4) | Model-driven manipulation with Panda |
| [All 10 LIBERO reference recordings](audit/2026-11-15/libero-10/README.md) | One successful reference episode per task |
| [UR5 motion](deliverables/week2/ur5-motion.mp4) | Camera, Cartesian control and gravity compensation |
| [Rigid insertion](deliverables/handoff-2026-11-16/UR5_Yerlestirme_Referans.mp4) | Scripted alignment before descent |
| [+20 degree paired strategies](week4/media/rigid_plus20deg_X_prealign_vs_hold_tilt.mp4) | Same signed base-X start, prealignment versus held tilt |
| [All 34 larger-angle recordings](angle-study/media/conditions/README.md) | Signed angle, axis, strategy and outcome in each filename |
| [Gravity diagnostic panel](gravity-lab/README.md) | Three recorded modes and an optional manual controller |
| [Soft contact, coarse and fine mesh](week4/media/soft_offset3mm_120Hz_coarse_vs_fine_quality_limits.mp4) | Real deformation with documented numerical quality limits |
| [Gentler soft contact](week4/media/soft_offset1mm_240Hz_fine_contact_accuracy_pending_2160635_7.mp4) | Positive sampled element volumes, contact-accuracy review still open |

Each larger-angle condition was attempted once. The comparison at +20 degrees about base X reached about 20.00 mm with prealignment and 4.13 mm while holding tilt. The controller holds the measured pose when the raw-normal-force guard triggers. Contact recovery is a later research task.

## Repository map

| Directory | Purpose |
| --- | --- |
| `week5/` | V2 dataset, fine-tuning and learned rollout, haptic instrumentation and measured results |
| `week4/` | December 7 rigid source, replay checks, adapter build entry and dated evidence |
| `soft-contact-week4/` | Explicit tetrahedral soft block, factorial study, independent geometry analysis |
| `soft-contact-refined/` | Explicit peg collider and gentler-contact follow-ups |
| `angle-study/` | Larger-angle protocols, runners and measured results |
| `ur5-pilot/` | Motion, gravity and episode-interface pilot |
| `rigid-insertion/` and `data-adapter/` | Historical 15 November pilot matching its archived hashes |
| `deliverables/` and `audit/` | Dated deliveries, source plan, reference recordings and checks |
| `docs/` | Getting started, status and provenance |
| `gravity-lab/` | Recorded gravity comparison and optional manual diagnostic panel |
| `interactive-lab/` | Experimental scene exploration clients, with explicit connection limitations |

The historical pilot remains available with its original source hashes. Each new experiment records a separate source snapshot. Raw images, runtime containers and model weights are stored in the working data archive. [Setup and storage](HPC_SETUP.md)

Personal meeting notes, speaking scripts and preparation PDFs stay outside this repository. The technical handoff includes exact VALAR data/runtime paths and a clean-checkout adapter check. The week 5–6 package includes the implemented fine-tuning entry, learned-policy execution and current haptic evidence.

## CPU checks

Use Python 3.10 or later and install `requirements-test.txt`. Run these commands from the repository root.

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s ur5-pilot -p 'test_*.py' -v
PYTHONPATH=ur5-pilot python -m unittest discover -s rigid-insertion -p 'test_*.py' -v
python -m unittest discover -s data-adapter -p 'test_*.py' -v
python -m unittest discover -s angle-study -p 'test_*.py' -v
python -m unittest discover -s week4/rigid-insertion -p 'test_*.py' -v
python -m unittest discover -s week4/data-adapter -p 'test_*.py' -v
python -m unittest discover -s soft-contact-week4 -p 'test_*.py' -v
```

These suites passed 66 local tests. GitHub Actions runs the same seven suites. GPU physics and model behaviour have separate recorded validations.

## Research scope

The primary simulation campaign uses Isaac Lab 2.3.0 and Isaac Sim 5.1.0. A separate aligned Isaac Sim 6.2 reference was recorded on VALAR on 27 November. Pretrained OpenVLA-OFT inference uses the existing A40 environment.

The peg is fixed to the UR5 wrist. The tool mount was calibrated to point downward at the initial pose, with physical flange alignment still to be resolved for the laboratory setup. Raw normal contact vectors and raw wrist reactions retain their respective interpretation limits. Physical UR5 calibration and experiments follow the simulation phase.

[Isaac Lab](https://github.com/isaac-sim/IsaacLab) · [OpenVLA-OFT](https://github.com/moojink/openvla-oft) · [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)

Third-party software, weights and robot assets retain their own licences.
