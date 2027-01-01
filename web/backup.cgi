#!/bin/sh
# backup.cgi - download / restore the player configuration (image 7).
# Backup = tar.gz of the config files listed by pcp_backup_list() in pcp_lib.sh
# (player settings + tweaks, SMB name, timezone/NTP, CPU pinning drop-in,
#  UI password hash, NetworkManager wired/WiFi profiles, LMS server.prefs).
# Restore = whitelisted, member-by-member extraction (no path traversal).
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

RESTORE_RESULT="${RESTORE_RESULT:-/tmp/a20-restore-result.txt}"

if [ "$FRM_action" = "download" ]; then
  tmp="${TMPDIR:-/tmp}/a20backup.$$.tar.gz"
  stage="${TMPDIR:-/tmp}/a20backup.$$.d"
  if ! pcp_backup_create "$stage" "$tmp"; then
    rm -rf "$stage" "$tmp"
    pcp_redirect "/cgi-bin/backup.cgi?err=create"
  fi
  fname="a20-backup-$(hostname 2>/dev/null)-$(date '+%Y%m%d-%H%M' 2>/dev/null).tar.gz"
  size=$(wc -c < "$tmp" | tr -d ' ')
  echo 'Content-Type: application/gzip'
  echo "Content-Disposition: attachment; filename=\"$fname\""
  echo "Content-Length: $size"
  echo 'Cache-Control: no-store'
  echo ''
  cat "$tmp"
  rm -rf "$stage" "$tmp"
  exit 0
fi

if [ "$FRM_action" = "backup_dir_save" ]; then
  # Backup destination (image 14): A20_BACKUP_DIR in the config; empty value
  # = internal default. a20-backup.sh no-ops on /mnt/<name> and /media/music
  # destinations while that mount is absent, so a stale pick never litters.
  # Load config FIRST (other fields + it would clobber A20_BACKUP_DIR when
  # sourced), then override from the form, then write.
  pcp_load_config
  A20_BACKUP_DIR=$(pcp_backup_dir_clean "${FRM_backup_dir:-}")
  pcp_write_config
  pcp_redirect "/cgi-bin/backup.cgi?dir=1"
fi

if [ "$FRM_action" = "backup_now" ]; then
  pcp_load_config
  A20_BACKUP_DIR="$A20_BACKUP_DIR" "$A20_BACKUP_SCRIPT" >/dev/null 2>&1
  rc=$?
  pcp_redirect "/cgi-bin/backup.cgi?ran=$rc"
fi

if [ "$FRM_action" = "restore" ]; then
  tmp="${TMPDIR:-/tmp}/a20restore.$$.tar.gz"
  printf '%s' "$FRM_backup_data" | tr -d ' \t\r\n' | base64 -d > "$tmp" 2>/dev/null
  if [ ! -s "$tmp" ]; then
    rm -f "$tmp"
    pcp_redirect "/cgi-bin/backup.cgi?err=badb64"
  fi
  pcp_backup_restore "$tmp" "$RESTORE_RESULT"
  rc=$?
  rm -f "$tmp" "$tmp.list" "$tmp.bad"
  case "$rc" in
    0) pcp_redirect "/cgi-bin/backup.cgi?restored=1" ;;
    2) pcp_redirect "/cgi-bin/backup.cgi?err=badmember" ;;
    3) pcp_redirect "/cgi-bin/backup.cgi?err=empty" ;;
    *) pcp_redirect "/cgi-bin/backup.cgi?err=badtar" ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)

msg=""
case "$FRM_err" in
  create)    msg="<p style=\"color:#cc0000;\">Could not create the backup archive.</p>" ;;
  badb64)    msg="<p style=\"color:#cc0000;\">No backup data received - choose a backup .tar.gz file (or paste its base64) and try again.</p>" ;;
  badtar)    msg="<p style=\"color:#cc0000;\">The uploaded data is not a readable .tar.gz backup archive.</p>" ;;
  badmember) msg="<p style=\"color:#cc0000;\">Restore refused: the archive contains entries that are not part of an A20 MICRO config backup. Nothing was changed.</p>" ;;
  empty)     msg="<p style=\"color:#cc0000;\">The archive contained no restorable files. Nothing was changed.</p>" ;;
esac
[ "$FRM_dir" = "1" ] && msg="$msg<p style=\"color:#008800;\">Backup destination saved.</p>"
if [ -n "$FRM_ran" ]; then
  if [ "$FRM_ran" = "0" ]; then
    msg="$msg<p style=\"color:#008800;\">Backup written - see the newest archive below.</p>"
  else
    msg="$msg<p style=\"color:#cc0000;\">Backup script exited with status $FRM_ran (destination not writable?).</p>"
  fi
fi
restored_html=""
if [ "$FRM_restored" = "1" ] && [ -s "$RESTORE_RESULT" ]; then
  restored_html='<p style="color:#008800;">Configuration restored. The player was restarted; settings that need it (timezone, SMB, LMS) were re-applied.</p><pre style="background:#f4f4f4; padding:6px; overflow-x:auto;">'"$(sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g' "$RESTORE_RESULT")"'</pre>'
fi

pcp_page_start "Backup & Restore" ""
echo "$msg"
echo "$restored_html"

# Backup destination (image 14): internal /var/lib/a20-backup by default,
# or a Drives mount / the music card. Mount-absent destinations are skipped
# by a20-backup.sh itself (guard before mkdir).
curdir="$A20_BACKUP_DIR"
[ -n "$curdir" ] || curdir="$A20_BACKUP_DEFAULT_DIR"
newest=$(ls -1t "$curdir"/a20-config-*.tar.gz 2>/dev/null | head -n 1)

