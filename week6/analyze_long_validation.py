"""Audit a completed 25-case validation sweep and compare it with its paired experts.

Usage: python analyze_long_validation.py POLICY_DIR EXPERT_RUNS PREVIOUS_JSON OUT_DIR
POLICY_DIR contains the 25 numbered rollout directories including exchange logs;
EXPERT_RUNS contains the corresponding V2 expert directories.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'week5' / 'rigid-insertion'))
from task_math import insertion_metrics, TaskSpec
from policy_client import bounded_action


def load(path):
    return json.loads(path.read_text())


def read_rows(path):
    return [json.loads(line) for line in path.open()]


def checked_run(directory, expected_case, learned):
    cfg = load(directory / 'config.json')
    episode = load(directory / 'episode.json')
    summary = load(directory / 'summary.json')
    rows = read_rows(directory / 'steps.jsonl')
    assert cfg['dataset_case']['id'] == expected_case == episode['scenario_id'], directory
    assert cfg['dataset_case']['split'] == episode['split'] == 'validation', directory
    assert bool(cfg['model_used']) == bool(summary.get('model_used', False)) == learned, directory
    assert bool(episode['expert_uses_ground_truth']) != learned, directory
    assert summary['frame_count'] == episode['transition_count'] == len(rows) == 150, directory
    assert summary['observation_count'] == episode['observation_count'] == 151, directory
    assert cfg['manifest_sha256'] == episode['manifest_sha256'], directory
    assert [row['step'] for row in rows] == list(range(150)), directory
    assert np.allclose([row['time_s'] for row in rows], np.arange(1, 151) / 20, atol=1e-8), directory
    assert summary['validation_passed'] and summary['gravity_compensation_clipped_steps'] == 0, directory
    spec = TaskSpec(**{k:v for k,v in cfg['spec'].items() if k in TaskSpec.__dataclass_fields__})
    streak = longest = 0
    for row in rows:
        ev = row['evaluation']
        independent = insertion_metrics(ev['tool_tip_world_m'], ev['tool_orientation_world_wxyz'], ev['hole_top_world_m'], spec)
        original = ev['insertion']
        for key in independent:
            assert math.isclose(independent[key], original[key], rel_tol=1e-7, abs_tol=1e-8), (directory, row['step'], key)
        streak = streak + 1 if independent['instant_success'] else 0
        longest = max(longest, streak)
    assert (streak >= spec.success_hold_steps) == summary['task_success'], directory
    assert streak == summary['final_success_streak'] and longest == summary['longest_success_streak'], directory
    assert math.isclose(max(row['evaluation']['insertion']['depth_m'] for row in rows), summary['max_insertion_depth_m'], abs_tol=1e-8), directory
    assert rows[-1]['evaluation']['insertion'] == summary['final_metrics'], directory
    latencies = []
    if learned:
        ready = load(directory / 'exchange' / 'ready.json')
        assert Path(ready['checkpoint']).name == 'ur5-v2-pilot-2322238--36000_chkpt', ready
        assert ready['crop_box'] == [240, 175, 400, 335] and ready['action_shape'] == [8, 7], ready
        assert not episode['eligible_for_insertion_dataset'] and not episode['eligible_for_insertion_training'], directory
        assert summary['policy_query_count'] == 75 and summary['policy_chunk_steps'] == 2, directory
        requests = sorted((directory / 'exchange').glob('request-*.json'))
        responses = sorted((directory / 'exchange').glob('response-*.json'))
        assert len(requests) == len(responses) == 75, directory
        for step, request_path, response_path in zip(range(0, 150, 2), requests, responses):
            request, response = load(request_path), load(response_path)
            assert request['step'] == response['step'] == step, directory
            before = rows[step]['observation_before_action']
            assert request['rgb'] == before['rgb'] and request['proprio'] == before['proprio'], directory
            assert request['instruction'] == episode['language_instruction'], directory
            assert np.asarray(response['actions']).shape == (8, 7) and np.isfinite(response['actions']).all(), directory
            latencies.append(response['latency_s'])
            for offset in (0, 1):
                info = rows[step+offset]['policy']
                assert info['policy_query_step'] == step and info['raw_action'] == response['actions'][offset], directory
                assert np.allclose(info['executed_action'], bounded_action(info['raw_action']), rtol=0, atol=1e-12), directory
                assert np.allclose(rows[step+offset]['action_delta_base'], info['executed_action'], rtol=0, atol=2e-6), directory
        assert sum(row['policy']['action_clamped'] for row in rows) == summary['policy_action_clamp_steps'], directory
        for line in (directory / 'source.sha256').read_text().splitlines():
            digest, file = line.split(maxsplit=1)
            source = directory / 'source' / file
            assert hashlib.sha256(source.read_bytes()).hexdigest() == digest, source
    evs = [row['evaluation'] for row in rows]
    metrics = [ev['insertion'] for ev in evs]
    result = dict(case=expected_case, hole_xy_mm=[v*1000 for v in evs[0]['hole_top_world_m'][:2]],
                  tip_xy_mm=[[v*1000 for v in ev['tool_tip_world_m'][:2]] for ev in evs],
                  lateral_mm=[m['tip_lateral_error_m']*1000 for m in metrics],
                  tilt_deg=[m['axis_tilt_deg'] for m in metrics], depth_mm=[m['depth_m']*1000 for m in metrics],
                  task_success=summary['task_success'], contact_steps=summary['contact_control_steps'],
                  peak_normal_force_n=summary['peak_contact_normal_force_n_raw'],
                  final_success_streak=streak, longest_success_streak=longest,
                  final_within_bore=summary['final_metrics']['within_bore'],
                  first_success_step=next((i+1 for i,r in enumerate(metrics) if r['instant_success']), None),
                  initial_tcp_base_m=rows[0]['observation_before_action']['tcp_position_base_m'],
                  initial_tcp_orientation_wxyz=rows[0]['observation_before_action']['tcp_orientation_base_wxyz'],
                  manifest_sha256=cfg['manifest_sha256'], parameters=cfg['dataset_case']['parameters'],
                  policy_queries=summary.get('policy_query_count', 0), clamped_motion_steps=summary.get('policy_action_clamp_steps', 0))
    if learned:
        result['mean_inference_latency_s'] = float(np.mean(latencies))
        result['fixed_tool_override_steps'] = sum(row['policy']['fixed_tool_overridden'] for row in rows)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('policy_dir', 'expert_runs', 'previous_json', 'out_dir'):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    previous = load(a.previous_json)
    baseline = previous['runs']['baseline']
    assert len(baseline) == 25 and len({r['case'] for r in baseline}) == 25
    expert_dirs = {load(d / 'episode.json')['scenario_id']:d for d in a.expert_runs.iterdir() if (d / 'episode.json').is_file()}
    assert len(expert_dirs) == 25
    pairs = []
    experts = []
    learned = []
    for index, base in enumerate(baseline):
        case = base['case']
        ex = checked_run(expert_dirs[case], case, False)
        model = checked_run(a.policy_dir / str(index), case, True)
        assert ex['task_success'] and ex['manifest_sha256'] == model['manifest_sha256']
        assert ex['parameters'] == model['parameters']
        assert np.allclose(ex['hole_xy_mm'], model['hole_xy_mm'], atol=.01, rtol=0)
        start_delta_mm = float(np.linalg.norm(np.array(ex['initial_tcp_base_m']) - model['initial_tcp_base_m'])*1000)
        assert start_delta_mm < .5, (case, start_delta_mm)
        ex['index'] = model['index'] = index
        pairs.append({'index':index, 'case':case, 'initial_position_delta_mm':start_delta_mm,
                      'parameters':model['parameters'], 'success':model['task_success'],
                      'depth_mm':model['depth_mm'][-1], 'max_depth_mm':max(model['depth_mm']),
                      'initial_lateral_mm':model['lateral_mm'][0], 'step30_lateral_mm':model['lateral_mm'][29],
                      'final_lateral_mm':model['lateral_mm'][-1], 'final_tilt_deg':model['tilt_deg'][-1],
                      'final_within_bore':model['final_within_bore'], 'longest_success_streak':model['longest_success_streak'],
                      'contact_steps':model['contact_steps'], 'peak_normal_force_n_raw':model['peak_normal_force_n'],
                      'mean_inference_latency_s':model['mean_inference_latency_s'], 'motion_clamp_steps':model['clamped_motion_steps'],
                      'fixed_tool_override_steps':model['fixed_tool_override_steps']})
        experts.append(ex); learned.append(model)
    assert sorted(int(d.name) for d in a.policy_dir.iterdir() if d.is_dir() and d.name.isdigit()) == list(range(25))
    eval_job = a.policy_dir.name.removeprefix('val-seq-')
    assert eval_job.isdigit(), a.policy_dir
    previous['jobs']['long_crop'] = [eval_job]; previous['training']['long_crop'] = '2322238'
    previous['jobs']['expert'] = ['V2 validation demonstrations']; previous['training']['expert'] = None
    previous['runs']['long_crop'] = learned; previous['runs']['expert'] = experts
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir / 'dogrulama_25_uzun_egitim.json').write_text(json.dumps(previous, separators=(',', ':'), allow_nan=False)+'\n')
    audit = dict(passed=True, training_job='2322238', evaluation_job=eval_job, split='validation', total_cases=len(pairs), total_control_steps=25*150,
                 total_model_queries=25*75, successful_cases=sum(r['success'] for r in pairs),
                 expert_successful_cases=sum(r['task_success'] for r in experts),
                 max_paired_initial_position_delta_mm=max(r['initial_position_delta_mm'] for r in pairs),
                 mean_inference_latency_s=float(np.mean([r['mean_inference_latency_s'] for r in pairs])),
                 total_motion_clamp_steps=sum(r['motion_clamp_steps'] for r in pairs),
                 total_fixed_tool_override_steps=sum(r['fixed_tool_override_steps'] for r in pairs), cases=pairs)
    (a.out_dir / 'long-validation-audit.json').write_text(json.dumps(audit, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in audit.items() if k!='cases'}, indent=2))


if __name__ == '__main__':
    main()
