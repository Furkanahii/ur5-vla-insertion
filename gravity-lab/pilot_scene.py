"""Record a small UR5 wrist motion and synchronized RGB frames in Isaac Lab 2.3."""

import argparse
import json
import os
import threading
import traceback
from math import dist
from pathlib import Path

from isaaclab.app import AppLauncher

from diagnostics import tracking_metrics
from episode import SCHEMA_VERSION, apply_delta, export_run, observation, pose_delta
from motion import CONTROL_HZ, orientations, targets

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--dx-m', type=float, default=0.03)
parser.add_argument('--replay', type=Path, help='steps.jsonl from a previous run of this scene')
parser.add_argument('--replay-actions', action='store_true', help='Reconstruct targets from recorded deltas and current measured pose')
parser.add_argument('--ur5-usd', help='Optional local replacement for the NVIDIA UR5 USD')
parser.add_argument('--disable-gravity', action='store_true', help='Diagnostic only: disable gravity on robot links')
parser.add_argument('--gravity-compensation', action='store_true', help='Keep gravity on and add PhysX gravity feed-forward torques')
parser.add_argument('--motion', choices=('x', 'hold', 'joint-hold'), default='x')
parser.add_argument('--warmup-steps', type=int, default=12)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
if not args.enable_cameras:
    parser.error('Pass --enable_cameras to record the RGB stream.')
if not 0 <= args.warmup_steps <= 600:
    parser.error('--warmup-steps must be between 0 and 600 physics steps.')
if args.replay and args.motion != 'x':
    parser.error('Replay uses recorded Cartesian targets; do not combine it with --motion.')
if args.gravity_compensation and args.disable_gravity:
    parser.error('Gravity compensation requires robot gravity to remain enabled.')
if args.replay_actions and args.replay is None:
    parser.error('--replay-actions requires --replay.')
app = AppLauncher(args).app

import torch
from PIL import Image

import isaaclab.sim as sim_utils
from isaaclab.actuators import ImplicitActuatorCfg
from isaaclab.assets import ArticulationCfg, AssetBaseCfg
from isaaclab.controllers import DifferentialIKController, DifferentialIKControllerCfg
from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
from isaaclab.sensors import CameraCfg
from isaaclab.utils import configclass
from isaaclab.utils.assets import ISAAC_NUCLEUS_DIR
from isaaclab.utils.math import matrix_from_quat, quat_inv, subtract_frame_transforms

PHYSICS_STEPS = 3
DT = 1.0 / (CONTROL_HZ * PHYSICS_STEPS)
WRIST = 'wrist_3_link'
JOINT_START = {
    'shoulder_pan_joint': 0.0,
    'shoulder_lift_joint': -1.25,
    'elbow_joint': 1.55,
    'wrist_1_joint': -1.35,
    'wrist_2_joint': -1.57,
    'wrist_3_joint': 0.0,
}


@configclass
class PilotScene(InteractiveSceneCfg):
    ground = AssetBaseCfg(prim_path='/World/Ground', spawn=sim_utils.GroundPlaneCfg())
    light = AssetBaseCfg(prim_path='/World/Light', spawn=sim_utils.DomeLightCfg(intensity=2500.0))
    robot = ArticulationCfg(
        prim_path='{ENV_REGEX_NS}/Robot',
        spawn=sim_utils.UsdFileCfg(
            usd_path=args.ur5_usd or f'{ISAAC_NUCLEUS_DIR}/Robots/UniversalRobots/ur5/ur5.usd',
            articulation_props=sim_utils.ArticulationRootPropertiesCfg(fix_root_link=True),
            rigid_props=sim_utils.RigidBodyPropertiesCfg(disable_gravity=args.disable_gravity),
        ),
        init_state=ArticulationCfg.InitialStateCfg(joint_pos=JOINT_START),
        actuators={
            'arm': ImplicitActuatorCfg(
                joint_names_expr=list(JOINT_START), stiffness=800.0, damping=60.0,
            ),
        },
    )
    camera = CameraCfg(
        prim_path='{ENV_REGEX_NS}/Camera',
        width=320,
        height=240,
        data_types=['rgb'],
        update_period=0,
        spawn=sim_utils.PinholeCameraCfg(focal_length=20.0, clipping_range=(0.05, 10.0)),
    )
