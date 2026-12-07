"""Require all three physics controls or all 12 frozen cases; never accept missing runs."""
import json,sys
from pathlib import Path
from check_force_insertion import check
from dataset_manifest import load_manifest

def main(project,mode,array_id):
    project=Path(project)
    if mode not in ('validation','dataset','replay'):raise ValueError('Unknown matrix mode')
    if not str(array_id).isdigit():raise ValueError('Expected array job ID')
    manifest,manifest_sha=load_manifest(project/'pilot_manifest.json')
    count=3 if mode=='validation' else 12
    reports=[];sources=set();source_versions=set()
    for index in range(count):
        run=project/'runs'/f'{array_id}_{index}'
        report=check(run)
        config=json.loads((run/'config.json').read_text())
        if mode=='validation':
            if config['scenario']!=('aligned','rim','filled')[index] or config['dataset_case'] is not None:
                raise ValueError('Wrong physical control')
        else:
            case=manifest['cases'][index]
            if config['dataset_case']!=case or config['manifest_sha256']!=manifest_sha:
                raise ValueError('Wrong case, split or manifest')
            if bool(config.get('replay_source'))!=(mode=='replay'):raise ValueError('Wrong matrix mode')
            if mode=='replay':
                source_name=Path(config['replay_source']).name
                prefix,suffix=source_name.rsplit('_',1)
                if suffix!=str(index):raise ValueError('Replay source index mismatch')
                sources.add(prefix)
            report.update({'scenario_id':case['id'],'split':case['split'],'parameters':case['parameters']})
        # Every member must use the identical recorded code snapshot.
        source_versions.add((run/'source.sha256').read_text())
        reports.append({'run':run.name,**report})
    if len(source_versions)!=1:raise ValueError('Matrix contains different source snapshots')
    if mode=='replay' and len(sources)!=1:raise ValueError('Replay sources came from multiple arrays')
    result={'mode':mode,'array_id':str(array_id),'passed':True,'runs':reports,
            'external_contact_wrench_validated':False,'manifest_sha256':manifest_sha}
    path=project/f'{mode}-{array_id}-verified.json'
    path.write_text(json.dumps(result,indent=2)+'\n')
    print('MATRIX_VERIFIED',path)
    return result

if __name__=='__main__':main(*sys.argv[1:])
