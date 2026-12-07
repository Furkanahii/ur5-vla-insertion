# UR5 gravity diagnostics panel

This optional inspection tool exposes recorded wrist-height measurements and a manual Isaac Lab session. The canonical insertion training/replay pipeline is under `week4/`.

The recorded three-mode comparison is included in `media/`, with sampled live checks in `media/live-validation.json`. Gravity off, gravity on without feed-forward and gravity on with gravity-compensation torques are separate modes. The fixed-pose and Cartesian commands help inspect the distinction between actuator position targets and gravity feed-forward.

## Inspect the existing recordings

From this directory, run `python3 serve.py`, then open `http://127.0.0.1:8775/`. This uses the included recordings without VPN or GPU access. A live panel requires a separately allocated, running VALAR job.

## Optional live session

Submit from this directory on VALAR, with the cached runtime available.

```bash
sbatch --partition=ai --account=ai --qos=ai --gres=gpu:ampere_a40:1 \
  --export=ALL,ACCEPT_EULA=Y,VLA_PROJECT_ROOT=/scratch/hpc-mkaraman/vla-hpc live.slurm
```

`live_ur5.py` runs the scene from `pilot_scene.py`. The sibling `ur5-pilot/` supplies the episode and motion helpers. Requests and replies are kept in the ignored `sessions/JOB_ID` directory. `bridge.py JOB_ID status` reads job status on VALAR.

On the local computer, `python3 serve.py JOB_ID` uses the existing authorized SSH control socket. `VLA_SSH_CONTROL` overrides its default `/tmp/vla-week4-control`. The bridge expects the deployed lab at `/scratch/hpc-mkaraman/vla-hpc/gravity-lab`; deploy the source there before using this optional live path. No SSH login or live GPU session is started by the local web server.

`prepare_records.py` rebuilds the comparison from the historical pilot runs. Set `UR5_PILOT_RUNS` to the actual full raw-run directory. It needs Pillow, ffmpeg and the preserved source runs. The included video and JSON can be inspected without rebuilding them.

The recorded panel checks are historical evidence. This publication does not assert that a live session is currently running. Manual panel actions are diagnostic experiments and do not modify the canonical dataset.
