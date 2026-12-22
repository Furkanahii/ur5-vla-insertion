"""Figures for the contact study: how forces, friction ratio and peg-tip moment evolve after first contact as a
function of time, initial pose (tilt axis/angle, lateral offset) and motion (descent speed, post-contact rotation).

Usage: python plot_haptics.py OUT_DIR DATASET_DIR [DATASET_DIR ...]
Each DATASET_DIR holds <study>-haptic-timeseries.csv.gz and <study>-run-summary.json from haptic_dataset.py.
Lines show the nominal repeat; the shaded band spans all repeats of the same nominal condition.
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
ts, sm = [], []
for d in map(Path, sys.argv[2:]):
    for f in d.glob('*-haptic-timeseries.csv.gz'):
        ts.append(pd.read_csv(f, low_memory=False))
    for f in d.glob('*-run-summary.json'):
        s = pd.DataFrame(json.load(open(f))); s['study'] = f.name.split('-')[0]; sm.append(s)
ts = pd.concat(ts, ignore_index=True); sm = pd.concat(sm, ignore_index=True)
ts['run'] = ts['run'].astype(str); sm['run'] = sm['run'].astype(str)


def nominal(df):
    df = df.copy()
    diag = (df.tilt_x_deg.abs() > 1) & (df.tilt_y_deg.abs() > 1)
    df['axis'] = np.where(diag, 'XY', np.where(df.tilt_y_deg.abs() > 1, 'Y', np.where(df.tilt_x_deg.abs() > 1, 'X', '-')))
    df['tilt'] = np.where(diag, 10.0, (np.hypot(df.tilt_x_deg, df.tilt_y_deg) / 5).round() * 5)
    df['offx'] = (df.offset_x_mm * 4).round() / 4; df['offy'] = (df.offset_y_mm * 4).round() / 4
    df['spd'] = df.speed_mm_s.round(1); df['trn'] = df.turn_deg_s.round(1)
    return df


ts = nominal(ts); sm = nominal(sm)
sm = sm[~np.isclose(sm.spd, 4.5)]  # early single pilot runs at 4.5 mm/s are not part of the speed series
ts = ts[ts.run.isin(sm.run)]
sm['final_Fn'] = sm.final_Fn_kenar_n + sm.final_Fn_duvar_n
for k in ('kenar', 'duvar'):
    ts[f'{k}_Fn'] = ts[f'{k}_Fn'].fillna(0.0)
ts['Fn_total'] = ts.kenar_Fn + ts.duvar_Fn
ts['Ft_total'] = np.hypot(ts.kenar_Ft_axial.fillna(0) + ts.duvar_Ft_axial.fillna(0), ts.kenar_Ft_circ.fillna(0) + ts.duvar_Ft_circ.fillna(0))
ts['Ft_axial_total'] = ts.kenar_Ft_axial.fillna(0) + ts.duvar_Ft_axial.fillna(0)
ts['mu_dom'] = np.where(ts.kenar_Fn >= ts.duvar_Fn, ts.kenar_mu, ts.duvar_mu)
ts.loc[ts.Fn_total < 0.3, 'mu_dom'] = np.nan
ts = ts[ts.t_contact_s.notna()]


def sel(df, **kw):
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        m &= np.isclose(df[k].astype(float), v) if not isinstance(v, str) else (df[k] == v)
    return df[m]


def condition_runs(**kw):
    s = sel(sm, **kw)
    return s.sort_values('repeat').run.tolist()


def timeseries_figure(name, title, groups, tmax=None):
    cols = [('Fn_total', 'Toplam normal kuvvet Fn [N]'), ('Ft_axial_total', 'Eksenel sürtünme Ft,eksen [N]'),
            ('mu_dom', 'μ = √(Ft₁²+Ft₂²)/Fn (baskın bölge)'), ('tau_nm', 'Pim ucu moment |τ| [N·m]'), ('depth_mm', 'Giriş derinliği [mm]')]
    fig, axes = plt.subplots(len(cols), 1, figsize=(10, 12), sharex=True, layout='constrained')
    cmap = plt.get_cmap('tab10')
    peaks = {col: [] for col, _ in cols}
    for gi, (label, runs) in enumerate(groups):
        if not runs:
            continue
        c = cmap(gi % 10)
        for ax, (col, _) in zip(axes, cols):
            curves = []
            for run in runs:
                r = ts[ts.run == run].sort_values('time_s')
                if tmax:
                    r = r[r.t_contact_s <= tmax]
                if len(r):
                    curves.append(r[['t_contact_s', col]].to_numpy()); peaks[col].append(r[col].to_numpy())
            if not curves:
                if col == cols[0][0]:
                    ax.plot([], [], color=c, label=label + ' (temas olmadı)')
                continue
            base = curves[0]
            if col == 'mu_dom':
                ax.plot(base[:, 0], base[:, 1], '.', ms=1.5, color=c, label=label)
            else:
                ax.plot(base[:, 0], base[:, 1], lw=1.2, color=c, label=label)
            if len(curves) > 1 and col != 'mu_dom':
                grid = base[:, 0]
                ys = np.array([np.interp(grid, cv[:, 0], cv[:, 1]) for cv in curves])
                ax.fill_between(grid, ys.min(0), ys.max(0), color=c, alpha=.18, lw=0)
    for ax, (col, lab) in zip(axes, cols):
        ax.set_ylabel(lab, fontsize=9); ax.grid(alpha=.2)
        vals = np.concatenate(peaks[col]) if peaks[col] else np.array([0.])
        vals = vals[np.isfinite(vals)]
        if col not in ('mu_dom', 'depth_mm') and len(vals):
            hi, lo, top = np.percentile(vals, 99.5), np.percentile(vals, 0.5), vals.max()
            pad = .1 * max(hi - lo, 1e-6); ax.set_ylim(min(0, lo - pad), hi + pad)
            if top > hi + pad:
                ax.text(.995, .96, f'kırpılan anlık tepe: {top:.3g}', transform=ax.transAxes, ha='right', va='top', fontsize=7, color='#555')
        if col == 'mu_dom':
            ax.set_ylim(0, .5); ax.axhline(.3, color='k', lw=.8, ls='--'); ax.axhline(.4, color='k', lw=.6, ls=':')
    axes[0].legend(fontsize=8, ncol=3, loc='upper left'); axes[-1].set_xlabel('İlk temastan itibaren süre [s]')
    fig.suptitle(title + '\nÇizgi: nominal tekrar · gölge: tüm tekrarların aralığı · μ kesikli 0,3 (dinamik), noktalı 0,4 (statik)', fontsize=10)
    fig.savefig(out / name, dpi=150); plt.close(fig)
    return name


made = []
centre = dict(offx=0.0, offy=0.0, trn=0.0)
g = [('Dik (0°)', condition_runs(axis='-', spd=5.0, **centre))]
for t in (5, 10, 15, 20):
    g.append((f'+{t}° X', condition_runs(axis='X', tilt=t, spd=5.0, **centre)))
made.append(timeseries_figure('zaman_egim_aci.png', 'Eğim açısının etkisi (X ekseni, 5 mm/s, merkez, dönme yok)', g, tmax=6))
g = []
for t in (10, 20):
    g.append((f'+{t}° X', condition_runs(axis='X', tilt=t, spd=5.0, **centre)))
    g.append((f'+{t}° Y', condition_runs(axis='Y', tilt=t, spd=5.0, **centre)))
g.append(('10° X+Y çapraz', condition_runs(axis='XY', spd=5.0, **centre)))
made.append(timeseries_figure('zaman_egim_eksen.png', 'Eğim ekseninin etkisi (X, Y, çapraz; 5 mm/s, merkez)', g, tmax=6))
g = []
for ax_ in ('X', 'Y'):
    for s in (2.0, 5.0, 10.0):
        g.append((f'+20° {ax_}, {s:g} mm/s', condition_runs(axis=ax_, tilt=20, spd=s, **centre)))
made.append(timeseries_figure('zaman_hiz.png', 'İniş hızının etkisi (+20° eğim, merkez)', g, tmax=6))
g = [('kayma yok', condition_runs(axis='-', spd=5.0, **centre))]
for o in (0.25, 0.5, 0.75, 1.0):
    g.append((f'X {o:g} mm', condition_runs(axis='-', spd=5.0, offx=o, offy=0.0, trn=0.0)))
for o in (0.5, 0.75):
    g.append((f'Y {o:g} mm', condition_runs(axis='-', spd=5.0, offx=0.0, offy=o, trn=0.0)))
made.append(timeseries_figure('zaman_kayma.png', 'Yanal konum hatasının etkisi (dik pim, 5 mm/s; radyal boşluk 0,75 mm)', g, tmax=4))
g = []
for t, turns in ((10, (-4.0, -2.0, -1.0, 0.0, 1.0, 2.0, 4.0)), (20, (-2.0, 0.0, 2.0))):
    for trn in turns:
        g.append((f'+{t}° X, {trn:+g}°/s', condition_runs(axis='X', tilt=t, spd=5.0, offx=0.0, offy=0.0, trn=trn)))
made.append(timeseries_figure('zaman_donme.png', 'Temas sonrası açısal hızın etkisi (5 mm/s; −: eğimi azaltan, +: artıran)', g, tmax=8))
# Position and orientation errors together. A tilt about X leans the peg in the Y-Z plane: Y offsets lie in the tilt plane, X offsets across it.
def both(t, ox, oy):
    return condition_runs(axis='X', tilt=t, spd=5.0, offx=ox, offy=oy, trn=0.0)
BOTH = [(f'+{t}° X, Y {oy:+g} mm' if oy else f'+{t}° X, merkez', both(t, 0.0, oy)) for t in (10, 20) for oy in (-0.5, 0.0, 0.5)] + [('+10° X, X +0,5 mm', both(10, 0.5, 0.0))]
made.append(timeseries_figure('zaman_konum_yonelim.png', 'Konum ve yönelim hatası birlikte (5 mm/s, dönme yok)', BOTH, tmax=6))

# Scalar summaries versus each parameter
fig, axes = plt.subplots(4, 4, figsize=(16, 14), layout='constrained')
metrics = [('final_Fn', 'Kararlı toplam Fn [N]\n(son 1 s ort.)'), ('final_tau_nm', 'Kararlı |τ| [N·m]\n(son 1 s ort.)'),
           ('peak_tau_nm', 'Tepe |τ| [N·m]\n(anlık çarpmalar dahil)'), ('max_depth_mm', 'En büyük derinlik [mm]\n(başarı ≥ 18 mm)')]
def errplot(ax, x, df, col, label, **kw):
    gdf = df.groupby(x)[col].agg(['mean', 'min', 'max']).reset_index()
    if len(gdf):
        ax.errorbar(gdf[x].to_numpy(), gdf['mean'].to_numpy(), yerr=[(gdf['mean'] - gdf['min']).clip(lower=0).to_numpy(), (gdf['max'] - gdf['mean']).clip(lower=0).to_numpy()], marker='o', capsize=3, label=label, **kw)
for row, (col, lab) in enumerate(metrics):
    ax = axes[row, 0]
    for ax_name in ('X', 'Y'):
        d = sm[((sm.axis == ax_name) | (sm.axis == '-')) & np.isclose(sm.spd, 5) & np.isclose(sm.offx, 0) & np.isclose(sm.offy, 0) & np.isclose(sm.trn, 0)]
        errplot(ax, 'tilt', d, col, f'{ax_name} ekseni')
    ax.set(xlabel='Eğim [°]', ylabel=lab, title='Eğim'); ax.legend(fontsize=8)
    ax = axes[row, 1]
    for ax_name in ('X', 'Y'):
        d = sm[(sm.axis == ax_name) & np.isclose(sm.tilt, 20) & np.isclose(sm.offx, 0) & np.isclose(sm.offy, 0) & np.isclose(sm.trn, 0)]
        errplot(ax, 'spd', d, col, f'+20° {ax_name}')
    ax.set(xlabel='İniş hızı [mm/s]', title='Hız'); ax.legend(fontsize=8)
    ax = axes[row, 2]
    d = sm[(sm.axis == '-') & np.isclose(sm.spd, 5) & np.isclose(sm.offy, 0) & np.isclose(sm.trn, 0)]; errplot(ax, 'offx', d, col, 'X yönü')
    d = sm[(sm.axis == '-') & np.isclose(sm.spd, 5) & np.isclose(sm.offx, 0) & np.isclose(sm.trn, 0)]; errplot(ax, 'offy', d, col, 'Y yönü')
    ax.axvline(.75, color='k', ls=':', lw=.8); ax.set(xlabel='Yanal kayma [mm] (noktalı: boşluk)', title='Konum hatası'); ax.legend(fontsize=8)
    ax = axes[row, 3]
    for t in (10, 20):
        d = sm[(sm.axis == 'X') & np.isclose(sm.tilt, t) & np.isclose(sm.spd, 5) & np.isclose(sm.offx, 0) & np.isclose(sm.offy, 0)]
        errplot(ax, 'trn', d, col, f'+{t}° X')
    ax.set(xlabel='Temas sonrası dönme hızı [°/s]', title='Açısal hız'); ax.legend(fontsize=8)
for ax in axes.flat:
    ax.grid(alpha=.2)
fig.suptitle('Koşul özetleri · nokta: tekrar ortalaması, çubuk: min–maks', fontsize=11)
fig.savefig(out / 'ozet_parametreler.png', dpi=150); plt.close(fig); made.append('ozet_parametreler.png')

# All requested components separately: Fn and both tangential components per contact region, and the three peg-frame torques
def component_figure(name, title, groups, tmax=3.0):
    panels = [[('kenar_Fn', 'Fn [N]'), ('duvar_Fn', 'Fn [N]'), ('tau_x_nm', 'τx [N·m]')],
              [('kenar_Ft_axial', 'Ft1, eksenel [N]'), ('duvar_Ft_axial', 'Ft1, eksenel [N]'), ('tau_y_nm', 'τy [N·m]')],
              [('kenar_Ft_circ', 'Ft2, çevresel [N]'), ('duvar_Ft_circ', 'Ft2, çevresel [N]'), ('tau_z_nm', 'τz (pim ekseni) [N·m]')]]
    fig, axes = plt.subplots(3, 3, figsize=(15, 9), sharex=True, layout='constrained')
    lim = {}
    for gi, (label, runs) in enumerate(groups):
        if not runs:
            continue
        r = ts[(ts.run == runs[0]) & (ts.t_contact_s <= tmax)].sort_values('time_s')
        held = r.phase == 'guard_hold'; t_hold = r.t_contact_s[held].min() if held.any() else np.inf
        for i in range(3):
            for j in range(3):
                col = panels[i][j][0]; y = r[col].fillna(0.0); c = plt.get_cmap('tab10')(gi % 10)
                move = r.t_contact_s <= t_hold
                axes[i, j].plot(r.t_contact_s[move], y[move], color=c, lw=1.3, label=label if len(r) else label + ' (temas olmadı)')
                axes[i, j].plot(r.t_contact_s[~move], y[~move], color=c, lw=1.0, alpha=.35)
                if np.isfinite(t_hold):
                    k = int(np.argmin(np.abs(r.t_contact_s.to_numpy() - t_hold))); axes[i, j].plot(r.t_contact_s.iloc[k], y.iloc[k], 'o', color=c, ms=4)
                lim.setdefault((i, j), []).append(y.to_numpy())
    # A shared scale within the forces row and within the torques keeps small components visibly small.
    for i in range(3):
        for cols_ in ([0, 1],):
            v = np.concatenate([x for j in cols_ for x in lim[(i, j)]]); lo, hi = np.percentile(v, [.3, 99.7]); pad = .1 * max(hi - lo, .1)
            for j in cols_:
                axes[i, j].set_ylim(lo - pad, hi + pad)
    v = np.concatenate([x for i in range(3) for x in lim[(i, 2)]]); m = max(np.percentile(np.abs(v), 99.7), 1e-3) * 1.1
    for i in range(3):
        axes[i, 2].set_ylim(-m, m)
        for j in range(3):
            axes[i, j].set_ylabel(panels[i][j][1]); axes[i, j].grid(alpha=.2); axes[i, j].axhline(0, color='k', lw=.5)
    for j, t in enumerate(('Delik ağzı kenarındaki temas', 'Karşı duvardaki temas', 'Pim ucuna göre tork (pim çerçevesi)')):
        axes[0, j].set_title(t); axes[2, j].set_xlabel('İlk temastan itibaren süre [s]')
    axes[0, 0].legend(fontsize=8, loc='upper right')
    fig.suptitle(title + '\nNominal tekrar · nokta: 5 N korumasının pozu kilitlediği an, soluk kısım: robot pozu tutarken · eksenler 99,7. yüzdelikte kırpıldı', fontsize=10)
    fig.savefig(out / name, dpi=150); plt.close(fig)
    return name


X = lambda t, s=5.0, w=0.0: condition_runs(axis='X', tilt=t, spd=s, offx=0.0, offy=0.0, trn=w)
Y = lambda t, s=5.0: condition_runs(axis='Y', tilt=t, spd=s, **centre)
made.append(component_figure('bilesen_egim_aci.png', 'Kuvvet ve tork bileşenleri: eğim açısı (X ekseni, 5 mm/s)', [(f'+{t}° X', X(t)) for t in (5, 10, 15, 20)]))
made.append(component_figure('bilesen_egim_eksen.png', 'Kuvvet ve tork bileşenleri: eğim ekseni (5 mm/s)',
                             [('+10° X', X(10)), ('+10° Y', Y(10)), ('10° X+Y', condition_runs(axis='XY', spd=5.0, **centre)), ('+20° X', X(20)), ('+20° Y', Y(20))]))
made.append(component_figure('bilesen_hiz.png', 'Kuvvet ve tork bileşenleri: iniş hızı (+20° X)', [(f'{s:g} mm/s', X(20, s)) for s in (2.0, 5.0, 10.0)]))
made.append(component_figure('bilesen_donme.png', 'Kuvvet ve tork bileşenleri: temas sonrası dönme (+10° X, 5 mm/s)', [(f'{w:+g} °/s', X(10, 5.0, w)) for w in (-4.0, -2.0, -1.0, 0.0, 1.0, 2.0, 4.0)]))
made.append(component_figure('bilesen_konum_yonelim.png', 'Kuvvet ve tork bileşenleri: konum ve yönelim hatası birlikte (5 mm/s)', BOTH))
off = lambda x, y: condition_runs(axis='-', spd=5.0, offx=x, offy=y, trn=0.0)
made.append(component_figure('bilesen_kayma.png', 'Kuvvet ve tork bileşenleri: yanal kayma (dik pim, 5 mm/s)', [('X 0,75 mm', off(.75, 0.0)), ('Y 0,75 mm', off(0.0, .75)), ('X 1 mm', off(1.0, 0.0))]))

# Load against insertion depth, only while the robot is still moving down, with the geometric two-point jam depth
def jam_depth_mm(deg, peg=4.0, hole=4.75):
    c, s_ = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return (2 * hole * c - peg * (1 + c * c)) / s_


fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), layout='constrained'); jam = {}
for gi, (t, w) in enumerate(((5, 0.0), (10, -2.0), (10, 0.0), (15, 0.0), (20, 0.0))):
    runs = X(t, 5.0, w); r = ts[(ts.run == runs[0]) & ts.t_contact_s.notna() & (ts.phase != 'guard_hold')].sort_values('time_s'); c = plt.get_cmap('tab10')(gi)
    lab = f'+{t}° X' + (f', {w:+g} °/s' if w else '')
    for ax, y in zip(axes, (r.Fn_total, np.hypot(r.kenar_Ft_axial.fillna(0), r.kenar_Ft_circ.fillna(0)) + np.hypot(r.duvar_Ft_axial.fillna(0), r.duvar_Ft_circ.fillna(0)), r.tau_nm)):
        ax.plot(r.depth_mm, y, color=c, lw=1.2, label=lab)
        if not w:
            ax.axvline(jam_depth_mm(t), color=c, ls=':', lw=1)
    if not w:
        got = sm[sm.run.isin(runs)].max_depth_mm; jam[f'{t} deg'] = dict(geometric_mm=float(jam_depth_mm(t)), measured_mean_mm=float(got.mean()), measured_min_mm=float(got.min()), measured_max_mm=float(got.max()))
for ax, lab, top in zip(axes, ('Fn, bölgelerin toplamı [N]', '|Ft|, bölgelerin toplamı [N]', 'Pim ucu |τ| [N·m]'), (30, 9, .15)):
    ax.set(xlabel='Giriş derinliği [mm]', ylabel=lab, ylim=(0, top)); ax.grid(alpha=.2)
axes[0].legend(fontsize=8)
fig.suptitle('Pim deliğe girerken yük (robot hareket ederken, 5 mm/s) · noktalı çizgi: geometriden hesaplanan iki noktalı sıkışma derinliği', fontsize=10)
fig.savefig(out / 'kuvvet_derinlik.png', dpi=150); plt.close(fig); made.append('kuvvet_derinlik.png')

# Friction and moment validation
fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), layout='constrained')
for k in ('kenar', 'duvar'):
    m = ts[f'{k}_Fn'] > 0.5
    sl = ts.loc[m & (ts[f'{k}_sliding'] == True), f'{k}_mu']; st = ts.loc[m & (ts[f'{k}_sliding'] == False), f'{k}_mu']
    axes[0].hist(sl.clip(upper=.6), bins=np.linspace(0, .6, 61), histtype='step', lw=1.5, label=f'{k}, kayma (n={len(sl)})')
    axes[0].hist(st.clip(upper=.6), bins=np.linspace(0, .6, 61), histtype='step', lw=1.0, ls='--', label=f'{k}, yapışma (n={len(st)})')
axes[0].axvline(.3, color='k', ls='--', lw=.8); axes[0].axvline(.4, color='k', ls=':', lw=.8); axes[0].set_yscale('log')
axes[0].set(xlabel='μ (0,6 üstü son kutuda)', ylabel='örnek sayısı', title='Bölge bazında μ: kayma → 0,3, yapışma ≤ 0,4 beklenir'); axes[0].legend(fontsize=8)
mt = ts.patch_tau_diff_nm.notna() & (ts.Fn_total > 0.5) & ts.status.isin(['complete', 'one_patch_inferred', 'residual_assigned_by_tangency'])
axes[1].scatter(ts.loc[mt, 'tau_nm'], ts.loc[mt, 'patch_tau_diff_nm'], s=1, alpha=.3)
axes[1].set(xlabel='Newton–Euler pim ucu |τ| [N·m]', ylabel='|τ_bölge − τ_NE| [N·m]', title='Bölgelerden hesaplanan moment ile bağımsız kontrol')
axes[1].grid(alpha=.2)
fig.savefig(out / 'mu_ve_moment_dogrulama.png', dpi=150); plt.close(fig); made.append('mu_ve_moment_dogrulama.png')

valid_stick = []
for k in ('kenar', 'duvar'):
    m = (ts[f'{k}_Fn'] > 0.5) & (ts[f'{k}_sliding'] == False)
    valid_stick.append(ts.loc[m, f'{k}_mu'])
vs = pd.concat(valid_stick); vsl = pd.concat([ts.loc[(ts[f'{k}_Fn'] > 0.5) & (ts[f'{k}_sliding'] == True), f'{k}_mu'] for k in ('kenar', 'duvar')])
stats = dict(runs=int(sm.run.nunique()), contact_samples=int(len(ts)), status_counts=ts.status.value_counts().to_dict(),
             mu_sliding=dict(n=int(len(vsl)), median=float(vsl.median()), p05=float(vsl.quantile(.05)), p95=float(vsl.quantile(.95))),
             mu_sticking=dict(n=int(len(vs)), median=float(vs.median()), p95=float(vs.quantile(.95)), above_0_42_fraction=float((vs > .42).mean())),
             patch_vs_ne_torque=dict(n=int(mt.sum()), median_diff_nm=float(ts.loc[mt, 'patch_tau_diff_nm'].median()), p95_diff_nm=float(ts.loc[mt, 'patch_tau_diff_nm'].quantile(.95)),
                                     median_tau_nm=float(ts.loc[mt, 'tau_nm'].median())), figures=made,
             mu_sliding_points_reported_by_physx_only={k: ts.loc[(ts.status == 'complete') & (ts[f'{k}_Fn'] > .5) & (ts[f'{k}_sliding'] == True), f'{k}_mu'].describe(percentiles=[.05, .5, .95])[['count', '5%', '50%', '95%']].to_dict() for k in ('kenar', 'duvar')},
             jam_depth_geometry_vs_measured=jam)
(out / 'haptic_stats.json').write_text(json.dumps(stats, indent=2) + '\n')
print(json.dumps(stats, indent=1))
