import io
import tarfile
import pathlib

import pytsk3

WORK = pathlib.Path(r'C:\Users\Phil\AppData\Local\Temp\opencode\a20-squeezelite')
IMG = WORK / 'A20-OLinuXino-bookworm-minimal-20261125-115700.img'
OUT = WORK / 'rootfs.tar.gz'
SQ = WORK / 'squeezelite' / 'extract' / 'squeezelite'
PCP_ASSETS = WORK / 'pcp-assets'
WEB = WORK / 'web'

ROOT_PASSWORD_HASH = '$6$2n94IUGV2EW2lUHd$gleeUMzLsnG0Nz9LY62.cY2pdsUjzScscKiFjhCSZ9ex.ohNl4ETxt0slSGVozodLBwEeGXRj7fNzVcXcGDh.0'  # 'a20micro'

etc_default = '''# Defaults for squeezelite (A20-OLinuXino-MICRO player)
# Managed by the A20 MICRO web UI (/var/www/squeezelite/cgi-bin)

# Player name shown in LMS
SL_NAME="A20-Micro"

# ALSA output device
SL_SOUNDCARD="plughw:CARD=sun4icodec,DEV=0"

# Lyrion Media Server
SB_SERVER_IP="10.1.1.30"

# Extra squeezelite options (built by the Tweaks page; editable on Squeezelite Settings)
SB_EXTRA_ARGS="-a 80:4::1:"

# Tweaks fields (source of SB_EXTRA_ARGS above)
ALSA_BUFFER="80"
ALSA_PERIOD="4"
SL_MAXRATE=""
SL_CODECS=""
SL_LOGLEVEL=""
'''

systemd_unit = '''[Unit]
Description=Squeezelite audio player
After=network-online.target
Wants=network-online.target
RequiresMountsFor=/boot

[Service]
Type=simple
EnvironmentFile=/etc/default/squeezelite
ExecStart=/usr/local/bin/slstart.sh
Restart=always
RestartSec=5
User=root

[Install]
WantedBy=multi-user.target
'''

web_unit = '''[Unit]
Description=Squeezelite web setup page
After=network.target
Wants=network.target

[Service]
Type=simple
ExecStart=/usr/bin/busybox httpd -f -p 80 -h /var/www/squeezelite
Restart=always
RestartSec=3
User=root

[Install]
WantedBy=multi-user.target
'''

index_html = '''<!DOCTYPE html>
<html lang="en-US">
<head>
 <meta charset="UTF-8">
 <meta http-equiv="refresh" content="1;url=/cgi-bin/main.cgi">
 <script>
 window.location.href = "/cgi-bin/main.cgi";
 </script>
 <title>A20 MICRO Squeezelite</title>
</head>
<body>
</body>
</html>
'''

version_text = '''A20 MICRO Squeezelite image 4 (2026-12-24)
Base: Olimex A20-OLinuXino Debian Bookworm minimal 20261125
UI: pCP-style CGI pages (pcp_lib.sh) on busybox httpd
Fixes in image 4 (web UI): meta-refresh redirects everywhere (busybox httpd
sends CGI Location: as 200 -> white screens), Main page action handlers now
run AFTER config load (transport/volume/mute buttons were silent no-ops),
mute/unmute buttons + (muted) state via LMS "mixer muting", diagnostics
summary is a real overview, Tweaks device list shows descriptions one per
line (squeezelite 2.x format), extra-args help + Restore default, LMS IP
links to http://IP:9000/, muted-green header banner (L7), status bar shows
LMS server + connected state on Main/Squeezelite pages, HDMI boot banner
shows player name + "LMS <ip>: connected/unreachable" (with retry),
Expand-rootfs button on Main (grows partition + ext4 to fill the card).
Fixes in image 4 (boot): boot the MICRO FIT config (U-Boot default was LIME
whose DTB has the analog codec disabled - no sound card), fstab points at
/dev/mmcblk0p1, root filesystem writable, status shows one word.
Fixes in image 3: forced sun4i-codec load, SSH root login enabled,
HDMI console IP banner (ipshow.service), squeezelite update button,
static IP page with DHCP rollback safety.
'''

uenv_txt = '''# A20 MICRO Squeezelite player - u-boot env overrides
# boot_config FORCES the FIT configuration for THIS board. Without it U-Boot
# falls back to config-7739 (LIME) because the A20 MICRO has no detection
# EEPROM - and the LIME DTB has the analog codec DISABLED (no sound card).
boot_config=config-4614

# Overlays (none used)
fdtoverlays=
'''


def fs_read(path: str) -> bytes:
    f = fs.open(path)
    meta = f.info.meta
    return f.read_random(0, meta.size)


