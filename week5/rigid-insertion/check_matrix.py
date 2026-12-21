"""Summarise a manifest v2 array: every case must have a run; expert failures are kept, not hidden.

    python check_matrix.py PROJECT dataset ARRAY_ID [--manifest manifest_v2.json]
    python check_matrix.py PROJECT replay ARRAY_ID
    python check_matrix.py PROJECT validation ARRAY_ID

A run is 'verified' when its files pass check_force_insertion; 'expert_failed'
when the simulator finished but the scripted expert did not insert;
'check_failed' when the expert inserted but the files or acceptance checks
fail; and 'simulator_error' when no summary was written. Only verified runs are dataset
eligible. The array passes when no case is missing, no run is a simulator
error and all runs share one source snapshot. Expert success per split is
reported because it is the oracle baseline on the held-out sets.
"""
import argparse
import json
from pathlib import Path

from check_force_insertion import check
from dataset_manifest import SPLITS, load_manifest, magnitudes


def classify(run,mode):
    if not run.is_dir():
        return 'missing',None
    summary=run/'summary.json'
    if not summary.exists():
        return 'simulator_error',None
    data=json.loads(summary.read_text())
    if mode!='validation' and not data['task_success']:
        return 'expert_failed',data
    try:
        return 'verified',check(run)
    except (ValueError,KeyError,OSError) as error:
        # e.g. clipped gravity torque or a corrupt frame: keep it out of the dataset, report why.
        return 'check_failed',{'error':str(error)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('project',type=Path)
    parser.add_argument('mode',choices=('validation','dataset','replay'))
    parser.add_argument('array_id')
    parser.add_argument('--manifest',default='manifest_v2.json')
    args=parser.parse_args(argv)
    if not args.array_id.isdigit(): parser.error('Expected an array job ID.')
    manifest,manifest_sha=load_manifest(args.project/args.manifest)
    cases=[None]*3 if args.mode=='validation' else manifest['cases']
    reports=[];source_versions=set();replay_sources=set()
    for index,case in enumerate(cases):
        run=args.project/'runs'/f'{args.array_id}_{index}'
        status,detail=classify(run,args.mode)
        entry={'index':index,'run':run.name,'status':status}
        if status!='missing' and (run/'source.sha256').exists():
            source_versions.add((run/'source.sha256').read_text())
        if status in ('verified','expert_failed'):
            config=json.loads((run/'config.json').read_text())
            if args.mode=='validation':
                if config['scenario']!=('aligned','rim','filled')[index] or config['dataset_case'] is not None:
                    raise ValueError(f'Wrong physical control at index {index}')
            else:
                if config['dataset_case']!=case or config['manifest_sha256']!=manifest_sha:
                    raise ValueError(f'Wrong case, split or manifest at index {index}')
                if bool(config.get('replay_source'))!=(args.mode=='replay'):
                    raise ValueError('Wrong matrix mode')
                if args.mode=='replay':
                    source=Path(config['replay_source']).name
                    prefix,suffix=source.rsplit('_',1)
                    if suffix!=str(index): raise ValueError('Replay source index mismatch')
                    replay_sources.add(prefix)
        if case is not None:
            offset,tilt=magnitudes(case['parameters'])
            entry.update({'scenario_id':case['id'],'split':case['split'],'ood_kind':case.get('ood_kind'),
                          'offset_mm':round(offset,3),'tilt_deg':round(tilt,3)})
        if status=='verified': entry['task_success']=detail['task_success']
        if status=='check_failed': entry['error']=detail['error']
        if status=='expert_failed':
            entry['final_metrics']=detail['final_metrics']
            entry['max_insertion_depth_m']=detail['max_insertion_depth_m']
        reports.append(entry)

    by_split={}
    if args.mode!='validation':
        for split in SPLITS:
            members=[r for r in reports if r['split']==split]
            ok=sum(r['status']=='verified' for r in members)
            by_split[split]={'cases':len(members),'verified':ok,
                             'expert_failed':sum(r['status']=='expert_failed' for r in members),
                             'expert_success_rate':ok/len(members) if members else None}
        for kind in ('offset','tilt','both'):
            members=[r for r in reports if r.get('ood_kind')==kind]
            by_split['test_unseen_'+kind]={'cases':len(members),'verified':sum(r['status']=='verified' for r in members)}
    problems=[]
    missing=[r['index'] for r in reports if r['status']=='missing']
    errors=[r['index'] for r in reports if r['status']=='simulator_error']
    if missing: problems.append(f'missing runs: {missing}')
    if errors: problems.append(f'simulator errors (no summary.json): {errors}')
    failed_checks=[r['index'] for r in reports if r['status']=='check_failed']
    if failed_checks: problems.append(f'file/acceptance checks failed: {failed_checks}')
    if len(source_versions)>1: problems.append('runs use different source snapshots')
    if args.mode=='replay' and len(replay_sources)>1: problems.append('replay sources from several arrays')
    if args.mode=='validation' and any(r['status']!='verified' for r in reports):
        problems.append('physical controls must all pass')
    result={'mode':args.mode,'array_id':args.array_id,'manifest_sha256':manifest_sha,'passed':not problems,
            'problems':problems,'by_split':by_split,'external_contact_wrench_validated':False,'runs':reports}
    path=args.project/f'{args.mode}-{args.array_id}-matrix.json'
    path.write_text(json.dumps(result,indent=2)+'\n')
    for split,info in by_split.items(): print('SPLIT',split,json.dumps(info))
    print('MATRIX_PASSED' if not problems else 'MATRIX_PROBLEMS '+'; '.join(problems),path)
    return result


if __name__=='__main__':
    raise SystemExit(0 if main()['passed'] else 1)
