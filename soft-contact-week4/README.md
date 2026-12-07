# Rigid peg and deformable hole feasibility

The 16-condition study and five follow-ups have completed. Read the [measured feasibility report](../week4/SOFT_FEASIBILITY.md) for the observed contact and numerical limits.

This experiment addresses the separate rigid-soft feasibility gate in the original project plan. A prescribed rigid peg trajectory interacts with a tetrahedral elastomer block. It uses Isaac Lab 2.3.0 and the existing Isaac Sim 5.1.0 container.

## Geometry and boundary conditions

The block is 40 by 40 by 15 mm and has a through-opening with a nominal diameter of 9.5 mm. The kinematic peg diameter is 8 mm and its length is 30 mm. The bottom outer boundary nodes are fixed. Gravity is zero in this isolated contact test. Young's modulus is 100 kPa, Poisson ratio 0.4, density 1000 kg/m³ and material dynamic friction 0.25. These are assumed material values awaiting physical calibration.

`geometry.py` generates a conforming periodic grid and splits each cell into six tetrahedra. The same explicit topology is used for simulation and collision. The coarse mesh has 800 nodes and 3,072 tetrahedra. The fine mesh has 2,352 nodes and 10,368 tetrahedra. Polygonal bore minimum radii are approximately 4.727 and 4.740 mm. Local tests check positive element volumes, a watertight surface, and a half-space bound that excludes tetrahedra crossing the open bore.

The historical automatic cooking probe placed simulation nodes inside the hole and stopped. Its raw logs remain in the historical working directory. The explicit mesh is a new version of the experiment.

## Prescribed motion and comparison

The peg tip begins 2 mm above the surface. Each four-second run includes 0.5 s settling, 1.5 s descent to 3 mm nominal insertion, 0.5 s dwell and 1.5 s retraction. The `clear` control centres the peg. The `rim` case shifts the peg 3 mm along X.

The predeclared matrix in `planned_cases.json` contains 16 conditions. It combines clear/rim, 120/240 Hz, coarse/fine mesh and two repeats. PNG images and nodal geometry are sampled at 20 Hz. Each job preserves its source copy, hash, GPU metadata, USD scene and measured nodal positions.

## Local checks

```bash
python3 -m unittest discover -s . -p 'test_*.py' -v
python3 -m py_compile *.py
bash -n job.slurm
```

## VALAR execution

Place this directory at `/scratch/$USER/vla-hpc/soft-contact-week4`. The existing container is expected at `../ur5-pilot/.runtime/isaac-lab-2.3.0-amd64.sif`, and the existing host Python at `../.runtime/env/bin/python`.

After the NVIDIA EULA has been accepted, submit a single pilot, inspect its output, then submit the matrix.

```bash
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --export=ALL,ACCEPT_EULA=Y job.slurm rim 120 coarse 0

sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --export=ALL,ACCEPT_EULA=Y --array=0-15%1 job.slurm
```

`job.slurm` requires a completed summary and an independent `analyze_run.py` pass. The simulator's process exit status alone is insufficient because application cleanup can mask Python exceptions. Inspect `geometry_analysis.json` as well as Slurm state.

## Evidence and interpretation

`analyze_run.py` checks record length, signed tetrahedron volumes, clamp displacement and geometric intrusion into the prescribed peg. Collision surface triangles are clipped to the cylinder's axial span and their minimum distance to its axis is calculated. Capped-cylinder penetration is also measured by intersecting the surface with successively eroded cylinders. Its bisection resolution is about 3.9 micrometres. The geometry measurement is sampled at 20 Hz. Intermediate physics-step penetration requires additional measurement before a stronger bound can be claimed.

Force output is `null`. The current runner has no validated deformable contact-force readout. Material calibration and force-displacement validation remain future checks. The rigid-soft force reporting limitation is described in [NVIDIA's physics limitations](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/guides/current_limitations.html) and [Isaac Lab issue 806](https://github.com/isaac-sim/IsaacLab/issues/806).

This experiment is kept outside the UR5 demonstration training dataset. Its purpose is to document deformation, numerical behaviour, geometry checks and force-access limits for the week-4 feasibility report.
