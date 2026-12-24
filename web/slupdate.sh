#!/bin/sh
# slupdate.sh - download and install a squeezelite armhf build from SourceForge.
# Usage: slupdate.sh [version]   (default 2.0.0.1612)
# Logs to /var/log/slupdate.log. Runs from the web UI (Update Squeezelite).

VER="${1:-2.0.0.1612}"
URL="https://sourceforge.net/projects/lmsclients/files/squeezelite/linux/squeezelite-${VER}-armhf.tar.gz/download"
LOG=/var/log/slupdate.log
DEST=/usr/bin/squeezelite
WORK=/tmp/slupdate.$$

log() {
  echo "$(date '+%Y-%m-%d %H:%M:%S') $1" >> "$LOG"
}

mkdir -p "$WORK"
log "update: downloading squeezelite $VER armhf"

if ! wget -q --timeout=60 --tries=2 -O "$WORK/sl.tar.gz" "$URL"; then
  log "update: FAILED download from $URL"
  rm -rf "$WORK"
  exit 1
fi

size=$(stat -c %s "$WORK/sl.tar.gz" 2>/dev/null || echo 0)
log "update: downloaded $size bytes"
if [ "$size" -lt 100000 ]; then
  log "update: FAILED file too small ($size bytes) - not a tarball"
  rm -rf "$WORK"
  exit 1
fi

tar -xzf "$WORK/sl.tar.gz" -C "$WORK" 2>>"$LOG" || {
  log "update: FAILED tar extract"
  rm -rf "$WORK"
  exit 1
}

BIN="$WORK/squeezelite"
if [ ! -f "$BIN" ]; then
  BIN=$(find "$WORK" -type f -name 'squeezelite*' ! -name '*.tar.gz' | head -n 1)
fi
if [ -z "$BIN" ] || [ ! -f "$BIN" ]; then
  log "update: FAILED no squeezelite binary in tarball"
  rm -rf "$WORK"
  exit 1
fi

magic=$(dd if="$BIN" bs=1 count=4 2>/dev/null)
if [ "$magic" != "$(printf '\177ELF')" ]; then
  log "update: FAILED not an ELF binary"
  rm -rf "$WORK"
  exit 1
fi

systemctl stop squeezelite >/dev/null 2>&1
cp "$BIN" "$DEST" || { log "update: FAILED copy to $DEST"; rm -rf "$WORK"; exit 1; }
chmod 755 "$DEST"
log "update: installed $( $DEST -t 2>/dev/null | head -n 1 )"
rm -rf "$WORK"
systemctl start squeezelite >/dev/null 2>&1
sleep 2
log "update: service now $(systemctl is-active squeezelite 2>/dev/null || echo unknown)"
log "update: OK"
exit 0
