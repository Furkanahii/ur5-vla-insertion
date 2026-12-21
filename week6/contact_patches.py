"""Per-contact-patch normal/tangential decomposition, friction ratio and tip moment.

Why: the peg-hole contact has several simultaneous patches (typically a wall patch and a rim/edge patch on
opposite sides). The aggregate normal and friction vectors partly cancel, so sqrt(Ftx^2+Fty^2)/Fn on the
aggregate is not a friction coefficient. The detailed PhysX point data report zero normal impulse at the
rim-edge points while still reporting their friction anchors; the aggregate normal force matrix does include
that load. We therefore
  1. cluster normal points and friction anchors into contact sides (azimuth around the hole axis, single linkage),
  2. take each patch's reported point normals, and assign the residual (aggregate - sum of point normals)
     to the single patch whose friction is non-zero but whose reported normal is zero ("inferred" patch),
  3. per patch: Fn, unit normal n, tangential friction in the basis
       t_axial = peg axis projected onto the contact plane, t_circ = n x t_axial,
     mu = sqrt(Ft_axial^2 + Ft_circ^2) / Fn, and the slip speed of the peg material point at the patch,
  4. tip moment from the patches, compared with the validated Newton-Euler tip moment (independent check).

Usage: python contact_patches.py RUN_DIR [RUN_DIR ...] --out OUT_DIR
Writes OUT_DIR/<run>-patches.csv.gz (one row per patch per physics sample) and OUT_DIR/<run>-patch-summary.json.
"""
import argparse, csv, gzip, json, math
from pathlib import Path
import numpy as np

LINK_DEG = 25.0        # single-linkage azimuth gap (deg) for one contact side
FN_MIN = 0.05          # N, below this a ratio is undefined
SLIP_MIN = 0.5e-3      # m/s, slip speed separating sliding from sticking
ZERO = 1e-6
VALID = ('complete', 'one_patch_inferred', 'residual_assigned_by_tangency')


def quat_rotate(q, v):
    w, x, y, z = q
    u = np.array([x, y, z]); v = np.asarray(v, float)
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def clusters(points_mm):
    """Group contact points by the side of the hole they touch (azimuth around the hole axis, single linkage).

    A tilted peg touches the wall along a line that can span several millimetres in depth, so distance-based
    clustering would split one physical contact. Contacts on opposite sides stay separate."""
    az = np.degrees(np.arctan2(points_mm[:, 1], points_mm[:, 0]))
    n = len(az); label = [-1] * n; k = 0
    for i in range(n):
        if label[i] >= 0:
            continue
        label[i] = k; stack = [i]
        while stack:
            a = stack.pop()
            d = np.abs((az - az[a] + 180) % 360 - 180)
            for b in np.where(d < LINK_DEG)[0]:
                if label[b] < 0:
                    label[b] = k; stack.append(b)
        k += 1
    return np.array(label), k


