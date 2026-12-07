"""Verify a clean checkout against existing VALAR data without training a model."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

OFT_COMMIT = 'e4287e94541f459edc4feabc4e181f537cd569a8'
SNAPSHOT = '95220f9a3421a7ff12d4218e73d09ade830fa9a3'
MANIFEST_SHA = '92c906c40261a90651ed609ff0da300456491e220afcc63bc225d771a6e77483'
STATS_SHA = 'bd466161d8b010d97cccdf06ecdd0b7119f973336c331bfffd3356a93633b535'


def run(*args, **kwargs):
    return subprocess.check_output(args, text=True, **kwargs).strip()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--dataset', type=Path, required=True)
    parser.add_argument('--rigid-project', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    require(not run('git', '-C', str(repo), 'status', '--porcelain'), 'Use a clean Git checkout.')
    commit = run('git', '-C', str(repo), 'rev-parse', 'HEAD')
    oft = args.runtime_root / '.runtime/openvla-oft'
    require(run('git', '-C', str(oft), 'rev-parse', 'HEAD') == OFT_COMMIT, 'Unexpected OpenVLA-OFT revision.')
    require(not run('git', '-C', str(oft), 'diff', '--name-only', 'HEAD'), 'Tracked OpenVLA sources were modified.')
    checkpoint = args.runtime_root / '.runtime/huggingface/hub/models--moojink--openvla-7b-oft-finetuned-libero-10/snapshots' / SNAPSHOT
    weight_index = json.loads((checkpoint / 'model.safetensors.index.json').read_text())
    shards = sorted(set(weight_index['weight_map'].values()))
    require(bool(shards), 'Empty checkpoint weight index.')
    require(all((checkpoint / name).is_file() and (checkpoint / name).stat().st_size > 0 for name in shards), 'Missing cached weight shards.')
    container = args.runtime_root / 'ur5-pilot/.runtime/isaac-lab-2.3.0-amd64.sif'
    require(container.is_file() and container.stat().st_size > 0, 'Isaac Lab container missing.')
    sys.path.insert(0, str(repo / 'week4/rigid-insertion'))
    from dataset_manifest import load_manifest
    _, manifest_sha = load_manifest(args.dataset / 'dataset_manifest.json')
    require(manifest_sha == MANIFEST_SHA, 'Unexpected canonical manifest content.')
    manifest_file_sha = hashlib.sha256((args.dataset / 'dataset_manifest.json').read_bytes()).hexdigest()
    expected = {'dataset_manifest.json': manifest_file_sha, 'train_statistics.json': STATS_SHA}
    for name, digest in expected.items():
        require(hashlib.sha256((args.dataset / name).read_bytes()).hexdigest() == digest, f'Unexpected {name}.')
    summary = json.loads((args.dataset / 'build_summary.json').read_text())
    require(summary['split_episode_counts'] == {'train': 8, 'val': 2, 'test': 2}, 'Unexpected split.')
    require(summary['manifest_sha256'] == MANIFEST_SHA, 'Manifest provenance changed.')
    require(summary['train_statistics_sha256'] == STATS_SHA, 'Statistics provenance changed.')
    pip_check = run(sys.executable, '-m', 'pip', 'check')
    # The smoke checker writes a report. Keep the original dataset unchanged.
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    view = output / 'dataset-view'
    view.mkdir()
    for name in ('dataset_manifest.json', 'train_statistics.json', 'build_summary.json'):
        shutil.copy2(args.dataset / name, view / name)
    (view / 'tfds').symlink_to((args.dataset / 'tfds').resolve(), target_is_directory=True)
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join(map(str, (repo / 'week4/data-adapter', repo / 'week4/rigid-insertion', oft)))
    env.update(HF_HOME=str(args.runtime_root / '.runtime/huggingface'), HF_HUB_OFFLINE='1',
               TOKENIZERS_PARALLELISM='false', CUDA_VISIBLE_DEVICES='', TF_CPP_MIN_LOG_LEVEL='2',
               OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               TF_NUM_INTRAOP_THREADS='2', TF_NUM_INTEROP_THREADS='2')
    runs = [args.rigid_project / 'runs' / f'2100963_{i}' for i in range(12)]
    with (output / 'adapter.log').open('w') as log:
        subprocess.run([sys.executable, str(repo / 'week4/data-adapter/smoke_adapter.py'),
                        '--dataset', str(view), '--checkpoint', str(checkpoint), *map(str, runs)],
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    verification = json.loads((view / 'adapter_verification.json').read_text())
    require(verification['passed'] and not verification['training_started'], 'Adapter verification failed.')
    for name, digest in expected.items():
        require(hashlib.sha256((args.dataset / name).read_bytes()).hexdigest() == digest, 'Source data changed.')
    report = {'passed': True, 'checked_at_utc': datetime.now(timezone.utc).isoformat(),
              'repository_commit': commit, 'clean_checkout': True, 'openvla_oft_commit': OFT_COMMIT,
              'python': sys.version, 'pip_check': pip_check, 'dataset': str(args.dataset),
              'manifest_sha256': MANIFEST_SHA, 'train_statistics_sha256': STATS_SHA,
              'manifest_file_sha256': manifest_file_sha,
              'checkpoint_snapshot': SNAPSHOT, 'cached_weight_shards_present': len(shards),
              'checkpoint_weights_cryptographically_rehashed': False,
              'isaac_container_present': True, 'isaac_container_bytes': container.stat().st_size,
              'simulation_launched': False, 'model_weights_loaded': False, 'training_started': False,
              'adapter': verification}
    (output / 'handoff_verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print('WEEK5_HANDOFF_VERIFIED', output / 'handoff_verification.json', flush=True)


if __name__ == '__main__':
    main()
