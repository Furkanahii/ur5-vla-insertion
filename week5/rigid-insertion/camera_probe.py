"""Camera probe: how precisely can a small CNN read the hole from the image, per zoom?

The probe runs render the 30-step align phase at 3x resolution (1920x1440)
with the contract camera. For an ideal pinhole camera, a longer focal length
at the same pose is exactly a centred crop of a shorter one, so every zoom is
evaluated from the SAME renders:

    zoom z  <=>  focal = base_focal * z,  crop = centre (W/z x H/z),  then 224x224

For each zoom (and optionally a square, undistorted crop) a ResNet-18 learns
to predict the hole-minus-peg-tip offset in x/y (mm) from the 224x224 image
alone, as the policy must. Training uses train cases only (15% of them held
out for model selection); errors are reported on test_seen and test_unseen.

This measures how much hole-position information reaches the model input. It
does not show whether OpenVLA will use it; prefer the widest view whose error
has stopped improving.

    python camera_probe.py PROJECT PROBE_ARRAY_ID [--zooms 1 1.5 2 2.5 3 3.5]
"""
import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image

from camera_check import evaluate as geometry_report
from dataset_manifest import load_manifest

OUT_SIZE = 224
CLEARANCE_MM = 0.75
SPLIT_NAMES = ('train', 'val', 'test_seen', 'test_unseen')


def crop_box(width, height, zoom, square=False):
    """Centred crop that a camera with focal*zoom at the same pose would see (as floats)."""
    if zoom < 1:
        raise ValueError('zoom must be >= 1: a crop cannot widen the view')
    crop_h = height / zoom
    crop_w = crop_h if square else width / zoom
    left, top = (width - crop_w) / 2, (height - crop_h) / 2
    return (left, top, left + crop_w, top + crop_h)


def variant_name(zoom, square):
    return f"z{zoom:g}{'-square' if square else ''}"


