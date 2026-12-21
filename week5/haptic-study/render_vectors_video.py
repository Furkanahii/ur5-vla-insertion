"""Render all recorded camera frames with same-step resultant vector overlays."""
import argparse,json,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))
from overlay_vectors import arrow

p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
config=json.loads((args.run/'config.json').read_text())
rows=[json.loads(l) for l in (args.run/'steps.jsonl').open()]
physics=[json.loads(l) for l in (args.run/'physics_contact.jsonl').open()]
last={r['control_step']:r for r in physics}
process=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','920x480','-r','20','-i','-','-vcodec','libx264','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(args.output)],stdin=subprocess.PIPE)
font=ImageFont.load_default(size=16);small=ImageFont.load_default(size=13)
colors=['#42bdff','#ffb33c','#f46cf7']
try:
    for r in rows:
        sample=last[r['step']];f=sample['hole_normal_force_world_n'];t=sample['hole_tangential_force_world_n'];total=[x+y for x,y in zip(f,t)]
        with Image.open(args.run/r['rgb']) as im:
            canvas=Image.new('RGB',(920,480),'#142539');canvas.paste(im.convert('RGB'),(0,0))
        d=ImageDraw.Draw(canvas);origin=r['evaluation']['tool_tip_world_m']
        for v,color in zip([f,t,total],colors):
            arrow(d,origin,v,.006,color,config['camera_position_world_m'],config['camera_orientation_ros_wxyz'],config['camera_intrinsics'],0)
        d.text((650,12),'UR5 rigid contact',fill='white',font=font)
        d.text((650,38),f"t={sample['time_s']:.3f} s, {r['phase']}",fill='#a6dfff',font=small)
        y=72
        for label,v,color in zip(['Normal','Tangential','Resultant'],[f,t,total],colors):
            norm=sum(x*x for x in v)**.5;d.text((650,y),f"{label}: {norm:.3f} N",fill=color,font=font)
            d.text((650,y+23),f"X={v[0]:+.3f} Y={v[1]:+.3f} Z={v[2]:+.3f}",fill=color,font=small);y+=75
        d.text((650,y),f"Depth {r['evaluation']['insertion']['depth_m']*1000:.2f} mm",fill='white',font=font)
        d.text((650,y+35),'Arrows at peg tip; illustrative origin.',fill='#bdcbd9',font=small)
        d.text((650,y+58),'Camera & final physics sample / step.',fill='#bdcbd9',font=small)
        process.stdin.write(canvas.tobytes())
finally:
    process.stdin.close()
    if process.wait():raise SystemExit('ffmpeg failed')
