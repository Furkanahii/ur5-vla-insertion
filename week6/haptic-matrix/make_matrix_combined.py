"""Second week 6 matrix: the two gaps left by matrix.json.
1. Position and orientation errors TOGETHER (all tilted runs so far started centred, all shifted runs upright).
   Tilt about X leans the peg in the Y-Z plane, so +-Y offsets lie in the tilt plane and X offsets across it.
2. Post-contact angular speed at more than one magnitude (so far only 0 and +-2 deg/s).
Same repeat rule as make_matrix.py: repeat 0 nominal, repeats 1-2 with seeded +-0.05 mm / +-0.25 deg jitter."""
import json, math, random
from math import hypot
rng = random.Random(20261223)
base = []
def add(name, x=0., y=0., speed=5., ox=0., oy=0., turn=0.):
    base.append(dict(name=name, x=x, y=y, speed=speed, offset=ox, offset_y=oy, turn=turn))
for t in (10, 20):
    for oy in (0.5, -0.5): add(f'tiltX{t}_offsetY{oy:+g}', x=t, oy=oy)
add('tiltX10_offsetX+0.5', x=10, ox=0.5)
for turn in (-4., -1., 1., 4.): add(f'tiltX10_turn{turn:+.0f}', x=10, turn=turn)
rows = []
for b in base:
    for rep in range(3):
        r = dict(b, repeat=rep)
        if rep:
            for k in ('offset', 'offset_y'): r[k] = round(b[k] + rng.uniform(-.05, .05), 4)
            for k in ('x', 'y'): r[k] = round(b[k] + rng.uniform(-.25, .25), 4)
            mag = hypot(r['x'], r['y'])
            if mag > 20:
                r['x'], r['y'] = (math.trunc(v * 19.999 / mag * 1e4) / 1e4 for v in (r['x'], r['y']))
        r['index'] = len(rows); rows.append(r)
json.dump(rows, open('matrix_combined.json', 'w'), indent=1)
print(len(rows), 'runs')
