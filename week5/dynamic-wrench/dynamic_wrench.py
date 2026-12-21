"""Newton–Euler reconstruction of non-gravity external wrench on fixed peg."""
import numpy as np
from task_math import rotate

def outside_wrench(anchor, body_q, com, inertia_q, mass, inertia_diagonal,
                   incoming_child, old_velocity, velocity, tip, dt):
    anchor,com,tip=map(lambda x:np.asarray(x,dtype=float),(anchor,com,tip))
    j=np.array(rotate(body_q,incoming_child[:3]))
    m=np.array(rotate(body_q,incoming_child[3:]))
    old_velocity=np.asarray(old_velocity,dtype=float)
    velocity=np.asarray(velocity,dtype=float)
    a,alpha=np.split((velocity-old_velocity)/dt,2)
    omega=velocity[3:]
    rotation=np.column_stack([rotate(inertia_q,v) for v in np.eye(3)])
    inertia=rotation@np.diag(inertia_diagonal)@rotation.T
    force=mass*a-np.array([0.,0.,-mass*9.81])-j
    torque_com=inertia@alpha+np.cross(omega,inertia@omega)-m-np.cross(anchor-com,j)
    torque_tip=torque_com+np.cross(com-tip,force)
    inverse=[body_q[0], *[-v for v in body_q[1:]]]
    return {'external_force_world_n':force.tolist(),'external_torque_tip_world_nm':torque_tip.tolist(),
            'external_force_tool_n':rotate(inverse,force.tolist()),'external_torque_tip_tool_nm':rotate(inverse,torque_tip.tolist()),
            'linear_acceleration_com_world_m_s2':a.tolist(),'angular_acceleration_world_rad_s2':alpha.tolist()}