def patch_shadow(data: bytes) -> bytes:
    text = data.decode('utf-8', 'replace')
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if line.startswith('root:'):
            fields = line.split(':')
            fields[1] = ROOT_PASSWORD_HASH
            lines[i] = ':'.join(fields)
            break
    return '\n'.join(lines).encode()


def patch_sshd(data: bytes) -> bytes:
    text = data.decode('utf-8', 'replace')
    kept = []
    for line in text.split('\n'):
        stripped = line.strip()
        if stripped.startswith('PermitRootLogin') or stripped.startswith('PasswordAuthentication'):
            continue  # drop active occurrences; sshd uses first-value-wins
        kept.append(line)
    kept.append('')
    kept.append('# Added by A20 image build 3')
    kept.append('PermitRootLogin yes')
    kept.append('PasswordAuthentication yes')
    return '\n'.join(kept).encode()


def patch_modules(data: bytes) -> bytes:
    text = data.decode('utf-8', 'replace')
    if 'sun4i-codec' in text:
        return data
    if not text.endswith('\n'):
        text += '\n'
    text += '# Analog audio codec (no udev coldplug on this image)\nsun4i-codec\n'
    return text.encode()


def patch_fstab(data: bytes) -> bytes:
    # The Olimex image's fstab references the ORIGINAL rootfs UUID, which no
    # longer exists after mke2fs creates our new rootfs -> boot-time rw remount
    # fails and root stays read-only (config saves break). Point at the device.
    text = data.decode('utf-8', 'replace')
    text = text.replace(
        'UUID=86c76014-45a1-4f19-9b1e-1d150ba6444c',
        '/dev/mmcblk0p1')
    return text.encode()


def safe_name(name: str) -> str:
    return name.lstrip('/')


class TskReader:
    def __init__(self, fobj, size):
        self.fobj = fobj
        self.size = size
        self.pos = 0

    def read(self, size=-1):
        if size < 0:
            size = self.size - self.pos
        if size <= 0:
            return b''
        size = min(size, self.size - self.pos)
        if size <= 0:
            return b''
        data = self.fobj.read_random(self.pos, size)
        self.pos += len(data)
        return data

    def seek(self, offset, whence=0):
        if whence == 0:
            self.pos = offset
        elif whence == 1:
            self.pos += offset
        elif whence == 2:
            self.pos = self.size + offset
        return self.pos

    def tell(self):
        return self.pos

    def close(self):
        pass


def add_entry(tf: tarfile.TarFile, entry, path: str, read: bool = True):
    meta = entry.info.meta
    name = safe_name(path)
    if name in ('', '.'):
        return
    mode = meta.mode & 0o7777
    uid = meta.uid
    gid = meta.gid
    mtime = meta.mtime
    mtype = meta.type
    link = getattr(meta, 'link', None)
    if link is not None:
        link = link.decode('utf-8', 'replace') if isinstance(link, bytes) else str(link)
    if mtype == pytsk3.TSK_FS_META_TYPE_DIR:
        info = tarfile.TarInfo(name)
        info.type = tarfile.DIRTYPE
        info.mode = mode
        info.uid = uid
        info.gid = gid
        info.mtime = mtime
        tf.addfile(info)
        return
    if mtype == pytsk3.TSK_FS_META_TYPE_LNK:
        info = tarfile.TarInfo(name)
        info.type = tarfile.SYMTYPE
        info.mode = mode
        info.uid = uid
        info.gid = gid
        info.mtime = mtime
        info.linkname = link or ''
        tf.addfile(info, io.BytesIO(b''))
        return
    if mtype == pytsk3.TSK_FS_META_TYPE_REG:
        info = tarfile.TarInfo(name)
        info.type = tarfile.REGTYPE
        info.mode = mode
        info.uid = uid
        info.gid = gid
        info.mtime = mtime
        info.size = meta.size
        fobj = fs.open(path)
        reader = TskReader(fobj, meta.size)
        if read:
            tf.addfile(info, reader)
        else:
            tf.addfile(info)
        return
    # Ignore char/block/fifo/socket for now.


def walk(path: str):
    try:
        entry = fs.open(path)
    except Exception:
        return
    add_entry(tf, entry, path)
    try:
        d = fs.open_dir(path)
    except Exception:
        return
    for e in d:
        name = e.info.name.name.decode('utf-8', 'replace') if e.info.name else None
        if not name or name in ('.', '..'):
            continue
        child = (path.rstrip('/') + '/' + name).lstrip('/')
        walk('/' + child)


def add_dir(path: str, mode: int = 0o755):
    name = safe_name(path)
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.mtime = 0
    tf.addfile(info)


def add_from_bytes(path: str, data: bytes, mode: int):
    name = safe_name(path)
    info = tarfile.TarInfo(name)
    info.type = tarfile.REGTYPE
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.mtime = 0
    info.size = len(data)
    tf.addfile(info, io.BytesIO(data))


