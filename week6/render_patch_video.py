"""Contact video: per-patch normal and friction vectors, resultant and peg-tip moment, with time traces.

Three panels per frame: a close-up of the recorded simulator camera with the vectors projected onto it, a
true-scale cross-section of the hole in the vertical plane of the peg tilt (contacts happen inside the hole and
are hard to see from the camera), and the numbers. Below: time traces aligned to first contact with a cursor.

Inputs: a run directory (rgb/, steps.jsonl, physics_contact.jsonl, config.json) and the matching
<run>-patches.csv.gz from contact_patches.py. Arrows sit at each contact patch centre. Raw RGB is only read.

Usage: python render_patch_video.py RUN_DIR PATCH_CSV OUT.mp4 [--title TEXT] [--fps 10] [--lead 1.0]
"""
import argparse, csv, gzip, json, math, subprocess
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

W, H = 1600, 720
PANEL = 540                     # camera and section panels are PANEL x PANEL
ZOOM = 4.0                      # camera close-up magnification
CAM_FORCE_M_PER_N = 0.004
CAM_MOMENT_M_PER_NM = 0.3
SEC_PX_PER_MM = 20.0
SEC_PX_PER_N = 26.0
SEC_TOP_Y = 200                 # pixel row of the hole opening in the section panel
BLUE, LIGHTBLUE, ORANGE, MAGENTA, GREEN = '#42bdff', '#9be7ff', '#ffb33c', '#f46cf7', '#7cfab7'


# --lang en: every drawn string goes through these replacements (longest first).
ENGLISH = {'ilk temastan itibaren süre [s]': 'time after first contact [s]', 'Normal kuvvet [N]': 'Normal force [N]', '(kesikli: dinamik 0,3 · noktalı: statik 0,4)': '(dashed: dynamic 0.3 · dotted: static 0.4)',
           'Pim ucu moment |τ| [N·m]': 'Peg-tip torque |τ| [N·m]', 'Kamera (yakın plan)': 'Camera (close-up)', 'Delik kesiti (gerçek ölçek, eğim düzlemi)': 'Hole section (true scale, tilt plane)',
           'düzlem dışı bileşenler izdüşümlü': 'out-of-plane parts projected', 'yatay yön': 'horizontal axis', 'İlk temastan sonra': 'After first contact', 'temas öncesi': 'before contact', 'temas yok': 'no contact',
           'faz:': 'phase:', 'Pim ucu [mm]': 'Peg tip [mm]', 'Doğrusal hız': 'Linear velocity', 'Açısal hız': 'Angular velocity', 'Bölge': 'Region', 'Ft eksen: pim ekseni yönünde, Ft çevre: ona dik teğet bileşen.': 'Ft axial: along the peg. Ft circ: around the peg.',
           'Ft eksen': 'Ft axial', 'Ft çevre': 'Ft circ', 'durum': 'state', 'yapışma': 'sticking', 'kayma': 'sliding', 'Bileşke kuvvet (tüm temaslar)': 'Resultant force (all contacts)', 'Pim ucu moment (TCP eksenleri)': 'Peg-tip torque (tool axes)',
           'Giriş derinliği': 'Insertion depth', 'normal kuvvet (her temas bölgesinde)': 'normal force (each contact region)', 'sürtünme / teğetsel kuvvet (her bölgede)': 'friction / tangential force (each region)',
           'bileşke kuvvet (pim ucunda)': 'resultant force (at the peg tip)', 'moment vektörü (pim ucunda, kamera)': 'torque vector (at the peg tip, camera)', '* Bu bölgenin normali = toplam normal − bildirilen nokta normalleri.': '* Normal of this region = total normal − reported point normals.',
           'kenar': 'rim', 'duvar': 'wall', 'eğim': 'tilt'}
LANG = 'tr'


def L(text):
    if LANG == 'en':
        for k in sorted(ENGLISH, key=len, reverse=True):
            text = text.replace(k, ENGLISH[k])
    return text


_draw_text = ImageDraw.ImageDraw.text
ImageDraw.ImageDraw.text = lambda self, xy, text, *a, **k: _draw_text(self, xy, L(text), *a, **k)


def font(size):
    for f in ('/System/Library/Fonts/Supplemental/Arial.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf'):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size=size)


def qrot(q, v):
    w, x, y, z = q; u = np.array([x, y, z]); v = np.asarray(v, float)
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


