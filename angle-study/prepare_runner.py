"""Generate an isolated runner from the audited pilot; never edit the pilot."""
from pathlib import Path
import hashlib,json,shutil
D=Path(__file__).resolve().parent
origin=D.parent
(D/'src').mkdir(exist_ok=True)
s=(origin/'rigid-insertion/run_insertion.py').read_text()
def change(old,new):
    global s
    assert s.count(old)==1,(old,s.count(old))
    s=s.replace(old,new)
change('from task_math import tilt_quaternion,toward_identity',
       'from task_math import toward_identity\nfrom study_protocol import study_quaternion,targets,ramp_steps,ForceGuard')
change("parser.add_argument('--scenario-id')", "parser.add_argument('--scenario-id')\nparser.add_argument('--protocol',choices=('prealign','hold_tilt'),required=True)\nparser.add_argument('--guard-n',type=float,default=5.0)")
change('dataset_case=None', "if args.manifest or args.scenario_id or args.scenario!='aligned':\n    parser.error('Study runs are separate from the historical dataset and use the open hole.')\nif not isfinite(args.guard_n) or args.guard_n<=0:\n    parser.error('Invalid guard threshold.')\ndataset_case=None")
change('requested_initial_q=tilt_quaternion(', 'requested_initial_q=study_quaternion(')
change('    def advance_control(target,target_q):',
       '    physics_samples=[]\n\n    def advance_control(target,target_q):\n        physics_samples.clear()')
change('            control_peak=max(control_peak,force_norm)',
       "            physics_samples.append({'substep':substep,'normal_force_world_n_raw':force.tolist(),'normal_norm_n_raw':force_norm})\n            control_peak=max(control_peak,force_norm)")
change('    for i in range(1,41):',
       '    prep_ramp=ramp_steps(hypot(args.tilt_x_deg,args.tilt_y_deg),SPEC.control_hz)\n    for i in range(1,prep_ramp+11):')
change('1-min(i,30)/30','1-min(i,prep_ramp)/prep_ramp')
change('        advance_control(start,setup_q)', '        setup_peak,_,_=advance_control(start,setup_q)\n        if setup_peak>=args.guard_n:\n            raise RuntimeError("Unexpected contact during tilt preparation; inspect mounting/clearance.")')
change("planned=expert_targets(p[0].tolist(),hole_top,args.scenario,SPEC,q[0].tolist())",
       "planned=targets(p[0].tolist(),hole_top,SPEC,q[0].tolist(),args.protocol)")
change("'preparation_control_steps':40", "'preparation_control_steps':prep_ramp+10,'study_protocol':args.protocol,'guard_threshold_n_raw':args.guard_n,'guard_latency_s_max':1/SPEC.control_hz")
change("    with (args.output/'steps.jsonl').open('w') as log:",
       "    guard=ForceGuard(args.guard_n)\n    previous_peak=0.0\n    guard_first_step=None\n    with (args.output/'steps.jsonl').open('w') as log, (args.output/'physics_contact.jsonl').open('w') as physics_log:")
change("            target=reference['position']", "            reference=guard.choose(reference,previous_peak,p[0].tolist(),q[0].tolist())\n            if guard.hold is not None and guard_first_step is None: guard_first_step=step\n            target=reference['position']")
change('            p,q,p_world,q_world,_=tcp()\n            metrics=',
       "            previous_peak=control_peak\n            for sample in physics_samples:\n                sample.update({'control_step':step,'time_s':step/SPEC.control_hz+(sample['substep']+1)/SPEC.physics_hz,'phase':reference['phase']})\n                physics_log.write(json.dumps(sample,allow_nan=False)+'\\n')\n            physics_log.flush()\n            p,q,p_world,q_world,_=tcp()\n            metrics=")
change("'split':dataset_case['split'] if dataset_case else 'geometry_validation_only'", "'split':'angle_study_excluded_from_training'")
change("    passed=task_success if args.scenario=='aligned' else blocked", "    # A completed measurement is not necessarily a successful insertion.\n    passed=task_success and guard.hold is None if args.protocol=='prealign' else True")
change("'task_success':task_success,'expected_task_success':args.scenario=='aligned'", "'task_success':task_success,'expected_task_success':True if args.protocol=='prealign' else None,\n             'study_protocol':args.protocol,'measurement_completed':True,'guard_triggered':guard.hold is not None,\n             'guard_first_control_step':guard_first_step,'guard_threshold_n_raw':args.guard_n,\n             'physics_contact_samples':len(rows)*SUBSTEPS,'contact_recovery_demonstrated':False")
(D/'src/run_insertion.py').write_text(s)
hashes={}
for name in ['task_math.py','scene_geometry.py','dataset_manifest.py','pilot_manifest.json']:
    p=origin/'rigid-insertion'/name;shutil.copyfile(p,D/'src'/name)
    hashes[str(p.relative_to(origin))]=hashlib.sha256(p.read_bytes()).hexdigest()
p=origin/'ur5-pilot/episode.py';shutil.copyfile(p,D/'src/episode.py')
hashes['ur5-pilot/episode.py']=hashlib.sha256(p.read_bytes()).hexdigest()
hashes['rigid-insertion/run_insertion.py']=hashlib.sha256((origin/'rigid-insertion/run_insertion.py').read_bytes()).hexdigest()
(D/'baseline-source.json').write_text(json.dumps(hashes,indent=2)+'\n')
print('Generated isolated runner; original pilot files unchanged.')
