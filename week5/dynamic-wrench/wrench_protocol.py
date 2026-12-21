"""Static parent-on-child wrench references at PegToolJoint child anchor."""
import math
VERSION='week4-wrist-wrench-v1'
G=9.81
PHASE_S=2.
SETTLE_S=1.5
LIMITS={'force_rel':.05,'force_abs_n':.05,'torque_rel':.05,'torque_abs_nm':.005,
        'speed_m_s':.005,'angular_speed_rad_s':.05,'drift_m':.001,'normal_contact_peak_n':.02}

def phases():
    out=[{'name':'gravity_only','force_world_n':[0.,0.,0.],'torque_world_nm':[0.,0.,0.],'offset_world_m':[0.,0.,0.]}]
    for i,axis in enumerate('xyz'):
        f=[0.,0.,0.];f[i]=1.
        out.append({'name':'force_'+axis,'force_world_n':f,'torque_world_nm':[0.,0.,0.],'offset_world_m':[0.,0.,0.]})
    for i,axis in enumerate('xyz'):
        t=[0.,0.,0.];t[i]=.05
        out.append({'name':'torque_'+axis,'force_world_n':[0.,0.,0.],'torque_world_nm':t,'offset_world_m':[0.,0.,0.]})
    for axis,force in [('y',[0.,1.,0.]),('z',[0.,0.,1.])]:
        out.append({'name':'lever_'+axis,'force_world_n':force,'torque_world_nm':[0.,0.,0.],'offset_world_m':[.05,0.,0.]})
    out.append({'name':'gravity_return','force_world_n':[0.,0.,0.],'torque_world_nm':[0.,0.,0.],'offset_world_m':[0.,0.,0.]})
    return out

def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def norm(v):return math.sqrt(sum(x*x for x in v))
def rotate(q,v):
    if len(q)!=4 or not all(math.isfinite(x) for x in q) or abs(norm(q)-1)>1e-3:raise ValueError('Invalid wxyz quaternion')
    q=[x/norm(q) for x in q];w,x,y,z=q
    t=cross([x,y,z],v);t=[2*a for a in t];c=cross([x,y,z],t)
    return [v[i]+w*t[i]+c[i] for i in range(3)]
def inverse_rotate(q,v):return rotate([q[0],-q[1],-q[2],-q[3]],v)

def expected(row,mass,com_local):
    q=row['tool_quaternion_world_wxyz']
    r_com=rotate(q,com_local)
    weight=[0.,0.,-mass*G]
    f=row['applied_force_world_n'];torque=row['applied_torque_world_nm']
    arm=[a-b for a,b in zip(row['applied_position_world_m'],row['anchor_position_world_m'])]
    force=[-a-b for a,b in zip(weight,f)]
    t_weight=cross(r_com,weight);t_load=cross(arm,f)
    moment=[-a-b-c for a,b,c in zip(t_weight,t_load,torque)]
    return inverse_rotate(q,force)+inverse_rotate(q,moment)

def analyze(rows,config):
    hz=config['physics_hz'];count=int(PHASE_S*hz)
    if hz not in (120,240) or len(rows)!=len(phases())*count:raise ValueError('Unexpected sample count / timestep')
    results=[]
    for index,phase in enumerate(phases()):
        block=rows[index*count:(index+1)*count]
        for k,row in enumerate(block):
            if row['phase']!=phase['name'] or row['phase_step']!=k+1 or row['physics_step']!=index*count+k+1:
                raise ValueError('Invalid phase ordering')
            if abs(row['phase_time_s']-(k+1)/hz)>1e-8:raise ValueError('Invalid timestamp')
            for key,size in [('incoming_wrench_child_raw',6),('tool_quaternion_world_wxyz',4),('anchor_position_world_m',3),
                ('applied_position_world_m',3),('applied_force_world_n',3),('applied_torque_world_nm',3),
                ('tool_velocity_world_m_s',3),('tool_angular_velocity_world_rad_s',3),('normal_contact_world_n',3)]:
                if len(row[key])!=size or not all(math.isfinite(x) for x in row[key]):raise ValueError('Invalid state sample')
            if row['applied_force_world_n']!=phase['force_world_n']:raise ValueError('Applied force differs from protocol')
            if max(abs(a-b) for a,b in zip(row['applied_torque_world_nm'],phase['torque_world_nm']))>1e-8:raise ValueError('Applied moment differs from protocol')
        steady=block[int(SETTLE_S*hz):]
        ref=[expected(row,config['tool_mass_kg'],config['tool_com_local_m']) for row in steady]
        mean=[sum(r['incoming_wrench_child_raw'][k] for r in steady)/len(steady) for k in range(6)]
        target=[sum(r[k] for r in ref)/len(ref) for k in range(6)]
        ferr=norm([a-b for a,b in zip(mean[:3],target[:3])]);terr=norm([a-b for a,b in zip(mean[3:],target[3:])])
        ftol=max(LIMITS['force_abs_n'],LIMITS['force_rel']*norm(target[:3]))
        ttol=max(LIMITS['torque_abs_nm'],LIMITS['torque_rel']*norm(target[3:]))
        frms=math.sqrt(sum(sum((r['incoming_wrench_child_raw'][k]-e[k])**2 for k in range(3)) for r,e in zip(steady,ref))/len(steady))
        trms=math.sqrt(sum(sum((r['incoming_wrench_child_raw'][k]-e[k])**2 for k in range(3,6)) for r,e in zip(steady,ref))/len(steady))
        speed=max(norm(r['tool_velocity_world_m_s']) for r in steady)
        angular=max(norm(r['tool_angular_velocity_world_rad_s']) for r in steady)
        drift=max(norm([a-b for a,b in zip(r['anchor_position_world_m'],steady[0]['anchor_position_world_m'])]) for r in steady)
        contact=max(norm(r['normal_contact_world_n']) for r in block)
        checks={'force_mean':ferr<=ftol,'torque_mean':terr<=ttol,'force_rms':frms<=ftol,'torque_rms':trms<=ttol,
            'steady_speed':speed<=LIMITS['speed_m_s'],'steady_angular_speed':angular<=LIMITS['angular_speed_rad_s'],
            'steady_drift':drift<=LIMITS['drift_m'],'no_contact':contact<=LIMITS['normal_contact_peak_n']}
        results.append({'phase':phase['name'],'mean_wrench_child':mean,'expected_mean_wrench_child':target,
            'force_error_n':ferr,'torque_error_nm':terr,'force_limit_n':ftol,'torque_limit_nm':ttol,
            'force_residual_rms_n':frms,'torque_residual_rms_nm':trms,'max_speed_m_s':speed,
            'max_angular_speed_rad_s':angular,'drift_m':drift,'contact_peak_n':contact,'checks':checks,'passed':all(checks.values())})
    return results
