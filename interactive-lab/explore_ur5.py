"""Interactive exploration copy; not an evaluation or training episode."""

import argparse
import hashlib
import json
import os
from math import hypot,isfinite
from pathlib import Path
import shutil
import threading
import traceback

from isaaclab.app import AppLauncher
from dataset_manifest import CONTRACT,get_case,load_manifest
from task_math import tilt_quaternion,toward_identity

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--scenario',choices=('aligned','rim','filled'),default='aligned')
parser.add_argument('--offset-x-mm',type=float,default=0.0)
parser.add_argument('--offset-y-mm',type=float,default=0.0)
parser.add_argument('--tilt-x-deg',type=float,default=0.0)
parser.add_argument('--tilt-y-deg',type=float,default=0.0)
parser.add_argument('--manifest',type=Path)
parser.add_argument('--scenario-id')
AppLauncher.add_app_launcher_args(parser)
args=parser.parse_args()
dataset_case=None
manifest_sha=None
if bool(args.manifest)!=bool(args.scenario_id):
    parser.error('Use --manifest and --scenario-id together.')
if args.manifest:
    manifest,manifest_sha=load_manifest(args.manifest)
    dataset_case=get_case(manifest,args.scenario_id)
    for key,value in dataset_case['parameters'].items(): setattr(args,key,value)
    args.scenario='aligned'
try:
    requested_initial_q=tilt_quaternion(args.tilt_x_deg,args.tilt_y_deg)
except ValueError as error:
    parser.error(str(error))
if not args.enable_cameras:
    parser.error('Use --enable_cameras.')
if not all(isfinite(v) for v in (args.offset_x_mm,args.offset_y_mm)) or hypot(args.offset_x_mm,args.offset_y_mm)>4:
    parser.error('Use a finite initial fixture offset within 4 mm radially.')
app=AppLauncher(args).app

import torch
from PIL import Image
from isaacsim.core.utils.stage import get_current_stage
import isaaclab.sim as sim_utils
from isaaclab.actuators import ImplicitActuatorCfg
from isaaclab.assets import ArticulationCfg,AssetBaseCfg
from isaaclab.controllers import DifferentialIKController,DifferentialIKControllerCfg
from isaaclab.scene import InteractiveScene,InteractiveSceneCfg
from isaaclab.sensors import CameraCfg,ContactSensorCfg
from isaaclab.utils import configclass
from isaaclab.utils.assets import ISAAC_NUCLEUS_DIR
from isaaclab.utils.math import matrix_from_quat,quat_apply,quat_inv,subtract_frame_transforms

from episode import ACTION_NAMES,SCHEMA_VERSION,observation,pose_delta,validate_transitions
from scene_geometry import DOWN_Q,build_geometry
from task_math import TaskSpec,expert_targets,insertion_metrics

SPEC=TaskSpec()
DT=1/SPEC.physics_hz
SUBSTEPS=SPEC.physics_hz//SPEC.control_hz
JOINT_START={'shoulder_pan_joint':0.0,'shoulder_lift_joint':-1.25,'elbow_joint':1.55,
             'wrist_1_joint':-1.35,'wrist_2_joint':-1.57,'wrist_3_joint':0.0}


@configclass
class InsertionScene(InteractiveSceneCfg):
    ground=AssetBaseCfg(prim_path='/World/Ground',spawn=sim_utils.GroundPlaneCfg())
    light=AssetBaseCfg(prim_path='/World/Light',spawn=sim_utils.DomeLightCfg(intensity=3000))
    robot=ArticulationCfg(
        prim_path='{ENV_REGEX_NS}/Robot',
        spawn=sim_utils.UsdFileCfg(
            usd_path=f'{ISAAC_NUCLEUS_DIR}/Robots/UniversalRobots/ur5/ur5.usd',
            articulation_props=sim_utils.ArticulationRootPropertiesCfg(fix_root_link=True,enabled_self_collisions=False,
                                                                      solver_position_iteration_count=16,solver_velocity_iteration_count=4),
            rigid_props=sim_utils.RigidBodyPropertiesCfg(disable_gravity=False),
        ),
        init_state=ArticulationCfg.InitialStateCfg(joint_pos=JOINT_START),
        actuators={'arm':ImplicitActuatorCfg(joint_names_expr=list(JOINT_START),stiffness=800.0,damping=60.0)},
    )
    camera=CameraCfg(prim_path='{ENV_REGEX_NS}/Camera',width=640,height=480,data_types=['rgb'],update_period=0,
                     spawn=sim_utils.PinholeCameraCfg(focal_length=30.0,clipping_range=(.03,10.0)))
    contacts=ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/PegTool',update_period=0,history_length=1)


