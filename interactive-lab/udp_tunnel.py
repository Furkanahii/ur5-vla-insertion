"""Loopback-only UDP media forwarding inside the authenticated SSH connection."""
import argparse
import os
import socket
import struct
import subprocess
import sys
import threading
import time

def frames(stream):
    while True:
        head=stream.read(4)
        if not head: return
        while len(head)<4:
            part=stream.read(4-len(head))
            if not part: return
            head+=part
        n=struct.unpack('!I',head)[0]
        if n>65535: raise ValueError('Invalid media frame length')
        data=b''
        while len(data)<n:
            part=stream.read(n-len(data))
            if not part: return
            data+=part
        yield data

def send(stream,data):
    stream.write(struct.pack('!I',len(data))+data)
    stream.flush()

p=argparse.ArgumentParser()
p.add_argument('--remote',action='store_true')
p.add_argument('--job')
a=p.parse_args()
if a.remote:
    import resource
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    udp.connect(('127.0.0.1',47998))
    def inbound():
        for data in frames(sys.stdin.buffer):
            try: udp.send(data)
            except OSError: pass
        os._exit(0)
    threading.Thread(target=inbound,daemon=True).start()
    while True:
        try:
            data=udp.recv(65535)
            send(sys.stdout.buffer,data)
        except OSError:
            time.sleep(.05)
else:
    if not a.job or not a.job.isdigit(): p.error('--job required')
    command=['ssh','-T','-S','/tmp/vla-live-control','-o','UserKnownHostsFile=/tmp/vla-audit-known-hosts',
        'hpc-mkaraman@login.valar.ku.edu.tr',
        'srun --jobid='+a.job+' --overlap --unbuffered python3 /scratch/hpc-mkaraman/vla-hpc/interactive-lab/udp_tunnel.py --remote']
    child=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
    udp=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    udp.bind(('127.0.0.1',47998))
    peer=[None]
    counts=[0,0]
    def inbound():
        for data in frames(child.stdout):
            if peer[0]:
                try:
                    udp.sendto(data,('127.0.0.1',peer[0][1]))
                    counts[1]+=1
                except OSError as error:
                    if counts[1]<20: print('UDP_SEND_RETRY',repr(peer[0]),str(error),file=sys.stderr,flush=True)
        print('Remote media tunnel ended',file=sys.stderr,flush=True)
        os._exit(1)
    threading.Thread(target=inbound,daemon=True).start()
    print('MEDIA_TUNNEL_READY 127.0.0.1:47998',flush=True)
    while True:
        data,addr=udp.recvfrom(65535)
        if peer[0]!=addr: print('LOCAL_MEDIA_PEER',repr(addr),flush=True)
        peer[0]=addr
        send(child.stdin,data)
        counts[0]+=1
        if counts[0] in (1,100,1000): print('MEDIA_PACKETS',counts,flush=True)
