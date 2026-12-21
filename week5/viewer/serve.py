"""Local-only review server with optional VALAR live snapshot polling."""
import argparse
import json
from pathlib import Path
import subprocess
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import shlex

parser=argparse.ArgumentParser()
parser.add_argument('--job',type=int)
parser.add_argument('--port',type=int,default=8879)
parser.add_argument('--study',choices=('haptic-study','haptic-dynamic'),default='haptic-study')
args=parser.parse_args()
directory=Path(__file__).resolve().parent
snapshot=None
if args.job:
    def follow():
        global snapshot
        path=f'/scratch/hpc-mkaraman/vla-hpc/haptic-dec21/{args.study}/runs/{args.job}/live.json'
        script='import os,time,sys; from pathlib import Path\np=Path(sys.argv[1]); last=0\nfor _ in range(3600):\n try:\n  m=p.stat().st_mtime_ns\n  if m!=last:\n   print(p.read_text(),flush=True);last=m\n except FileNotFoundError: pass\n time.sleep(.5)'
        remote='python3 -u -c '+shlex.quote(script)+' '+shlex.quote(path)
        command=['ssh','-S','/tmp/vla-dec21-control','-o','BatchMode=yes','-o','UserKnownHostsFile=/tmp/vla-dec21-known-hosts','-o','ConnectTimeout=8','hpc-mkaraman@login.valar.ku.edu.tr',remote]
        try:
            with subprocess.Popen(command,stdout=subprocess.PIPE,text=True) as process:
                for line in process.stdout:
                    try:
                        data=json.loads(line);data['received_local_time']=time.time();data['job']=args.job
                        snapshot=json.dumps(data).encode()
                    except ValueError: pass
        except OSError: pass
    threading.Thread(target=follow,daemon=True).start()
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(directory),**kw)
    def do_GET(self):
        if self.path=='/live.json':
            body=snapshot or b'{}'
            self.send_response(200 if snapshot else 503);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        else:super().do_GET()
    def log_message(self,*args):pass
print(f'http://127.0.0.1:{args.port}/',flush=True)
ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
