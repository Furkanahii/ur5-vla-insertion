from pathlib import Path
import sys
import unittest
import numpy as np

root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'haptic-study/src'))
sys.path.insert(0,str(root/'dynamic-wrench'))
from dynamic_wrench import outside_wrench
from haptic_math import enrich_sample

class ContactArithmeticTests(unittest.TestCase):
    def test_same_time_vector_and_moment(self):
        sample={'hole_normal_force_world_n':[0.,0.,2.],
                'hole_tangential_force_world_n':[1.,0.,0.],
                'hole_detailed_normal_sum_world_n_diagnostic':[0.,0.,2.],
                'hole_normal_contact_points_world_m':[[1,0,0]],
                'hole_normal_contact_vectors_world_n':[[0,0,2]],
                'hole_friction_points_world_m':[[0,1,0]],
                'hole_friction_vectors_world_n':[[1,0,0]]}
        row=enrich_sample(sample,[0,0,0],[1,0,0,0],[0,0,0],[0]*6)
        np.testing.assert_allclose(row['resultant_contact_force_world_n'],[1,0,2])
        np.testing.assert_allclose(row['point_contact_torque_peg_nm_diagnostic'],[0,-2,-1])
        self.assertEqual(row['net_force_ratio_diagnostic'],.5)
        self.assertFalse(row['contact_torque_validated'])
    def test_newton_euler_lever_reference(self):
        # Weight plus a 1 N Y force at anchor; body is stationary.
        result=outside_wrench([0,0,0],[1,0,0,0],[0,0,.1],[1,0,0,0],1,[.1,.1,.1],
            [0,-1,9.81,0,0,0],[0]*6,[0]*6,[0,0,.2],.01)
        np.testing.assert_allclose(result['external_force_world_n'],[0,1,0],atol=1e-12)
        np.testing.assert_allclose(result['external_torque_tip_world_nm'],[.2,0,0],atol=1e-12)
    def test_inertia_compensation(self):
        # 1 kg body accelerates at 2 m/s² in X; joint supplies it and weight.
        result=outside_wrench([0,0,0],[1,0,0,0],[0,0,0],[1,0,0,0],1,[.1,.1,.1],
            [2,0,9.81,0,0,0],[0]*6,[.02,0,0,0,0,0],[0,0,.1],.01)
        np.testing.assert_allclose(result['external_force_world_n'],[0,0,0],atol=1e-12)
        np.testing.assert_allclose(result['external_torque_tip_world_nm'],[0,0,0],atol=1e-12)
if __name__=='__main__':unittest.main()
