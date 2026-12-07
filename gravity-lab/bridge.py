"""Read the live job or pass one allowlisted command through shared storage."""
import json
import os
import sys
import time
import uuid
from pathlib import Path

COMMANDS = {'on', 'off', 'comp', 'reset', 'warmup', 'joint_hold', 'plus_x', 'minus_x', 'ik_hold'}
job, command = sys.argv[1:]
if not job.isdecimal() or command not in COMMANDS | {'status'}:
    raise SystemExit('Invalid job or command')
session = Path(__file__).resolve().parent / 'sessions' / job
status = session / 'status.json'
if not status.is_file():
    print(json.dumps({'error': 'GPU oturumu açılıyor. Durumu yeniden kontrol et.'}))
elif command == 'status':
    print(status.read_text())
else:
    name = uuid.uuid4().hex + '.json'
    pending = session / 'requests' / name
    temporary = pending.with_suffix('.tmp')
    temporary.write_text(json.dumps({'command': command}))
    os.replace(temporary, pending)
    response = session / 'replies' / name
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if response.is_file():
            print(response.read_text())
            response.unlink()
            break
        time.sleep(.12)
    else:
        print(json.dumps({'error': 'GPU cevabı zaman aşımına uğradı. Durumu kontrol et.'}))
