"""Compare policy variants and the paired expert on the same 25 validation cases.

Main question: does the lateral motion follow the hole? For every case the lateral motion the peg needed
(hole centre minus start position) is plotted against the motion the policy made. A policy that finds the hole
lies on the diagonal (slope 1); a policy that ignores it makes the same motion everywhere (slope 0).

Usage: python compare_policies.py evidence/politika/dogrulama_25_senaryo.json OUT_DIR
"""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

runs = json.load(open(sys.argv[1]))['runs']; out = Path(sys.argv[2])
names = {'baseline': 'Tam kare 5k', 'crop': 'Kırpmalı 5k', 'long_crop': 'Kırpmalı 36k', 'expert': 'Uzman gösterimi'}
colour = {'baseline': 'tab:blue', 'crop': 'tab:orange', 'long_crop': 'tab:purple', 'expert': 'tab:green'}
for rs in runs.values():
    assert [r['case'] for r in runs['baseline']] == [r['case'] for r in rs]
out.mkdir(parents=True, exist_ok=True)
fig, ax = plt.subplots(1, 3, figsize=(15, 4.8), layout='constrained'); stats = {}
for n, rs in runs.items():
    hole = np.array([r['hole_xy_mm'] for r in rs]); tip = np.array([r['tip_xy_mm'] for r in rs])
    need = hole - tip[:, 0]; made = tip[:, -1] - tip[:, 0]; lat = np.array([r['lateral_mm'] for r in rs])
    s = dict(cases=len(rs), task_success=sum(r['task_success'] for r in rs), entered_hole_over_1mm=sum(max(r['depth_mm']) > 1 for r in rs),
             stayed_above_2mm=sum(max(r['depth_mm']) < -2 for r in rs), closer_at_end=int((lat[:, -1] < lat[:, 0]).sum()),
             lateral_median_mm={k: round(float(np.median(lat[:, i])), 2) for k, i in (('start', 0), ('step30', 29), ('final', -1))},
             tilt_median_deg={k: round(float(np.median([r['tilt_deg'][i] for r in rs])), 2) for k, i in (('start', 0), ('step30', 29), ('final', -1))})
    for a, label in enumerate('xy'):
        s[f'slope_{label}'] = round(float(np.polyfit(need[:, a], made[:, a], 1)[0]), 3)
        ax[a].plot(need[:, a], made[:, a], 'o', color=colour[n], label=f'{names[n]} (eğim {s[f"slope_{label}"]:+.2f})')
    ax[2].plot(np.arange(1, lat.shape[1] + 1), np.median(lat, 0), color=colour[n], label=f'{names[n]}, medyan')
    ax[2].fill_between(np.arange(1, lat.shape[1] + 1), *np.percentile(lat, [25, 75], axis=0), color=colour[n], alpha=.15, lw=0)
    stats[n] = s
for a, label in enumerate('XY'):
    ax[a].plot([-10, 10], [-10, 10], 'k--', lw=1, label='deliği bulan model (eğim 1)'); ax[a].axhline(0, color='k', lw=.5)
    ax[a].set(xlabel=f'Gereken {label} hareketi [mm]', ylabel=f'Modelin yaptığı {label} hareketi [mm]', xlim=(-11, 11), ylim=(-11, 11)); ax[a].grid(alpha=.2); ax[a].legend(fontsize=8)
ax[2].axhline(.65, color='k', ls=':', lw=1, label='başarı sınırı (0,65 mm)')
ax[2].set(xlabel='Kontrol adımı (20 Hz)', ylabel='Deliğe yanal uzaklık [mm]', ylim=(0, None)); ax[2].grid(alpha=.2); ax[2].legend(fontsize=8)
fig.suptitle('25 eşleştirilmiş doğrulama senaryosu: hedefe göre hareket ve yanal hata', fontsize=11)
fig.savefig(out / 'politika_karsilastirma.png', dpi=150)
(out / 'politika_karsilastirma.json').write_text(json.dumps(stats, indent=2, ensure_ascii=False) + '\n')
print(json.dumps(stats, indent=1))
