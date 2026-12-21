"""Week 6 haptic matrix: extends the 42-run week 5 study to Y tilt, intermediate/combined tilt, X/Y lateral
offsets below and near the 0.75 mm radial clearance, and post-contact turning at +20 deg.
Repeat 0 is nominal. Repeats 1 and 2 add seeded jitter (lateral +-0.05 mm per axis, tilt +-0.25 deg per axis,
never beyond the 20 deg study limit) so repeats measure sensitivity instead of replaying a deterministic run.
The applied values are written explicitly; nothing is randomised inside the simulator."""
import json, math, random
from math import hypot
rng = random.Random(20261222)
base = []
def add(name, x=0., y=0., speed=5., ox=0., oy=0., turn=0.):
    base.append(dict(name=name, x=x, y=y, speed=speed, offset=ox, offset_y=oy, turn=turn))
for t in (10, 20): add(f'tiltY{t}', y=t)
for t in (5, 15): add(f'tiltX{t}', x=t)
add('tiltXY10_diag', x=7.0711, y=7.0711)
for o in (0.25, 0.5, 0.75): add(f'offsetX{o}', ox=o)
for o in (0.5, 0.75): add(f'offsetY{o}', oy=o)
for s in (2., 10.): add(f'tiltY20_speed{int(s)}', y=20, speed=s)
for turn in (2., -2.): add(f'tiltX20_turn{turn:+.0f}', x=20, turn=turn)
rows = []
for b in base:
    for rep in range(3):
        r = dict(b, repeat=rep)
        if rep:
            r['offset'] = round(b['offset'] + rng.uniform(-.05, .05), 4)
            r['offset_y'] = round(b['offset_y'] + rng.uniform(-.05, .05), 4)
            for k in ('x', 'y'):
                if b[k] or b['x'] or b['y']:
                    r[k] = round(b[k] + rng.uniform(-.25, .25), 4)
            mag = hypot(r['x'], r['y'])
            if mag > 20:  # stay inside the validated study limit (truncate so rounding cannot exceed it)
                r['x'], r['y'] = (math.trunc(v * 19.999 / mag * 1e4) / 1e4 for v in (r['x'], r['y']))
        r['index'] = len(rows); rows.append(r)
json.dump(rows, open('matrix.json', 'w'), indent=1)
print(len(rows), 'runs')
