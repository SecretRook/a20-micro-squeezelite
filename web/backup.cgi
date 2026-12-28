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
restored_html=""
if [ "$FRM_restored" = "1" ] && [ -s "$RESTORE_RESULT" ]; then
  restored_html='<p style="color:#008800;">Configuration restored. The player was restarted; settings that need it (timezone, SMB, LMS) were re-applied.</p><pre style="background:#f4f4f4; padding:6px; overflow-x:auto;">'"$(sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g' "$RESTORE_RESULT")"'</pre>'
fi

pcp_page_start "Backup & Restore" ""
echo "$msg"
echo "$restored_html"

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
echo '   <p>pick a file from an earlier "Download backup" - read locally in the browser</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Backup data (base64)</p>'
pcp_row_mid
echo '   <p><textarea id="bkdata" name="backup_data" rows="4" cols="24" style="width:196px; height:72px;" placeholder="filled automatically when you choose a file above; you can also paste the base64 text of a backup"></textarea></p>'
pcp_row_end
echo '   <p>only the config members listed above are accepted - any other archive entry rejects the whole restore</p>'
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
