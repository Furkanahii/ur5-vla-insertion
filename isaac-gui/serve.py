"""Show the remote Isaac Sim editor in a local browser tab: python3 serve.py SLURM_JOB_ID, then open http://127.0.0.1:8791

Uses the already authorized SSH control connection; the page is reachable only from this computer.
VLA_SSH_HOST, VLA_SSH_CONTROL and VLA_SSH_KNOWN_HOSTS override the connection; VLA_GUI_REMOTE the remote folder.
"""
import asyncio, http, os, struct, sys
from pathlib import Path
from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.http11 import Response

JOB = sys.argv[1]; assert JOB.isdigit()
PORT = int(os.environ.get('PORT', 8791)); HERE = Path(__file__).parent
E = os.environ.get
SSH = ['ssh', '-T', '-C', '-S', E('VLA_SSH_CONTROL', '/tmp/vla-dec21-control'), '-o', 'BatchMode=yes', '-o', 'UserKnownHostsFile=' + E('VLA_SSH_KNOWN_HOSTS', '/tmp/vla-dec21-known-hosts'), E('VLA_SSH_HOST')]
assert SSH[-1], 'Set VLA_SSH_HOST=user@login-node'
REMOTE = f'srun --jobid={JOB} --overlap --unbuffered --ntasks=1 python3 {E("VLA_GUI_REMOTE", "/scratch/$USER/vla-hpc/isaac-gui")}/bridge.py /tmp/isaac-gui-$USER-{JOB}/s'
HOSTS = {f'127.0.0.1:{PORT}', f'localhost:{PORT}'}


def page(connection, request):
    if request.headers.get('Host') not in HOSTS: return connection.respond(http.HTTPStatus.FORBIDDEN, 'forbidden\n')
    if request.path == '/ws': return None
    if request.path != '/': return connection.respond(http.HTTPStatus.NOT_FOUND, 'not found\n')
    body = (HERE / 'viewer.html').read_bytes()
    return Response(200, 'OK', Headers({'Content-Type': 'text/html; charset=utf-8', 'Content-Length': str(len(body)), 'Cache-Control': 'no-store'}), body)


current = None


async def session(ws):
    global current  # One viewer at a time; a new tab takes over and the old one is told not to reconnect.
    old, current = current, ws
    if old: await old.close(4001, 'taken over')
    p = await asyncio.create_subprocess_exec(*SSH, REMOTE, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=2 ** 24)
    async def down():
        while True:
            n, = struct.unpack('!I', await p.stdout.readexactly(4))
            await ws.send(await p.stdout.readexactly(n))
    async def up():
        async for message in ws:
            p.stdin.write(message.encode() + b'\n'); await p.stdin.drain()
    tasks = [asyncio.create_task(down()), asyncio.create_task(up())]
    try: await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks: t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if p.returncode is None: p.terminate()


async def main():
    async with serve(session, '127.0.0.1', PORT, process_request=page, origins=['http://' + h for h in HOSTS], compression=None):
        print(f'http://127.0.0.1:{PORT}', flush=True)
        await asyncio.Future()

asyncio.run(main())
