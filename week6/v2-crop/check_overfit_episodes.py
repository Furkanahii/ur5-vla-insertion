"""List which training scenarios UR5_OVERFIT_EPISODES=N selects, by matching their actions to the raw expert runs.

Usage: UR5_OVERFIT_EPISODES=N python check_overfit_episodes.py BUILD_DIR RIGID_INSERTION_DIR
"""
import json, sys
from pathlib import Path
import numpy as np
from ur5_loader import make_ur5_dataset

build, raw = Path(sys.argv[1]), Path(sys.argv[2])
stats = json.loads((build / 'train_statistics.json').read_text())['action']
q1, q9 = np.array(stats['q01']), np.array(stats['q99'])
want = [np.asarray(t['action'])[:, 0, :6] for t in make_ur5_dataset(build, 'train', decode_images=False, flatten=False)[0].as_numpy_iterator()]
cases = json.loads((raw / 'v2-night-production/final-summary.json').read_text())['cases']
V, ids = [], []
for c in (c for c in cases if c['split'] == 'train'):
    rows = [json.loads(l) for l in (raw / c['run'] / 'transitions.jsonl').open()]
    a = np.array([r['action'] for r in rows]); n = np.clip(2 * (a - q1) / (q9 - q1 + 1e-8) - 1, -1, 1)
    V.append(n); ids.append(c['case_id'])
V = np.stack(V); V[..., 6] = 0
found = []
for w in want:
    err = np.abs(V[:, :143, :6] - w).max((1, 2)); i = int(err.argmin()); assert err[i] < 1e-3 and np.sort(err)[1] > 1e-2, err.min()
    found.append(i)
sel = V[found]; idx = np.arange(143)[:, None] + np.arange(8)
blind = np.abs(np.median(sel, 0) - sel)[:, idx].mean()
print('CASES', ':'.join(ids[i] for i in found))
print('needed lateral motion mm', [[round(float(x) * 1000, 1) for x in (((V[i, :30, :2] + 1) / 2 * (q9 - q1)[:2] + q1[:2]).sum(0))] for i in found])
print('hole-blind per-step median L1 on these episodes', round(float(blind), 4))
