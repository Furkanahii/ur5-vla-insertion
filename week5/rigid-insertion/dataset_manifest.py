"""Manifest v2: sampled scenario benchmark with seen and unseen test regions.

Splits are assigned before any simulation. train/validation/test_seen share the
seen region; test_unseen lies outside it in offset, tilt or both. Held-out
cases are never used for fitting or hyperparameter selection.
"""
import hashlib
import json
from math import hypot, isfinite
from pathlib import Path

from task_math import MAX_FIXTURE_OFFSET_M, MAX_INITIAL_TILT_DEG, TaskSpec, hole_top_position, tilt_quaternion

SCHEMA_VERSION='ur5_insertion_manifest_v2'
SPLITS=('train','validation','test_seen','test_unseen')
SEEN_SPLITS=('train','validation','test_seen')
OOD_KINDS=('offset','tilt','both')
PARAMETERS=('offset_x_mm','offset_y_mm','tilt_x_deg','tilt_y_deg')
DEFAULT_FOCAL_LENGTH_MM=30.0


def make_contract(camera_focal_length_mm=DEFAULT_FOCAL_LENGTH_MM):
    focal=float(camera_focal_length_mm)
    if not isfinite(focal) or not 10<=focal<=200:
        raise ValueError('Camera focal length must be between 10 and 200 mm.')
    nominal=hole_top_position()
    return {
        'task_id':'ur5_rigid_peg_insertion_v2',
        'spec':TaskSpec().metadata(),
        'tcp_frame':'tip_z_up_v1',
        'camera_position_world_m':[.82,.40,.43],
        'camera_look_at_world_m':[*nominal[:2],nominal[2]+.025],
        'camera_resolution':[640,480],
        'camera_focal_length_mm':focal,
        'expert':'align_position_and_orientation_30_insert_100_dwell_20',
        'setup':'rotate_at_fixed_tip_30_hold_10',
        'joint_stiffness':800.0,'joint_damping':60.0,
        'gravity_compensation':True,
        'instruction':'Insert the peg into the hole.',
        'tilt_convention':'base-frame rotation vector x/y in degrees; not Euler angles',
        'scenario_envelope':{'max_fixture_offset_mm':MAX_FIXTURE_OFFSET_M*1000,
                             'max_initial_tilt_deg':MAX_INITIAL_TILT_DEG},
    }


CONTRACT=make_contract()


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def case_id(parameters,contract=CONTRACT):
    return 'case-'+digest({'contract':contract,'parameters':parameters})[:16]


def magnitudes(parameters):
    return (hypot(parameters['offset_x_mm'],parameters['offset_y_mm']),
            hypot(parameters['tilt_x_deg'],parameters['tilt_y_deg']))


def ood_kind(parameters,seen_region):
    """None inside the seen region, otherwise which magnitude exceeds it."""
    offset,tilt=magnitudes(parameters)
    outside_offset=offset>seen_region['max_offset_mm']
    outside_tilt=tilt>seen_region['max_tilt_deg']
    if outside_offset and outside_tilt: return 'both'
    if outside_offset: return 'offset'
    if outside_tilt: return 'tilt'
    return None


def check_sampling(sampling):
    seen,unseen=sampling['seen_region'],sampling['unseen_region']
    if not (0<seen['max_offset_mm']<unseen['min_offset_mm']<=unseen['max_offset_mm']<=MAX_FIXTURE_OFFSET_M*1000+1e-9):
        raise ValueError('Offset regions must be ordered and inside the scenario envelope.')
    if not (0<seen['max_tilt_deg']<unseen['min_tilt_deg']<=unseen['max_tilt_deg']<=MAX_INITIAL_TILT_DEG+1e-9):
        raise ValueError('Tilt regions must be ordered and inside the scenario envelope.')
    if set(sampling['counts'])!=set(SPLITS) or any(int(v)!=v or v<1 for v in sampling['counts'].values()):
        raise ValueError('Every split needs a positive integer count.')


