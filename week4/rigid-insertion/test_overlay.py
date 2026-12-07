import json,tempfile,unittest,hashlib
from pathlib import Path
from PIL import Image
from overlay_vectors import main

class OverlayTests(unittest.TestCase):
    def test_overlay_leaves_raw_frames_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'rgb').mkdir()
            for p in [root/'initial_rgb.png',root/'rgb/0000.png']:
                Image.new('RGB',(640,480),(60,70,80)).save(p)
            original=hashlib.sha256((root/'rgb/0000.png').read_bytes()).hexdigest()
            config={'camera_position_world_m':[0,0,0],'camera_orientation_ros_wxyz':[1,0,0,0],
                    'camera_intrinsics':[[300,0,320],[0,300,240],[0,0,1]]}
            info={'incoming_wrench_child_raw':[1,0,0,0,.05,0],'tool_quaternion_world_wxyz':[1,0,0,0],
                  'normal_force_world_n':[0,1,0],'tcp_position_world_m':[0,0,1],
                  'anchor_position_world_m':[0,0,1.1]}
            row={'step':0,'phase':'insert','rgb':'rgb/0000.png','evaluation':{'joint_wrench':info,'insertion':{'depth_m':.01}}}
            (root/'config.json').write_text(json.dumps(config))
            (root/'steps.jsonl').write_text(json.dumps(row)+'\n')
            main(root)
            self.assertEqual(original,hashlib.sha256((root/'rgb/0000.png').read_bytes()).hexdigest())
            with Image.open(root/'diagnostic-overlays/0000.png') as im:self.assertEqual(im.size,(640,560))
            self.assertEqual(len(json.loads((root/'diagnostic-overlays/raw_image_sha256.json').read_text())),2)
            self.assertTrue((root/'force-vectors.gif').exists())

if __name__=='__main__':unittest.main()
