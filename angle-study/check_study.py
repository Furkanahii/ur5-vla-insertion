"""Audit completed study files without trusting reported success alone."""
import hashlib,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'src'))
from task_math import insertion_metrics,TaskSpec

def check(path, *, require_images=True):
    p=Path(path)
    cfg=json.loads((p/'config.json').read_text())
    result=json.loads((p/'summary.json').read_text())
    episode=json.loads((p/'episode.json').read_text())
    for line in (p/'source.sha256').read_text().splitlines():
        digest,name=line.split(maxsplit=1)
        assert hashlib.sha256((p/'source'/name).read_bytes()).hexdigest()==digest,name
    rows=[json.loads(s) for s in (p/'steps.jsonl').read_text().splitlines()]
    physics=[json.loads(s) for s in (p/'physics_contact.jsonl').read_text().splitlines()]
    assert len(rows)==result['frame_count']==episode['transition_count']
    assert len(physics)==len(rows)*6==result['physics_contact_samples']
    assert not episode['eligible_for_insertion_training']
    assert cfg['model_used'] is False and result['contact_recovery_demonstrated'] is False
    streak=0
    first_contact=None
    missing_images=[]
    for i,row in enumerate(rows):
        assert row['step']==i and math.isclose(row['time_s'],(i+1)/20)
        if not (p/row['rgb']).is_file():
            missing_images.append(row['rgb'])
            if require_images:
                raise FileNotFoundError(p/row['rgb'])
        ev=row['evaluation']
        metric=insertion_metrics(ev['tool_tip_world_m'],ev['tool_orientation_world_wxyz'],ev['hole_top_world_m'],TaskSpec())
        for key in ('depth_m','axis_tilt_deg','occupied_radius_m'):
            assert math.isclose(metric[key],ev['insertion'][key],abs_tol=1e-9)
        streak=streak+1 if metric['instant_success'] else 0
        segment=physics[i*6:(i+1)*6]
        for j,s in enumerate(segment):
            assert s['control_step']==i and s['substep']==j
            assert math.isclose(s['time_s'],i/20+(j+1)/120)
            norm=math.sqrt(sum(v*v for v in s['normal_force_world_n_raw']))
            assert math.isclose(norm,s['normal_norm_n_raw'],rel_tol=1e-5,abs_tol=1e-6)
        peak=max(s['normal_norm_n_raw'] for s in segment)
        assert math.isclose(peak,ev['contact']['peak_normal_force_n_raw'])
        if peak>.5 and first_contact is None:
            first_contact={'step':i,'time_s':row['time_s'],'tilt_deg':metric['axis_tilt_deg'],'depth_mm':metric['depth_m']*1000}
    assert result['task_success']==(streak>=10)
    guard=result['guard_first_control_step']
    if guard is not None:
        assert guard>0
        assert rows[guard-1]['evaluation']['contact']['peak_normal_force_n_raw']>=cfg['guard_threshold_n_raw']
        held=rows[guard]['evaluation']['target_pose_base_m_wxyz']
        before=rows[guard-1]['tcp_position_base_m']+rows[guard-1]['tcp_orientation_base_wxyz']
        assert held==before
        assert all(row['phase']=='guard_hold' and row['evaluation']['target_pose_base_m_wxyz']==held for row in rows[guard:])
    audit={'run':p.name,'record_consistency_passed':True,'first_contact_over_0_5n':first_contact,
           'task_success':result['task_success'],'guard_triggered':result['guard_triggered'],
           'initial_tilt_deg':cfg['measured_initial_axis_tilt_deg'],
           'raw_images_required':require_images,'raw_image_count':len(rows)-len(missing_images),
           'missing_raw_image_count':len(missing_images),
           'raw_image_files_complete':not missing_images,
           'note':'Record consistency and explicitly reported image availability. Contact force calibration and real-robot validation remain separate.'}
    (p/'study_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    return audit
if __name__=='__main__':print(json.dumps(check(sys.argv[1]),indent=2))