class Camera:
    def __init__(self, cfg):
        self.c = np.array(cfg['camera_position_world_m']); q = cfg['camera_orientation_ros_wxyz']
        self.qi = [q[0], -q[1], -q[2], -q[3]]; self.K = np.array(cfg['camera_intrinsics'])

    def px(self, p):
        x, y, z = qrot(self.qi, np.asarray(p) - self.c)
        if z <= 1e-3:
            return None
        return np.array([self.K[0, 0] * x / z + self.K[0, 2], self.K[1, 1] * y / z + self.K[1, 2]])


def arrow(d, a, b, color, width=4, head=13):
    if a is None or b is None or np.linalg.norm(np.asarray(b) - np.asarray(a)) < 2:
        return
    d.line([tuple(a), tuple(b)], fill=color, width=width)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    d.polygon([tuple(b), (b[0] - head * math.cos(ang - .45), b[1] - head * math.sin(ang - .45)),
               (b[0] - head * math.cos(ang + .45), b[1] - head * math.sin(ang + .45))], fill=color)


def kind(cz_mm):
    return 'kenar' if cz_mm > -0.6 else 'duvar'


def patch_vectors(p, q_tcp):
    n = np.array([float(p['nx']), float(p['ny']), float(p['nz'])]); fn = float(p['Fn'])
    axis = qrot(q_tcp, [0, 0, 1]); ta = axis - np.dot(axis, n) * n; ta /= np.linalg.norm(ta); tc = np.cross(n, ta)
    return n * fn, float(p['Ft_axial']) * ta + float(p['Ft_circ']) * tc


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('run', type=Path); ap.add_argument('patches', type=Path); ap.add_argument('out', type=Path)
    ap.add_argument('--title', default=''); ap.add_argument('--fps', type=int, default=10); ap.add_argument('--lead', type=float, default=1.0); ap.add_argument('--lang', choices=('tr', 'en'), default='tr')
    a = ap.parse_args(); global LANG; LANG = a.lang
    cfg = json.loads((a.run / 'config.json').read_text()); cam = Camera(cfg); spec = cfg['spec']
    R_hole, R_peg = spec['hole_radius_m'] * 1000, spec['peg_radius_m'] * 1000
    steps = [json.loads(l) for l in (a.run / 'steps.jsonl').open()]
    phys = [json.loads(l) for l in (a.run / 'physics_contact.jsonl').open()]
    last = {r['control_step']: r for r in phys}
    by_t = defaultdict(list)
    for row in csv.DictReader(gzip.open(a.patches, 'rt')):
        by_t[round(float(row['time_s']), 6)].append(row)
    first = next((r for r in phys if r.get('time_since_first_contact_s') is not None), None)
    if first is None:
        raise SystemExit('run has no contact')
    t0 = first['time_s'] - first['time_since_first_contact_s']
    # Section plane: vertical plane through the hole axis along the horizontal direction of the peg tilt at contact
    # (or of the lateral tip offset when the peg is upright). Fixed for the whole video.
    ax0 = qrot(first['tcp_orientation_hole_wxyz'], [0, 0, 1])
    e = np.array([ax0[0], ax0[1], 0.])
    if np.linalg.norm(e) < 0.03:
        e = np.array([first['tcp_position_hole_m'][0], first['tcp_position_hole_m'][1], 0.])
    e = e / np.linalg.norm(e) if np.linalg.norm(e) > 1e-6 else np.array([1., 0., 0.])
    e_name = f'yatay yön ({e[0]:+.2f}, {e[1]:+.2f}, 0)'

    # Time traces (physics rate), relative to first contact.
    tr = defaultdict(list)
    for r in phys:
        t = r['time_s'] - t0
        if t < -a.lead:
            continue
        rows = by_t.get(round(r['time_s'], 6), [])
        fn = {'kenar': 0., 'duvar': 0.}; mu = {'kenar': np.nan, 'duvar': np.nan}; best = {'kenar': 0, 'duvar': 0}
        for p in rows:
            k = kind(float(p['cz_mm'])); f = float(p['Fn']); fn[k] += f
            if p['mu'] not in ('', 'None') and f > 0.3 and f > best[k]:
                best[k] = f; mu[k] = float(p['mu'])
        tr['t'].append(t); tr['fn_k'].append(fn['kenar']); tr['fn_d'].append(fn['duvar']); tr['mu_k'].append(mu['kenar']); tr['mu_d'].append(mu['duvar'])
        tr['tau'].append(float(np.linalg.norm(r['external_torque_tip_tcp_nm'])))
    t_end = tr['t'][-1]
    fig, axes = plt.subplots(1, 3, figsize=(W / 100, (H - PANEL) / 100), dpi=100, facecolor='#0f1d2c')
    for axx in axes:
        axx.set_facecolor('#0f1d2c'); axx.tick_params(colors='#c7d5e4', labelsize=8); [s.set_color('#50647a') for s in axx.spines.values()]
        axx.set_xlim(-a.lead, t_end); axx.axvline(0, color='#888', lw=.8, ls=':')
        axx.set_xlabel(L('ilk temastan itibaren süre [s]'), color='#c7d5e4', fontsize=8)
    axes[0].plot(tr['t'], tr['fn_k'], color=BLUE, lw=1.2, label=L('Fn kenar')); axes[0].plot(tr['t'], tr['fn_d'], color=LIGHTBLUE, lw=1.2, ls='--', label=L('Fn duvar'))
    axes[0].set_title(L('Normal kuvvet [N]'), color='white', fontsize=9); axes[0].legend(fontsize=7, facecolor='#0f1d2c', labelcolor='white', loc='upper left')
    axes[1].plot(tr['t'], tr['mu_k'], '.', ms=2, color=ORANGE, label=L('μ kenar')); axes[1].plot(tr['t'], tr['mu_d'], '.', ms=2, color='#ffe08a', label=L('μ duvar'))
    axes[1].axhline(.3, color='#aaa', lw=.7, ls='--'); axes[1].axhline(.4, color='#666', lw=.7, ls=':'); axes[1].set_ylim(0, .5)
    axes[1].set_title(L('μ = √(Ft₁²+Ft₂²) / Fn   (kesikli: dinamik 0,3 · noktalı: statik 0,4)'), color='white', fontsize=9)
    axes[1].legend(fontsize=7, facecolor='#0f1d2c', labelcolor='white', loc='lower right')
    axes[2].plot(tr['t'], tr['tau'], color=GREEN, lw=1.2); axes[2].set_title(L('Pim ucu moment |τ| [N·m]'), color='white', fontsize=9)
    fig.tight_layout(pad=.4); fig.canvas.draw()
    strip = Image.frombuffer('RGBA', fig.canvas.get_width_height(), fig.canvas.buffer_rgba()).convert('RGB').resize((W, H - PANEL))
    xmaps = [(axx.get_position().x0 * W, axx.get_position().x1 * W) for axx in axes]
    plt.close(fig)
    F = {s: font(s) for s in (13, 14, 15, 16, 18, 20)}
    proc = subprocess.Popen(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(a.fps), '-i', '-',
                             '-vcodec', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(a.out)], stdin=subprocess.PIPE)
    sec = lambda p_mm: (PANEL + PANEL / 2 + float(np.dot(p_mm, e)) * SEC_PX_PER_MM, SEC_TOP_Y - float(p_mm[2]) * SEC_PX_PER_MM)
    sec_vec = lambda o, v: (o[0] + float(np.dot(v, e)) * SEC_PX_PER_N, o[1] - float(v[2]) * SEC_PX_PER_N)
    frames = 0
    try:
        for s in steps:
            r = last[s['step']]; t = r['time_s'] - t0
            if t < -a.lead:
                continue
            tip = np.array(r['tcp_position_world_m']); tip_px = cam.px(tip); hole_origin = tip - np.array(r['tcp_position_hole_m'])
            canvas = Image.new('RGB', (W, H), '#142539')
            # Camera close-up
            with Image.open(a.run / s['rgb']) as im:
                im = im.convert('RGB'); cw = PANEL / ZOOM
                cx = min(max(tip_px[0], cw / 2), im.width - cw / 2); cy = min(max(tip_px[1], cw / 2), im.height - cw / 2)
                box = (cx - cw / 2, cy - cw / 2, cx + cw / 2, cy + cw / 2)
                canvas.paste(im.crop(tuple(int(round(v)) for v in box)).resize((PANEL, PANEL), Image.LANCZOS), (0, 0))
            d = ImageDraw.Draw(canvas)
            to_z = lambda p: None if p is None else (p - np.array(box[:2])) * ZOOM
            # Section background: fixture material, opening and peg
            d.rectangle([PANEL, 0, 2 * PANEL, PANEL], fill='#1b3046')
            mat = '#7fb8d6'
            for sign in (-1, 1):
                x_in = PANEL + PANEL / 2 + sign * R_hole * SEC_PX_PER_MM; x_out = PANEL + PANEL / 2 + sign * 13.0 * SEC_PX_PER_MM
                d.rectangle([min(x_in, x_out), SEC_TOP_Y, max(x_in, x_out), PANEL - 4], fill=mat)
            ax = qrot(r['tcp_orientation_hole_wxyz'], [0, 0, 1]); ap2 = np.array([np.dot(ax, e), ax[2]]); ap2 /= np.linalg.norm(ap2)
            tip_mm = np.array(r['tcp_position_hole_m']) * 1000; tip_s = np.array(sec(tip_mm))
            perp = np.array([ap2[1], ap2[0]])          # screen-space perpendicular (x right, y down)
            along = np.array([ap2[0], -ap2[1]]) * SEC_PX_PER_MM
            half = R_peg * SEC_PX_PER_MM
            corners = [tip_s + perp * half, tip_s - perp * half, tip_s - perp * half + along * 30, tip_s + perp * half + along * 30]
            d.polygon([tuple(c) for c in corners], fill='#e8c34a', outline='#ffe58a')
            d.text((PANEL + 12, 10), 'Delik kesiti (gerçek ölçek, eğim düzlemi)', fill='white', font=F[16])
            d.text((PANEL + 12, 32), f'{e_name}; düzlem dışı bileşenler izdüşümlü', fill='#8fa6bd', font=F[13])
            d.line([(PANEL + 20, PANEL - 22), (PANEL + 20 + 5 * SEC_PX_PER_MM, PANEL - 22)], fill='white', width=2)
            d.text((PANEL + 22, PANEL - 42), '5 mm', fill='white', font=F[13])
            d.line([(PANEL + 140, PANEL - 22), (PANEL + 140 + 2 * SEC_PX_PER_N, PANEL - 22)], fill=BLUE, width=3)
            d.text((PANEL + 142, PANEL - 42), '2 N', fill=BLUE, font=F[13])
            # Per-patch vectors
            rows = by_t.get(round(r['time_s'], 6), []); lines = []
            for p in sorted(rows, key=lambda p: -float(p['Fn'])):
                if float(p['Fn']) < 0.05 or p['nx'] in ('', 'None'):
                    continue
                c_mm = np.array([float(p['cx_mm']), float(p['cy_mm']), float(p['cz_mm'])]); c = c_mm / 1000 + hole_origin
                frc, ft = patch_vectors(p, r['tcp_orientation_hole_wxyz'])
                arrow(d, to_z(cam.px(c)), to_z(cam.px(c + frc * CAM_FORCE_M_PER_N)), BLUE)
                arrow(d, to_z(cam.px(c)), to_z(cam.px(c + ft * CAM_FORCE_M_PER_N)), ORANGE)
                lab = kind(float(p['cz_mm'])); pc = to_z(cam.px(c))
                if pc is not None:
                    d.ellipse([pc[0] - 5, pc[1] - 5, pc[0] + 5, pc[1] + 5], fill='white'); d.text((pc[0] + 8, pc[1] + 4), lab, fill='white', font=F[15])
                so = sec(c_mm)
                arrow(d, so, sec_vec(so, frc), BLUE, 4, 12); arrow(d, so, sec_vec(so, ft), ORANGE, 4, 12)
                d.ellipse([so[0] - 5, so[1] - 5, so[0] + 5, so[1] + 5], fill='white'); d.text((so[0] + 8, so[1] - 22), lab, fill='white', font=F[14])
                lines.append((lab, float(p['Fn']), float(p['Ft_axial']), float(p['Ft_circ']), float(p['mu']), p['sliding'] == 'True', p['inferred_normal'] == 'True'))
            res = np.array(r['resultant_contact_force_world_n']); tau_w = np.array(r['external_torque_tip_world_nm'])
            arrow(d, to_z(tip_px), to_z(cam.px(tip + res * CAM_FORCE_M_PER_N)), MAGENTA, 3)
            arrow(d, to_z(tip_px), to_z(cam.px(tip + tau_w * CAM_MOMENT_M_PER_NM)), GREEN, 3)
            arrow(d, tuple(tip_s), sec_vec(tuple(tip_s), res), MAGENTA, 3, 10)
            d.text((12, 10), 'Kamera (yakın plan)', fill='white', font=F[16])
            # Numbers panel
            x0 = 2 * PANEL + 22; d.text((x0, 12), a.title or f'Koşu {a.run.name}', fill='white', font=F[20])
            tc_txt = 'temas öncesi' if t < 0 else f'{t:+.3f} s'
            v = np.array(r['tcp_linear_velocity_hole_m_s']) * 1000; om = np.degrees(np.array(r['tcp_angular_velocity_hole_rad_s']))
            q = r['tcp_orientation_hole_wxyz']; tilt = math.degrees(math.acos(max(-1, min(1, 1 - 2 * (q[1] ** 2 + q[2] ** 2)))))
            d.text((x0, 42), f'İlk temastan sonra: {tc_txt}    faz: {r["phase"]}', fill='#a6dfff', font=F[15])
            d.text((x0, 64), f'Pim ucu [mm]: {tip_mm[0]:+.2f}  {tip_mm[1]:+.2f}  {tip_mm[2]:+.2f}   eğim {tilt:.2f}°', fill='#dfe8f1', font=F[15])
            d.text((x0, 86), f'Doğrusal hız [mm/s]: {v[0]:+.2f}  {v[1]:+.2f}  {v[2]:+.2f}', fill='#dfe8f1', font=F[15])
            d.text((x0, 108), f'Açısal hız [°/s]: {om[0]:+.2f}  {om[1]:+.2f}  {om[2]:+.2f}', fill='#dfe8f1', font=F[15])
            ys = 140
            for xx, txt in ((0, 'Bölge'), (90, 'Fn [N]'), (165, 'Ft eksen'), (250, 'Ft çevre'), (335, 'μ'), (395, 'durum')):
                d.text((x0 + xx, ys), txt, fill='#8fa6bd', font=F[14])
            ys += 22
            for lab, fn, fa, fc, mu, slide, inf in lines[:4]:
                col = BLUE if lab == 'kenar' else LIGHTBLUE
                for xx, txt in ((0, lab + (' *' if inf else '')), (90, f'{fn:.2f}'), (165, f'{fa:+.2f}'), (250, f'{fc:+.2f}'), (335, f'{mu:.3f}'), (395, 'kayma' if slide else 'yapışma')):
                    d.text((x0 + xx, ys), txt, fill=col, font=F[16])
                ys += 24
            if not lines:
                d.text((x0, ys), 'temas yok', fill='#8fa6bd', font=F[16]); ys += 24
            ys = max(ys, 230)
            d.text((x0, ys), f'Bileşke kuvvet (tüm temaslar): {np.linalg.norm(res):.3f} N', fill=MAGENTA, font=F[16])
            d.text((x0, ys + 22), f'X {res[0]:+.3f}   Y {res[1]:+.3f}   Z {res[2]:+.3f}', fill=MAGENTA, font=F[15])
            tt = np.array(r['external_torque_tip_tcp_nm'])
            d.text((x0, ys + 52), f'Pim ucu moment (TCP eksenleri): {np.linalg.norm(tt):.4f} N·m', fill=GREEN, font=F[16])
            d.text((x0, ys + 74), f'X {tt[0]:+.4f}   Y {tt[1]:+.4f}   Z {tt[2]:+.4f}', fill=GREEN, font=F[15])
            d.text((x0, ys + 104), f'Giriş derinliği: {-tip_mm[2]:.2f} mm', fill='white', font=F[16])
            leg = ys + 140
            for i, (col, txt) in enumerate([(BLUE, 'normal kuvvet (her temas bölgesinde)'), (ORANGE, 'sürtünme / teğetsel kuvvet (her bölgede)'),
                                            (MAGENTA, 'bileşke kuvvet (pim ucunda)'), (GREEN, 'moment vektörü (pim ucunda, kamera)')]):
                d.rectangle([x0, leg + i * 22 + 4, x0 + 14, leg + i * 22 + 16], fill=col); d.text((x0 + 22, leg + i * 22), txt, fill='#dfe8f1', font=F[14])
            d.text((x0, leg + 94), 'Ft eksen: pim ekseni yönünde, Ft çevre: ona dik teğet bileşen.', fill='#8fa6bd', font=F[13])
            d.text((x0, leg + 112), '* Bu bölgenin normali = toplam normal − bildirilen nokta normalleri.', fill='#8fa6bd', font=F[13])
            canvas.paste(strip, (0, PANEL)); d = ImageDraw.Draw(canvas)
            for xa, xb in xmaps:
                xx = xa + (t + a.lead) / (t_end + a.lead) * (xb - xa)
                d.line([(xx, PANEL + 18), (xx, H - 30)], fill='white', width=1)
            proc.stdin.write(canvas.tobytes()); frames += 1
    finally:
        proc.stdin.close()
        if proc.wait():
            raise SystemExit('ffmpeg failed')
    print('VIDEO_WRITTEN', a.out, frames, 'frames')


if __name__ == '__main__':
    main()
