"""Extract numeric loss history from an offline W&B run, with run identity check."""
import argparse,json
from pathlib import Path
from wandb.sdk.internal.datastore import DataStore
from wandb.proto import wandb_internal_pb2

def read(path):
    store=DataStore();store.open_for_scan(str(path));result=[];identity=[]
    while True:
        data=store.scan_data()
        if data is None:break
        r=wandb_internal_pb2.Record();r.ParseFromString(data)
        if r.HasField('run'):
            identity.extend([r.run.run_id,r.run.display_name])
        if r.HasField('history'):
            row={}
            for item in r.history.item:
                key='/'.join(item.nested_key) if item.nested_key else item.key
                if key=='_step' or key.startswith('VLA Train/') or key.startswith('VLA Val/'):
                    row[key]=json.loads(item.value_json)
            if row:result.append(row)
    return identity,result

p=argparse.ArgumentParser();p.add_argument('--wandb-dir',type=Path,required=True);p.add_argument('--job',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
for f in sorted(a.wandb_dir.glob('offline-run-*/run-*.wandb'),key=lambda x:x.stat().st_mtime,reverse=True):
    identity,history=read(f)
    if any('ur5-v2-pilot-'+a.job in name or 'ur5-v2-smoke-'+a.job in name for name in identity):
        a.output.write_text(json.dumps(history,indent=2)+'\n')
        print('METRICS_EXTRACTED',a.job,len(history),identity,history[-1])
        break
else:raise SystemExit('Could not identify offline run by job ID')
