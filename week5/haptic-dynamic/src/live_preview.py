"""Publish one atomic annotated camera frame and the identical physics sample."""
import base64
import io
import json
from PIL import ImageDraw, ImageFont
from overlay_vectors import arrow

def publish_preview(output, frame, sample, config):
    image=frame.copy()
    draw=ImageDraw.Draw(image)
    font=ImageFont.load_default()
    origin=sample['tcp_position_world_m']
    colors=['#34bbff','#ffb33c','#e84bf4']
    keys=['hole_normal_force_world_n','hole_tangential_force_world_n','resultant_contact_force_world_n']
    for key,color in zip(keys,colors):
        arrow(draw,origin,sample[key],.006,color,config['camera_position_world_m'],
              config['camera_orientation_ros_wxyz'],config['camera_intrinsics'],0)
    draw.rectangle((0,0,640,104),fill='#101b2c')
    draw.text((8,4),f"t={sample['time_s']:.3f} s | {sample['phase']} | arrows at peg tip (illustrative origin)",font=font,fill='white')
    for i,(label,key,color) in enumerate(zip(['Normal','Tangential','Resultant'],keys,colors)):
        f=sample[key]
        draw.text((8,22+i*18),f"{label}: X {f[0]:+.3f}  Y {f[1]:+.3f}  Z {f[2]:+.3f}   [N]",fill=color,font=font)
    if "external_torque_tip_tcp_nm" in sample:
        t=sample["external_torque_tip_tcp_nm"]
        draw.text((8,77),f"Tip torque estimate [Nm]: X {t[0]:+.4f} Y {t[1]:+.4f} Z {t[2]:+.4f}",fill="#a5efd5",font=font)
    data=io.BytesIO();image.save(data,format='JPEG',quality=80)
    record={'sample':sample,'image_jpeg_base64':base64.b64encode(data.getvalue()).decode('ascii'),
            'force_frame':'world / aligned hole axes','arrow_origin':'measured peg tip, illustrative'}
    temp=output/'live.tmp'
    temp.write_text(json.dumps(record,allow_nan=False))
    temp.replace(output/'live.json')
