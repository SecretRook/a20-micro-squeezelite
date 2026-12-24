import pathlib
import shutil

BASE = pathlib.Path(r'C:\Users\Phil\AppData\Local\Temp\opencode\a20-squeezelite')
SRC = BASE / 'A20-OLinuXino-bookworm-minimal-20261125-115700.img'
ROOT = BASE / 'rootfs.img'
OUT = BASE / 'a20-micro-squeezelite.img'

OFFSET = 10485760  # partition start from MBR
HEADER = OFFSET    # keep the original U-Boot/MBR area intact

out_size = OFFSET + ROOT.stat().st_size

with SRC.open('rb') as src, ROOT.open('rb') as root, OUT.open('wb') as out:
    out.truncate(out_size)
    out.seek(0)
    shutil.copyfileobj(src, out, HEADER)
    out.seek(OFFSET)
    shutil.copyfileobj(root, out, 1024 * 1024)

print('final image:', OUT, OUT.stat().st_size)
