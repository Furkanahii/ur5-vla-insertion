"""Write manifest v2: deterministic low-discrepancy scenarios with frozen splits.

Each split draws from its own disjoint index range of one 4-D Halton sequence
(bases 2, 3, 5, 7), so the output is identical for identical arguments and
needs no random-number library. Offsets and tilts are sampled uniformly over
discs (radius = R*sqrt(u)) or annuli for the unseen region.

    python make_manifest_v2.py --output manifest_v2.json
"""
import argparse
import json
from math import cos, pi, sin, sqrt
from pathlib import Path

from dataset_manifest import (DEFAULT_FOCAL_LENGTH_MM, OOD_KINDS, SCHEMA_VERSION, SPLITS, case_id,
                              load_manifest, make_contract, ood_kind, check_sampling)

BASES=(2,3,5,7)
DECIMALS=3


def radical_inverse(index,base):
    result,fraction=0.0,1.0/base
    while index:
        index,digit=divmod(index,base)
        result+=digit*fraction
        fraction/=base
    return result


def halton(index):
    return [radical_inverse(index,base) for base in BASES]


def polar(radius,angle):
    return round(radius*cos(angle),DECIMALS),round(radius*sin(angle),DECIMALS)


def disc_radius(u,low,high):
    """Area-uniform radius in [low, high]; low=0 gives a full disc."""
    return sqrt(low*low+u*(high*high-low*low))


def sample_parameters(u,split_kind,seen,unseen):
    """u: four numbers in (0,1). split_kind: None (seen) or one of OOD_KINDS."""
    offset_band=(unseen['min_offset_mm'],unseen['max_offset_mm']) if split_kind in ('offset','both') else (0.0,seen['max_offset_mm'])
    tilt_band=(unseen['min_tilt_deg'],unseen['max_tilt_deg']) if split_kind in ('tilt','both') else (0.0,seen['max_tilt_deg'])
    ox,oy=polar(disc_radius(u[0],*offset_band),2*pi*u[1])
    tx,ty=polar(disc_radius(u[2],*tilt_band),2*pi*u[3])
    return {'offset_x_mm':ox,'offset_y_mm':oy,'tilt_x_deg':tx,'tilt_y_deg':ty}


def build_manifest(counts,seen,unseen,focal_length_mm=DEFAULT_FOCAL_LENGTH_MM,skip=1):
    sampling={'method':'halton_4d_area_uniform_polar','bases':list(BASES),'skip':skip,'decimals':DECIMALS,
              'seen_region':seen,'unseen_region':unseen,'counts':dict(counts),
              'unseen_kind_cycle':list(OOD_KINDS),
              'note':'Index ranges are consecutive per split in SPLITS order; test_unseen cycles offset/tilt/both.'}
    check_sampling(sampling)
    contract=make_contract(focal_length_mm)
    cases=[]
    index=skip
    for split in SPLITS:
        for k in range(counts[split]):
            kind=OOD_KINDS[k%len(OOD_KINDS)] if split=='test_unseen' else None
            parameters=sample_parameters(halton(index),kind,seen,unseen)
            index+=1
            recorded=ood_kind(parameters,seen)
            if recorded!=kind:
                raise ValueError(f'Rounding moved a {split} case across a region boundary: {parameters}')
            cases.append({'id':case_id(parameters,contract),'split':split,'parameters':parameters,'ood_kind':recorded})
    return {'schema_version':SCHEMA_VERSION,
            'purpose':'Week 5 rigid-hole demonstration benchmark: seen/unseen offsets and tilts',
            'contract':contract,'sampling':sampling,'cases':cases}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--train',type=int,default=200)
    parser.add_argument('--validation',type=int,default=25)
    parser.add_argument('--test-seen',type=int,default=50)
    parser.add_argument('--test-unseen',type=int,default=48)
    parser.add_argument('--seen-max-offset-mm',type=float,default=10.0)
    parser.add_argument('--seen-max-tilt-deg',type=float,default=5.0)
    parser.add_argument('--unseen-min-offset-mm',type=float,default=10.5,
                        help='Start of the unseen offset band; the gap to the seen maximum avoids near-duplicate cases.')
    parser.add_argument('--unseen-max-offset-mm',type=float,default=15.0)
    parser.add_argument('--unseen-min-tilt-deg',type=float,default=5.5)
    parser.add_argument('--unseen-max-tilt-deg',type=float,default=8.0)
    parser.add_argument('--camera-focal-length-mm',type=float,default=DEFAULT_FOCAL_LENGTH_MM)
    parser.add_argument('--force',action='store_true',help='Overwrite an existing manifest file.')
    args=parser.parse_args(argv)
    if args.output.exists() and not args.force:
        parser.error(f'{args.output} exists; a frozen manifest is never overwritten silently (use --force).')
    counts={'train':args.train,'validation':args.validation,'test_seen':args.test_seen,'test_unseen':args.test_unseen}
    seen={'max_offset_mm':args.seen_max_offset_mm,'max_tilt_deg':args.seen_max_tilt_deg}
    unseen={'min_offset_mm':args.unseen_min_offset_mm,'max_offset_mm':args.unseen_max_offset_mm,
            'min_tilt_deg':args.unseen_min_tilt_deg,'max_tilt_deg':args.unseen_max_tilt_deg}
    manifest=build_manifest(counts,seen,unseen,args.camera_focal_length_mm)
    args.output.write_text(json.dumps(manifest,indent=1,allow_nan=False)+'\n')
    _,sha=load_manifest(args.output)
    print('MANIFEST_V2_WRITTEN',args.output,'cases',len(manifest['cases']),'sha256',sha)


if __name__=='__main__':
    main()
