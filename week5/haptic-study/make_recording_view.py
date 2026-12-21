"""Render an inspection viewer from a recorded UR5 contact sequence."""
import argparse
import json
from pathlib import Path
import sys
import math
import shutil

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('run',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    cfg=json.loads((args.run/'config.json').read_text())
    rows=[json.loads(line) for line in (args.run/'physics_contact.jsonl').open()]
    steps=[json.loads(line) for line in (args.run/'steps.jsonl').open()]
    records=[]
    first=None
    for row in rows:
        normal=row['hole_normal_force_world_n']; tang=row['hole_tangential_force_world_n']
        resultant=[a+b for a,b in zip(normal,tang)]
        norm=lambda v: math.sqrt(sum(x*x for x in v))
        if first is None and row['hole_normal_contact_count']>0 and norm(normal)>.05: first=row['time_s']
        control=steps[row['control_step']]
        records.append({'t':row['time_s'],'tc':None if first is None else row['time_s']-first,
                        'step':row['control_step'],'substep':row['substep'],'phase':row['phase'],
                        'n':normal,'f':tang,'r':resultant,
                        'nmag':norm(normal),'fmag':norm(tang),'rmag':norm(resultant),
                        'points':row['hole_normal_contact_count'],
                        'tip':control['evaluation']['tool_tip_world_m'],
                        'relative':control['evaluation']['peg_tip_pose_in_hole_m_wxyz'],
                        'depth':control['evaluation']['insertion']['depth_m']*1000,
                        'tilt':control['evaluation']['insertion']['axis_tilt_deg'],
                        'rgb':control['rgb'],
                        'normal_residual':norm([a-b for a,b in zip(normal,row['hole_detailed_normal_sum_world_n_diagnostic'])])})
    args.output.mkdir(parents=True,exist_ok=True)
    data={'records':records,'peak':max(range(len(records)),key=lambda i:records[i]['nmag']),
          'camera':cfg['camera_position_world_m'],'quat':cfg['camera_orientation_ros_wxyz'],
          'K':cfg['camera_intrinsics'],'run':args.run.name}
    (args.output/'record.js').write_text('const DATA = '+json.dumps(data,separators=(',',':'))+';\n')
    link=args.output/'record'
    if not link.exists():link.symlink_to(args.run.resolve(),target_is_directory=True)
    print('RECORD_VIEW_READY',len(records),len(steps),data['peak'],records[data['peak']]['rmag'])
if __name__=='__main__':main()
