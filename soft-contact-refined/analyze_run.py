"""Independent topology, volume, clamp, and cylinder/surface overlap checks."""
import argparse
import json
from pathlib import Path
import numpy as np


def clip_z(polygon, height, keep_above):
    result = []
    previous = polygon[-1]
    previous_inside = previous[2] >= height if keep_above else previous[2] <= height
    for current in polygon:
        inside = current[2] >= height if keep_above else current[2] <= height
        if inside != previous_inside:
            fraction = (height - previous[2]) / (current[2] - previous[2])
            result.append(previous + fraction * (current - previous))
        if inside:
            result.append(current)
        previous, previous_inside = current, inside
    return result


def surface_overlap(points, triangles, tip_z, offset_x, radius=.004, height=.03):
    """Maximum radial intrusion of the clipped collision surface into a capped peg.

    Each triangle is clipped to the peg's axial interval. The nearest point
    of its convex XY projection to the peg axis gives lateral intrusion.
    This measures geometric overlap, not a validated force or contact wrench.
    """
    candidate = points[triangles]
    candidate = candidate[(candidate[:, :, 2].max(axis=1) >= tip_z) &
                          (candidate[:, :, 2].min(axis=1) <= tip_z + height)]
    low=candidate[:,:,:2].min(axis=1)-[offset_x,0]
    high=candidate[:,:,:2].max(axis=1)-[offset_x,0]
    closest=np.maximum(low,np.minimum(0,high))
    candidate=candidate[np.linalg.norm(closest,axis=1)<=radius]
    minimum = float('inf')
    for triangle in candidate:
        polygon = clip_z(list(triangle), tip_z, True)
        if len(polygon) < 3:
            continue
        polygon = clip_z(polygon, tip_z + height, False)
        if len(polygon) < 3:
            continue
        xy = np.array(polygon)[:, :2] - [offset_x, 0]
        following = np.roll(xy, -1, axis=0)
        edges = following - xy
        denominator = np.einsum('ij,ij->i', edges, edges)
        fractions = np.divide(-np.einsum('ij,ij->i', xy, edges), denominator,
                              out=np.zeros_like(denominator), where=denominator > 1e-24)
        nearest = xy + np.clip(fractions, 0, 1)[:, None] * edges
        distance = np.linalg.norm(nearest, axis=1).min()
        cross = edges[:, 0] * (-xy[:, 1]) - edges[:, 1] * (-xy[:, 0])
        area2 = abs(np.sum(xy[:, 0] * following[:, 1] - xy[:, 1] * following[:, 0]))
        if area2 > 1e-16 and (np.all(cross >= -1e-16) or np.all(cross <= 1e-16)):
            distance = 0.0
        minimum = min(minimum, float(distance))
    return max(0.0, radius - minimum)


def capped_penetration(points, triangles, tip_z, offset_x):
    """Deepest surface point inside the capped cylinder, within 4 micrometres.

    A point has signed interior distance >= d exactly when it lies inside
    the cylinder eroded by d in radius and at both end caps. Bisection of
    triangle/cylinder intersection therefore accounts for grazing tip contact.
    """
    if surface_overlap(points, triangles, tip_z, offset_x) <= 0:
        return 0.0
    lower,upper=0.0,.004
    for _ in range(10):
        distance=(lower+upper)/2
        overlap=surface_overlap(points,triangles,tip_z+distance,offset_x,
                                radius=.004-distance,height=.03-2*distance)
        if overlap>0:
            lower=distance
        else:
            upper=distance
    return lower


def analyze(folder):
    folder = Path(folder)
    config = json.loads((folder / 'config.json').read_text())
    summary = json.loads((folder / 'summary.json').read_text())
    rows = [json.loads(line) for line in (folder / 'steps.jsonl').read_text().splitlines()]
    mesh = np.load(folder / 'mesh.npz')
    states = np.load(folder / 'simulation_nodes.npz')
    positions = states['positions']
    collision = states['collision_positions']
    tets = mesh['tetrahedra']
    faces = mesh['surface_triangles']
    if len(rows) != 80 or positions.shape[0] != 81 or not np.isfinite(positions).all():
        raise ValueError('Incomplete or nonfinite record')
    if collision.shape[0] != positions.shape[0] or collision.shape[1] < positions.shape[1]:
        raise ValueError('Simulation/collision topology no longer matches')
    valid_nodes=positions.shape[1]
    np.testing.assert_allclose(collision[0,:valid_nodes],positions[0],atol=1e-7,rtol=0)
    collision=collision[:,:valid_nodes]
    minimum_volume = float('inf')
    maximum_overlap = 0.0
    maximum_capped = 0.0
    overlap_series = []
    for index, row in enumerate(rows, 1):
        points = positions[index]
        volume = np.linalg.det(points[tets[:, 1:]] - points[tets[:, :1]]) / 6
        minimum_volume = min(minimum_volume, float(volume.min()))
        overlap = surface_overlap(collision[index], faces, row['peg_tip_z_m'], config['peg_offset_x_m'])
        maximum_overlap = max(maximum_overlap, overlap)
        capped=capped_penetration(collision[index],faces,row['peg_tip_z_m'],config['peg_offset_x_m'])
        maximum_capped=max(maximum_capped,capped)
        overlap_series.append({'time_s': row['time_s'], 'radial_surface_intrusion_m': overlap,'capped_surface_penetration_m':capped})
    displacement = np.linalg.norm(positions - positions[:1], axis=-1)
    precontact = displacement[1:11].max()
    result = {
        'run': folder.name, 'case': config['case'], 'physics_hz': config['physics_hz'],
        'mesh_resolution': config['mesh_resolution'], 'repeat': config['repeat'],
        'frames': len(rows), 'simulation_nodes': positions.shape[1], 'tetrahedra': len(tets),
        'minimum_signed_tetrahedron_volume_m3': minimum_volume,
        'all_sampled_tetrahedra_noninverted': minimum_volume > 0,
        'maximum_collision_surface_intrusion_m': maximum_overlap,
        'maximum_capped_surface_penetration_m':maximum_capped,
        'penetration_bisection_resolution_m':.004/1024,
        'maximum_anchor_displacement_m': summary['max_anchor_displacement_m'],
        'peak_rim_displacement_m': summary['max_rim_displacement_m'],
        'peak_node_displacement_m': summary['max_node_displacement_m'],
        'final_node_displacement_m': summary['final_max_node_displacement_m'],
        'precontact_peak_node_displacement_m': float(precontact),
        'force_readout_n': None, 'force_validated': False,
        'record_integrity_passed': True,
        'penetration_method':'Collision surface vs eroded capped cylinder, bisection within 4 micrometres; radial intrusion reported separately',
        'sampling_hz': 20,
        'limitation': 'Inter-frame penetration is not bounded by 20 Hz geometry sampling; material uncalibrated.'
    }
    (folder / 'geometry_analysis.json').write_text(json.dumps(result, indent=2) + '\n')
    (folder / 'overlap.json').write_text(json.dumps(overlap_series) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.run), indent=2))
