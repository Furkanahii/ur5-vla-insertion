"""Same-step force vectors, local pose and explicitly provisional contact moments."""
from math import sqrt
import numpy as np
from task_math import rotate

def enrich_sample(sample, position, orientation, hole_top, velocity):
    normal = np.array(sample['hole_normal_force_world_n'], dtype=float)
    friction = np.array(sample['hole_tangential_force_world_n'], dtype=float)
    detailed = np.array(sample['hole_detailed_normal_sum_world_n_diagnostic'], dtype=float)
    residual = float(np.linalg.norm(normal-detailed))
    nmag=float(np.linalg.norm(normal)); tmag=float(np.linalg.norm(friction))
    normal_points=np.asarray(sample['hole_normal_contact_points_world_m'],dtype=float).reshape(-1,3)
    normal_vectors=np.asarray(sample['hole_normal_contact_vectors_world_n'],dtype=float).reshape(-1,3)
    friction_points=np.asarray(sample['hole_friction_points_world_m'],dtype=float).reshape(-1,3)
    friction_vectors=np.asarray(sample['hole_friction_vectors_world_n'],dtype=float).reshape(-1,3)
    if len(normal_points)!=len(normal_vectors) or len(friction_points)!=len(friction_vectors):
        raise ValueError('Contact points and vectors differ in length')
    total=normal+friction
    inverse=[orientation[0], *[-v for v in orientation[1:]]]
    # Per-contact normal detail is inconsistent with the aggregate in the
    # existing UR5 recording. Preserve a diagnostic moment; do not certify it.
    tau=np.cross(normal_points-position, normal_vectors).sum(axis=0)+np.cross(friction_points-position, friction_vectors).sum(axis=0)
    normal_sum=float(np.linalg.norm(normal_vectors,axis=1).sum())
    fields={
        'tcp_position_world_m':position,
        'tcp_position_hole_m':[a-b for a,b in zip(position,hole_top)],
        'tcp_orientation_hole_wxyz':orientation,
        'tcp_linear_velocity_hole_m_s':None if velocity is None else velocity[:3],
        'tcp_angular_velocity_hole_rad_s':None if velocity is None else velocity[3:],
        'resultant_contact_force_world_n':total.tolist(),
        'normal_force_peg_n':rotate(inverse,normal.tolist()),
        'tangential_force_peg_n':rotate(inverse,friction.tolist()),
        'resultant_contact_force_peg_n':rotate(inverse,total.tolist()),
        'normal_magnitude_n':nmag,'tangential_magnitude_n':tmag,
        'resultant_magnitude_n':float(np.linalg.norm(total)),
        'net_force_ratio_diagnostic':tmag/nmag if nmag>=.05 else None,
        'normal_point_load_sum_n_diagnostic':normal_sum,
        'point_normal_aggregate_residual_n':residual,
        'point_normal_consistent':residual<=max(.05,.05*nmag),
        'point_contact_torque_peg_nm_diagnostic':rotate(inverse,tau.tolist()),
        'contact_torque_validated':False
    }
    return fields
