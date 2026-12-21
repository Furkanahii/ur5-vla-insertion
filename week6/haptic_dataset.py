"""Build one analysis table per study: time, pose, velocity and per-contact-type forces, friction and moment.

For every physics sample (120 Hz) of every run: condition labels, time since first contact, peg-tip pose in the
hole frame (position, quaternion, tilt), linear/angular velocity, and for each contact type
('kenar' = hole-opening rim, 'duvar' = inner wall) the summed normal force Fn, the friction components along the
peg axis (Ft_axial) and around it (Ft_circ), mu = sqrt(Ft_axial^2 + Ft_circ^2)/Fn of the dominant patch of that type
and whether that patch slides. Also the total contact resultant and the validated Newton-Euler peg-tip moment.
A per-run summary (peaks, steady state over the last second, mu sliding/sticking) is written as JSON.

Usage: python haptic_dataset.py --study NAME --out OUT_DIR RUN_DIR [RUN_DIR ...]
"""
import argparse, csv, gzip, json, math
from pathlib import Path
import numpy as np
from contact_patches import analyse_sample, VALID

KINDS = ('kenar', 'duvar')


def kind(cz_mm):
    return 'kenar' if cz_mm > -0.6 else 'duvar'


def condition(cfg):
    h = cfg.get('haptic_study', {}); q = cfg['requested_initial_tcp_quaternion_wxyz']
    a = 2 * math.acos(min(1, abs(q[0]))); n = math.sqrt(sum(v * v for v in q[1:]))
    tx, ty = [round(math.degrees(a) * v / n, 4) if n else 0.0 for v in q[1:3]]
    return dict(tilt_x_deg=h.get('requested_tilt_x_deg', tx), tilt_y_deg=h.get('requested_tilt_y_deg', ty),
                offset_x_mm=h.get('requested_contact_offset_x_mm', 0.0), offset_y_mm=h.get('requested_contact_offset_y_mm', 0.0),
                speed_mm_s=h.get('requested_linear_speed_mm_s'), turn_deg_s=h.get('requested_contact_turn_deg_s', 0.0), repeat=h.get('repeat', 0))


