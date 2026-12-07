"""Project recorded world vectors onto separate annotated images; keep training RGB untouched."""
import json,math,hashlib
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from task_math import rotate

def project(point,camera,quat,K):
    q=[quat[0],-quat[1],-quat[2],-quat[3]]
    x,y,z=rotate(q,[a-b for a,b in zip(point,camera)])
    if z<=.001:return None
    return [K[0][0]*x/z+K[0][2],K[1][1]*y/z+K[1][2]]

def arrow(draw,origin,vector,scale,color,camera,quat,K,pad):
    size=math.sqrt(sum(v*v for v in vector))
    if size<1e-5:return
    length=min(.08,scale*size)
    target=[a+v*length/size for a,v in zip(origin,vector)]
    a=project(origin,camera,quat,K);b=project(target,camera,quat,K)
    if a is None or b is None:return
    a=[a[0],a[1]+pad];b=[b[0],b[1]+pad]
    if not all(math.isfinite(x) and abs(x)<1e5 for x in a+b):return
    draw.line([tuple(a),tuple(b)],fill=color,width=3)
    angle=math.atan2(b[1]-a[1],b[0]-a[0]);head=8
    points=[tuple(b),(b[0]-head*math.cos(angle-.5),b[1]-head*math.sin(angle-.5)),(b[0]-head*math.cos(angle+.5),b[1]-head*math.sin(angle+.5))]
    draw.polygon(points,fill=color)

def main(root):
    root=Path(root);cfg=json.loads((root/'config.json').read_text())
    rows=[json.loads(line) for line in (root/'steps.jsonl').read_text().splitlines()]
    source_images=[root/'initial_rgb.png']+sorted((root/'rgb').glob('*.png'))
    before={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_images}
    out=root/'diagnostic-overlays';out.mkdir(exist_ok=True)
    font=ImageFont.load_default()
    frames=[];pad=80
    for row in rows[::3]:
        info=row['evaluation']['joint_wrench'];w=info['incoming_wrench_child_raw'];q=info['tool_quaternion_world_wxyz']
        f=info['normal_force_world_n'];F=rotate(q,w[:3]);T=rotate(q,w[3:])
        with Image.open(root/row['rgb']) as raw:
            image=Image.new('RGB',(raw.width,raw.height+pad),'white');image.paste(raw,(0,pad))
        draw=ImageDraw.Draw(image)
        draw.text((6,5),f"step={row['step']} phase={row['phase']}   depth={row['evaluation']['insertion']['depth_m']*1000:.2f} mm",fill='black',font=font)
        draw.text((6,21),'GREEN: normal contact resultant at TCP (illustrative origin, not measured contact point)',fill='#167541',font=font)
        draw.text((6,37),'RED: raw joint reaction force at mount; BLUE: raw joint moment vector at mount',fill='black',font=font)
        draw.text((6,53),f"Normal [N]: {f[0]:+.2f}, {f[1]:+.2f}, {f[2]:+.2f}  | Joint moment [Nm]: {T[0]:+.3f}, {T[1]:+.3f}, {T[2]:+.3f}",fill='black',font=font)
        for origin,vector,scale,color in [(info['tcp_position_world_m'],f,.005,'#16a05a'),(info['anchor_position_world_m'],F,.005,'#d43b35'),(info['anchor_position_world_m'],T,.1,'#286acc')]:
            arrow(draw,origin,vector,scale,color,cfg['camera_position_world_m'],cfg['camera_orientation_ros_wxyz'],cfg['camera_intrinsics'],pad)
        image.save(out/f"{row['step']:04d}.png");frames.append(image)
    frames[0].save(root/'force-vectors.gif',save_all=True,append_images=frames[1:],duration=150,loop=0)
    (out/'visualization.json').write_text(json.dumps({'source':'saved poses/wrenches and raw RGB; no extra simulation',
        'training_rgb_modified':False,'normal_origin':'TCP for illustration; not measured contact point',
        'joint_origin':'mount anchor','force_scale_m_per_n':.005,'moment_scale_m_per_nm':.1,'max_arrow_m':.08,
        'external_contact_wrench_validated':False,'frame_count':len(frames)},indent=2)+'\n')
    after={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source_images}
    if before!=after:raise RuntimeError('Raw training images changed during annotation')
    (out/'raw_image_sha256.json').write_text(json.dumps(before,indent=2)+'\n')
    print('VECTOR_OVERLAYS_WRITTEN',str(root/'force-vectors.gif'))

if __name__=='__main__':
    import sys
    main(sys.argv[1])
