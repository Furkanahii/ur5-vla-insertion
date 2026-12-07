import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

D = Path(__file__).resolve().parent
HOST = '127.0.0.1'
PORT = 8775
JOB = sys.argv[1] if len(sys.argv)>1 else None
if JOB is not None and not JOB.isdecimal():
    raise SystemExit('Pass a numeric Slurm job ID.')
allowed = {'on','off','comp','reset','warmup','joint_hold','plus_x','minus_x','ik_hold'}
files = {
    '/': (D/'index.html', 'text/html; charset=utf-8'),
    '/records.json': (D/'media/records.json', 'application/json'),
    '/gravity.mp4': (D/'media/UR5_yercekim_kapali_acik_telafili_30mm_X_karsilastirma.mp4', 'video/mp4'),
}
lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, media_type, body, extra=None):
        self.send_response(code)
        self.send_header('Content-Type', media_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control','no-store')
        for k,v in (extra or {}).items():
            self.send_header(k,v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):
            pass

    def live(self, command):
        if JOB is None:
            result = {'error':'Canlı GPU oturumu bağlı değil. Kayıt inceleme bölümü kullanılabilir.'}
        else:
            try:
                with lock:
                    response = subprocess.run(
                        ['ssh','-S',os.environ.get('VLA_SSH_CONTROL','/tmp/vla-week4-control'),'-o','BatchMode=yes','-o','ConnectTimeout=5',
                         'hpc-mkaraman@login.valar.ku.edu.tr','python3',
                         '/scratch/hpc-mkaraman/vla-hpc/gravity-lab/bridge.py', JOB, command],
                        check=True,capture_output=True,text=True,timeout=45,
                    )
                result = json.loads(response.stdout)
                result['job'] = JOB
            except (subprocess.SubprocessError,ValueError):
                result = {'error':'VALAR bağlantısı yanıt vermiyor. Kayıtlar aşağıda açılabilir.'}
        self.reply(200,'application/json',json.dumps(result,ensure_ascii=False).encode())

    def do_GET(self):
        if self.path=='/live':
            return self.live('status')
        item = files.get(self.path)
        if not item:
            return self.send_error(404)
        path,media_type = item
        data = path.read_bytes()
        byte_range = self.headers.get('Range') if self.path=='/gravity.mp4' else None
        if byte_range:
            try:
                first,last = byte_range.removeprefix('bytes=').split('-',1)
                start = int(first)
                end = min(int(last) if last else len(data)-1,len(data)-1)
                assert 0<=start<=end
            except (AssertionError,ValueError):
                return self.send_error(416)
            return self.reply(206,media_type,data[start:end+1],
                              {'Content-Range':f'bytes {start}-{end}/{len(data)}','Accept-Ranges':'bytes'})
        self.reply(200,media_type,data,{'Accept-Ranges':'bytes'} if self.path=='/gravity.mp4' else None)

    def do_POST(self):
        command = self.path.removeprefix('/live/')
        if (not self.path.startswith('/live/') or command not in allowed
                or self.headers.get('Host')!=f'{HOST}:{PORT}'
                or self.headers.get('X-Gravity-Lab')!='manual'):
            return self.send_error(403)
        self.live(command)

    def log_message(self,*args):
        pass


if __name__=='__main__':
    print(f'http://{HOST}:{PORT}/',flush=True)
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
