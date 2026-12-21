"""Static UR5 PegToolJoint wrench reference. Known applied loads, not insertion data."""
import argparse,json,os,threading,traceback,math
import numpy as np
from dynamic_wrench import outside_wrench
from episode import quat_multiply
from pathlib import Path
from isaaclab.app import AppLauncher
from wrench_protocol import VERSION,G,PHASE_S,SETTLE_S,LIMITS,phases,analyze,rotate
from task_math import TaskSpec,insertion_metrics
from dataset_manifest import CONTRACT

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--hz',type=int,choices=(120,240),default=120)
AppLauncher.add_app_launcher_args(parser)
args=parser.parse_args()
if not args.enable_cameras:parser.error('Use --enable_cameras')
app=AppLauncher(args).app

import torch
from PIL import Image
from pxr import UsdPhysics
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
from scene_geometry import build_geometry


SPEC=TaskSpec()
JOINT_START={'shoulder_pan_joint':0.,'shoulder_lift_joint':-1.25,'elbow_joint':1.55,'wrist_1_joint':-1.35,'wrist_2_joint':-1.57,'wrist_3_joint':0.}
@configclass
class ReferenceScene(InteractiveSceneCfg):
    ground=AssetBaseCfg(prim_path='/World/Ground',spawn=sim_utils.GroundPlaneCfg())
    light=AssetBaseCfg(prim_path='/World/Light',spawn=sim_utils.DomeLightCfg(intensity=3000.))
    robot=ArticulationCfg(prim_path='{ENV_REGEX_NS}/Robot',spawn=sim_utils.UsdFileCfg(
        usd_path=f'{ISAAC_NUCLEUS_DIR}/Robots/UniversalRobots/ur5/ur5.usd',
        articulation_props=sim_utils.ArticulationRootPropertiesCfg(fix_root_link=True,enabled_self_collisions=False,solver_position_iteration_count=16,solver_velocity_iteration_count=4),
        rigid_props=sim_utils.RigidBodyPropertiesCfg(disable_gravity=False)),
        init_state=ArticulationCfg.InitialStateCfg(joint_pos=JOINT_START),
        actuators={'arm':ImplicitActuatorCfg(joint_names_expr=list(JOINT_START),stiffness=800.,damping=60.)})
    camera=CameraCfg(prim_path='{ENV_REGEX_NS}/Camera',width=640,height=480,data_types=['rgb'],update_period=0,
        spawn=sim_utils.PinholeCameraCfg(focal_length=30.,clipping_range=(.03,10.)))
    contacts=ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/PegTool',update_period=0,history_length=1)

def dump(path,data):path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')

