from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig,axes=plt.subplots(3,1,figsize=(9,8),sharex=True)
for run,label,color in [('2088850','A: önce hizala','#087f8c'),('2088855','B: eğimi koru','#ca5937')]:
    p=D/'runs'/run
    rows=[json.loads(s) for s in (p/'steps.jsonl').read_text().splitlines()]
    physics=[json.loads(s) for s in (p/'physics_contact.jsonl').read_text().splitlines()]
    t=[r['time_s'] for r in rows]
    for ax,key,factor in [(axes[0],'axis_tilt_deg',1),(axes[1],'depth_m',1000)]:
        ax.plot(t,[r['evaluation']['insertion'][key]*factor for r in rows],label=label,color=color)
    axes[2].plot([r['time_s'] for r in physics],[r['normal_norm_n_raw'] for r in physics],color=color,label=label)
for ax in axes:
    ax.grid(alpha=.25);ax.axvline(2.5,color='#65727c',linestyle=':',linewidth=1)
    ax.axvline(11.5,color='#ca5937',linestyle='--',linewidth=1)
axes[0].set_ylabel('Ölçülen eğim (°)');axes[0].legend(loc='center right')
axes[1].set_ylabel('Giriş derinliği (mm)');axes[1].axhline(0,color='gray',linewidth=.8)
axes[2].set_ylabel('Ham net normal norm (N)');axes[2].set_xlabel('Simülasyon zamanı (s)')
axes[2].axhline(5,color='#ca5937',linestyle=':',linewidth=1)
fig.suptitle('Aynı 5° başlangıç: strateji değişince sonuç değişiyor',fontsize=14)
fig.text(.10,.01,'Noktalı dikey: iniş başlangıcı 2,5 s · Kesikli dikey: hedefi tutma başlangıcı 11,50 s\nKuvvet: 120 Hz ham net normal vektör normu. Kalibre edilmiş 6B kuvvet-moment değil.',fontsize=9)
fig.tight_layout(rect=[0,.06,1,.95])
fig.savefig(D/'media/paired-measurements.png',dpi=150);plt.close(fig)
