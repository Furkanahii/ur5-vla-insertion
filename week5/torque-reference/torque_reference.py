"""Flat-plate known-moment reference for contact-point torque reconstruction."""
import argparse
import json
import math
import os
from pathlib import Path
import threading
from isaaclab.app import AppLauncher

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
parser.add_argument("--hz", type=int, choices=(120, 240), required=True)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
app = AppLauncher(args).app

import torch
import isaaclab.sim as sim_utils
from isaaclab.assets import RigidObject, RigidObjectCfg
from isaaclab.sensors import ContactSensor, ContactSensorCfg

G = 9.81
MU_STATIC, MU_DYNAMIC = 0.5, 0.25
TORQUES={"roll":(.12,0.,0.),"pitch":(0.,-.12,0.),"yaw":(0.,0.,.08),"rest":(0.,0.,0.)}
CASES = [
    ("rest", 1.0, (0., 0., 0.), (0., 0., 0.)),
    ("roll", 1.0, (0., 0., 0.), (0., 0., 0.)),
    ("pitch", 1.0, (0., 0., 0.), (0., 0., 0.)),
    ("yaw", 1.0, (0., 0., 0.), (0., 0., 0.)),
]

def mean(rows, key):
    return torch.tensor([r[key] for r in rows], dtype=torch.float64).mean(dim=0)

def compare(actual, expected):
    expected = torch.tensor(expected, dtype=torch.float64)
    size = float(expected.norm())
    error = float((actual-expected).norm())
    limit = max(.05, .05*size)
    cosine = float(torch.dot(actual, expected) / (actual.norm()*size)) if size and actual.norm() else None
    angle = math.degrees(math.acos(max(-1., min(1., cosine)))) if cosine is not None else None
    passed = error <= limit and (size == 0 or (angle is not None and angle <= 3.))
    return dict(mean_n=actual.tolist(), expected_n=expected.tolist(), error_n=error,
                limit_n=limit, direction_error_deg=angle, passed=passed)

def sample(view, dt, origin):
    normal, points, directions, _, counts, starts = view.get_contact_data(dt=dt)
    friction, friction_points, friction_counts, friction_starts = view.get_friction_data(dt=dt)
    if counts.numel() != 1 or friction_counts.numel() != 1:
        raise RuntimeError("Expected one filtered body pair")
    begin, size = int(starts.item()), int(counts.item())
    f_begin, f_size = int(friction_starts.item()), int(friction_counts.item())
    if begin+size > len(normal) or f_begin+f_size > len(friction):
        raise RuntimeError("Contact buffer overflow")
    sl = slice(begin, begin+size)
    nv=normal[sl].reshape(-1, 1)*directions[sl]
    fs=slice(f_begin,f_begin+f_size)
    tau=torch.cross(points[sl]-origin,nv,dim=-1).sum(dim=0)+torch.cross(friction_points[fs]-origin,friction[fs],dim=-1).sum(dim=0)
    return (nv.sum(dim=0).tolist(), friction[fs].sum(dim=0).tolist(), size, f_size,tau.tolist())

