"""Copy the login node's existing desktop dependencies into the user workspace."""
import os
from pathlib import Path
import re
import shutil
import subprocess
root=Path('/scratch/hpc-mkaraman/vla-hpc/interactive-lab/bin')
(root/'lib').mkdir(parents=True,exist_ok=True)
for name in ['Xvnc','xkbcomp']:
    shutil.copy2('/usr/bin/'+name,str(root/name))
    env=dict(os.environ)
    env.pop('LD_LIBRARY_PATH',None)
    out=subprocess.check_output(['ldd','/usr/bin/'+name],env=env).decode()
    for line in out.splitlines():
        m=re.search(r'=> (/\S+)',line)
        if not m: continue
        src=Path(m.group(1))
        if src.name in ['libc.so.6','libdl.so.2','libpthread.so.0','libm.so.6','librt.so.1']: continue
        shutil.copyfile(str(src.resolve()),str(root/'lib'/src.name))
if not (root/'xkb').exists(): shutil.copytree('/usr/share/X11/xkb',str(root/'xkb'),symlinks=True)
print('Desktop dependencies prepared in user workspace.')
