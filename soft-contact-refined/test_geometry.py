import unittest
from collections import Counter
import numpy as np
from geometry import block_mesh, INNER
from analyze_run import surface_overlap,capped_penetration


class GeometryTests(unittest.TestCase):
    def test_positive_volume_and_watertight_connected_surface(self):
        for resolution in ('coarse', 'fine'):
            points, tets, faces, bore = block_mesh(resolution)
            volume6 = np.linalg.det(points[tets[:, 1:]] - points[tets[:, :1]])
            self.assertTrue(np.all(volume6 > 0))
            edges = Counter(tuple(sorted((int(a), int(b))))
                            for face in faces for a, b in zip(face, np.roll(face, -1)))
            self.assertEqual(set(edges.values()), {2})
            volume = volume6.sum() / 6
            self.assertLess(abs(volume - (.04 ** 2 - np.pi * INNER ** 2) * .015) / volume, .002)
            self.assertGreater(bore, .0047)

    def test_every_tetrahedron_stays_outside_open_bore(self):
        for resolution in ('coarse', 'fine'):
            points, tets, _, bound = block_mesh(resolution)
            xy = points[tets, :2]
            angles = np.unwrap(np.arctan2(xy[:, :, 1], xy[:, :, 0]), axis=1)
            middle = (angles.min(axis=1) + angles.max(axis=1)) / 2
            direction = np.column_stack((np.cos(middle), np.sin(middle)))
            projection = np.einsum('nvc,nc->nv', xy, direction)
            self.assertTrue(np.all(projection.min(axis=1) >= bound - 1e-12))

    def test_surface_intrusion_detects_wall_overlap_and_respects_tip(self):
        points = np.array([[.003, -.001, .02], [.003, .001, .02], [.003, .001, .04]])
        triangles = np.array([[0, 1, 2]])
        self.assertAlmostEqual(surface_overlap(points, triangles, .025, 0), .001)
        self.assertEqual(surface_overlap(points, triangles, .05, 0), 0)
        self.assertEqual(surface_overlap(points, triangles, .025, -.003), 0)

    def test_tip_grazing_is_bounded_by_axial_overlap(self):
        points=np.array([[.003,-.001,.025001],[.003,.001,.025001],[.0035,0,.025001]])
        faces=np.array([[0,1,2]])
        self.assertGreater(surface_overlap(points,faces,.025,0),.0009)
        self.assertLess(capped_penetration(points,faces,.025,0),.000004)


if __name__ == '__main__':
    unittest.main()
