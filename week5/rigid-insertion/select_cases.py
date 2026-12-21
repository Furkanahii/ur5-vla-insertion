"""Print manifest indices for a Slurm --array list.

    sbatch --array=$(python select_cases.py manifest_v2.json --pilot) ... job.slurm dataset
    sbatch --array=$(python select_cases.py manifest_v2.json --split train) ...
    sbatch --array=$(python select_cases.py manifest_v2.json --probe) ... job.slurm probe

--pilot picks the hardest cases first: per split the largest offset and the
largest tilt, plus the largest of each unseen kind and the most central train
case, so a short run shows whether the expert copes with the full envelope.
"""
import argparse
from pathlib import Path

from dataset_manifest import SPLITS, load_manifest, magnitudes


def pilot_indices(manifest):
    cases=list(enumerate(manifest['cases']))
    chosen=[]

    def add(index):
        if index not in chosen: chosen.append(index)

    for split in SPLITS:
        members=[(i,c) for i,c in cases if c['split']==split]
        add(max(members,key=lambda ic:magnitudes(ic[1]['parameters'])[0])[0])
        add(max(members,key=lambda ic:magnitudes(ic[1]['parameters'])[1])[0])
    for kind in ('offset','tilt','both'):
        members=[(i,c) for i,c in cases if c.get('ood_kind')==kind]
        add(max(members,key=lambda ic:sum(magnitudes(ic[1]['parameters'])))[0])
    train=[(i,c) for i,c in cases if c['split']=='train']
    add(min(train,key=lambda ic:sum(magnitudes(ic[1]['parameters'])))[0])
    return chosen


def probe_indices(manifest,train=100,seen=25,unseen_per_kind=8):
    """Camera-probe subset: the first cases of each split in manifest order.

    Halton order means every prefix is spread over its region. Unseen cases
    are taken evenly from the offset, tilt and both kinds.
    """
    cases=list(enumerate(manifest['cases']))
    pick=[i for i,c in cases if c['split']=='train'][:train]
    pick+=[i for i,c in cases if c['split']=='test_seen'][:seen]
    for kind in ('offset','tilt','both'):
        pick+=[i for i,c in cases if c.get('ood_kind')==kind][:unseen_per_kind]
    return sorted(pick)


def compress(indices):
    """[0,1,2,5] -> '0-2,5' for sbatch --array."""
    indices=sorted(indices);parts=[];start=prev=None
    for i in indices+[None]:
        if start is None: start=prev=i;continue
        if i is not None and i==prev+1: prev=i;continue
        parts.append(str(start) if start==prev else f'{start}-{prev}')
        start=prev=i
    return ','.join(parts)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('manifest',type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--pilot',action='store_true')
    group.add_argument('--split',choices=SPLITS)
    group.add_argument('--all',action='store_true')
    group.add_argument('--probe',action='store_true',help='camera-probe subset (see probe_indices)')
    parser.add_argument('--probe-train',type=int,default=100)
    parser.add_argument('--probe-seen',type=int,default=25)
    parser.add_argument('--probe-unseen-per-kind',type=int,default=8)
    args=parser.parse_args(argv)
    manifest,_=load_manifest(args.manifest)
    if args.pilot: indices=pilot_indices(manifest)
    elif args.probe: indices=probe_indices(manifest,args.probe_train,args.probe_seen,args.probe_unseen_per_kind)
    elif args.split: indices=[i for i,c in enumerate(manifest['cases']) if c['split']==args.split]
    else: indices=list(range(len(manifest['cases'])))
    text=compress(indices)
    print(text)
    return text


if __name__=='__main__':
    main()
