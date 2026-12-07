"""Conforming tetrahedral elastomer block with an open cylindrical bore. SI units."""
from collections import Counter
from itertools import permutations
from math import cos, sin, pi
import numpy as np

INNER = 0.00475
OUTER = 0.020
BOTTOM = 0.025
TOP = 0.040


def block_mesh(resolution):
    """Split a periodic angular/radial/vertical grid into six conforming tets per cell."""
    segments, radial, vertical = {'coarse': (32, 4, 4), 'fine': (48, 6, 6)}[resolution]
    points = []
    for z in np.linspace(BOTTOM, TOP, vertical + 1):
        for fraction in np.linspace(0, 1, radial + 1):
            for angle in np.arange(segments) * (2 * pi / segments):
                outer_radius = OUTER / max(abs(cos(angle)), abs(sin(angle)))
                radius = INNER + fraction * (outer_radius - INNER)
                points.append((radius * cos(angle), radius * sin(angle), z))
    points = np.asarray(points)

    def index(r, a, z):
        return (z * (radial + 1) + r) * segments + a % segments

    tetrahedra = []
    for z in range(vertical):
        for r in range(radial):
            for a in range(segments):
                for order in permutations(range(3)):
                    offset = [0, 0, 0]
                    cell = [index(r, a, z)]
                    for axis in order:
                        offset[axis] += 1
                        cell.append(index(r + offset[0], a + offset[1], z + offset[2]))
                    tetrahedra.append(cell)
    tetrahedra = np.asarray(tetrahedra, dtype=np.int32)
    edges = points[tetrahedra[:, 1:]] - points[tetrahedra[:, :1]]
    volumes6 = np.linalg.det(edges)
    negative = volumes6 < 0
    tetrahedra[negative, 1:3] = tetrahedra[negative, 2:0:-1]
    if np.min(np.abs(volumes6)) < 1e-15:
        raise ValueError('Degenerate tetrahedron')
    faces = {}
    counts = Counter()
    for tet in tetrahedra:
        for face in ((tet[1], tet[2], tet[3]), (tet[0], tet[3], tet[2]),
                     (tet[0], tet[1], tet[3]), (tet[0], tet[2], tet[1])):
            key = tuple(sorted(face))
            counts[key] += 1
            faces[key] = face
    if max(counts.values()) != 2:
        raise ValueError('Nonmanifold tetrahedral grid')
    surface = np.asarray([faces[k] for k, count in counts.items() if count == 1], dtype=np.int32)
    # Every tet lies inside one angular wedge. Its projection onto the middle
    # radial direction is at least INNER*cos(pi/n), so it cannot bridge the bore.
    min_bore_radius = INNER * cos(pi / segments)
    return points, tetrahedra, surface, min_bore_radius


def peg_tip(t):
    if not np.isfinite(t) or not 0 <= t <= 4.0 + 1e-8:
        raise ValueError('Time outside [0,4]')
    fraction = 0.0
    if .5 < t <= 2.5:
        fraction = min((t - .5) / 1.5, 1)
    elif t > 2.5:
        fraction = max(1 - (t - 2.5) / 1.5, 0)
    return TOP + .002 - .005 * fraction
