import unittest
from overlay_vectors import project
class ProjectionTests(unittest.TestCase):
    def test_ros_camera_forward_and_axes(self):
        K=[[100,0,320],[0,100,240],[0,0,1]]
        self.assertEqual(project([0,0,1],[0,0,0],[1,0,0,0],K),[320,240])
        self.assertEqual(project([1,1,1],[0,0,0],[1,0,0,0],K),[420,340])
        self.assertIsNone(project([0,0,-1],[0,0,0],[1,0,0,0],K))
    def test_translated_camera(self):
        self.assertEqual(project([1,2,4],[1,2,3],[1,0,0,0],[[100,0,320],[0,100,240],[0,0,1]]),[320,240])
if __name__=='__main__':unittest.main()
