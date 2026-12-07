import json,math,sys
from pathlib import Path
from PIL import Image
from check_insertion import check as check_original
from replay_metrics import compare_rows

def load(path):return json.loads(Path(path).read_text())
def check(root):
    root=Path(root)
    if (root/'failure.json').exists():raise ValueError('Simulator failure: inspect failure.json and Slurm log')
    check_original(root)
    config=load(root/'config.json');metadata=load(root/'episode.json')
    if config.get('instrumentation')!='week4-rigid-force-v1' or config.get('training_rgb_has_force_arrows') or metadata.get('training_rgb_has_force_arrows'):
        raise ValueError('Unexpected instrumentation or training image contamination')
    rows=[json.loads(line) for line in (root/'steps.jsonl').read_text().splitlines()]
    physics=[json.loads(line) for line in (root/'contact_physics.jsonl').read_text().splitlines()]
    if len(physics)!=1140:raise ValueError('Expected 40 setup + 150 recording control steps, each with 6 physics steps')
    for index,row in enumerate(physics):
        control=index//6-40;substep=index%6
        if row['physics_step']!=index+1 or row['control_step']!=control or row['substep']!=substep:raise ValueError('Invalid physics sequence')
        if abs(row['time_after_warmup_s']-(index+1)/120)>1e-8:raise ValueError('Invalid physics timestamp')
        for name,size in [('normal_force_world_n',3),('incoming_wrench_child_raw',6),('anchor_position_world_m',3),('tool_quaternion_world_wxyz',4),('tcp_position_world_m',3)]:
            if len(row[name])!=size or not all(math.isfinite(x) for x in row[name]):raise ValueError('Missing/nonfinite sensor channel')
    for step,row in enumerate(rows):
        block=physics[(40+step)*6:(41+step)*6]
        if row['evaluation']['joint_wrench']!=block[-1]:raise ValueError('Control/physics wrench pairing mismatch')
        if math.dist(block[-1]['tcp_position_world_m'],row['evaluation']['tool_tip_world_m'])>1e-7:raise ValueError('Pose/wrench timing mismatch')
        peak=max(math.sqrt(sum(v*v for v in r['normal_force_world_n'])) for r in block)
        if abs(peak-row['evaluation']['contact']['peak_normal_force_n_raw'])>1e-5:raise ValueError('Peak normal signal mismatch')
    images=[root/'initial_rgb.png']+sorted((root/'rgb').glob('*.png'))
    if len(images)!=151:raise ValueError('Missing/extra raw RGB frames')
    for image in images:
        with Image.open(image) as im:im.load()
    report={'original_task_checks_passed':True,'physics_samples':len(physics),'recording_physics_samples':900,
        'raw_images':len(images),'normal_and_raw_joint_wrench_logged':True,'external_contact_wrench_validated':False,
        'training_rgb_has_force_arrows':False,'task_success':load(root/'summary.json')['task_success']}
    if config.get('replay_source'):
        # Source is a container path in config; resolve by run directory name in the local runs directory.
        source=root.parent/Path(config['replay_source']).name
        check_original(source)
        a=load(source/'episode.json')
        if a['scenario_id']!=metadata['scenario_id'] or a['manifest_sha256']!=metadata['manifest_sha256']:raise ValueError('Source case/manifest mismatch')
        source_rows=[json.loads(line) for line in (source/'steps.jsonl').read_text().splitlines()]
        metric=compare_rows(source_rows,rows)
        if not metric['endpoint_passed'] or not report['task_success']:raise ValueError('Independent replay acceptance failed: '+json.dumps(metric))
        report['replay']=metric
    (root/'host_verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print('FORCE_INSERTION_VERIFIED '+json.dumps(report))
    return report

if __name__=='__main__':check(sys.argv[1])
