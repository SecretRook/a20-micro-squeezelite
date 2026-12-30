#!/bin/sh
# Boot wrapper for the Drives page (image 12, item 17): regenerate any
# missing per-drive unit/wrapper from $A20_DRIVES_CONF (self-heal after a
# config-restore onto a fresh card), start every drive's unit and log the
# outcome. A drive that cannot mount is logged and skipped - it must never
# block the boot. The mountpoint state is NOT re-checked here: pcp_drive_mount
# asks systemd whether the oneshot unit stayed active.
# Test overrides: A20_DRIVES_CONF, DRIVES_LOG, DRIVE_UNIT_DIR, DRIVE_BIN_DIR,
# DRIVE_CRED_DIR, PCP_LIB, PCP_STUB_DIR.
PCP_LIB="${PCP_LIB:-/var/www/squeezelite/cgi-bin/pcp_lib.sh}"
. "$PCP_LIB"

[ -r "$A20_DRIVES_CONF" ] || exit 0

stamp() { date '+%Y-%m-%d %H:%M:%S'; }

while IFS='|' read -r dtype dname dtarget duser dpass dopts; do
  case "$dtype" in cifs|dev) ;; *) continue ;; esac
  pcp_drive_valid_name "$dname" || continue
  # self-heal: after a backup-restore the conf exists but units do not
  if [ ! -f "$DRIVE_UNIT_DIR/$(pcp_drive_unit "$dname")" ] || \
     [ ! -f "$(pcp_drive_wrapper "$dname")" ]; then
    if pcp_drive_write_unit "$dtype|$dname|$dtarget|$duser|$dpass|$dopts"; then
      echo "$(stamp) regenerated unit for $dname ($dtarget)" >> "$DRIVES_LOG"
    else
      echo "$(stamp) ERROR regenerating unit for $dname - skipped" >> "$DRIVES_LOG"
      continue
    fi
  fi
  if pcp_drive_mount "$dname"; then
    echo "$(stamp) mounted $dname ($dtarget)" >> "$DRIVES_LOG"
  else
    # one retry: DHCP/DNS may still be settling right after network-online
    sleep 3
    if pcp_drive_mount "$dname"; then
      echo "$(stamp) mounted $dname ($dtarget, retry)" >> "$DRIVES_LOG"
    else
      echo "$(stamp) FAILED $dname ($dtarget) - use the Drives page to retry" >> "$DRIVES_LOG"
    fi
  fi
done < "$A20_DRIVES_CONF"
exit 0
