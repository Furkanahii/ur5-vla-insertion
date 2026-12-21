"""Create technical plots from completed dynamic contact data, with no imputation."""
import argparse,csv,gzip,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser();p.add_argument('analysis',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
r=json.loads((a.analysis/'matrix_results.json').read_text())
names={'aligned_center':'Dik, merkez','aligned_offset':'Dik, 1 mm kayma','tilt10_center':'+10° X','tilt20_center':'+20° X'}
fig,ax=plt.subplots(1,2,figsize=(11,4.5),layout='constrained')
for name,label in names.items():
    g=sorted((x for x in r['groups'] if x['condition']==name),key=lambda x:x['requested_speed_mm_s'])
    x=[v['requested_speed_mm_s'] for v in g]
    for a0,key in zip(ax,['reconstructed_peak_tip_torque_nm','force_reconstruction_max_residual_n']):
        a0.errorbar(x,[v['metrics'][key]['mean'] for v in g],yerr=[v['metrics'][key]['sample_sd'] for v in g],marker='o',capsize=3,label=label)
ax[0].set(title='Pim ucunda tepe moment normu',ylabel='N·m');ax[1].set(title='En büyük dinamik kuvvet tutarsızlığı',ylabel='N')
for a0 in ax:a0.set(xlabel='İniş hızı (mm/s)',xticks=[2,5,10]);a0.grid(alpha=.2);a0.legend(fontsize=8)
fig.suptitle('Dinamik temas • 3 tekrar, ortalama ± örnek SD')
fig.savefig(a.output/'dynamic_torque_speed.png',dpi=180);plt.close(fig)
selected={c['index']:c for c in r['records'] if c['x']==20 and c['speed']==5 and c['offset']==0 and c['turn']==0}
d={i:[] for i in selected}
with gzip.open(a.analysis/'timeseries.csv.gz','rt') as f:
    for row in csv.DictReader(f):
        idx=int(row['case'])
        if idx in d and row['time_since_first_contact_s']!='':d[idx].append(row)
fig,ax=plt.subplots(3,1,figsize=(11,8),layout='constrained',sharex=True)
colors=['#2384bb','#e79721','#a743b0']
for i,rows in d.items():
    t=np.array([float(x['time_since_first_contact_s']) for x in rows]);rep=selected[i]['repeat']
    for axis,col in enumerate(['x','y','z']):
        y=[float(x[f'reconstructed_tip_torque_{col}_nm']) for x in rows]
        ax[0].plot(t,y,color=colors[axis],alpha=.85 if rep==0 else .25,label=col.upper() if rep==0 else None)
    for axis,key in enumerate(['Fn_aggregate_n','Ftx_projected_n','Fty_projected_n']):
        y=[float(x[key]) if x[key] else np.nan for x in rows]
        ax[1].plot(t,y,color=colors[axis],alpha=.85 if rep==0 else .25,label=key if rep==0 else None)
    y=[float(x['mu_projected_diagnostic']) if x['mu_projected_diagnostic'] else np.nan for x in rows]
    ax[2].plot(t,y,color='#2384bb',alpha=.85 if rep==0 else .25)
for a0,title,y in zip(ax,['Rekonstre edilmiş pim ucu momenti','Toplu normal ve seçili teğet düzleme izdüşüm','Tanısal izdüşüm kuvvet oranı'],['N·m','N','Oran']):
    a0.set(title=title,ylabel=y);a0.grid(alpha=.2)
ax[0].legend();ax[1].legend(fontsize=8);ax[2].set_xlabel('İlk temastan sonra (s)')
fig.suptitle('+20° X, 5 mm/s • 3 tekrar, 120 Hz')
fig.savefig(a.output/'dynamic_20deg_torque_friction_history.png',dpi=180);plt.close(fig)
