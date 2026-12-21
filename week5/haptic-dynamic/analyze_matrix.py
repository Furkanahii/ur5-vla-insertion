"""Compare frozen repeated haptic runs, retaining per-step records and diagnostic limits."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import math
from collections import defaultdict
import numpy as np
import statistics as st

def key(h):
    return (h['requested_linear_speed_mm_s'],h['requested_contact_offset_x_mm'],h['requested_contact_turn_deg_s'],h['repeat'])

def norm(v):return math.sqrt(sum(x*x for x in v))
def read(p):return json.loads(p.read_text())

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--study',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    cases=read(args.study/'matrix.json');output=args.output;output.mkdir(parents=True,exist_ok=False)
    runs={}
    for run in sorted((args.study/'runs').iterdir()):
        if not (run/'summary.json').is_file():continue
        cfg=read(run/'config.json')
        h=cfg['haptic_study']
        q=cfg['requested_initial_tcp_quaternion_wxyz']
        a=2*math.acos(min(1,abs(q[0])));n=norm(q[1:])
        x,y=[round(math.degrees(a)*v/n,6) if n else 0 for v in q[1:3]]
        identity=(x,y,*key(h))
        if identity in runs: raise ValueError(f'Duplicate {identity}')
        runs[identity]=run
    result=[];groups=defaultdict(list);keys=['case','run','repeat','time_s','time_since_first_contact_s','phase','pos_x_mm','pos_y_mm','pos_z_mm',
        'q_w','q_x','q_y','q_z','v_x_mm_s','v_y_mm_s','v_z_mm_s','omega_x_rad_s','omega_y_rad_s','omega_z_rad_s',
        'normal_x_n','normal_y_n','normal_z_n','tangent_x_n','tangent_y_n','tangent_z_n','resultant_x_n','resultant_y_n','resultant_z_n',
        'normal_norm_n','tangent_norm_n','resultant_norm_n','net_ratio_diagnostic','torque_x_nm_diagnostic','torque_y_nm_diagnostic','torque_z_nm_diagnostic','normal_residual_n','normal_point_consistent','normal_points','reconstructed_force_x_n','reconstructed_force_y_n','reconstructed_force_z_n','reconstructed_tip_torque_x_nm','reconstructed_tip_torque_y_nm','reconstructed_tip_torque_z_nm','reconstructed_force_residual_n','Fn_aggregate_n','Ftx_projected_n','Fty_projected_n','Ft_parallel_residual_n','mu_projected_diagnostic','normal_axis_x','normal_axis_y','normal_axis_z','tangent_x_axis_x','tangent_x_axis_y','tangent_x_axis_z','tangent_y_axis_x','tangent_y_axis_y','tangent_y_axis_z']
    with gzip.open(output/'timeseries.csv.gz','wt',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=keys);writer.writeheader()
        for case in cases:
            identity=(case['x'],case['y'],case['speed'],case['offset'],case['turn'],case['repeat'])
            run=runs[identity]; summary=read(run/'summary.json');cfg=read(run/'config.json')
            if not summary['measurement_completed']:raise ValueError(f'Incomplete run {run}')
            samples=[json.loads(line) for line in (run/'physics_contact.jsonl').open()]
            if len(samples)!=summary['physics_contact_samples']:raise ValueError(f'Missing samples {run}')
            contact=[s for s in samples if s['time_since_first_contact_s'] is not None and s['hole_normal_contact_count']>0]
            active=[s for s in contact if s['phase']=='insert']
            descent=[s for s in samples if s['phase']=='insert']
            first=contact[0] if contact else None
            peak=lambda field:max(s[field] for s in samples)
            peakrow=max(samples,key=lambda s:s['normal_magnitude_n'])
            row={**case,'run':run.name,'samples':len(samples),'contact_samples':len(contact),'active_contact_samples':len(active),
                 'task_success':summary['task_success'],'guard_triggered':summary['guard_triggered'],
                 'max_depth_mm':summary['max_insertion_depth_m']*1000,
                 'first_contact_time_s':first['time_s'] if first else None,
                 'first_contact_pose_hole_m_wxyz':first['tcp_position_hole_m']+first['tcp_orientation_hole_wxyz'] if first else None,
                 'initial_descent_pose_hole_m_wxyz':descent[0]['tcp_position_hole_m']+descent[0]['tcp_orientation_hole_wxyz'] if descent else None,
                 'peak_normal_n':peak('normal_magnitude_n'),'peak_tangent_n':peak('tangential_magnitude_n'),'peak_resultant_n':peak('resultant_magnitude_n'),
                 'at_normal_peak_vectors':{k:peakrow[k] for k in ('hole_normal_force_world_n','hole_tangential_force_world_n','resultant_contact_force_world_n')},
                 'peak_normal_residual_n':peak('point_normal_aggregate_residual_n'),
                 'point_normal_inconsistent_contact_samples':sum(not s['point_normal_consistent'] for s in contact),
                 'median_measured_descent_speed_mm_s':st.median(abs(s['tcp_linear_velocity_hole_m_s'][2])*1000 for s in descent),
                 'max_active_contact_angular_speed_rad_s':max((norm(s['tcp_angular_velocity_hole_rad_s']) for s in active),default=0),
                 'max_diagnostic_torque_nm':max(norm(s['point_contact_torque_peg_nm_diagnostic']) for s in samples),
                 'contact_torque_validated':False,'reconstructed_peak_tip_torque_nm':max(norm(s['external_torque_tip_tcp_nm']) for s in samples),
                 'force_reconstruction_rms_n':math.sqrt(st.mean(s['external_force_resultant_residual_n']**2 for s in samples)),
                 'force_reconstruction_max_residual_n':max(s['external_force_resultant_residual_n'] for s in samples)}
            result.append(row);groups[(case['name'],case['speed'],case['turn'])].append(row)
            for s in samples:
                values=[case['index'],run.name,case['repeat'],s['time_s'],s['time_since_first_contact_s'],s['phase'],
                        *[v*1000 for v in s['tcp_position_hole_m']],*s['tcp_orientation_hole_wxyz'],
                        *[v*1000 for v in s['tcp_linear_velocity_hole_m_s']],*s['tcp_angular_velocity_hole_rad_s'],
                        *s['hole_normal_force_world_n'],*s['hole_tangential_force_world_n'],*s['resultant_contact_force_world_n'],
                        s['normal_magnitude_n'],s['tangential_magnitude_n'],s['resultant_magnitude_n'],s['net_force_ratio_diagnostic'],
                        *s['point_contact_torque_peg_nm_diagnostic'],s['point_normal_aggregate_residual_n'],s['point_normal_consistent'],s['hole_normal_contact_count']]
                n=np.asarray(s['hole_normal_force_world_n'],dtype=float);f=np.asarray(s['hole_tangential_force_world_n'],dtype=float)
                fn=float(np.linalg.norm(n));proj=[None]*14
                if fn>=.05:
                    na=n/fn;seed=np.array([1.,0.,0.]) if abs(na[0])<.95 else np.array([0.,1.,0.])
                    tx=seed-na*np.dot(seed,na);tx/=np.linalg.norm(tx);ty=np.cross(na,tx)
                    ftx=float(np.dot(f,tx));fty=float(np.dot(f,ty));parallel=float(np.dot(f,na))
                    # Projected apparent ratio; normal directions differ across contacts.
                    proj=[fn,ftx,fty,parallel,math.hypot(ftx,fty)/fn,*na.tolist(),*tx.tolist(),*ty.tolist()]
                values += [*s['external_force_world_n'],*s['external_torque_tip_tcp_nm'],s['external_force_resultant_residual_n'],*proj]
                assert len(keys)==len(values)
                writer.writerow(dict(zip(keys,values)))
    grouped=[]
    for k,v in groups.items():
        if len(v)!=3:raise ValueError(f'Need three repetitions for {k}')
        metrics={}
        for name in ('peak_normal_n','peak_tangent_n','peak_resultant_n','max_depth_mm','median_measured_descent_speed_mm_s','max_active_contact_angular_speed_rad_s','reconstructed_peak_tip_torque_nm','force_reconstruction_max_residual_n'):
            values=[x[name] for x in v];metrics[name]={'mean':st.mean(values),'sample_sd':st.stdev(values),'min':min(values),'max':max(values)}
        grouped.append({'condition':k[0],'requested_speed_mm_s':k[1],'requested_turn_deg_s':k[2],'repeats':len(v),'task_successes':sum(r['task_success'] for r in v),
                        'guard_events':sum(r['guard_triggered'] for r in v),'metrics':metrics})
    report={'conditions':len(grouped),'runs':len(result),'all_runs_complete':True,'physics_samples':sum(x['samples'] for x in result),
            'contact_samples':sum(x['contact_samples'] for x in result),'point_normal_inconsistent_contact_samples':sum(x['point_normal_inconsistent_contact_samples'] for x in result),
            'torque_validated':False,'dynamic_wrench_known_load_validated':True,'independent_contact_torque_ground_truth':False,'max_force_reconstruction_residual_n':max(x['force_reconstruction_max_residual_n'] for x in result),'friction_ratio_is_diagnostic':True,'records':result,'groups':grouped}
    (output/'matrix_results.json').write_text(json.dumps(report,indent=2)+'\n')
    print('HAPTIC_MATRIX_ANALYZED',json.dumps({k:v for k,v in report.items() if k not in ('records','groups')}),flush=True)
if __name__=='__main__':main()