def main():
    (args.output/'rgb').mkdir(parents=True,exist_ok=False)
    dt=1./args.hz
    sim=sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=dt,device=args.device,gravity=(0.,0.,-G)))
    scene=InteractiveScene(ReferenceScene(num_envs=1,env_spacing=2.))
    stage=get_current_stage()
    geometry=build_geometry(stage,'aligned',SPEC,(0.,0.))
    joint=UsdPhysics.FixedJoint.Get(stage,'/World/envs/env_0/Robot/PegToolJoint')
    if not joint or tuple(joint.GetLocalPos1Attr().Get())!=(0.,0.,0.):raise RuntimeError('Expected PegTool child anchor at local origin')
    q1=joint.GetLocalRot1Attr().Get()
    if abs(float(q1.GetReal())-1.)>1e-8 or any(abs(float(x))>1e-8 for x in q1.GetImaginary()):raise RuntimeError('Nonidentity child joint orientation requires a documented transform')
    sim.reset()
    robot,camera,contacts=scene['robot'],scene['camera'],scene['contacts']
    ids,_=robot.find_bodies('PegTool')
    if len(ids)!=1 or not robot.is_fixed_base or set(robot.joint_names)!=set(JOINT_START):raise RuntimeError('Expected fixed UR5 with six actuated joints and a separate PegTool link')
    body_id=ids[0]
    if robot.body_names!=robot.root_physx_view.shared_metatype.link_names:raise RuntimeError('Body ordering differs from PhysX link ordering')
    if not hasattr(robot.root_physx_view,'get_link_incoming_joint_force'):raise RuntimeError('6D incoming joint force API unavailable')
    actual_mass=float(robot.root_physx_view.get_masses()[0,body_id])
    actual_com=robot.root_physx_view.get_coms()[0,body_id,:3].tolist()
    props=geometry['mass_properties']
    if abs(actual_mass-props['mass_kg'])>1e-6 or max(abs(a-b) for a,b in zip(actual_com,props['center_of_mass_tool_m']))>1e-6:
        raise RuntimeError(f'Physical tool mass/COM differs from authored values: {actual_mass}, {actual_com}')
    tip_offset=torch.tensor([[0.,0.,SPEC.tip_offset_m]],device=sim.device)
    robot.write_joint_state_to_sim(robot.data.default_joint_pos,robot.data.default_joint_vel)
    robot.set_joint_position_target(robot.data.default_joint_pos);scene.reset()
    camera.set_world_poses_from_view(torch.tensor([CONTRACT['camera_position_world_m']],device=sim.device),torch.tensor([CONTRACT['camera_look_at_world_m']],device=sim.device))
    clipped=0
    def compensation():
        nonlocal clipped
        raw=robot.root_physx_view.get_gravity_compensation_forces().clone()
        if raw.shape!=robot.data.joint_pos.shape or not bool(torch.isfinite(raw).all()):raise RuntimeError('Invalid gravity compensation')
        applied=raw.clamp(-robot.data.joint_effort_limits,robot.data.joint_effort_limits)
        clipped+=int(bool((raw!=applied).any()));robot.set_joint_effort_target(applied)
    def tcp():
        body=robot.data.body_pose_w[:,body_id];offset=quat_apply(body[:,3:],tip_offset)
        world=body[:,:3]+offset
        quat=torch.stack((-body[:,4],body[:,3],body[:,6],-body[:,5]),dim=-1)
        root=robot.data.root_pose_w
        p,q=subtract_frame_transforms(root[:,:3],root[:,3:],world,quat)
        return p,q,offset
    for _ in range(args.hz):
        compensation();scene.write_data_to_sim();sim.step();scene.update(dt)
    p,q,_=tcp();hold_p=p.clone();hold_q=q.clone()
    home=robot.data.body_pose_w[0,body_id]
    tip=home[:3]+quat_apply(home[None,3:],tip_offset)[0]
    metrics=insertion_metrics(tip.tolist(),home[3:].tolist(),geometry['hole_top_world_m'],SPEC)
    if abs(metrics['depth_m']+SPEC.approach_gap_m)>.002:raise RuntimeError('Reference must start above fixture without contact')
    controller=DifferentialIKController(DifferentialIKControllerCfg(command_type='pose',use_relative_mode=False,ik_method='dls'),num_envs=1,device=sim.device)
    controller.set_command(torch.cat((hold_p,hold_q),dim=-1))
    limits=robot.data.soft_joint_pos_limits
    nbody=robot.num_bodies
    articulation_indices=torch.arange(1,dtype=torch.long,device=sim.device)
    forces=torch.zeros((1,nbody,3),device=sim.device);torques=torch.zeros_like(forces)
    config={'protocol':VERSION,'physics_hz':args.hz,'camera_hz':20,'phase_s':PHASE_S,'settle_s':SETTLE_S,
        'phases':phases(),'limits':LIMITS,'tool_mass_kg':actual_mass,'tool_com_local_m':actual_com,
        'spec':SPEC.metadata(),'tool_body_index':body_id,'body_names':robot.body_names,'joint_names':robot.joint_names,
        'channel':'PhysX get_link_incoming_joint_force()[0, PegTool, :]',
        'reported_frame':'child-side incoming joint frame; identity localRot1, localPos1=0',
        'reported_origin':'PegToolJoint child anchor (tool mounting origin)',
        'sign':'joint reaction on child balances weight and known applied load; no fitted sign flip',
        'units':['N','N','N','Nm','Nm','Nm'],'geometry':geometry,
        'visualization':{'red':'known applied force at application point; 0.04 m/N','green':'measured parent-on-child force at anchor; 0.04 m/N',
            'blue':'measured moment vector at anchor; 0.8 m/Nm','clamp_length_m':.12},
        'eligible_for_training':False,'model_used':False,'external_contact_wrench_validated':False}
    dump(args.output/'config.json',config)
    print('WRENCH_REFERENCE_READY '+json.dumps(config),flush=True)
    frames=[];rows=[]
    start_time=0.0
    inertia=props['diagonal_inertia_kg_m2']
    with (args.output/'wrench_physics.jsonl').open('w') as stream:
        for phase_index,phase in enumerate(phases()):
            for step in range(int(PHASE_S*args.hz)):
                p,q,offset=tcp()
                t=(phase_index*int(PHASE_S*args.hz)+step)/args.hz
                target=hold_p.clone();target[:,0]+=.006*math.sin(2*math.pi*.7*t);target[:,2]+=.004*math.sin(2*math.pi*1.0*t)
                angle=math.radians(5)*math.sin(2*math.pi*.8*t)
                orient=quat_multiply([math.cos(angle/2),math.sin(angle/2),0.,0.],hold_q[0].tolist())
                controller.set_command(torch.cat((target,torch.tensor([orient],device=sim.device)),dim=-1))
                old_velocity=robot.data.body_com_vel_w[0,body_id].tolist()
                jac=robot.root_physx_view.get_jacobians()[:,body_id-1].clone()
                rx,ry,rz=offset[0];skew=torch.zeros((1,3,3),device=sim.device)
                skew[0,0,1],skew[0,0,2]=-rz,ry;skew[0,1,0],skew[0,1,2]=rz,-rx;skew[0,2,0],skew[0,2,1]=-ry,rx
                jac[:,:3]-=skew@jac[:,3:]
                rot=matrix_from_quat(quat_inv(robot.data.root_pose_w[:,3:]))
                jac=torch.cat((rot@jac[:,:3],rot@jac[:,3:]),dim=1)
                current=robot.data.joint_pos
                desired=controller.compute(p,q,jac,current)
                desired=current+(desired-current).clamp(-.02,.02)
                robot.set_joint_position_target(desired.clamp(limits[...,0],limits[...,1]))
                compensation();scene.write_data_to_sim()
                # Use the pinned PhysX tensor API; explicit world-space application point.
                positions=robot.data.body_pos_w.clone()
                positions[:,body_id]+=torch.tensor(phase['offset_world_m'],device=sim.device)
                forces.zero_();torques.zero_()
                forces[:,body_id]=torch.tensor(phase['force_world_n'],device=sim.device)
                torques[:,body_id]=torch.tensor(phase['torque_world_nm'],device=sim.device)
                applied_point=positions[0,body_id].tolist()
                robot.root_physx_view.apply_forces_and_torques_at_position(forces.view(-1,3),torques.view(-1,3),positions.view(-1,3),articulation_indices,True)
                sim.step(render=False);scene.update(dt)
                incoming=robot.root_physx_view.get_link_incoming_joint_force()
                if tuple(incoming.shape)!=(1,nbody,6) or not bool(torch.isfinite(incoming).all()):raise RuntimeError(f'Invalid incoming wrench tensor: {incoming.shape}')
                body=robot.data.body_pose_w[0,body_id]
                wrench=incoming[0,body_id].tolist()
                row={'phase':phase['name'],'phase_step':step+1,'phase_time_s':(step+1)*dt,
                    'physics_step':phase_index*int(PHASE_S*args.hz)+step+1,
                    'incoming_wrench_child_raw':wrench,'tool_quaternion_world_wxyz':body[3:].tolist(),
                    'anchor_position_world_m':body[:3].tolist(),'applied_position_world_m':applied_point,
                    'applied_force_world_n':phase['force_world_n'],'applied_torque_world_nm':phase['torque_world_nm'],
                    'tool_velocity_world_m_s':robot.data.body_lin_vel_w[0,body_id].tolist(),
                    'tool_angular_velocity_world_rad_s':robot.data.body_ang_vel_w[0,body_id].tolist(),
                    'normal_contact_world_n':contacts.data.net_forces_w[0,0].tolist()}
                tip_now=(body[:3]+quat_apply(body[None,3:],tip_offset)[0]).tolist()
                com_now=robot.data.body_com_pos_w[0,body_id].tolist()
                velocity=robot.data.body_com_vel_w[0,body_id].tolist()
                inertia_q=robot.data.body_com_quat_w[0,body_id].tolist()
                est=outside_wrench(body[:3].tolist(),body[3:].tolist(),com_now,inertia_q,actual_mass,inertia,wrench,old_velocity,velocity,tip_now,dt)
                expected=np.array(phase['torque_world_nm'])+np.cross(np.array(applied_point)-tip_now,phase['force_world_n'])
                row.update(est,expected_force_world_n=phase['force_world_n'],expected_torque_tip_world_nm=expected.tolist(),tip_world_m=tip_now,com_world_m=com_now,inertia_quaternion_world_wxyz=inertia_q,previous_com_velocity_world=old_velocity,current_com_velocity_world=velocity)
                stream.write(json.dumps(row,allow_nan=False)+'\n');rows.append(row)
                if (step+1)%(args.hz//20)==0:
                    sim.render();camera.update(0.,force_recompute=True)
                    frame=Image.fromarray(camera.data.output['rgb'][0,...,:3].cpu().numpy())
                    frame.save(args.output/'rgb'/f'{len(frames):04d}.png');frames.append(frame)
            stream.flush();frames[-1].save(args.output/(phase['name']+'.png'))
            print('WRENCH_PHASE_COMPLETE '+phase['name'],flush=True)
    frames[0].save(args.output/'wrench-reference.gif',save_all=True,append_images=frames[1:],duration=50,loop=0)
    result=[]
    for phase in phases():
        samples=[r for r in rows if r['phase']==phase['name'] and r['phase_time_s']>.3]
        force=np.array([r['external_force_world_n'] for r in samples])-np.array([r['expected_force_world_n'] for r in samples])
        torque=np.array([r['external_torque_tip_world_nm'] for r in samples])-np.array([r['expected_torque_tip_world_nm'] for r in samples])
        force_rms=float(np.sqrt(np.mean(np.sum(force**2,axis=1))))
        torque_rms=float(np.sqrt(np.mean(np.sum(torque**2,axis=1))))
        contact=max(np.linalg.norm(r['normal_contact_world_n']) for r in samples)
        result.append(dict(phase=phase['name'],force_rms_n=force_rms,torque_rms_nm=torque_rms,
            max_force_error_n=float(np.linalg.norm(force,axis=1).max()),max_torque_error_nm=float(np.linalg.norm(torque,axis=1).max()),
            contact_peak_n=float(contact),passed=bool(force_rms<=.1 and torque_rms<=.01 and contact<=.02)))
    summary={'protocol':'dynamic_known_load_reference','run_complete':True,'frame_count':len(frames),'phase_results':result,
        'dynamic_known_load_passed':all(r['passed'] for r in result) and clipped==0,
        'gravity_compensation_clipped_steps':clipped,'external_contact_wrench_validated':False,
        'scope':'Moving peg, known applied force and torque; contact validation remains separate.'}
    dump(args.output/'summary.json',summary)
    print('WRENCH_REFERENCE_COMPLETE '+json.dumps(summary),flush=True)
    if not summary['dynamic_known_load_passed']:raise RuntimeError('Known-load wrench reference failed; do not fit a sign/frame to the result')

try:main()
except BaseException:
    args.output.mkdir(parents=True,exist_ok=True)
    dump(args.output/'failure.json',{'traceback':traceback.format_exc()})
    traceback.print_exc();raise
finally:
    timer=threading.Timer(45,lambda:os._exit(124));timer.daemon=True;timer.start()
    app.close(wait_for_replicator=False,skip_cleanup=True);timer.cancel()
