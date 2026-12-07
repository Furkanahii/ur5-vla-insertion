"""Prescribed-displacement rigid peg / tetrahedral soft block feasibility experiment."""
import argparse
import json
import os
import threading
import traceback
from pathlib import Path
from isaaclab.app import AppLauncher

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--case',choices=['clear','rim'],required=True)
parser.add_argument('--hz',type=int,choices=[120,240],default=120)
parser.add_argument('--resolution',choices=['coarse','fine'],default='coarse')
parser.add_argument('--repeat',type=int,default=0)
AppLauncher.add_app_launcher_args(parser)
args=parser.parse_args()
if not args.enable_cameras: parser.error('Use --enable_cameras')
app=AppLauncher(args).app

import numpy as np
import torch
import math
from PIL import Image
from pxr import Gf, UsdGeom, UsdPhysics, PhysxSchema
from omni.physx.scripts import deformableUtils
import omni.usd
import isaaclab.sim as sim_utils
from isaaclab.assets import DeformableObject, DeformableObjectCfg, RigidObject, RigidObjectCfg
from isaaclab.sensors import Camera, CameraCfg
from geometry import block_mesh, peg_tip, INNER, OUTER, TOP, BOTTOM

def main():
    args.output.mkdir(parents=True,exist_ok=True)
    sim=sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=1/args.hz,device=args.device,gravity=(0.0,0.0,0.0)))
    sim_utils.DomeLightCfg(intensity=2500).func('/World/Light',sim_utils.DomeLightCfg(intensity=2500))
    stage=omni.usd.get_context().get_stage()
    UsdGeom.Xform.Define(stage,'/World/Soft')
    mesh=UsdGeom.Mesh.Define(stage,'/World/Soft/Ring')
    points,tetrahedra,faces,bore_bound=block_mesh(args.resolution)
    mesh.CreatePointsAttr([Gf.Vec3f(*p) for p in points])
    mesh.CreateFaceVertexCountsAttr([3]*len(faces))
    mesh.CreateFaceVertexIndicesAttr(faces.reshape(-1).tolist())
    mesh.CreateSubdivisionSchemeAttr('none')
    mesh.CreateDisplayColorAttr([Gf.Vec3f(.1,.55,.85)])
    vertices=[Gf.Vec3f(*p) for p in points]
    indices=tetrahedra.reshape(-1).tolist()
    if not deformableUtils.add_physx_deformable_body(
            stage,'/World/Soft/Ring',
            collision_rest_points=vertices,collision_indices=indices,
            simulation_rest_points=vertices,simulation_indices=indices,
            solver_position_iteration_count=128,vertex_velocity_damping=.05,
            self_collision=False):
        raise RuntimeError('Explicit tetrahedral mesh authoring failed')
    collision=PhysxSchema.PhysxCollisionAPI(mesh.GetPrim())
    collision.CreateContactOffsetAttr(.0005)
    collision.CreateRestOffsetAttr(0.0)
    material=sim_utils.DeformableBodyMaterialCfg(youngs_modulus=1e5,poissons_ratio=.4,density=1000.0,dynamic_friction=.25)
    material.func('/World/SoftMaterial',material)
    sim_utils.bind_physics_material('/World/Soft/Ring','/World/SoftMaterial')
    UsdPhysics.MassAPI.Apply(mesh.GetPrim()).CreateDensityAttr(1000.0)
    soft=DeformableObject(DeformableObjectCfg(prim_path='/World/Soft',spawn=None))
    x=0.0 if args.case=='clear' else .001
    peg_root=UsdGeom.Xform.Define(stage,'/World/Peg')
    UsdGeom.Xformable(peg_root).AddTranslateOp().Set(Gf.Vec3d(x,0,peg_tip(0)+.015))
    rigid=UsdPhysics.RigidBodyAPI.Apply(peg_root.GetPrim())
    rigid.CreateKinematicEnabledAttr(True)
    PhysxSchema.PhysxRigidBodyAPI.Apply(peg_root.GetPrim()).CreateDisableGravityAttr(True)
    UsdPhysics.MassAPI.Apply(peg_root.GetPrim()).CreateMassAttr(.03)
    sides=64
    peg_points=[(.004*math.cos(2*math.pi*i/sides),.004*math.sin(2*math.pi*i/sides),z)
                for z in (-.015,.015) for i in range(sides)]
    peg_faces=[tuple(reversed(range(sides))),tuple(range(sides,2*sides))]
    peg_faces += [(i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides)]
    peg_mesh=UsdGeom.Mesh.Define(stage,'/World/Peg/Collision')
    peg_mesh.CreatePointsAttr([Gf.Vec3f(*point) for point in peg_points])
    peg_mesh.CreateFaceVertexCountsAttr([len(face) for face in peg_faces])
    peg_mesh.CreateFaceVertexIndicesAttr([index for face in peg_faces for index in face])
    peg_mesh.CreateSubdivisionSchemeAttr('none')
    peg_mesh.CreateDisplayColorAttr([Gf.Vec3f(1,.65,.05)])
    UsdPhysics.CollisionAPI.Apply(peg_mesh.GetPrim())
    UsdPhysics.MeshCollisionAPI.Apply(peg_mesh.GetPrim()).CreateApproximationAttr('convexHull')
    hull=PhysxSchema.PhysxConvexHullCollisionAPI.Apply(peg_mesh.GetPrim())
    hull.CreateHullVertexLimitAttr(256)
    properties=PhysxSchema.PhysxCollisionAPI.Apply(peg_mesh.GetPrim())
    properties.CreateContactOffsetAttr(.0005)
    properties.CreateRestOffsetAttr(0.0)
    peg=RigidObject(RigidObjectCfg(prim_path='/World/Peg',spawn=None,
        init_state=RigidObjectCfg.InitialStateCfg(pos=(x,0,peg_tip(0)+.015))))
    cam=Camera(CameraCfg(prim_path='/World/Camera',width=640,height=480,data_types=['rgb'],
        spawn=sim_utils.PinholeCameraCfg(focal_length=24,clipping_range=(.001,1))))
    sim.reset()
    cam.set_world_poses_from_view(torch.tensor([[.065,.075,.09]],device=sim.device),
        torch.tensor([[0,0,.035]],device=sim.device))
    initial=soft.data.nodal_pos_w.clone()
    if not bool(torch.isfinite(initial).all()): raise RuntimeError('Invalid cooked simulation mesh')
    r=initial[0,:,:2].norm(dim=-1)
    anchors=(initial[0,:,:2].abs().max(dim=-1).values>=OUTER-.0001)&(initial[0,:,2]<=BOTTOM+.0001)
    inner=(r<=INNER+.0001)&(initial[0,:,2]>=TOP-.0001)
    if not bool(anchors.any()) or not bool(inner.any()):
        raise RuntimeError('Cooking did not produce identifiable anchor/hole-rim nodes')
    # Preliminary node check only: does not prove that no tetrahedron bridges the bore.
    bore_nodes=int((r<INNER-.001).sum())
    if bore_nodes:
        nodes = initial[0].cpu().numpy()
        suspect = nodes[(r < INNER-.001).cpu().numpy()]
        np.savez_compressed(args.output/'cooking_diagnostic.npz',
                            nodes=nodes, suspect=suspect)
        print('COOKING_DIAGNOSTIC', {
            'total_nodes': len(nodes),
            'bore_nodes': bore_nodes,
            'suspect_min_xyz': suspect.min(axis=0).tolist(),
            'suspect_max_xyz': suspect.max(axis=0).tolist(),
            'first_10': suspect[:10].tolist()
        }, flush=True)
        raise RuntimeError('Cooked nodes intrude into the bore; inspect tetrahedralization')
    if initial.shape[1] != len(points):
        raise RuntimeError('PhysX changed the explicit simulation topology')
    np.savez_compressed(args.output/'mesh.npz',rest_points=points,tetrahedra=tetrahedra,
                        surface_triangles=faces,bore_min_radius_m=bore_bound)
    stage.GetRootLayer().Export(str(args.output/'scene.usda'))
    ktarget=soft.data.nodal_kinematic_target.clone()
    ktarget[...,:3]=initial
    ktarget[...,3]=1.0
    ktarget[0,anchors,3]=0.0
    soft.write_nodal_kinematic_target_to_sim(ktarget)
    config={'case':args.case,'physics_hz':args.hz,'mesh_resolution':args.resolution,'repeat':args.repeat,
        'mesh_method':'explicit conforming tetrahedra; same simulation and collision topology',
        'contact_offset_m':.0005,'rest_offset_m':0.0,'solver_position_iterations':128,
        'tetrahedron_count':len(tetrahedra),'surface_triangle_count':len(faces),'bore_min_radius_m':bore_bound,
        'youngs_modulus_pa':1e5,'poissons_ratio':.4,'density_kg_m3':1000,'dynamic_friction':.25,
        'gravity_world_m_s2':[0,0,0],'peg_radius_m':.004,'peg_offset_x_m':x,
        'peg_collider':'explicit 64-sided convex mesh, hull vertex limit 256',
        'peg_chord_error_bound_m':.004*(1-math.cos(math.pi/64)),
        'hole_radius_m':INNER,'outer_radius_m':OUTER,'bottom_m':BOTTOM,'top_m':TOP,
        'anchor_node_count':int(anchors.sum()),'inner_rim_node_count':int(inner.sum()),
        'simulation_node_count':int(r.numel()),'force_readout':'not implemented; not zero force',
        'limitations':['prescribed kinematic motion','unvalidated material and contact',
          'finite-element and polygonal geometry approximation','contact force readout unavailable in this runner']}
    (args.output/'config.json').write_text(json.dumps(config,indent=2))
    snapshots=[initial[0].cpu().numpy()]
    collision_rest=soft.root_physx_view.get_nodal_positions()[0,:len(points)].cpu().numpy().copy()
    np.testing.assert_allclose(collision_rest,initial[0].cpu().numpy(),atol=1e-7,rtol=0)
    collision_indices=soft.root_physx_view.get_element_indices()[0].cpu().numpy()
    valid_collision=collision_indices[(np.sort(collision_indices,axis=1)[:,1:] != np.sort(collision_indices,axis=1)[:,:-1]).all(axis=1)]
    expected_tets=sorted(tuple(sorted(t)) for t in tetrahedra.tolist())
    actual_tets=sorted(tuple(sorted(t)) for t in valid_collision.tolist())
    if actual_tets != expected_tets:
        raise RuntimeError('Cooked collision tetrahedra differ from authored topology')
    collision_snapshots=[soft.root_physx_view.get_nodal_positions()[0,:len(points)].cpu().numpy().copy()]
    frames=[]; rows=[]
    with (args.output/'steps.jsonl').open('w') as stream:
        for step in range(4*args.hz):
            t=(step+1)/args.hz
            pose=peg.data.root_pose_w.clone()
            pose[:,0]=x; pose[:,1]=0; pose[:,2]=peg_tip(t)+.015
            peg.write_root_pose_to_sim(pose)
            soft.write_nodal_kinematic_target_to_sim(ktarget)
            sample=(step+1)%(args.hz//20)==0
            sim.step(render=sample)
            soft.update(1/args.hz); peg.update(1/args.hz); cam.update(1/args.hz)
            p=soft.data.nodal_pos_w.clone()
            v=soft.data.nodal_vel_w
            if not bool(torch.isfinite(p).all() and torch.isfinite(v).all()):
                raise RuntimeError('Nonfinite deformable state')
            displacement=(p-initial).norm(dim=-1)
            max_d=float(displacement.max()); max_v=float(v.norm(dim=-1).max())
            if max_d>.03 or max_v>2:
                raise RuntimeError('Numerical guard exceeded; not a validated stable run')
            if sample:
                row={'time_s':t,'peg_tip_z_m':peg_tip(t),'max_node_displacement_m':max_d,
                    'max_inner_rim_displacement_m':float(displacement[0,inner].max()),
                    'max_anchor_displacement_m':float(displacement[0,anchors].max()),
                    'max_node_speed_m_s':max_v,'force_n':None}
                rows.append(row); stream.write(json.dumps(row)+'\n'); stream.flush()
                snapshots.append(p[0].cpu().numpy())
                collision_snapshots.append(soft.root_physx_view.get_nodal_positions()[0,:len(points)].cpu().numpy().copy())
                rgb=cam.data.output['rgb'][0,...,:3].cpu().numpy()
                if rgb.shape!=(480,640,3) or rgb.max()==rgb.min(): raise RuntimeError('Invalid camera frame')
                frame=Image.fromarray(rgb); frame.save(args.output/f'{len(frames):04d}.png'); frames.append(frame)
    np.savez_compressed(args.output/'simulation_nodes.npz',positions=np.stack(snapshots),collision_positions=np.stack(collision_snapshots),inner_mask=inner.cpu().numpy(),anchor_mask=anchors.cpu().numpy())
    frames[0].save(args.output/'motion.gif',save_all=True,append_images=frames[1:],duration=50,loop=0)
    summary={'run_complete':True,'frame_count':len(frames),'numerical_guards_passed':True,
        'max_rim_displacement_m':max(row['max_inner_rim_displacement_m'] for row in rows),
        'max_anchor_displacement_m':max(row['max_anchor_displacement_m'] for row in rows),
        'feasibility_validated':False,'force_validated':False,'force_readout_n':None,
        'max_node_displacement_m':max(row['max_node_displacement_m'] for row in rows),
        'final_max_node_displacement_m':rows[-1]['max_node_displacement_m'],
        'max_node_speed_m_s':max(row['max_node_speed_m_s'] for row in rows),
        'next':'Independent paired control, penetration, repeatability, time-step and mesh comparison.'}
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2))
    print('SOFT_PROBE_COMPLETE '+json.dumps(summary),flush=True)

try:
    main()
except BaseException:
    traceback.print_exc()
    raise
finally:
    watchdog=threading.Timer(45,lambda:os._exit(124)); watchdog.daemon=True; watchdog.start()
    app.close(wait_for_replicator=False,skip_cleanup=True)
    watchdog.cancel()
