import unittest
from pathlib import Path
import math
from dataset_manifest import load_manifest
from policy_client import bounded_action

class V2ContractTests(unittest.TestCase):
    def test_frozen_manifest(self):
        manifest,sha=load_manifest(Path(__file__).with_name('manifest_v2.json'))
        self.assertEqual(sha,'118049668b99c3240c74d4ac5b4bbce7eafb0d52e9f24382c4764918784bc619')
        self.assertEqual(manifest['sampling']['counts'],{'train':200,'validation':25,'test_seen':50,'test_unseen':48})
        self.assertEqual(len({c['id'] for c in manifest['cases']}),323)
    def test_bound_motion_and_fixed_tool(self):
        action=bounded_action([.01,.01,0,.1,0,0,1])
        self.assertAlmostEqual(math.hypot(*action[:3]),.005)
        self.assertAlmostEqual(math.hypot(*action[3:6]),.05)
        self.assertEqual(action[-1],0)
        self.assertEqual(bounded_action([0.]*7),[0.]*7)
        with self.assertRaises(ValueError):bounded_action([float('nan')]*7)
if __name__=='__main__':unittest.main()
