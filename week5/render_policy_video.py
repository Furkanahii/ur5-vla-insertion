"""Annotate a recorded learned-policy rollout; source RGB is read only."""
import argparse,json,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('output',type=Path);p.add_argument('--label',default='Learned closed-loop policy');a=p.parse_args()
rows=[json.loads(l) for l in (a.run/'steps.jsonl').open()];summary=json.loads((a.run/'summary.json').read_text())
canvas_width,canvas_height=920,480
font=ImageFont.load_default(size=17);small=ImageFont.load_default(size=13)
process=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','920x480','-r','20','-i','-','-vcodec','libx264','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(a.output)],stdin=subprocess.PIPE)
try:
    for r in rows:
        with Image.open(a.run/r['rgb']) as im:canvas=Image.new('RGB',(canvas_width,canvas_height),'#142539');canvas.paste(im.convert('RGB'),(0,0))
        d=ImageDraw.Draw(canvas);m=r['evaluation']['insertion'];pol=r['policy']
        lines=[('UR5 / OpenVLA-OFT', '#9edcff',font),(a.label,'#f5faff',small),
               (f"Time: {r['time_s']:.2f} s",'white',font),(f"Depth: {m['depth_m']*1000:.2f} mm",'white',font),
               (f"Lateral error: {m['tip_lateral_error_m']*1000:.2f} mm",'white',font),
               (f"Tilt: {m['axis_tilt_deg']:.2f} deg",'white',font),(f"Query at step: {pol['policy_query_step']}",'white',small),
               ('Goal: >=18 mm + alignment','#a5d3e8',small),(f"Result: {'success' if summary['task_success'] else 'criterion not met'}",'#76e3bb' if summary['task_success'] else '#f6b970',font)]
        y=18
        for text,color,f in lines:d.text((650,y),text,fill=color,font=f);y+=38
        process.stdin.write(canvas.tobytes())
finally:
    process.stdin.close()
    if process.wait():raise SystemExit('ffmpeg failed')