pcp_table_top "Backup destination"
pcp_row_start even
echo '   <p>Current destination</p>'
pcp_row_mid
echo "   <p>$(pcp_html_escape "$curdir")</p>"
if [ -n "$newest" ]; then
  nsz=$(wc -c < "$newest" 2>/dev/null | tr -d ' ')
  echo "   <p style=\"font-size:11px;\">newest archive: $(pcp_html_escape "$newest") (${nsz:-0} B)</p>"
else
  echo '   <p style="font-size:11px;">newest archive: none yet</p>'
fi
pcp_row_end
echo '<form method="post" action="/cgi-bin/backup.cgi">'
pcp_row_start odd
echo '   <p>Back up to</p>'
pcp_row_mid
echo '   <p><select name="backup_dir">'
sel=""; [ -z "$A20_BACKUP_DIR" ] && sel=' selected'
echo "    <option value=\"\"$sel>Internal ($A20_BACKUP_DEFAULT_DIR)</option>"
if mountpoint -q /media/music 2>/dev/null; then
  sel=""; [ "$A20_BACKUP_DIR" = "/media/music/a20-backup" ] && sel=' selected'
  echo "    <option value=\"/media/music/a20-backup\"$sel>Music card (/media/music/a20-backup)</option>"
fi
# Only MOUNTED Drives appear: picking an absent mount would silently stop
# backups until it is mounted again (pcp_drives_list output is consumed in
# a subshell - echo-only, safe after a pipe).
pcp_drives_list | while IFS='|' read -r dname dtype dtarget duser dstate dsz dfr; do
  [ "$dstate" = "mounted" ] || continue
  opt="/mnt/$dname/a20-backup"
  sel=""; [ "$A20_BACKUP_DIR" = "$opt" ] && sel=' selected'
  echo "    <option value=\"$opt\"$sel>Drive $dname ($opt)</option>"
done
echo '   </select></p>'
pcp_row_end
echo '   <p>Destinations under a Drives mount or the music card are skipped while that mount is absent - nothing is written to the SD card itself. The internal destination is always available but a reflash wipes it; pick a Drives mount for backups that survive a reflash.</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="backup_dir_save">Save destination</button> <button type="submit" name="action" value="backup_now">Back up now</button>'
pcp_table_end
echo '</form>'

pcp_table_top "Backup"
pcp_row_start even
echo '   <p>Included in the backup</p>'
pcp_row_mid
blist="${TMPDIR:-/tmp}/a20bklist.$$"
pcp_backup_list > "$blist"
if [ -s "$blist" ]; then
  while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    sz=$(wc -c < "${A20_SYSROOT:-}/$rel" 2>/dev/null | tr -d ' ')
    echo "   <p>$(pcp_html_escape "$rel") <span style=\"font-size:11px;\">(${sz:-0} B)</span></p>"
  done < "$blist"
else
  echo '   <p>nothing found to back up</p>'
fi
rm -f "$blist"
pcp_row_end
echo '   <p>tar.gz: player settings + tweaks, SMB name, timezone/NTP, CPU pinning, UI password hash, network profiles (contains the WiFi password), LMS server prefs</p>'
pcp_row_close
pcp_buttons_row '<a href="/cgi-bin/backup.cgi?action=download">Download backup</a>'
pcp_table_end

echo '<form method="post" action="/cgi-bin/backup.cgi" onsubmit="return a20restoreCheck();">'
pcp_table_top "Restore"
pcp_row_start even
echo '   <p>Backup file</p>'
pcp_row_mid
echo '   <p><input type="file" id="bkfile" accept=".gz,.tgz,.tar.gz,application/gzip"> <span id="bkname" style="font-size:11px;"></span></p>'
pcp_row_end
echo '   <p>Pick a file from an earlier "Download backup" - read locally in the browser</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Backup data (base64)</p>'
pcp_row_mid
echo '   <p><textarea id="bkdata" name="backup_data" rows="4" cols="24" style="width:196px; height:72px;" placeholder="filled automatically when you choose a file above; you can also paste the base64 text of a backup"></textarea></p>'
pcp_row_end
echo '   <p>Only the config members listed above are accepted - any other archive entry rejects the whole restore</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="restore">Restore config</button>'
pcp_table_end
echo '</form>'
cat <<'JS'
<script>
(function () {
  var f = document.getElementById('bkfile');
  var d = document.getElementById('bkdata');
  var n = document.getElementById('bkname');
  if (!f || !d) return;
  f.addEventListener('change', function () {
    var file = f.files && f.files[0];
    if (!file) return;
    var r = new FileReader();
    r.onload = function () {
      var s = String(r.result || '');
      var i = s.indexOf(',');
      d.value = i >= 0 ? s.slice(i + 1) : s;
      n.textContent = file.name + ' loaded - now click Restore config';
    };
    r.onerror = function () { n.textContent = 'could not read ' + file.name; };
    r.readAsDataURL(file);
  });
  window.a20restoreCheck = function () {
    if (!d.value || !d.value.replace(/\s+/g, '')) {
      alert('Choose a backup file first (or paste the backup base64).');
      return false;
    }
    return confirm('Restore this configuration? Current settings included in the archive will be overwritten and the player restarted.');
  };
})();
</script>
JS

pcp_table_top "Back"
pcp_buttons_row '<a href="/cgi-bin/main.cgi">Go to Main Page</a>'
pcp_table_end

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
