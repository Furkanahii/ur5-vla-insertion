import math
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'src'))
from study_protocol import study_quaternion,targets,ForceGuard,ramp_steps
from task_math import TaskSpec,tilt_quaternion,rotate

class ProtocolTests(unittest.TestCase):
    def test_original_limit_is_preserved(self):
        with self.assertRaises(ValueError): tilt_quaternion(5,0)
    def test_angles_and_both_axis_signs(self):
        for axis in (0,1):
            for a in (-20,-15,-10,-5,0,5,10,15,20):
                v=[0,0];v[axis]=a;q=study_quaternion(*v)
                self.assertAlmostEqual(sum(x*x for x in q),1)
                z=rotate(q,[0,0,1])
                self.assertAlmostEqual(math.degrees(math.acos(z[2])),abs(a),places=6)
                self.assertAlmostEqual(z[1] if axis==0 else z[0],(-1 if axis==0 else 1)*math.sin(math.radians(a)))
    def test_invalid_angles(self):
        for v in [(float('nan'),0),(float('inf'),0),(20,1),(21,0)]:
            with self.assertRaises(ValueError):study_quaternion(*v)
    def test_precontact_vs_held_orientation(self):
        spec=TaskSpec();q=study_quaternion(15,0)
        a=targets([0,0,.025],[0,0,0],spec,q,'prealign')
        b=targets([0,0,.025],[0,0,0],spec,q,'hold_tilt')
        self.assertEqual(len(a),len(b))
        self.assertEqual([r['position'] for r in a],[r['position'] for r in b])
        self.assertEqual(a[ramp_steps(15)-1]['orientation'],[1.,0.,0.,0.])
        self.assertTrue(all(r['orientation']==q for r in b))
        self.assertAlmostEqual(a[-1]['position'][2],-.020)
        self.assertTrue(all(r['position'][2]>=.025 for r in a if r['phase']=='align'))
    def test_bounded_angular_speed(self):
        for a in (0,2.69,5,10,15):self.assertLessEqual(a/ramp_steps(a)*20,2)
    def test_force_latches_measured_not_commanded_pose(self):
        g=ForceGuard();ref={'position':[0,0,-.02],'orientation':[1,0,0,0],'phase':'insert'}
        self.assertIs(g.choose(ref,4.99,[0,0,0],[1,0,0,0]),ref)
        held=g.choose(ref,5,[.001,0,.002],[1,0,0,0])
        self.assertEqual(held['position'],[.001,0,.002])
        self.assertIs(g.choose(ref,0,[9,9,9],[1,0,0,0]),held)
    def test_bad_guard_signal(self):
        for value in (-1,float('nan')):
            with self.assertRaises(ValueError):ForceGuard().choose({},value,[],[])

if __name__=='__main__':unittest.main()
