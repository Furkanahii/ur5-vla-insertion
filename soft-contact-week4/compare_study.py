"""Recheck the complete predeclared rigid-soft matrix and report its limits."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from analyze_run import analyze


def compare(root, array, output):
    paths = [root / 'runs' / f'{array}_{index}' for index in range(16)]
    output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        records = list(pool.map(analyze, paths))
    by_case = {(r['case'], r['physics_hz'], r['mesh_resolution'], r['repeat']): r for r in records}
    if len(by_case) != 16:
        raise ValueError('Matrix has missing or duplicate conditions')
    repeat_checks = []
    for case in ('clear', 'rim'):
        for hz in (120, 240):
            for mesh in ('coarse', 'fine'):
                first, second = [by_case[case, hz, mesh, repeat] for repeat in (0, 1)]
                a = np.load(root / 'runs' / first['run'] / 'simulation_nodes.npz')['positions']
                b = np.load(root / 'runs' / second['run'] / 'simulation_nodes.npz')['positions']
                difference = np.linalg.norm(a-b, axis=-1)
                repeat_checks.append({'case': case, 'physics_hz': hz, 'mesh_resolution': mesh,
                    'maximum_nodal_trajectory_difference_m': float(difference.max()),
                    'rms_nodal_trajectory_difference_m': float(np.sqrt(np.mean(difference**2)))})
    timestep = []
    for mesh in ('coarse', 'fine'):
        a,b = [by_case['rim',hz,mesh,0] for hz in (120,240)]
        timestep.append({'mesh':mesh,'peak_rim_displacement_difference_m':abs(a['peak_rim_displacement_m']-b['peak_rim_displacement_m']),
            'relative_peak_rim_difference':abs(a['peak_rim_displacement_m']-b['peak_rim_displacement_m'])/a['peak_rim_displacement_m']})
    mesh_checks=[]
    for hz in (120,240):
        a,b=[by_case['rim',hz,mesh,0] for mesh in ('coarse','fine')]
        mesh_checks.append({'physics_hz':hz,'peak_rim_displacement_difference_m':abs(a['peak_rim_displacement_m']-b['peak_rim_displacement_m']),
            'relative_peak_rim_difference':abs(a['peak_rim_displacement_m']-b['peak_rim_displacement_m'])/b['peak_rim_displacement_m']})
    penetration_limit=.0002
    numerical_stability=all(r['all_sampled_tetrahedra_noninverted'] and r['maximum_anchor_displacement_m']<=1e-5 for r in records)
    repeated=all(r['maximum_nodal_trajectory_difference_m']<=1e-5 for r in repeat_checks)
    controls=all(r['peak_node_displacement_m']<2e-5 if r['case']=='clear' else r['peak_rim_displacement_m']>1e-4 for r in records)
    penetration_ok=all(r['maximum_capped_surface_penetration_m']<=penetration_limit for r in records)
    result={'matrix_array':str(array),'conditions_completed':len(records),'records':records,
        'numerical_stability_checks_passed':numerical_stability,'repeatability_checks_passed':repeated,
        'clear_vs_rim_checks_passed':controls,'penetration_review_tolerance_m':penetration_limit,
        'all_configurations_within_penetration_review_tolerance':penetration_ok,
        'feasibility_gate_passed':numerical_stability and repeated and controls and penetration_ok,
        'force_readout_n':None,'force_validated':False,'material_calibrated':False,
        'repeat_checks':repeat_checks,'time_step_comparison':timestep,'mesh_comparison':mesh_checks,
        'analysis_source_sha256':hashlib.sha256((Path(__file__).parent/'analyze_run.py').read_bytes()).hexdigest(),
        'sampling_hz':20,'interpretation_tr':'Gerçek deformasyon, kontrol koşulları, tekrarlar ve sayısal ayarlar ölçüldü. Kuvvet okuması ve gerçek malzeme kalibrasyonu açık. Geometrik iç içe geçme sonuçları ayrıca raporlandı.'}
    if not penetration_ok:
        result['interpretation_tr']+=' Bazı ayarlar önceden belirlenen 0,2 mm geometrik iç içe geçme inceleme eşiğini aşıyor, temas doğruluğu için iyileştirme gerekiyor.'
    (output/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    keys=['run','case','physics_hz','mesh_resolution','repeat','peak_rim_displacement_m','final_node_displacement_m','maximum_capped_surface_penetration_m','minimum_signed_tetrahedron_volume_m3','maximum_anchor_displacement_m']
    with (output/'results.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=keys,extrasaction='ignore');writer.writeheader();writer.writerows(records)
    print(json.dumps({k:v for k,v in result.items() if k not in ('records','repeat_checks')},indent=2))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--array',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    compare(args.root,args.array,args.output)
