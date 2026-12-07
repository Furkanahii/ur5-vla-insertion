"""Audit historical runs and create a synchronized video from real RGB frames."""
import json
import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
PILOT = Path(os.environ.get('UR5_PILOT_RUNS', str(ROOT.parent / 'ur5-pilot/runs')))
OUT = ROOT / 'media'
CASES = {
    '2025274_4': 'Yerçekimi açık · telafi yok',
    '2025262_5': 'Yerçekimi kapalı',
    '2025430': 'Yerçekimi açık · telafi var',
    '2025274_0': 'Yerçekimi açık · eklemleri sabit hedefte tut',
    '2025274_2': 'Yerçekimi açık · IK ile sabit poz',
}

def audit():
    result = {}
    for run, name in CASES.items():
        folder = PILOT / run
        conf = json.loads((folder / 'config.json').read_text())
        summary = json.loads((folder / 'summary.json').read_text())
        rows = [json.loads(line) for line in (folder / 'steps.jsonl').read_text().splitlines()]
        assert len(rows) == summary['frame_count'] == 50
        assert (conf['physics_hz'], conf['control_hz'], conf['warmup_steps']) == (60, 20, 12)
        assert conf['wrist_body'] == 'wrist_3_link'
        initial = [x*1000 for x in summary['initial_wrist_position_base_m']]
        before = [x*1000 for x in summary['wrist_position_before_warmup_base_m']]
        samples = []
        for i, row in enumerate(rows):
            target = [x*1000 for x in row['target_position_base_m']]
            measured = [x*1000 for x in row['wrist_position_base_m']]
            assert row['step']==i and abs(row['time_s']-(i+1)/20)<1e-8
            assert abs(target[2]-initial[2])<1e-6
            assert (folder / row['rgb']).is_file()
            samples.append({'t': row['time_s'], 'x': measured[0], 'z': measured[2],
                            'target_x': target[0], 'target_z': target[2]})
        assert abs(samples[-1]['z']-summary['final_wrist_position_base_m'][2]*1000)<1e-6
        command_x = samples[-1]['target_x'] - initial[0]
        assert abs(command_x - (30 if conf['motion']=='x' else 0)) < 1e-5
        max_z = max(abs(s['z']-s['target_z']) for s in samples)
        assert abs(max_z-summary['tracking_metrics']['max_abs_tracking_error_xyz_m'][2]*1000)<1e-5
        result[run] = {'title':name,'before':before,'initial':initial,'samples':samples,
                       'final_z':samples[-1]['z'],'peak_z_error':max_z,'command_x':command_x,
                       'warmup_drop':before[2]-initial[2],'motion_drop':initial[2]-samples[-1]['z'],
                       'total_drop':before[2]-samples[-1]['z']}
    return result


def video(records):
    ffmpeg = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
    font = '/System/Library/Fonts/Supplemental/Arial.ttf'
    title = ImageFont.truetype(font, 24)
    detail = ImageFont.truetype(font, 19)
    caption = ImageFont.truetype(font, 18)
    output = OUT / 'UR5_yercekim_kapali_acik_telafili_30mm_X_karsilastirma.mp4'
    selected = ('2025274_4','2025262_5','2025430')
    # Keep all 50 original recorded frames per run. Display at half the sim rate.
    with subprocess.Popen([ffmpeg,'-hide_banner','-loglevel','error','-y','-f','rawvideo',
                           '-pix_fmt','rgb24','-s','1440x502','-r','10','-i','-','-an','-c:v','libx264',
                           '-pix_fmt','yuv420p','-crf','20','-movflags','+faststart',str(output)],
                          stdin=subprocess.PIPE) as enc:
        for i in range(50):
            frame = Image.new('RGB',(1440,502),'#132931')
            draw = ImageDraw.Draw(frame)
            for panel, run in enumerate(selected):
                r=records[run]
                v=r['samples'][i]
                x=panel*480
                with Image.open(PILOT/run/f'rgb/{i:04}.png') as image:
                    frame.paste(image.convert('RGB').resize((480,360),Image.Resampling.LANCZOS),(x,94))
                draw.text((x+16,12),r['title'],font=title,fill='white')
                draw.text((x+16,50), f"Z: {r['before'][2]:.2f} → {r['initial'][2]:.2f} mm (ısınma)",font=detail,fill='#a8e8d4')
                draw.text((x+16,468),f"t={v['t']:.2f} s   Z: {v['z']:.2f} mm   Hedef: {v['target_z']:.2f} mm",
                          font=caption,fill='white')
            enc.stdin.write(frame.tobytes())
        enc.stdin.close()
        assert enc.wait()==0
    print(output)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    records=audit()
    (OUT/'records.json').write_text(json.dumps(records,ensure_ascii=False)+'\n')
    video(records)