def validate_case_region(case,sampling):
    p=case['parameters']
    offset,tilt=magnitudes(p)
    kind=ood_kind(p,sampling['seen_region'])
    if case.get('ood_kind')!=kind:
        raise ValueError('Recorded ood_kind differs from the parameters.')
    if case['split'] in SEEN_SPLITS:
        if kind is not None: raise ValueError('Seen-split case lies outside the seen region.')
        return
    unseen=sampling['unseen_region']
    if kind is None: raise ValueError('test_unseen case lies inside the seen region.')
    # Each exceeded magnitude must sit in the unseen band, separated by the gap.
    if kind in ('offset','both') and not unseen['min_offset_mm']<=offset<=unseen['max_offset_mm']+1e-9:
        raise ValueError('Unseen offset outside its band.')
    if kind in ('tilt','both') and not unseen['min_tilt_deg']<=tilt<=unseen['max_tilt_deg']+1e-9:
        raise ValueError('Unseen tilt outside its band.')


def load_manifest(path):
    manifest=json.loads(Path(path).read_text())
    if manifest.get('schema_version')!=SCHEMA_VERSION:
        raise ValueError('Unknown manifest schema.')
    contract=manifest.get('contract',{})
    if contract!=make_contract(contract.get('camera_focal_length_mm',DEFAULT_FOCAL_LENGTH_MM)):
        raise ValueError('Unknown task contract.')
    sampling=manifest['sampling']
    check_sampling(sampling)
    seen=set()
    counts={split:0 for split in SPLITS}
    for case in manifest['cases']:
        if case['split'] not in SPLITS:
            raise ValueError('Unknown split.')
        p=case['parameters']
        if set(p)!=set(PARAMETERS) or not all(isinstance(v,(int,float)) and isfinite(v) for v in p.values()):
            raise ValueError('Unexpected case parameters.')
        hole_top_position((p['offset_x_mm']/1000,p['offset_y_mm']/1000))
        tilt_quaternion(p['tilt_x_deg'],p['tilt_y_deg'])
        validate_case_region(case,sampling)
        expected=case_id(p,contract)
        if case['id']!=expected or expected in seen:
            raise ValueError('Case ID mismatch or duplicate scenario across splits.')
        seen.add(expected)
        counts[case['split']]+=1
    if counts!=sampling['counts']:
        raise ValueError(f'Split counts {counts} differ from sampling plan {sampling["counts"]}.')
    return manifest,digest(manifest)


def get_case(manifest,identifier):
    matches=[case for case in manifest['cases'] if case['id']==identifier]
    if len(matches)!=1: raise ValueError('Scenario ID must identify exactly one case.')
    return matches[0]


def verify_run_case(run,config,metadata):
    manifest,sha=load_manifest(Path(run)/'dataset_manifest.json')
    case=get_case(manifest,metadata['scenario_id'])
    contract=manifest['contract']
    if metadata['manifest_sha256']!=sha or metadata['split']!=case['split']:
        raise ValueError('Episode split or manifest hash mismatch.')
    if config['dataset_case']!=case or config['manifest_sha256']!=sha:
        raise ValueError('Run configuration does not match manifest.')
    if config['task_id']!=contract['task_id'] or config['scenario']!='aligned':
        raise ValueError('Only aligned v2 episodes belong to this dataset.')
    p=case['parameters']
    if config['geometry']['fixture_offset_xy_m']!=[p['offset_x_mm']/1000,p['offset_y_mm']/1000]:
        raise ValueError('Actual fixture offset differs from manifest.')
    if config['requested_initial_tcp_quaternion_wxyz']!=tilt_quaternion(p['tilt_x_deg'],p['tilt_y_deg']):
        raise ValueError('Requested physical tilt differs from manifest.')
    if max(abs(a-b) for a,b in zip(config['camera_position_world_m'],contract['camera_position_world_m']))>1e-6:
        raise ValueError('Dataset camera must stay at the contract pose across fixture offsets.')
    if config.get('camera_focal_length_mm')!=contract['camera_focal_length_mm']:
        raise ValueError('Rendered camera focal length differs from the manifest contract.')
    return case