def analyse_sample(r):
    tip_w = np.array(r['tcp_position_world_m']); tip_h = np.array(r['tcp_position_hole_m'])
    origin = tip_w - tip_h                                 # hole frame axes equal world axes
    P = np.array(r['hole_normal_contact_points_world_m'], float).reshape(-1, 3)
    N = np.array(r['hole_normal_contact_vectors_world_n'], float).reshape(-1, 3)
    Q = np.array(r['hole_friction_points_world_m'], float).reshape(-1, 3)
    F = np.array(r['hole_friction_vectors_world_n'], float).reshape(-1, 3)
    agg_n = np.array(r['hole_normal_force_world_n']); agg_f = np.array(r['hole_tangential_force_world_n'])
    if len(P) + len(Q) == 0:
        return [], None
    allp = np.vstack([P, Q]); lab, k = clusters((allp - origin) * 1000)
    lp, lq = lab[:len(P)], lab[len(P):]
    axis = quat_rotate(r['tcp_orientation_hole_wxyz'], [0, 0, 1])   # peg axis, toward wrist
    v = np.array(r['tcp_linear_velocity_hole_m_s']); w = np.array(r['tcp_angular_velocity_hole_rad_s'])
    patches = []
    for c in range(k):
        pn = N[lp == c].sum(0) if (lp == c).any() else np.zeros(3)
        pf = F[lq == c].sum(0) if (lq == c).any() else np.zeros(3)
        if np.linalg.norm(pn) < ZERO and np.linalg.norm(pf) < ZERO:
            continue
        pts = allp[lab == c]
        weights = np.r_[np.linalg.norm(N[lp == c], axis=1), np.linalg.norm(F[lq == c], axis=1)]
        centre = (pts * weights[:, None]).sum(0) / weights.sum() if weights.sum() > ZERO else pts.mean(0)
        patches.append(dict(id=c, normal=pn, friction=pf, centre=centre, inferred=False))
    residual = agg_n - sum((p['normal'] for p in patches), np.zeros(3))
    missing = [p for p in patches if np.linalg.norm(p['normal']) < ZERO and np.linalg.norm(p['friction']) > ZERO]
    status = 'complete'
    if np.linalg.norm(residual) > 0.05:
        if len(missing) == 1:
            missing[0]['normal'] = residual.copy(); missing[0]['inferred'] = True; status = 'one_patch_inferred'
        else:
            # Partially reported or several silent patches: assign the residual to the friction-carrying patch for
            # which the completed normal leaves its friction most nearly in the contact plane (Coulomb friction is
            # tangential). Does not use the friction magnitude, so mu is not forced. Rejected if nothing fits.
            best, score = None, 1.0
            for p in patches:
                fn = np.linalg.norm(p['friction'])
                if fn < ZERO:
                    continue
                n_new = p['normal'] + residual
                s = abs(np.dot(p['friction'], n_new / np.linalg.norm(n_new))) / fn
                if s < score:
                    best, score = p, s
            if best is not None and score < 0.1:
                best['normal'] = best['normal'] + residual; best['inferred'] = True
                status = 'one_patch_inferred' if len(missing) == 1 else 'residual_assigned_by_tangency'
            else:
                status = 'ambiguous_multiple_missing' if len(missing) > 1 else 'unassigned_residual'
    friction_unassigned = agg_f - sum((p['friction'] for p in patches), np.zeros(3))
    out = []; torque = np.zeros(3)
    for p in patches:
        Fn = float(np.linalg.norm(p['normal']))
        r_arm = p['centre'] - tip_w
        torque += np.cross(r_arm, p['normal'] + p['friction'])
        row = dict(patch=p['id'], inferred_normal=p['inferred'], Fn=Fn,
                   centre_hole_mm=((p['centre'] - origin) * 1000).tolist(), normal_force_n=p['normal'].tolist(),
                   friction_force_n=p['friction'].tolist())
        slip = v + np.cross(w, r_arm)
        if Fn > FN_MIN:
            n = p['normal'] / Fn
            ta = axis - np.dot(axis, n) * n
            ta = ta / np.linalg.norm(ta) if np.linalg.norm(ta) > 1e-9 else np.cross(n, [1, 0, 0]) / np.linalg.norm(np.cross(n, [1, 0, 0]))
            tc = np.cross(n, ta)
            ft_ax, ft_ci, ft_par = float(np.dot(p['friction'], ta)), float(np.dot(p['friction'], tc)), float(np.dot(p['friction'], n))
            slip_t = slip - np.dot(slip, n) * n
            row.update(unit_normal=n.tolist(), Ft_axial=ft_ax, Ft_circ=ft_ci, Ft_parallel_residual=ft_par,
                       mu=math.hypot(ft_ax, ft_ci) / Fn, slip_speed_m_s=float(np.linalg.norm(slip_t)),
                       sliding=bool(np.linalg.norm(slip_t) > SLIP_MIN))
        out.append(row)
    ne = np.array(r['external_torque_tip_world_nm'])
    return out, dict(status=status, residual_n=float(np.linalg.norm(residual)), patches=len(patches),
                     friction_unassigned_n=float(np.linalg.norm(friction_unassigned)),
                     patch_tip_torque_world_nm=torque.tolist(), ne_tip_torque_world_nm=ne.tolist(),
                     torque_difference_nm=float(np.linalg.norm(torque - ne)))


FIELDS = ['run', 'time_s', 'time_since_first_contact_s', 'phase', 'status', 'patch', 'inferred_normal', 'cx_mm', 'cy_mm', 'cz_mm',
          'nx', 'ny', 'nz', 'Fn', 'Ft_axial', 'Ft_circ', 'Ft_parallel_residual', 'mu', 'slip_speed_mm_s', 'sliding',
          'patch_torque_x', 'patch_torque_y', 'patch_torque_z', 'ne_torque_x', 'ne_torque_y', 'ne_torque_z', 'torque_difference_nm']