def add_from_file(path: str, src: pathlib.Path, mode: int):
    add_from_bytes(path, src.read_bytes(), mode)


def add_symlink(path: str, target: str):
    name = safe_name(path)
    info = tarfile.TarInfo(name)
    info.type = tarfile.SYMTYPE
    info.mode = 0o777
    info.uid = 0
    info.gid = 0
    info.mtime = 0
    info.linkname = target
    tf.addfile(info, io.BytesIO(b''))


img_info = pytsk3.Img_Info(str(IMG))
fs = pytsk3.FS_Info(img_info, offset=10485760)

shadow_patched = patch_shadow(fs_read('/etc/shadow'))
sshd_patched = patch_sshd(fs_read('/etc/ssh/sshd_config'))
modules_patched = patch_modules(fs_read('/etc/modules'))
fstab_patched = patch_fstab(fs_read('/etc/fstab'))

OUT.unlink(missing_ok=True)
with tarfile.open(OUT, mode='w:gz', compresslevel=6) as tf:
    root = fs.open('/')
    add_entry(tf, root, '/')
    walk('/')

    # --- directory skeleton for the overlay
    add_dir('/var/www')
    add_dir('/var/www/squeezelite')
    add_dir('/var/www/squeezelite/cgi-bin')
    add_dir('/var/www/squeezelite/css')
    add_dir('/var/www/squeezelite/images')
    add_dir('/usr/local/bin')
    add_dir('/etc/systemd/system/multi-user.target.wants')
    add_dir('/etc/systemd/system/getty.target.wants')

    # --- patched base files (replaces the walked originals)
    add_from_bytes('/etc/shadow', shadow_patched, 0o600)
    add_from_bytes('/etc/ssh/sshd_config', sshd_patched, 0o644)
    add_from_bytes('/etc/modules', modules_patched, 0o644)
    add_from_bytes('/etc/fstab', fstab_patched, 0o644)
    add_from_bytes('/etc/default/squeezelite', etc_default.encode(), 0o644)
    add_from_bytes('/etc/a20-image-version', version_text.encode(), 0o644)
    add_from_bytes('/boot/uEnv.txt', uenv_txt.encode(), 0o644)

    # --- services
    add_from_bytes('/etc/systemd/system/squeezelite.service', systemd_unit.encode(), 0o644)
    add_from_bytes('/etc/systemd/system/squeezelite-web.service', web_unit.encode(), 0o644)
    add_from_file('/etc/systemd/system/ipshow.service', WEB / 'ipshow.service', 0o644)

    # --- programs
    add_from_file('/usr/bin/squeezelite', SQ, 0o755)
    add_from_file('/usr/local/bin/slstart.sh', WORK / 'slstart.sh', 0o755)
    add_from_file('/usr/local/bin/slupdate.sh', WEB / 'slupdate.sh', 0o755)
    add_from_file('/usr/local/bin/ipissue.sh', WEB / 'ipissue.sh', 0o755)

    # --- web UI
    add_from_bytes('/var/www/squeezelite/index.html', index_html.encode(), 0o644)
    add_from_file('/var/www/squeezelite/css/piCorePlayer.css', PCP_ASSETS / 'css' / 'piCorePlayer.css', 0o644)
    add_from_file('/var/www/squeezelite/css/pCP_widths.css', PCP_ASSETS / 'css' / 'pCP_widths.css', 0o644)
    add_from_file('/var/www/squeezelite/css/Dark.css', PCP_ASSETS / 'css' / 'Dark.css', 0o644)
    add_from_file('/var/www/squeezelite/images/olimex-header.jpg', WEB / 'olimex-header.jpg', 0o644)
    add_from_file('/var/www/squeezelite/cgi-bin/pcp_lib.sh', WEB / 'pcp_lib.sh', 0o644)
    for page in ('main.cgi', 'squeezelite.cgi', 'tweaks.cgi', 'network.cgi',
                 'diagnostics.cgi', 'about.cgi', 'index.cgi'):
        add_from_file(f'/var/www/squeezelite/cgi-bin/{page}', WEB / page, 0o755)

    # --- enablement symlinks
    add_symlink('/etc/systemd/system/multi-user.target.wants/squeezelite.service',
                '/etc/systemd/system/squeezelite.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/squeezelite-web.service',
                '/etc/systemd/system/squeezelite-web.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/ipshow.service',
                '/etc/systemd/system/ipshow.service')
    add_symlink('/etc/systemd/system/getty.target.wants/getty@tty1.service',
                '/usr/lib/systemd/system/getty@.service')

print('tar built:', OUT, OUT.stat().st_size)
