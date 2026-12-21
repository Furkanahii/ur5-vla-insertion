"""Figures from 42 real measured runs; no extrapolation beyond each contact record."""
import argparse,json
from pathlib import Path
import numpy as np
import csv,gzip
from collections import defaultdict
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    p=argparse.ArgumentParser();p.add_argument('analysis',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    report=json.loads((a.analysis/'matrix_results.json').read_text())
    grouped=defaultdict(list)
    with gzip.open(a.analysis/'timeseries.csv.gz','rt') as stream:
        for row in csv.DictReader(stream):
            if row['time_since_first_contact_s']!='':grouped[int(row['case'])].append(row)
    def series(index):
        rows=grouped[index]
        return {k:np.array([float(r[k]) for r in rows]) for k in ('time_since_first_contact_s','normal_x_n','normal_y_n','normal_z_n','tangent_x_n','tangent_y_n','tangent_z_n','resultant_x_n','resultant_y_n','resultant_z_n','normal_norm_n','tangent_norm_n','resultant_norm_n','pos_z_mm','v_z_mm_s','omega_x_rad_s')}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    names={'aligned_center':'Dik, merkez','aligned_offset':'Dik, 1 mm kayma','tilt10_center':'+10° X','tilt20_center':'+20° X'}
    colors=['#2384bb','#e79721','#a743b0']
    fig,axes=plt.subplots(2,2,figsize=(11,8),layout='constrained')
    for ax,(key,ttl,unit) in zip(axes.flat,[('peak_normal_n','Normal tepe','N'),('peak_tangent_n','Teğetsel tepe','N'),('peak_resultant_n','Bileşke tepe','N'),('max_depth_mm','Maksimum giriş derinliği','mm')]):
        for name,label in names.items():
            groups=sorted([g for g in report['groups'] if g['condition']==name],key=lambda g:g['requested_speed_mm_s'])
            x=[g['requested_speed_mm_s'] for g in groups];y=[g['metrics'][key]['mean'] for g in groups];err=[g['metrics'][key]['sample_sd'] for g in groups]
            ax.errorbar(x,y,yerr=err,marker='o',capsize=3,label=label)
        ax.set(title=ttl,xlabel='Komutlanan iniş hızı (mm/s)',ylabel=unit,xticks=[2,5,10]);ax.grid(alpha=.2)
    axes[0,0].legend(fontsize=9);fig.suptitle('Rijit pim temas çalışması • her koşul 3 tekrar (ortalama ± örnek SD)')
    fig.savefig(a.output/'hiz_poz_karsilastirmasi.png',dpi=180);plt.close(fig)
    # Same start pose and speed, plot exact time-aligned components.
    rows=[r for r in report['records'] if r['name']=='tilt20_center' and r['speed']==5]
    fig,axes=plt.subplots(3,2,figsize=(12,10),layout='constrained',sharex=True)
    for rec in rows:
        d=series(rec['index']);t=d['time_since_first_contact_s']
        for ax,cols,title in [(axes[0,0],['normal_x_n','normal_y_n','normal_z_n'],'Normal vektör (N)'),
                              (axes[0,1],['tangent_x_n','tangent_y_n','tangent_z_n'],'Teğetsel vektör (N)'),
                              (axes[1,0],['resultant_x_n','resultant_y_n','resultant_z_n'],'Bileşke vektör (N)'),
                              (axes[1,1],['normal_norm_n','tangent_norm_n','resultant_norm_n'],'Vektör normları (N)')]:
            for i,col in enumerate(cols):
                ax.plot(t,d[col],color=colors[i],alpha=.85 if rec['repeat']==0 else .25,lw=1.0,label=col.split('_')[1] if rec['repeat']==0 else None)
            ax.set_title(title);ax.grid(alpha=.2)
        axes[2,0].plot(t,-d['pos_z_mm'],alpha=.7,label=f"Tekrar {rec['repeat']+1}")
        axes[2,1].plot(t,-d['v_z_mm_s'],alpha=.7)
    axes[2,0].set(title='Giriş derinliği',ylabel='mm',xlabel='İlk temastan sonra (s)');axes[2,1].set(title='Ölçülen düşey hız',ylabel='mm/s',xlabel='İlk temastan sonra (s)')
    for ax in axes.flat:ax.grid(alpha=.2)
    for ax in axes[0,:]:ax.legend(['X','Y','Z'],fontsize=9)
    axes[1,0].legend(['X','Y','Z'],fontsize=9);axes[1,1].legend(['Normal','Teğetsel','Bileşke'],fontsize=9);axes[2,0].legend()
    fig.suptitle('+20° X, 5 mm/s • üç tekrarda temas sonrası fizik adımları (120 Hz)')
    fig.savefig(a.output/'temas_sonrasi_vektorler_20deg_5mms.png',dpi=180);plt.close(fig)
    # Signed angular motion variation, actual measured pose and response.
    rows=[r for r in report['records'] if r['speed']==5 and r['x']==10 and r['offset']==0]
    fig,axes=plt.subplots(3,1,figsize=(11,9),layout='constrained',sharex=True)
    for r in rows:
        d=series(r['index']);t=d['time_since_first_contact_s']
        color={-2:colors[0],0:colors[1],2:colors[2]}[r['turn']]
        label=f"{r['turn']:+g}°/s" if r['repeat']==0 else None
        axes[0].plot(t,-d['pos_z_mm'],color=color,alpha=.85 if r['repeat']==0 else .25,label=label)
        axes[1].plot(t,np.degrees(d['omega_x_rad_s']),color=color,alpha=.85 if r['repeat']==0 else .25)
        axes[2].plot(t,d['resultant_norm_n'],color=color,alpha=.85 if r['repeat']==0 else .25)
    axes[0].set(ylabel='mm',title='Giriş derinliği');axes[0].legend()
    axes[1].set(ylabel='°/s',title='Ölçülen X etrafında açısal hız')
    axes[2].set(ylabel='N',title='Bileşke kuvvet büyüklüğü',xlabel='İlk temastan sonra (s)')
    for ax in axes:ax.grid(alpha=.2)
    fig.suptitle('+10° X, 5 mm/s • temas sonrası dönme komutu karşılaştırması')
    fig.savefig(a.output/'acisal_hiz_temasi_karsilastirma.png',dpi=180);plt.close(fig)
if __name__=='__main__':main()
