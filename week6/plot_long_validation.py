"""Create case-level failure diagnostics for the verified long-trained policy.

Usage: python plot_long_validation.py RESULTS_DIR
Reads the audit output, preserves the frozen acceptance criteria, and exports a
case table plus plots. The near-miss category is descriptive, never a success.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

out = Path(sys.argv[1])
audit = json.loads((out / 'long-validation-audit.json').read_text())
assert audit['passed'] and len(audit['cases']) == 25
rows = audit['cases']
for row in rows:
    failures = []
    if not 18 <= row['depth_mm'] <= 25:
        failures.append('depth')
    if row['final_tilt_deg'] > 1:
        failures.append('tilt')
    if not row['final_within_bore']:
        failures.append('bore clearance')
    if not failures and not row['success']:
        failures.append('hold duration')
    row['failed_final_criteria'] = '/'.join(failures)
    row['near_miss_depth_ge_18'] = (not row['success'] and row['max_depth_mm'] >= 18)
    assert not row['success'] or not failures
fields = ['index', 'case', 'success', 'depth_mm', 'max_depth_mm', 'initial_lateral_mm', 'step30_lateral_mm',
          'final_lateral_mm', 'final_tilt_deg', 'final_within_bore', 'longest_success_streak', 'failed_final_criteria',
          'near_miss_depth_ge_18', 'contact_steps', 'peak_normal_force_n_raw', 'mean_inference_latency_s', 'motion_clamp_steps']
with (out / 'long-validation-cases.csv').open('w', newline='') as f:
    wr = csv.DictWriter(f, fieldnames=['offset_x_mm','offset_y_mm','tilt_x_deg','tilt_y_deg',*fields],extrasaction='ignore', lineterminator='\n')
    wr.writeheader()
    for row in rows:
        wr.writerow({**row['parameters'], **row})

failed = [r for r in rows if not r['success']]
stats = {
    'cases': len(rows), 'success': sum(r['success'] for r in rows),
    'reached_18mm_max_depth': sum(r['max_depth_mm'] >= 18 for r in rows),
    'reached_18mm_but_failed': sum(r['near_miss_depth_ge_18'] for r in rows),
    'final_criteria_failures_overlap': {k:sum(k in r['failed_final_criteria'] for r in failed) for k in ['depth','tilt','bore clearance','hold duration']},
    'median_final_depth_mm': float(np.median([r['depth_mm'] for r in rows])),
    'median_peak_normal_force_n_raw': float(np.median([r['peak_normal_force_n_raw'] for r in rows])),
    'mean_initial_to_final_lateral_improvement_mm': float(np.mean([r['initial_lateral_mm']-r['final_lateral_mm'] for r in rows])),
    'max_final_lateral_error_mm': max(r['final_lateral_mm'] for r in rows),
    'success_case_indices': [r['index'] for r in rows if r['success']],
    'failed_case_indices': [r['index'] for r in failed],
}
(out / 'long-validation-diagnostics.json').write_text(json.dumps(stats,indent=2)+'\n')
indices = np.arange(25)
colours = ['#23856d' if r['success'] else '#c96d32' for r in rows]
fig, axes = plt.subplots(3, 1, figsize=(12, 8), sharex=True, layout='constrained')
for ax,key,label,limit in zip(axes,['depth_mm','final_lateral_mm','final_tilt_deg'],['Son derinlik (mm)','Son yanal hata (mm)','Son eğim (°)'],[18,.65,1]):
    ax.bar(indices,[r[key] for r in rows],color=colours,width=.72)
    ax.axhline(limit,color='#253c4d',ls='--',lw=1, label='18 mm alt sınır' if key=='depth_mm' else ('0,65 mm nominal radyal sınır' if key=='final_lateral_mm' else '1° üst sınır'))
    if key=='depth_mm':ax.axhline(0,color='gray',lw=.7)
    ax.set_ylabel(label);ax.grid(axis='y',alpha=.18);ax.legend(loc='upper right',fontsize=8)
axes[-1].set_xticks(indices);axes[-1].set_xlabel('Sabit doğrulama senaryosu (0–24)')
fig.suptitle(f'36.000 adım — {stats["success"]}/25 başarılı (yeşil), diğerleri turuncu\nDerinlik tek başına başarı ölçütü değildir; eğim, açıklık ve bekletme süresi birlikte kontrol edilir.',fontsize=13)
fig.savefig(out/'long-validation-case-results.png',dpi=160)
print(json.dumps(stats,indent=2))
