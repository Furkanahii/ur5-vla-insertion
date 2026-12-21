"""Runs on the compute node (srun): copies bytes between stdin/stdout and the editor's private Unix socket."""
import os, socket, sys, threading
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1])
def up():
    while True:
        data = os.read(0, 65536)
        if not data: os._exit(0)
        s.sendall(data)
threading.Thread(target=up, daemon=True).start()
while True:
    data = s.recv(262144)
    if not data: break
    view = memoryview(data)
    while view: view = view[os.write(1, view):]
