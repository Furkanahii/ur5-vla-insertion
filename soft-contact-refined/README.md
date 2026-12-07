# Gentle contact and explicit peg collider follow-ups

These five exploratory follow-ups supplement the [16-condition rigid-soft study](../week4/SOFT_FEASIBILITY.md). Each condition has one trial. The records and settings are in [followup_results.json](followup_results.json) and the preserved per-run source on VALAR.

The peg uses an explicit 64-sided convex mesh. Its nominal diameter is 8 mm and height is 30 mm, with a 256-vertex hull limit. The polygonal chord error is about 4.8 micrometres. The elastomer block and material assumptions match the main study.

| Runs | X offset | Physics / mesh | Contact offset / position iterations |
| --- | --- | --- | --- |
| 2160616 | 3 mm | 240 Hz, fine | 0.1 mm / 64 |
| 2160623_1 and _7 | 1 mm | 120 Hz coarse, 240 Hz fine | 0.1 mm / 64 |
| 2160635_1 and _7 | 1 mm | 120 Hz coarse, 240 Hz fine | 0.5 mm / 128 |

The current runner reproduces the last row. Submit from this directory using the existing VALAR runtime layout.

```bash
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --cpus-per-task=2 --export=ALL,ACCEPT_EULA=Y --array=1,7%2 job.slurm
```

Each task uses a private copy of the Kit home/cache to support concurrent runs. The task records the contact settings, mesh, source hash and numerical output. Independent analysis follows the simulator process.

In the last two trials, sampled element volumes remained positive. Peak rim deformation was about 0.438 mm in the coarse trial and 0.719 mm in the fine trial. Capped-cylinder surface penetration was about 0.219 mm in each, above the study's 0.200 mm review tolerance. These results document a bounded qualitative prototype and an outstanding contact-accuracy limit.

Physics step and mesh differ between the paired endpoints. Contact offset and solver iterations were also changed together between the second and third rows. The current evidence supports reporting these observed configurations. Isolating individual parameter effects requires additional matched trials. Force readout and physical material calibration remain open.
