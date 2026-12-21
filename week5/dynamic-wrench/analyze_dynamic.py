"""Recover dynamic reference acceptance from the complete raw record."""
import argparse,json
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
rows=[json.loads(l) for l in (a.run/'wrench_physics.jsonl').open()]
config=json.loads((a.run/'config.json').read_text())
hz=config['physics_hz'];assert len(rows)==10*int(2*hz)
results=[]
for phase in config['phases']:
    s=[r for r in rows if r['phase']==phase['name'] and r['phase_time_s']>.3]
    assert len(s)>0
    f=np.array([r['external_force_world_n'] for r in s])-np.array([r['expected_force_world_n'] for r in s])
    t=np.array([r['external_torque_tip_world_nm'] for r in s])-np.array([r['expected_torque_tip_world_nm'] for r in s])
    ferr=float(np.sqrt(np.mean(np.sum(f*f,axis=1))));terr=float(np.sqrt(np.mean(np.sum(t*t,axis=1))))
    c=float(max(np.linalg.norm(r['normal_contact_world_n']) for r in s))
    results.append({'phase':phase['name'],'force_rms_n':ferr,'torque_rms_nm':terr,'contact_peak_n':c,
                    'samples':len(s),'passed':bool(ferr<=.1 and terr<=.01 and c<=.02)})
result={'source_run':a.run.name,'source_samples':len(rows),'hz':hz,'results':results,'dynamic_known_load_passed':all(r['passed'] for r in results),
        'run_status':'raw completed; original result serialization failed','gravity_compensation_clipped_steps':None,'external_contact_wrench_validated':False}
a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
