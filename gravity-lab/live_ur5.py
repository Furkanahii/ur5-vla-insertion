"""Manual wrist experiment using the original pilot scene and control gains."""
import io
import json
import os
import time
from pathlib import Path

# The extracted pilot scene parses launcher flags and starts Kit on import.
from pilot_scene import (args, app, PilotScene, DT, WRIST, torch, sim_utils, Image,
                     InteractiveScene, DifferentialIKController, DifferentialIKControllerCfg,
                     matrix_from_quat, quat_inv, subtract_frame_transforms)
from motion import targets


def main():
    output = args.output
    inbox = output / 'requests'
    replies = output / 'replies'
    inbox.mkdir(exist_ok=True)
    replies.mkdir(exist_ok=True)
    sim = sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=DT, device=args.device))
    scene = InteractiveScene(PilotScene(num_envs=1, env_spacing=2.0))
    sim.reset()
    robot, camera = scene['robot'], scene['camera']
    ids, _ = robot.find_bodies(WRIST)
    assert robot.is_fixed_base and len(ids) == 1 and ids[0] > 0
    body = ids[0]
    camera.set_world_poses_from_view(
        torch.tensor([[1.25, 1.05, 0.95]], device=sim.device),
        torch.tensor([[0.0, 0.0, 0.38]], device=sim.device),
    )
    controller = DifferentialIKController(
        DifferentialIKControllerCfg(command_type='pose', use_relative_mode=False, ik_method='dls'),
        num_envs=1, device=sim.device,
    )
    limits = robot.data.soft_joint_pos_limits
    defaults = robot.data.default_joint_pos.clone()
    mode = 'on'
    ticks = 0
    history = []
    baseline = reference_z = None
    last_target = None
    motion_direction = None

    def pose():
        root = robot.data.root_pose_w
        wrist = robot.data.body_pose_w[:, body]
        return subtract_frame_transforms(root[:, :3], root[:, 3:], wrist[:, :3], wrist[:, 3:])

    def step(phase, render=False, target=None, orient=None):
        nonlocal ticks
        if target is None:
            desired = defaults
        else:
            controller.set_command(torch.cat((torch.tensor([target], device=sim.device), orient), dim=-1))
            p, q = pose()
            jacobian = robot.root_physx_view.get_jacobians()[:, body - 1]
            rotation = matrix_from_quat(quat_inv(robot.data.root_pose_w[:, 3:]))
            jacobian = torch.cat((rotation @ jacobian[:, :3], rotation @ jacobian[:, 3:]), dim=1)
            joints = robot.data.joint_pos
            desired = joints + (controller.compute(p, q, jacobian, joints) - joints).clamp(-0.04, 0.04)
        robot.set_joint_position_target(desired.clamp(limits[..., 0], limits[..., 1]))
        effort = (robot.root_physx_view.get_gravity_compensation_forces().clone()
                  if mode == 'comp' else torch.zeros_like(defaults))
        robot.set_joint_effort_target(effort.clamp(-robot.data.joint_effort_limits, robot.data.joint_effort_limits))
        scene.write_data_to_sim()
        sim.step(render=render)
        scene.update(DT)
        ticks += 1
        p = pose()[0][0].tolist()
        history.append({'t': ticks * DT, 'phase': phase, 'z': p[2] * 1000,
                        'target_z': target[2] * 1000 if target is not None else None})
        return p

    def reset(next_mode):
        nonlocal mode, ticks, baseline, reference_z, last_target, motion_direction
        mode = next_mode
        sim.get_physics_context().set_gravity(0.0 if mode == 'off' else -9.81)
        # Refresh PhysX gravity caches before establishing the reset state.
        # These settling steps are outside the measured/manual trajectory.
        robot.set_joint_position_target(defaults)
        robot.set_joint_effort_target(torch.zeros_like(defaults))
        for _ in range(2):
            scene.write_data_to_sim()
            sim.step(render=False)
            scene.update(DT)
        robot.write_joint_state_to_sim(defaults, robot.data.default_joint_vel)
        robot.set_joint_position_target(defaults)
        robot.set_joint_effort_target(torch.zeros_like(defaults))
        scene.reset()
        scene.write_data_to_sim()
        scene.update(DT)  # invalidate the articulation pose cache before reading the reset pose
        baseline = pose()[0][0].tolist()
        ticks = 0
        reference_z = None
        last_target = None
        motion_direction = None
        history.clear()
        history.append({'t': 0, 'phase': 'reset', 'z': baseline[2] * 1000, 'target_z': None})
        sim.render()

    def dispatch(command):
        nonlocal reference_z, last_target, motion_direction
        if command in ('on', 'off', 'comp'):
            reset(command)
        elif command == 'reset':
            reset(mode)
        elif command in ('warmup', 'joint_hold'):
            if motion_direction is not None:
                raise ValueError('Önce sahneyi sıfırla.')
            length = 12 if command == 'warmup' else 60
            for i in range(length):
                p = step(command, render=i == length - 1)
            reference_z = p[2] * 1000
        elif command in ('plus_x', 'minus_x', 'ik_hold'):
            p, q = pose()
            initial = p[0].tolist()
            reference_z = initial[2]*1000
            dx = -.03 if command == 'minus_x' else .03
            plan = targets(initial, dx, hold=command=='ik_hold')
            motion_direction = command
            for i, target in enumerate(plan):
                for j in range(3):
                    step(command, render=i == len(plan)-1 and j == 2, target=target, orient=q)
            last_target = plan[-1]
        elif command != 'status':
            raise ValueError('Bilinmeyen deney komutu.')

    def snapshot():
        p = pose()[0][0].tolist()
        rgb = camera.data.output['rgb'][0, ..., :3].cpu().numpy()
        if rgb.shape != (240, 320, 3) or rgb.min() == rgb.max():
            raise RuntimeError('Camera image has not initialized.')
        buffer = io.BytesIO()
        Image.fromarray(rgb).save(buffer, format='JPEG', quality=87)
        import base64
        return {'mode': mode, 'ticks': ticks, 'baseline_mm': [v*1000 for v in baseline],
                'xyz_mm': [v*1000 for v in p], 'z_before_command_mm': reference_z,
                'target_mm': [v*1000 for v in last_target] if last_target else None,
                'history': history[-1500:], 'image': base64.b64encode(buffer.getvalue()).decode()}

    def publish(path, result):
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, allow_nan=False))
        os.replace(temporary, path)

    reset('on')
    publish(output / 'status.json', snapshot())
    print('GRAVITY_LAB_READY', flush=True)
    while app.is_running():
        for request in sorted(inbox.glob('*.json')):
            response = replies / request.name
            try:
                command = json.loads(request.read_text())['command']
                dispatch(command)
                result = snapshot()
                publish(output / 'status.json', result)
                print(f'GRAVITY_LAB_COMMAND {command} z={result["xyz_mm"][2]:.4f}', flush=True)
            except Exception as error:
                result = {'error': str(error)}
            publish(response, result)
            request.unlink()
        time.sleep(.10)


if __name__ == '__main__':
    try:
        main()
    finally:
        app.close(wait_for_replicator=False, skip_cleanup=True)