def main():
    args.output.mkdir(parents=True, exist_ok=True)
    dt = 1./args.hz
    sim = sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=dt, device=args.device, gravity=(0., 0., -G)))
    entries = []
    for i, (name, mass, push, velocity) in enumerate(CASES):
        base = f"/World/Case{i}"
        x, y = 5.*(i%3), 5.*(i//3)
        material = sim_utils.RigidBodyMaterialCfg(static_friction=MU_STATIC, dynamic_friction=MU_DYNAMIC, restitution=0.)
        collision = sim_utils.CollisionPropertiesCfg(rest_offset=0., contact_offset=.0005)
        plate = sim_utils.CuboidCfg(size=(3., 3., .1), collision_props=collision, physics_material=material)
        plate.func(f"{base}/Plate", plate, translation=(x, y, -.05))
        spawn = sim_utils.CuboidCfg(size=(.2, .2, .05), activate_contact_sensors=True,
            rigid_props=sim_utils.RigidBodyPropertiesCfg(disable_gravity=name=="no_contact",
                linear_damping=0., angular_damping=0., solver_position_iteration_count=16,
                solver_velocity_iteration_count=4),
            collision_props=collision, mass_props=sim_utils.MassPropertiesCfg(mass=mass), physics_material=material)
        body = RigidObject(RigidObjectCfg(prim_path=f"{base}/Body", spawn=spawn,
            init_state=RigidObjectCfg.InitialStateCfg(pos=(x, y, .15 if name=="no_contact" else .0255))))
        sensor = ContactSensor(ContactSensorCfg(prim_path=f"{base}/Body", update_period=0.,
            filter_prim_paths_expr=[f"{base}/Plate/geometry/mesh"], max_contact_data_count_per_prim=128))
        entries.append((name, mass, push, velocity, body, sensor, []))
    sim.reset()
    for _ in range(args.hz//2):
        sim.step(render=False)
    for name, mass, push, velocity, body, sensor, rows in entries:
        body.set_external_force_and_torque(torch.tensor([[push]], device=sim.device),
            torch.tensor([[TORQUES[name]]],device=sim.device), is_global=True)
        if any(velocity):
            body.write_root_velocity_to_sim(torch.tensor([(*velocity, 0., 0., 0.)], device=sim.device))
    with (args.output/"physics.jsonl").open("w") as stream:
        for step in range(args.hz//2):
            for _, _, _, _, body, _, _ in entries:
                body.write_data_to_sim()
            sim.step(render=False)
            for name, mass, push, velocity, body, sensor, rows in entries:
                body.update(dt)
                sensor.update(dt)
                detail_normal, friction, count, anchors, torque = sample(sensor.contact_physx_view, dt, body.data.root_pos_w[0])
                normal = sensor.contact_physx_view.get_contact_force_matrix(dt=dt)[0, 0].tolist()
                net_normal = sensor.data.net_forces_w[0, 0].tolist()
                row = dict(case=name, t_s=(step+1)*dt, normal_n=normal, tangential_n=friction,
                    detailed_normal_n=detail_normal, net_normal_n=net_normal, contact_count=count, anchor_count=anchors, velocity_m_s=body.data.root_lin_vel_w[0].tolist(),angular_velocity_rad_s=body.data.root_ang_vel_w[0].tolist(),contact_torque_nm=torque,applied_torque_nm=TORQUES[name])
                rows.append(row)
                stream.write(json.dumps(row, allow_nan=False)+"\n")
    results=[]
    for name,mass,push,velocity,_,_,rows in entries:
        window=[r for r in rows if .12<=r["t_s"]<=.4]
        actual=mean(window,"contact_torque_nm")
        expected=-torch.tensor(TORQUES[name],dtype=torch.float64)
        error=float((actual-expected).norm())
        # Predeclared pilot tolerance (0.01 Nm or 10%).
        limit=max(.01,.1*float(expected.norm()))
        angular_max=max(math.sqrt(sum(x*x for x in r["angular_velocity_rad_s"])) for r in window)
        normal=compare(mean(window,"normal_n"),[0.,0.,mass*G])
        detail=compare(mean(window,"detailed_normal_n"),[0.,0.,mass*G])
        results.append(dict(case=name,contact_torque_nm=actual.tolist(),expected_torque_nm=expected.tolist(),
            error_nm=error,limit_nm=limit,max_angular_velocity_rad_s=angular_max,
            normal=normal,detailed_normal=detail,passed=error<=limit and angular_max<.05 and normal["passed"] and detail["passed"]))
    summary=dict(hz=args.hz,reference="static applied moment at cube COM",results=results,passed=all(r["passed"] for r in results))
    (args.output/"summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    print("TORQUE_REFERENCE", json.dumps(summary, allow_nan=False), flush=True)
    if not summary["passed"]:
        raise RuntimeError("Contact point torque reference acceptance failed")

try:
    main()
finally:
    watchdog = threading.Timer(45, lambda: os._exit(124))
    watchdog.daemon = True
    watchdog.start()
    app.close(wait_for_replicator=False, skip_cleanup=True)
    watchdog.cancel()