def run(run_dir, out_dir):
    run_dir = Path(run_dir); name = run_dir.name
    cfg = json.loads((run_dir / 'config.json').read_text()); hs = cfg.get('haptic_study', {})
    stats = dict(samples=0, contact_samples=0, status={}, mu_sliding=[], mu_sticking=[], torque_diff=[], torque_ne=[], inferred_dirs=[])
    with gzip.open(out_dir / f'{name}-patches.csv.gz', 'wt', newline='') as fh:
        wr = csv.DictWriter(fh, FIELDS); wr.writeheader()
        for line in (run_dir / 'physics_contact.jsonl').open():
            r = json.loads(line); stats['samples'] += 1
            if r['hole_normal_contact_count'] == 0 and r['hole_friction_anchor_count'] == 0:
                continue
            rows, s = analyse_sample(r)
            if s is None or not rows:
                continue
            stats['contact_samples'] += 1; stats['status'][s['status']] = stats['status'].get(s['status'], 0) + 1
            if s['status'] in VALID and np.linalg.norm(r['hole_normal_force_world_n']) > 0.5:
                stats['torque_diff'].append(s['torque_difference_nm']); stats['torque_ne'].append(float(np.linalg.norm(s['ne_tip_torque_world_nm'])))
            for p in rows:
                if 'mu' in p and p['Fn'] > 0.5 and s['status'] in VALID:
                    stats['mu_sliding' if p['sliding'] else 'mu_sticking'].append(p['mu'])
                if p.get('inferred_normal') and p['Fn'] > 0.5:
                    stats['inferred_dirs'].append(p['unit_normal'])
                wr.writerow(dict(run=name, time_s=r['time_s'], time_since_first_contact_s=r['time_since_first_contact_s'], phase=r['phase'],
                    status=s['status'], patch=p['patch'], inferred_normal=p['inferred_normal'],
                    cx_mm=p['centre_hole_mm'][0], cy_mm=p['centre_hole_mm'][1], cz_mm=p['centre_hole_mm'][2],
                    nx=(p.get('unit_normal') or [None] * 3)[0], ny=(p.get('unit_normal') or [None] * 3)[1], nz=(p.get('unit_normal') or [None] * 3)[2],
                    Fn=p['Fn'], Ft_axial=p.get('Ft_axial'), Ft_circ=p.get('Ft_circ'), Ft_parallel_residual=p.get('Ft_parallel_residual'),
                    mu=p.get('mu'), slip_speed_mm_s=None if 'slip_speed_m_s' not in p else p['slip_speed_m_s'] * 1000, sliding=p.get('sliding'),
                    patch_torque_x=s['patch_tip_torque_world_nm'][0], patch_torque_y=s['patch_tip_torque_world_nm'][1], patch_torque_z=s['patch_tip_torque_world_nm'][2],
                    ne_torque_x=s['ne_tip_torque_world_nm'][0], ne_torque_y=s['ne_tip_torque_world_nm'][1], ne_torque_z=s['ne_tip_torque_world_nm'][2],
                    torque_difference_nm=s['torque_difference_nm']))
    q = lambda a, p: float(np.percentile(a, p)) if len(a) else None
    summary = dict(run=name, condition=hs, samples=stats['samples'], contact_samples=stats['contact_samples'], status=stats['status'],
                   mu_sliding=dict(n=len(stats['mu_sliding']), median=q(stats['mu_sliding'], 50), p10=q(stats['mu_sliding'], 10), p90=q(stats['mu_sliding'], 90)),
                   mu_sticking=dict(n=len(stats['mu_sticking']), median=q(stats['mu_sticking'], 50), p90=q(stats['mu_sticking'], 90), max=max(stats['mu_sticking'], default=None)),
                   patch_vs_newton_euler_torque=dict(n=len(stats['torque_diff']), median_diff_nm=q(stats['torque_diff'], 50), p90_diff_nm=q(stats['torque_diff'], 90),
                                                     median_ne_norm_nm=q(stats['torque_ne'], 50)),
                   material=dict(static=0.4, dynamic=0.3), link_deg=LINK_DEG, fn_min_n=FN_MIN, slip_min_m_s=SLIP_MIN)
    (out_dir / f'{name}-patch-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('runs', nargs='+'); ap.add_argument('--out', required=True)
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for rd in a.runs:
        s = run(rd, out)
        print(json.dumps({k: s[k] for k in ('run', 'contact_samples', 'status', 'mu_sliding', 'mu_sticking', 'patch_vs_newton_euler_torque')}))
