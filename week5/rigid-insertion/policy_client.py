"""File-based bridge between pinned Isaac Lab and host OpenVLA Python."""
import json
import math
from pathlib import Path
import time

def atomic_json(path, value):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,allow_nan=False)+'\n')
    tmp.replace(path)

def bounded_action(raw):
    if len(raw)!=7 or not all(math.isfinite(v) for v in raw):
        raise ValueError('Invalid Cartesian action')
    result=list(raw)
    for start,limit in ((0,.005),(3,.05)):
        norm=math.sqrt(sum(x*x for x in result[start:start+3]))
        if norm>limit: result[start:start+3]=[x*limit/norm for x in result[start:start+3]]
    result[6]=0.0
    return result

class PolicyClient:
    def __init__(self, directory, steps):
        if not 1<=steps<=8:raise ValueError('Expected execution chunk length 1..8')
        self.directory=Path(directory);self.steps=steps
        self.chunk=[];self.query_count=0;self.clamped_steps=0;self.query_step=None
        self.wait(self.directory/'ready.json',480)

    def wait(self,path,timeout=180):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            if (self.directory/'error.json').exists():raise RuntimeError((self.directory/'error.json').read_text())
            if path.is_file():return json.loads(path.read_text())
            time.sleep(.02)
        raise TimeoutError(f'Policy bridge timed out: {path.name}')

    def action(self,step,rgb,proprio,instruction):
        latency=None
        if not self.chunk:
            request=self.directory/f'request-{step:04d}.json'
            atomic_json(request,{'step':step,'rgb':rgb,'proprio':proprio,'instruction':instruction})
            response=self.wait(self.directory/f'response-{step:04d}.json')
            if response['step']!=step or len(response['actions'])!=8:raise ValueError('Unexpected policy response')
            self.chunk=response['actions'][:self.steps]
            self.query_count+=1;self.query_step=step;latency=response['latency_s']
        raw=self.chunk.pop(0)
        bounded=bounded_action(raw)
        clamped=any(abs(a-b)>1e-10 for a,b in zip(raw[:6],bounded[:6]))
        self.clamped_steps+=int(clamped)
        return bounded,{'policy_query_step':self.query_step,'raw_action':raw,'executed_action':bounded,
                        'action_clamped':clamped,'fixed_tool_overridden':abs(raw[6])>1e-10,'inference_latency_s':latency}
