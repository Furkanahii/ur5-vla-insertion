import unittest,copy,math
from replay_metrics import compare_rows

class ReplayMetricTests(unittest.TestCase):
    def data(self):
        return [{'step':i,'tcp_position_base_m':[.5,0.,.2-i*.0001],'tcp_orientation_base_wxyz':[1.,0.,0.,0.],
                 'action_delta_base':[0.,0.,-.0001,0.,0.,0.,0.]} for i in range(150)]
    def test_endpoint_and_whole_path_are_distinct(self):
        a=self.data();b=copy.deepcopy(a);b[50]['tcp_position_base_m'][0]+=.002
        r=compare_rows(a,b);self.assertTrue(r['endpoint_passed']);self.assertAlmostEqual(r['max_sampled_tcp_difference_m'],.002)
        b[-1]['tcp_position_base_m'][0]+=.0011
        self.assertFalse(compare_rows(a,b)['endpoint_passed'])
    def test_orientation_sign_equivalence_and_angle_rejection(self):
        a=self.data();b=copy.deepcopy(a)
        for row in b:row['tcp_orientation_base_wxyz']=[-1.,0.,0.,0.]
        self.assertTrue(compare_rows(a,b)['endpoint_passed'])
        angle=math.radians(.2)
        b[-1]['tcp_orientation_base_wxyz']=[math.cos(angle/2),math.sin(angle/2),0.,0.]
        self.assertFalse(compare_rows(a,b)['endpoint_passed'])
    def test_wrong_action_is_not_delta_replay(self):
        a=self.data();b=copy.deepcopy(a);b[10]['action_delta_base'][0]=.002
        with self.assertRaises(ValueError):compare_rows(a,b)

if __name__=='__main__':unittest.main()
