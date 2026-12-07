#!/bin/bash -l
#SBATCH --job-name=week4-backup
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --output=/scratch/hpc-mkaraman/vla-hpc/week4-backup-%j.log
set -euo pipefail
root=/scratch/hpc-mkaraman/vla-hpc
backup="/home/$USER/research-backups"
mkdir -p "$backup"
archive="$backup/week4-complete-$SLURM_JOB_ID.tar.gz"
tar --exclude='*/runtime' --exclude='*/.runtime' --exclude='*/__pycache__' \
 -czf "$archive.partial" -C "$root" angle-study soft-contact-week4 soft-contact-refined week4-audit-2026-12-07 week4-canonical
gzip -t "$archive.partial"
tar -tzf "$archive.partial" > "$archive.contents.txt"
grep -q 'soft-contact-week4/studies/.*/results.json' "$archive.contents.txt"
grep -q 'soft-contact-week4/runs/2160592_15/summary.json' "$archive.contents.txt"
mv "$archive.partial" "$archive"
sha256sum "$archive" > "$archive.sha256"
sha256sum -c "$archive.sha256"
"$root/.runtime/env/bin/python" - "$archive" "$root/week4-audit-2026-12-07/backup_receipt.json" <<'PY'
import hashlib,json,sys
from pathlib import Path
path=Path(sys.argv[1]);sha=hashlib.sha256()
with path.open('rb') as stream:
 for block in iter(lambda:stream.read(1024*1024),b''):sha.update(block)
result={'archive':str(path),'bytes':path.stat().st_size,'sha256':sha.hexdigest(),'gzip_crc_verified':True,'tar_listing_verified':True,'raw_angle_and_soft_runs_included':True,'runtime_dependencies_excluded':True}
text=json.dumps(result,indent=2)+'\n'
Path(sys.argv[2]).write_text(text)
Path(str(path)+'.receipt.json').write_text(text)
print(text)
PY
