"""Predeclared endpoint limits; report whole-path differences without claiming identical frames."""
import math
from episode import pose_delta
POSITION_LIMIT_M=.001
ORIENTATION_LIMIT_DEG=.1

def compare_rows(source,replay):
    if len(source)!=150 or len(replay)!=150:raise ValueError('Expected 150 source and replay steps')
    position=[];orientation=[]
    for i,(a,b) in enumerate(zip(source,replay)):
        if a['step']!=i or b['step']!=i:raise ValueError('Invalid step identity')
        error=pose_delta(a['tcp_position_base_m'],a['tcp_orientation_base_wxyz'],b['tcp_position_base_m'],b['tcp_orientation_base_wxyz'])
        position.append(math.sqrt(sum(v*v for v in error[:3])))
        orientation.append(math.degrees(math.sqrt(sum(v*v for v in error[3:6]))))
        if max(abs(x-y) for x,y in zip(a['action_delta_base'],b['action_delta_base']))>1e-6:
            raise ValueError('Replay did not use the recorded Cartesian delta')
    return {'final_tcp_difference_m':position[-1],'max_sampled_tcp_difference_m':max(position),
        'rms_sampled_tcp_difference_m':math.sqrt(sum(x*x for x in position)/len(position)),
        'final_orientation_difference_deg':orientation[-1],'max_sampled_orientation_difference_deg':max(orientation),
        'limits':{'final_tcp_difference_m':POSITION_LIMIT_M,'final_orientation_difference_deg':ORIENTATION_LIMIT_DEG},
        'endpoint_passed':position[-1]<=POSITION_LIMIT_M and orientation[-1]<=ORIENTATION_LIMIT_DEG}
