"""How many model-input pixels does a millimetre at the hole occupy? Explains the learned policy's alignment floor.

Projects the hole rim and 1 mm displacements with the recorded camera intrinsics/pose, then reproduces the policy
input (full 640x480 frame resized to 224x224 without crop, as in policy_server.py).

Usage: python policy_resolution.py RUN_DIR OUT.png
"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def qrot(q, v):
    w, x, y, z = q; u = np.array([x, y, z]); v = np.asarray(v, float)
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


run, out = Path(sys.argv[1]), Path(sys.argv[2])
cfg = json.loads((run / 'config.json').read_text())
K = np.array(cfg['camera_intrinsics']); c = np.array(cfg['camera_position_world_m']); q = cfg['camera_orientation_ros_wxyz']; qi = [q[0], -q[1], -q[2], -q[3]]
def px(p):
    x, y, z = qrot(qi, np.asarray(p) - c); return np.array([K[0, 0] * x / z + K[0, 2], K[1, 1] * y / z + K[1, 2]])
hole = np.array(cfg['geometry']['hole_top_world_m']); R = cfg['spec']['hole_radius_m']; clr = cfg['spec']['radial_clearance_m']
im = Image.open(run / 'initial_rgb.png').convert('RGB'); W, H = im.size
sx, sy = 224 / W, 224 / H
h0 = px(hole)
mm_x = np.linalg.norm(px(hole + [0.001, 0, 0]) - h0); mm_y = np.linalg.norm(px(hole + [0, 0.001, 0]) - h0)
mm_model = (np.linalg.norm((px(hole + [0.001, 0, 0]) - h0) * [sx, sy]) + np.linalg.norm((px(hole + [0, 0.001, 0]) - h0) * [sx, sy])) / 2
dist = float(np.linalg.norm(hole - c))
small = im.resize((224, 224), Image.BILINEAR)
rim = np.array([px(hole + [R * math.cos(t), R * math.sin(t), 0]) for t in np.linspace(0, 2 * math.pi, 100)])
fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), layout='constrained')
axes[0].imshow(im); axes[0].plot(rim[:, 0], rim[:, 1], 'r-', lw=1); axes[0].set_title(f'Kamera görüntüsü {W}×{H} (delik kırmızı)')
axes[1].imshow(small, interpolation='nearest'); axes[1].plot(rim[:, 0] * sx, rim[:, 1] * sy, 'r-', lw=1); axes[1].set_title('Modelin gördüğü 224×224 giriş')
cx, cy = h0 * [sx, sy]; hw = 14
axes[2].imshow(small, interpolation='nearest'); axes[2].set_xlim(cx - hw, cx + hw); axes[2].set_ylim(cy + hw, cy - hw)
axes[2].plot(rim[:, 0] * sx, rim[:, 1] * sy, 'r-', lw=1.5, label=f'delik ⌀ {2*R*1000:.1f} mm')
inner = np.array([px(hole + [clr * math.cos(t), clr * math.sin(t), 0]) for t in np.linspace(0, 2 * math.pi, 60)]) * [sx, sy]
axes[2].plot(inner[:, 0], inner[:, 1], 'y-', lw=1.5, label=f'izin verilen merkez hatası ±{clr*1000:.2f} mm')
axes[2].set_title(f'Model girişi, delik çevresi (piksel ızgarası)\n1 mm ≈ {mm_model:.2f} piksel'); axes[2].legend(fontsize=8, loc='lower right')
for ax in axes[:2]:
    ax.axis('off')
fig.suptitle(f'Kamera–delik mesafesi {dist*1000:.0f} mm · tam görüntüde 1 mm ≈ {(mm_x+mm_y)/2:.2f} px · model girişinde 1 mm ≈ {mm_model:.2f} px '
             f'→ {clr*1000:.2f} mm boşluk ≈ {clr*1000*mm_model:.2f} px', fontsize=11)
fig.savefig(out, dpi=150)
print(json.dumps(dict(camera_hole_distance_mm=dist * 1000, full_px_per_mm=(mm_x + mm_y) / 2, model_px_per_mm=mm_model,
                      clearance_mm=clr * 1000, clearance_model_px=clr * 1000 * mm_model, hole_diameter_model_px=2 * R * 1000 * mm_model)))