FIELDS = (['study', 'run', 'tilt_x_deg', 'tilt_y_deg', 'offset_x_mm', 'offset_y_mm', 'speed_mm_s', 'turn_deg_s', 'repeat',
           'time_s', 't_contact_s', 'phase', 'status', 'pos_x_mm', 'pos_y_mm', 'pos_z_mm', 'depth_mm', 'tilt_deg', 'q_w', 'q_x', 'q_y', 'q_z',
           'v_x_mm_s', 'v_y_mm_s', 'v_z_mm_s', 'w_x_deg_s', 'w_y_deg_s', 'w_z_deg_s']
          + [f'{k}_{f}' for k in KINDS for f in ('Fn', 'Ft_axial', 'Ft_circ', 'mu', 'sliding', 'nx', 'ny', 'nz')]
          + ['resultant_x_n', 'resultant_y_n', 'resultant_z_n', 'resultant_n', 'tau_x_nm', 'tau_y_nm', 'tau_z_nm', 'tau_nm', 'patch_tau_diff_nm'])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--study', required=True); ap.add_argument('--out', type=Path, required=True); ap.add_argument('runs', nargs='+', type=Path)
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    summaries = []
    with gzip.open(a.out / f'{a.study}-haptic-timeseries.csv.gz', 'wt', newline='') as fh:
        wr = csv.DictWriter(fh, FIELDS); wr.writeheader()
        for run in sorted(a.runs):
            if not (run / 'summary.json').is_file():
                continue
            cfg = json.loads((run / 'config.json').read_text()); summ = json.loads((run / 'summary.json').read_text()); cond = condition(cfg)
            acc = dict(Fn={k: [] for k in KINDS}, tau=[], t=[], mu_slide=[], mu_stick=[], depth=[])
            for line in (run / 'physics_contact.jsonl').open():
                r = json.loads(line)
                rows, s = analyse_sample(r) if (r['hole_normal_contact_count'] or r['hole_friction_anchor_count']) else ([], None)
                q = r['tcp_orientation_hole_wxyz']; p = np.array(r['tcp_position_hole_m']) * 1000
                tilt = math.degrees(math.acos(max(-1, min(1, 1 - 2 * (q[1] ** 2 + q[2] ** 2)))))
                v = np.array(r['tcp_linear_velocity_hole_m_s']) * 1000; w = np.degrees(np.array(r['tcp_angular_velocity_hole_rad_s']))
                res = np.array(r['resultant_contact_force_world_n']); tau = np.array(r['external_torque_tip_tcp_nm'])
                out = dict(study=a.study, run=run.name, **cond, time_s=r['time_s'], t_contact_s=r.get('time_since_first_contact_s'), phase=r['phase'],
                           status=None if s is None else s['status'], pos_x_mm=p[0], pos_y_mm=p[1], pos_z_mm=p[2], depth_mm=-p[2], tilt_deg=tilt,
                           q_w=q[0], q_x=q[1], q_y=q[2], q_z=q[3], v_x_mm_s=v[0], v_y_mm_s=v[1], v_z_mm_s=v[2], w_x_deg_s=w[0], w_y_deg_s=w[1], w_z_deg_s=w[2],
                           resultant_x_n=res[0], resultant_y_n=res[1], resultant_z_n=res[2], resultant_n=float(np.linalg.norm(res)),
                           tau_x_nm=tau[0], tau_y_nm=tau[1], tau_z_nm=tau[2], tau_nm=float(np.linalg.norm(tau)),
                           patch_tau_diff_nm=None if s is None else s['torque_difference_nm'])
                valid = s is not None and s['status'] in VALID
                for k in KINDS:
                    ps = [x for x in rows if kind(x['centre_hole_mm'][2]) == k and 'mu' in x] if valid else []
                    if ps:
                        dom = max(ps, key=lambda x: x['Fn'])
                        out.update({f'{k}_Fn': sum(x['Fn'] for x in ps), f'{k}_Ft_axial': sum(x['Ft_axial'] for x in ps), f'{k}_Ft_circ': sum(x['Ft_circ'] for x in ps),
                                    f'{k}_mu': dom['mu'], f'{k}_sliding': dom['sliding'], f'{k}_nx': dom['unit_normal'][0], f'{k}_ny': dom['unit_normal'][1], f'{k}_nz': dom['unit_normal'][2]})
                        acc['Fn'][k].append(out[f'{k}_Fn'])
                        if dom['Fn'] > 0.5:
                            (acc['mu_slide'] if dom['sliding'] else acc['mu_stick']).append(dom['mu'])
                    else:
                        acc['Fn'][k].append(0.0)
                acc['tau'].append(out['tau_nm']); acc['t'].append(r['time_s']); acc['depth'].append(-p[2])
                wr.writerow(out)
            t = np.array(acc['t']); last = t >= t[-1] - 1.0
            pk = lambda arr: float(np.max(arr)) if len(arr) else 0.0
            med = lambda arr: float(np.median(arr)) if len(arr) else None
            summaries.append(dict(run=run.name, **cond, task_success=summ.get('task_success'), guard_triggered=summ.get('guard_triggered'),
                                  first_contact_time_s=summ.get('first_contact_time_s'), max_depth_mm=pk(acc['depth']),
                                  peak_Fn_kenar_n=pk(acc['Fn']['kenar']), peak_Fn_duvar_n=pk(acc['Fn']['duvar']), peak_tau_nm=pk(acc['tau']),
                                  time_of_peak_tau_s=float(t[int(np.argmax(acc['tau']))]),
                                  final_Fn_kenar_n=float(np.mean(np.array(acc['Fn']['kenar'])[last])), final_Fn_duvar_n=float(np.mean(np.array(acc['Fn']['duvar'])[last])),
                                  final_tau_nm=float(np.mean(np.array(acc['tau'])[last])),
                                  mu_sliding_median=med(acc['mu_slide']), mu_sliding_n=len(acc['mu_slide']), mu_sticking_median=med(acc['mu_stick']),
                                  mu_sticking_p95=float(np.percentile(acc['mu_stick'], 95)) if acc['mu_stick'] else None,
                                  mu_sticking_above_0_42_fraction=float(np.mean(np.array(acc['mu_stick']) > 0.42)) if acc['mu_stick'] else None, mu_sticking_n=len(acc['mu_stick'])))
            print('RUN', run.name, json.dumps({k: summaries[-1][k] for k in ('max_depth_mm', 'peak_tau_nm', 'mu_sliding_median', 'mu_sticking_median')}), flush=True)
    (a.out / f'{a.study}-run-summary.json').write_text(json.dumps(summaries, indent=1) + '\n')


if __name__ == '__main__':
    main()