def write_json(path,data):
    path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def main():
    (args.output/'rgb').mkdir(parents=True,exist_ok=False)
    sim=sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=DT,device=args.device))
    scene=InteractiveScene(InsertionScene(num_envs=1,env_spacing=2.0))
    geometry=build_geometry(get_current_stage(),args.scenario,SPEC,(args.offset_x_mm/1000,args.offset_y_mm/1000))
    sim.reset()
    robot,camera,contacts=scene['robot'],scene['camera'],scene['contacts']
    print('INSERTION_BODIES',robot.body_names,flush=True)
    print('INSERTION_JOINTS',robot.joint_names,flush=True)
    body_ids,_=robot.find_bodies('PegTool')
    if not robot.is_fixed_base or len(body_ids)!=1 or body_ids[0]==0 or set(robot.joint_names)!=set(JOINT_START):
        raise RuntimeError('Expected a fixed UR5 with a fixed-joint PegTool link and six actuated joints.')
    body_id=body_ids[0]
    tip_offset=torch.tensor([[0,0,SPEC.tip_offset_m]],device=sim.device)
    hole_top=geometry['hole_top_world_m']
    camera.set_world_poses_from_view(torch.tensor([CONTRACT['camera_position_world_m']],device=sim.device),
                                     torch.tensor([CONTRACT['camera_look_at_world_m']],device=sim.device))
    robot.write_joint_state_to_sim(robot.data.default_joint_pos,robot.data.default_joint_vel)
    robot.set_joint_position_target(robot.data.default_joint_pos)
    scene.reset()
    torque_peak=0.0
    torque_clipped=0

    def compensation():
        nonlocal torque_peak,torque_clipped
        raw=robot.root_physx_view.get_gravity_compensation_forces().clone()
        if raw.shape!=robot.data.joint_pos.shape or not bool(torch.isfinite(raw).all()):
            raise RuntimeError('Invalid gravity torque tensor for the augmented UR5.')
        applied=raw.clamp(-robot.data.joint_effort_limits,robot.data.joint_effort_limits)
        torque_peak=max(torque_peak,float(applied.abs().max()))
        torque_clipped+=int(bool((raw!=applied).any()))
        robot.set_joint_effort_target(applied)
        return applied

    def tcp():
        body=robot.data.body_pose_w[:,body_id]
        offset_world=quat_apply(body[:,3:],tip_offset)
        position_world=body[:,:3]+offset_world
        # q_body * RotX(pi); TCP +Z points back toward the wrist.
        tcp_quat_world=torch.stack((-body[:,4],body[:,3],body[:,6],-body[:,5]),dim=-1)
        root=robot.data.root_pose_w
        position_base,quat_base=subtract_frame_transforms(root[:,:3],root[:,3:],position_world,tcp_quat_world)
        return position_base,quat_base,position_world,body[:,3:],offset_world

    for _ in range(60):
        compensation()
        scene.write_data_to_sim()
        sim.step()
        scene.update(DT)
    p,q,p_world,q_world,_=tcp()
    start=p[0].tolist()
    start_metrics=insertion_metrics(p_world[0].tolist(),q_world[0].tolist(),hole_top,SPEC)
    if abs(start_metrics['depth_m']+SPEC.approach_gap_m)>.002 or start_metrics['axis_tilt_deg']>.2:
        raise RuntimeError(f'Tool mounting/TCP calibration differs from expected start: {start_metrics}')
    # World and base coincide in this scene; reject accidental changes rather than silently mixing frames.
    if float(robot.data.root_pose_w[0,:3].abs().max())>1e-6 or abs(float(robot.data.root_pose_w[0,3]))<.999999:
        raise RuntimeError('This first expert requires the documented identity base-to-world transform.')
    controller=DifferentialIKController(DifferentialIKControllerCfg(command_type='pose',use_relative_mode=False,ik_method='dls'),
                                         num_envs=1,device=sim.device)
    limits=robot.data.soft_joint_pos_limits

    def advance_control(target,target_q):
        controller.set_command(torch.tensor([target+target_q],device=sim.device))
        control_peak=0.0
        for substep in range(SUBSTEPS):
            p,q,_,_,offset_world=tcp()
            jacobian=robot.root_physx_view.get_jacobians()[:,body_id-1].clone()
            rx,ry,rz=offset_world[0]
            skew=torch.zeros((1,3,3),device=sim.device)
            skew[0,0,1],skew[0,0,2]=-rz,ry
            skew[0,1,0],skew[0,1,2]=rz,-rx
            skew[0,2,0],skew[0,2,1]=-ry,rx
            jacobian[:,:3]-=skew@jacobian[:,3:]
            rotation=matrix_from_quat(quat_inv(robot.data.root_pose_w[:,3:]))
            jacobian=torch.cat((rotation@jacobian[:,:3],rotation@jacobian[:,3:]),dim=1)
            current=robot.data.joint_pos
            desired=controller.compute(p,q,jacobian,current)
            desired=current+(desired-current).clamp(-.02,.02)
            robot.set_joint_position_target(desired.clamp(limits[...,0],limits[...,1]))
            applied_torque=compensation()
            scene.write_data_to_sim()
            sim.step(render=substep==SUBSTEPS-1)
            scene.update(DT)
            force=contacts.data.net_forces_w[0,0]
            force_norm=float(torch.linalg.vector_norm(force))
            if not torch.isfinite(force).all():
                raise RuntimeError('Non-finite contact signal.')
            control_peak=max(control_peak,force_norm)
        return control_peak,applied_torque,force

    # Physically rotate at fixed tip above the fixture before recording obs[0].
    # Setup samples are excluded from the episode, not synthetic augmentation.
    for i in range(1,41):
        # The calibrated home is nearly identity; use the requested rotation
        # along its shortest arc from identity, then hold for ten steps.
        setup_q=toward_identity(requested_initial_q,1-min(i,30)/30)
        advance_control(start,setup_q)
    p,q,p_world,q_world,_=tcp()
    initial_error=pose_delta(p[0].tolist(),q[0].tolist(),start,requested_initial_q)
    if sum(v*v for v in initial_error[:3])**.5>.0005 or sum(v*v for v in initial_error[3:6])**.5>.15*3.141592653589793/180:
        raise RuntimeError(f'Physical tilt preparation did not converge: {initial_error}')
    import time
    import omni.ui as ui
    from omni.kit.viewport.utility import get_active_viewport
    state={'op':None,'plan':None,'index':0,'frozen':False}
    home=start[:]
    hold=p[0].tolist()
    hold_q=q[0].tolist()
    def operation(name):
        state['op']=name
    def overview():
        sim.set_camera_view(eye=[1.5,1.4,1.25],target=[0,0,.45])
    def closeup():
        sim.set_camera_view(eye=CONTRACT['camera_position_world_m'],target=CONTRACT['camera_look_at_world_m'])
    overview()
    window=ui.Window('UR5 Exploration',width=360,height=430)
    with window.frame:
        with ui.VStack(spacing=8):
            ui.Label('Live Isaac Lab / UR5 - exploration only',word_wrap=True)
            ui.Label('Scripted expert; no learned VLA policy.',word_wrap=True)
            ui.Button('1. Overview',clicked_fn=overview)
            ui.Button('2. Close-up',clicked_fn=closeup)
            def sensor_view():
                get_active_viewport().camera_path='/World/envs/env_0/Camera'
            ui.Button('3. Sensor camera',clicked_fn=sensor_view)
            ui.Button('Run insertion expert',clicked_fn=lambda:operation('expert'))
            ui.Button('Reset arm',clicked_fn=lambda:operation('reset'))
            ui.Button('Freeze / resume physics',clicked_fn=lambda:operation('freeze'))
            ui.Button('Add orange obstacle',clicked_fn=lambda:operation('add'))
            ui.Button('Remove orange obstacle',clicked_fn=lambda:operation('remove'))
            ui.Button('Save scene copy',clicked_fn=lambda:operation('save'))
            label=ui.Label('Preparing...',word_wrap=True)
            ui.Label('Use Stage to select objects. Mouse navigation changes the view; sensor camera is separate.',word_wrap=True)
    deadline=time.monotonic()+45*60
    print('EXPLORER_READY',flush=True)
    while app.is_running() and time.monotonic()<deadline:
        tick=time.monotonic()
        op=state.pop('op',None)
        stage=get_current_stage()
        if op=='freeze':
            state['frozen']=not state['frozen']
        elif op=='reset':
            state['plan']=None
            robot.write_joint_state_to_sim(robot.data.default_joint_pos,robot.data.default_joint_vel)
            robot.set_joint_position_target(robot.data.default_joint_pos)
            controller.reset()
            scene.reset()
            hold=home[:]
            hold_q=[1,0,0,0]
            state['frozen']=False
        elif op=='expert':
            p,q,*_=tcp()
            state['plan']=expert_targets(p[0].tolist(),hole_top,args.scenario,SPEC,q[0].tolist())
            state['index']=0
            state['frozen']=False
        elif op=='add' and not stage.GetPrimAtPath('/World/ExploreObstacle').IsValid():
            cfg=sim_utils.CuboidCfg(size=(.03,.03,.03),collision_props=sim_utils.CollisionPropertiesCfg(),
                visual_material=sim_utils.PreviewSurfaceCfg(diffuse_color=(.95,.25,.05)))
            cfg.func('/World/ExploreObstacle',cfg,translation=(hole_top[0]+.08,hole_top[1],hole_top[2]+.015))
        elif op=='remove' and stage.GetPrimAtPath('/World/ExploreObstacle').IsValid():
            stage.RemovePrim('/World/ExploreObstacle')
        elif op=='save':
            stage.GetRootLayer().Export(str(args.output/'exploration_scene.usda'))
            print('EXPLORER_SAVED',flush=True)
        if not state['frozen']:
            if state['plan'] is not None:
                ref=state['plan'][state['index']]
                hold,hold_q=ref['position'],ref['orientation']
                state['index']+=1
                if state['index']>=len(state['plan']): state['plan']=None
            advance_control(hold,hold_q)
            p,q,p_world,q_world,_=tcp()
            measured=insertion_metrics(p_world[0].tolist(),q_world[0].tolist(),hole_top,SPEC)
            label.text=f"Depth: {measured['depth_m']*1000:.2f} mm | Tilt: {measured['axis_tilt_deg']:.2f} deg"
        else:
            sim.render()
            label.text='Physics frozen - inspection / editing mode'
        time.sleep(max(0,.05-(time.monotonic()-tick)))
    print('EXPLORER_CLOSED',flush=True)


try:
    main()
except BaseException:
    traceback.print_exc()
    raise
finally:
    def watchdog():
        print('INSERTION_CLOSE_TIMEOUT',flush=True)
        os._exit(124)
    timer=threading.Timer(45,watchdog)
    timer.daemon=True
    timer.start()
    app.close(wait_for_replicator=False,skip_cleanup=True)
    timer.cancel()
