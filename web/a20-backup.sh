#!/bin/sh
# Power-loss resilience (image 11): back up config + LMS prefs. Destination
# configurable since image 14 (Backup page -> A20_BACKUP_DIR in
# /etc/default/squeezelite, picked up by a20-backup.service's
# EnvironmentFile): internal /var/lib/a20-backup by default - "not every
# olimex will use one, or sd may be full". Triggered by a20-backup.timer
# (2 min after boot, then weekly) and runnable by hand / Backup page.
#
# Worst case after a dead OS card: reflash, then from a board shell
#   tar -C / -xzf <backup-dir>/<newest>.tar.gz
#   systemctl reboot
#
# The UI password (/etc/a20-ui-auth) is deliberately NOT backed up: backups
# may live on a guest-readable SMB share. 'rm /etc/a20-ui-auth' resets the
# password. Test overrides: A20_BACKUP_DIR, A20_BACKUP_ROOT, A20_BACKUP_KEEP.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ -n "$PCP_STUB_DIR" ] && PATH="$PCP_STUB_DIR:$PATH"
dir="${A20_BACKUP_DIR:-/var/lib/a20-backup}"
keep="${A20_BACKUP_KEEP:-4}"

# Destination guards BEFORE mkdir (image 14): a backup destination under
# /mnt/<name>/ (a Drives mount) or /media/music/ (the music card) is useless
# while that mount is absent - skip silently instead of mkdir-ing junk dirs
# on the rootfs; the next trigger catches it once mounted. Any other path
# (the internal default included) has no mount check.
mp=""
case "$dir" in
  /media/music|/media/music/*) mp="/media/music" ;;
  /mnt/*)
    rel="${dir#/mnt/}"
    mp="/mnt/${rel%%/*}"
    ;;
esac
if [ -n "$mp" ]; then
  mountpoint -q "$mp" || exit 0
fi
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