def holdout_val(scenario_id, fraction=0.15):
    """Deterministic case-level split of the probe's train cases into train/val."""
    return int(hashlib.sha256(scenario_id.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < fraction


def load_records(project, array_id, manifest):
    """One record per finished probe run of this array, in manifest order."""
    records, missing = [], []
    for index, case in enumerate(manifest['cases']):
        run = Path(project) / 'runs' / f'{array_id}_{index}'
        if not run.is_dir():
            continue
        probe = run / 'probe.json'
        if not probe.exists():
            missing.append(index)
            continue
        data = json.loads(probe.read_text())
        if data['scenario_id'] != case['id'] or data['split'] != case['split']:
            raise ValueError(f'{run}: probe does not match manifest case {index}')
        split = data['split']
        if split == 'train':
            split = 'val' if holdout_val(case['id']) else 'train'
        elif split not in ('test_seen', 'test_unseen'):
            continue  # validation cases are not part of the probe
        data['run'], data['index'], data['probe_split'] = run, index, split
        records.append(data)
    if not records:
        raise ValueError('No probe runs found for this array.')
    shapes = {tuple(r['camera_resolution']) for r in records}
    focals = {r['camera_focal_length_mm'] for r in records}
    if len(shapes) != 1 or len(focals) != 1:
        raise ValueError(f'Probe runs disagree on resolution {shapes} or focal length {focals}.')
    return records, missing


def build_variants(records, variants, out_size=OUT_SIZE):
    """Decode each frame once; produce every (zoom, square) crop resized to out_size."""
    frames = [(r, f) for r in records for f in r['frames']]
    n = len(frames)
    images = {v: np.empty((n, out_size, out_size, 3), dtype=np.uint8) for v in variants}
    labels = np.empty((n, 2), dtype=np.float32)
    meta = {'split': [], 'ood_kind': [], 'step': [], 'case': []}
    for i, (record, frame) in enumerate(frames):
        with Image.open(record['run'] / frame['rgb']) as image:
            image = image.convert('RGB')
            width, height = image.size
            for zoom, square in variants:
                box = crop_box(width, height, zoom, square)
                images[(zoom, square)][i] = np.asarray(image.resize((out_size, out_size), Image.LANCZOS, box=box))
        labels[i] = frame['hole_minus_tip_xy_mm']
        meta['split'].append(record['probe_split'])
        meta['ood_kind'].append(record.get('ood_kind'))
        meta['step'].append(frame['step'])
        meta['case'].append(record['index'])
    return images, labels, {k: np.array(v, dtype=object if k == 'ood_kind' else None) for k, v in meta.items()}


def error_summary(predicted, truth):
    radial = np.linalg.norm(predicted - truth, axis=1)
    return {'frames': int(len(radial)), 'mean_mm': float(radial.mean()), 'median_mm': float(np.median(radial)),
            'p90_mm': float(np.percentile(radial, 90)), 'within_clearance': float((radial < CLEARANCE_MM).mean()),
            'within_half_mm': float((radial < 0.5).mean())}


def train_localiser(images, labels, split, seed, epochs, batch_size, device, log=print):
    """ResNet-18 from scratch; returns predictions (mm) for every frame from the best-val epoch."""
    import torch
    import torchvision
    torch.manual_seed(seed)
    np.random.seed(seed)
    train_idx, val_idx = np.where(split == 'train')[0], np.where(split == 'val')[0]
    if len(train_idx) == 0 or len(val_idx) == 0:
        raise ValueError('Need both train and held-out train (val) frames.')
    y_mean, y_std = labels[train_idx].mean(0), labels[train_idx].std(0) + 1e-6
    x_all = torch.from_numpy(images).to(device)  # uint8 NHWC, kept on device
    y_all = torch.from_numpy((labels - y_mean) / y_std).to(device)
    mean = torch.tensor([0.485, 0.456, 0.406], device=device).view(1, 3, 1, 1)
    std = torch.tensor([0.229, 0.224, 0.225], device=device).view(1, 3, 1, 1)

    def prepare(idx, augment):
        x = x_all[idx].permute(0, 3, 1, 2).float() / 255
        if augment:  # photometric only: geometry is the signal
            b = x.shape[0]
            x = (x * (1 + 0.2 * (torch.rand(b, 1, 1, 1, device=device) - 0.5))
                 + 0.1 * (torch.rand(b, 1, 1, 1, device=device) - 0.5)).clamp(0, 1)
        return (x - mean) / std

    model = torchvision.models.resnet18(weights=None, num_classes=2).to(device)
    optimiser = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    steps_per_epoch = math.ceil(len(train_idx) / batch_size)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, max_lr=1e-3, total_steps=epochs * steps_per_epoch)

    def predict(idx):
        model.eval()
        out = []
        with torch.no_grad():
            for start in range(0, len(idx), 256):
                out.append(model(prepare(torch.as_tensor(idx[start:start + 256], device=device), False)))
        return torch.cat(out).cpu().numpy() * y_std + y_mean

    best, best_state = float('inf'), None
    for epoch in range(epochs):
        model.train()
        order = torch.as_tensor(np.random.permutation(train_idx), device=device)
        for start in range(0, len(order), batch_size):
            idx = order[start:start + batch_size]
            loss = torch.nn.functional.smooth_l1_loss(model(prepare(idx, True)), y_all[idx])
            optimiser.zero_grad(set_to_none=True)
            loss.backward()
            optimiser.step()
            schedule.step()
        val_error = float(np.linalg.norm(predict(val_idx) - labels[val_idx], axis=1).mean())
        if val_error < best:
            best, best_state = val_error, {k: v.detach().clone() for k, v in model.state_dict().items()}
        if epoch % 5 == 0 or epoch == epochs - 1:
            log(f'  epoch {epoch + 1}/{epochs} val_mean_mm {val_error:.3f} best {best:.3f}')
    model.load_state_dict(best_state)
    return predict(np.arange(len(labels))), best


def summarise(predicted, labels, meta):
    out = {}
    for name in SPLIT_NAMES:
        mask = meta['split'] == name
        if mask.any():
            out[name] = error_summary(predicted[mask], labels[mask])
    for kind in ('offset', 'tilt', 'both'):
        mask = (meta['split'] == 'test_unseen') & (meta['ood_kind'] == kind)
        if mask.any():
            out[f'test_unseen_{kind}'] = error_summary(predicted[mask], labels[mask])
    for name in ('test_seen', 'test_unseen'):
        late = (meta['split'] == name) & (meta['step'] >= 25)  # peg nearly above the hole: the precision that matters
        if late.any():
            out[f'{name}_late_align'] = error_summary(predicted[late], labels[late])
    return out


def recommend(rows, margins, tolerance=0.10, min_margin_px=40):
    """Smallest focal whose test_seen mean error is within `tolerance` of the best and that keeps a frame margin."""
    squash = [r for r in rows if not r['square']]
    best = min(r['test_seen_mean_mm'] for r in squash)
    for r in sorted(squash, key=lambda r: r['focal_mm']):
        if r['test_seen_mean_mm'] <= best * (1 + tolerance) and margins[r['focal_mm']] >= min_margin_px:
            return r['focal_mm']
    return None


def plot(rows, margins, path, base_focal):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axis = plt.subplots(figsize=(9, 5.5), dpi=150)
    for square, marker in ((False, 'o'), (True, 's')):
        sub = sorted((r for r in rows if r['square'] == square), key=lambda r: r['focal_mm'])
        if not sub:
            continue
        label = 'square crop' if square else '4:3 squashed to 224² (current pipeline)'
        for split, colour in (('test_seen', '#2166AC'), ('test_unseen', '#CC8410')):
            axis.plot([r['focal_mm'] for r in sub], [r[f'{split}_mean_mm'] for r in sub], marker=marker,
                      color=colour, ls='-' if not square else ':', label=f'{split.replace("_", " ")} · {label}')
    axis.axhline(CLEARANCE_MM, color='#5F626A', ls='--', lw=1)
    axis.text(axis.get_xlim()[0], CLEARANCE_MM, ' 0.75 mm radial clearance', va='bottom', color='#5F626A', fontsize=9)
    out = [f for f, m in margins.items() if m <= 0]
    if out:
        axis.axvspan(min(out), max(margins), color='#ECE9E1', zorder=0)
    axis.set_xlabel(f'Equivalent focal length (mm), from {base_focal:g} mm renders')
    axis.set_ylabel('Mean hole-position error (mm)')
    axis.grid(alpha=.3)
    axis.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('project', type=Path)
    parser.add_argument('array_id')
    parser.add_argument('--manifest', default='manifest_v2.json')
    parser.add_argument('--zooms', type=float, nargs='+', default=[1, 1.5, 2, 2.5, 3, 3.5])
    parser.add_argument('--square-zooms', type=float, nargs='*', default=[1.5, 2.5, 3])
    parser.add_argument('--seeds', type=int, nargs='+', default=[0, 1])
    parser.add_argument('--epochs', type=int, default=40)
    parser.add_argument('--batch-size', type=int, default=64)
    parser.add_argument('--device', default=None)
    parser.add_argument('--out-size', type=int, default=OUT_SIZE)
    args = parser.parse_args(argv)
    if not args.array_id.isdigit():
        parser.error('Expected the probe array job ID.')
    import torch
    device = args.device or ('cuda' if torch.cuda.is_available() else 'cpu')
    manifest, manifest_sha = load_manifest(args.project / args.manifest)
    records, missing = load_records(args.project, args.array_id, manifest)
    base_focal = records[0]['camera_focal_length_mm']
    variants = [(z, False) for z in args.zooms] + [(z, True) for z in args.square_zooms]
    started = time.time()
    images, labels, meta = build_variants(records, variants, args.out_size)
    print(f'PROBE_DATA {len(records)} runs, {len(labels)} frames, {len(variants)} variants, '
          f'{time.time() - started:.0f}s, device {device}', flush=True)
    counts = {name: int((meta['split'] == name).sum()) for name in SPLIT_NAMES}
    margins = {}
    rows, detail = [], {}
    for zoom, square in variants:
        focal = round(base_focal * zoom, 3)
        if focal not in margins:
            margins[focal] = geometry_report(manifest, focal)['worst_margin_px']
        runs = []
        for seed in args.seeds:
            print(f'VARIANT {variant_name(zoom, square)} focal {focal} seed {seed}', flush=True)
            predicted, best_val = train_localiser(images[(zoom, square)], labels, meta['split'], seed,
                                                  args.epochs, args.batch_size, device)
            runs.append(summarise(predicted, labels, meta) | {'best_val_mean_mm': best_val})
        detail[variant_name(zoom, square)] = runs
        row = {'variant': variant_name(zoom, square), 'zoom': zoom, 'square': square, 'focal_mm': focal,
               'frame_margin_px_640': round(margins[focal], 1)}
        for key in ('test_seen', 'test_unseen', 'test_seen_late_align', 'test_unseen_late_align'):
            for metric in ('mean_mm', 'p90_mm', 'within_clearance'):
                values = [r[key][metric] for r in runs if key in r]
                row[f'{key}_{metric}'] = float(np.mean(values)) if values else None
        rows.append(row)
        print('RESULT', json.dumps(row), flush=True)
    baseline = {name: error_summary(np.repeat(labels[meta['split'] == 'train'].mean(0, keepdims=True),
                                              int((meta['split'] == name).sum()), 0), labels[meta['split'] == name])
                for name in ('test_seen', 'test_unseen') if (meta['split'] == name).any()}
    suggestion = recommend(rows, margins)
    out = args.project / f'camera-probe-{args.array_id}'
    out.mkdir(exist_ok=True)
    report = {'probe_array_id': args.array_id, 'manifest_sha256': manifest_sha, 'base_focal_mm': base_focal,
              'render_resolution': records[0]['camera_resolution'], 'runs_used': len(records),
              'runs_without_probe_json': missing, 'frames_per_split': counts, 'seeds': args.seeds,
              'epochs': args.epochs, 'model': 'ResNet-18 from scratch, photometric augmentation only',
              'target': 'hole-minus-peg-tip x/y in the base frame (mm), image only',
              'predict_train_mean_baseline': baseline, 'rows': rows, 'per_seed': detail,
              'suggested_focal_mm': suggestion,
              'suggestion_rule': 'smallest focal within 10% of the best test_seen mean error, with >= 40 px frame margin',
              'caveat': 'Information in the image, not OpenVLA performance; robot occlusion is included because it is rendered.'}
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    with (out / 'summary.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    try:
        plot(rows, margins, out / 'error_vs_focal.png', base_focal)
    except ImportError:
        print('matplotlib not available: no plot written')
    print('BASELINE', json.dumps(baseline))
    print('SUGGESTED_FOCAL_MM', suggestion, '->', out)
    return report


if __name__ == '__main__':
    main()
