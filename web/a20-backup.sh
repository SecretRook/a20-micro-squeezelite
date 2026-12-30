#!/bin/sh
# Power-loss resilience (image 11): back up config + LMS prefs to the music
# card. Triggered by a20-backup.timer (2 min after boot, then weekly) and
# runnable by hand. No card mounted -> exit 0, the next trigger catches it.
#
# Worst case after a dead OS card: reflash, then from a board shell
#   tar -C / -xzf /media/music/a20-backup/<newest>.tar.gz
#   systemctl reboot
#
# The UI password (/etc/a20-ui-auth) is deliberately NOT backed up: the music
# card is guest-readable over SMB. 'rm /etc/a20-ui-auth' resets the password.
# Test overrides: A20_BACKUP_DIR, A20_BACKUP_ROOT, A20_BACKUP_KEEP.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ -n "$PCP_STUB_DIR" ] && PATH="$PCP_STUB_DIR:$PATH"
dir="${A20_BACKUP_DIR:-/media/music/a20-backup}"
keep="${A20_BACKUP_KEEP:-4}"

mountpoint -q /media/music || exit 0
mkdir -p "$dir" 2>/dev/null || exit 0
: > "$dir/.wtest" 2>/dev/null || exit 0
rm -f "$dir/.wtest"

stamp=$(date +%Y%m%d-%H%M%S)
out="$dir/a20-config-$stamp.tar.gz"
# -C root: members are relative paths. --ignore-failed-read skips optional
# files (smb.conf, .jivelite may legitimately be absent) without rc noise.
tar -C "${A20_BACKUP_ROOT:-/}" --ignore-failed-read -czf "$out" \
  etc/default/squeezelite \
  etc/timezone \
  etc/hostname \
  etc/hosts \
  etc/chrony/chrony.conf \
  etc/samba/smb.conf \
  etc/NetworkManager/system-connections \
  etc/systemd/system/multi-user.target.wants \
  root/.jivelite \
  var/lib/squeezeboxserver/prefs \
  var/lib/squeezeboxserver/playlists \
  >/dev/null 2>&1
[ -s "$out" ] || { rm -f "$out"; exit 0; }
ls -1t "$dir"/a20-config-*.tar.gz 2>/dev/null | tail -n +$((keep + 1)) | xargs -r rm -f
logger -t a20-backup "config backup written: $out"
exit 0
