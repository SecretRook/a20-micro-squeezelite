#!/bin/sh
# drives.cgi - generic disk mounts (image 12, item 17): pCP Drives parity.
# CIFS network shares + local block devices (SATA/USB) mounted at /mnt/<name>
# by a per-drive oneshot unit; the boot wrapper a20-drives.sh remounts them
# after network-online. Conf: /etc/default/a20-drives.conf (0600), one
# "type|name|target|user|pass|options" line per drive.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    add)
      dtype=$(printf '%s' "$FRM_dtype" | tr -d '\r\n')
      dname=$(printf '%s' "$FRM_dname" | tr -d '\r\n')
      duser="$FRM_duser"
      dpass="$FRM_dpass"
      dopts=$(pcp_drive_clean_opts "$FRM_dopts")
      dtarget=""
      case "$dtype" in
        cifs)
          # server: hostname/IP only; share: no slashes/metachars
          dserver=$(printf '%s' "$FRM_dserver" | tr -d '\r\n' | sed 's/[^A-Za-z0-9.-]//g')
          dshare=$(printf '%s' "$FRM_dshare" | tr -d '\r\n' | sed 's/[^A-Za-z0-9._-]//g')
          [ -n "$dserver" ] && [ -n "$dshare" ] || pcp_redirect "/cgi-bin/drives.cgi?err=target"
          dtarget="//$dserver/$dshare"
          ;;
        dev)
          ddev=$(pcp_drive_clean_target "$FRM_ddrive")
          case "$ddev" in
            /dev/*)
              # resolve the stable UUID at add-time (enumeration order can
              # change between boots; the music card is mmcblk1p1)
              u=$($BLKID -s UUID -o value "$ddev" 2>/dev/null)
              if [ -n "$u" ]; then
                dtarget="UUID=$u"
              else
                dtarget="$ddev"
              fi
              ;;
            UUID=*|PARTUUID=*) dtarget="$ddev" ;;
            *) pcp_redirect "/cgi-bin/drives.cgi?err=target" ;;
          esac
          ;;
        *) pcp_redirect "/cgi-bin/drives.cgi?err=type" ;;
      esac
      pcp_drive_valid_name "$dname" || pcp_redirect "/cgi-bin/drives.cgi?err=name"
      if pcp_drive_add "$dtype" "$dname" "$dtarget" "$duser" "$dpass" "$dopts"; then
        pcp_redirect "/cgi-bin/drives.cgi?msg=added"
      else
        # conf + unit are saved; only the immediate mount failed
        pcp_redirect "/cgi-bin/drives.cgi?msg=addednm"
      fi
      ;;
    remove)
      dname=$(printf '%s' "$FRM_dname" | tr -d '\r\n')
      pcp_drive_valid_name "$dname" || pcp_redirect "/cgi-bin/drives.cgi?err=name"
      pcp_drive_remove "$dname"
      pcp_redirect "/cgi-bin/drives.cgi?msg=removed"
      ;;
    mount)
      dname=$(printf '%s' "$FRM_dname" | tr -d '\r\n')
      pcp_drive_valid_name "$dname" || pcp_redirect "/cgi-bin/drives.cgi?err=name"
      if pcp_drive_mount "$dname"; then
        pcp_redirect "/cgi-bin/drives.cgi?msg=dmounted"
      else
        pcp_redirect "/cgi-bin/drives.cgi?err=dmount"
      fi
      ;;
    unmount)
      dname=$(printf '%s' "$FRM_dname" | tr -d '\r\n')
      pcp_drive_valid_name "$dname" || pcp_redirect "/cgi-bin/drives.cgi?err=name"
      pcp_drive_unmount "$dname"
      pcp_redirect "/cgi-bin/drives.cgi?msg=dunmounted"
      ;;
    rescan)
      pcp_redirect "/cgi-bin/drives.cgi?msg=drescan"
      ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)

msg=""
case "$FRM_msg" in
  added)    msg="<p style=\"color:#008800;\">Drive added and mounted.</p>" ;;
  addednm)  msg="<p style=\"color:#cc0000;\">Drive saved, but the mount failed - it is listed below as not mounted. Check the server/share (or the device), then use its Mount button.</p>" ;;
  removed)  msg="<p style=\"color:#008800;\">Drive removed (unmounted, configuration and unit deleted).</p>" ;;
  dmounted) msg="<p style=\"color:#008800;\">Drive mounted.</p>" ;;
  dunmounted) msg="<p style=\"color:#008800;\">Drive unmounted. The configuration stays - use Mount to bring it back, Remove to delete it.</p>" ;;
  drescan)  msg="<p style=\"color:#008800;\">Drive states refreshed.</p>" ;;
esac
case "$FRM_err" in
  name)   msg="<p style=\"color:#cc0000;\">Invalid name: 1-32 characters, must start with a letter or digit; then letters, digits, dash, underscore.</p>" ;;
  type)   msg="<p style=\"color:#cc0000;\">Unknown drive type (use cifs or dev).</p>" ;;
  target) msg="<p style=\"color:#cc0000;\">Invalid target: a CIFS share needs both server and share name; a local device must be /dev/..., UUID=... or PARTUUID=...</p>" ;;
  dmount) msg="<p style=\"color:#cc0000;\">Mount failed - check that the server (or device) is reachable, then try again.</p>" ;;
esac

pcp_page_start "Drives" "drives"
echo "$msg"

# ---- Current Drives: one form + table per drive (hidden dname + buttons)
# heredoc-fed while (NOT a pipe) so the shell that renders is this one.
# IFS is the pipe: like the conf format, non-whitespace separators keep the
# EMPTY user field of a guest drive from shifting the later fields.
drives_out=$(pcp_drives_list)
if [ -n "$drives_out" ]; then
  while IFS='|' read -r dname dtype dtarget duser dstate dsz dfr; do
    [ -n "$dname" ] || continue
    if [ "$dstate" = "mounted" ]; then
      sthtml="<b style=\"color:#008800;\">mounted</b>"
      szline="$dsz total, $dfr free"
    else
      sthtml="<b style=\"color:#cc6600;\">not mounted</b>"
      szline="-"
    fi
    echo '<form method="post" action="/cgi-bin/drives.cgi">'
    pcp_table_top "Drive: $(pcp_html_escape "$dname")"
    pcp_row_start even
    echo '   <p>Type</p>'
    pcp_row_mid
    echo "   <p>$(pcp_html_escape "$dtype")</p>"
    pcp_row_end
    echo '   <p>cifs = network share, dev = local disk/USB</p>'
    pcp_row_close
    pcp_row_start odd
    echo '   <p>Target</p>'
    pcp_row_mid
    echo "   <p>$(pcp_html_escape "$dtarget")</p>"
    pcp_row_end
    if [ "$dtype" = "cifs" ] && [ -n "$duser" ]; then
      echo "   <p>user: $(pcp_html_escape "$duser") (password stored locally)</p>"
    else
      echo '   <p></p>'
    fi
    pcp_row_close
    pcp_row_start even
    echo '   <p>State</p>'
    pcp_row_mid
    echo "   <p>$sthtml</p>"
    pcp_row_end
    echo "   <p>$szline</p>"
    pcp_row_close
    pcp_row_start odd
    echo '   <p>Mount point</p>'
    pcp_row_mid
    echo "   <p>$(pcp_drive_mntpoint "$dname")</p>"
    pcp_row_end
    echo '   <p>Use this path as the Lyrion media folder</p>'
    pcp_row_close
    echo "   <input type=\"hidden\" name=\"dname\" value=\"$(pcp_html_escape "$dname")\">"
    if [ "$dstate" = "mounted" ]; then
      btn='<button type="submit" name="action" value="unmount">Unmount</button>'
    else
      btn='<button type="submit" name="action" value="mount">Mount</button>'
    fi
    btn="$btn <button type=\"submit\" name=\"action\" value=\"remove\">Remove</button>"
    pcp_buttons_row "$btn"
    pcp_table_end
    echo '</form>'
  done <<DRIVES_EOF
$drives_out
DRIVES_EOF
else
  pcp_table_top "Current Drives"
  pcp_row_start even
  echo '   <p>Drives</p>'
  pcp_row_mid
  echo '   <p>none configured</p>'
  pcp_row_end
  echo '   <p>Add one below</p>'
  pcp_row_close
  pcp_table_end
fi

# rescan button (state recomputes on every render; this is just a refresh)
echo '<form method="post" action="/cgi-bin/drives.cgi">'
pcp_table_top "Refresh"
pcp_buttons_row '<button type="submit" name="action" value="rescan">Refresh states</button>'
pcp_table_end
echo '</form>'

# ---- Add Drive form
devlist=$($BLKID 2>/dev/null | sed 's/TYPE=.*//' | sed 's/^ *//')
echo '<form method="post" action="/cgi-bin/drives.cgi">'
pcp_table_top "Add Drive"
pcp_row_start even
echo '   <p>Type</p>'
pcp_row_mid
cat <<TYPESEL
   <select class="large13" name="dtype">
    <option value="cifs" selected>CIFS network share</option>
    <option value="dev">Local device (SATA / USB)</option>
   </select>
TYPESEL
pcp_row_end
echo '   <p>CIFS = SMB share; dev = a disk or USB stick</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Name</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="dname" value="" maxlength="32">'
pcp_row_end
echo '   <p>The mount point becomes /mnt/<name></p>'
pcp_row_close
pcp_row_start even
echo '   <p>CIFS server</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="dserver" value="" placeholder="10.1.1.20">'
pcp_row_end
echo '   <p>Hostname or IP (CIFS only)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>CIFS share</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="dshare" value="" placeholder="music">'
pcp_row_end
echo '   <p>Share name, no slashes (CIFS only)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Local device</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="ddrive" value="" placeholder="/dev/sda1 or UUID=...">'
pcp_row_end
echo '   <p>dev only; a /dev/... path is stored as its stable UUID when blkid can read it</p>'
pcp_row_close
if [ -n "$devlist" ]; then
  pcp_row_start odd
  echo '   <p>Detected devices</p>'
  pcp_row_mid
  echo "   <p>$(printf '%s\n' "$(pcp_html_escape "$devlist")" | awk '{printf "%s<br>", $0}')</p>"
  pcp_row_end
  echo '   <p>From blkid - use a path above, or its UUID</p>'
  pcp_row_close
fi
pcp_row_start even
echo '   <p>User</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="duser" value="" autocomplete="off">'
pcp_row_end
echo '   <p>Empty for a guest share</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Password</p>'
pcp_row_mid
echo '   <input class="large13" type="password" name="dpass" value="" autocomplete="new-password">'
pcp_row_end
echo '   <p>No pipes or newlines; stored in plain text on this card</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Options</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="dopts" value="ro" maxlength="128">'
pcp_row_end
echo '   <p>Mount options, comma separated (e.g. ro,vers=3.0). Some NAS servers need vers=3.0 plus the share owner uid/gid (e.g. vers=3.0,uid=1001,gid=50,rw) - if a mount fails with permission errors, try those</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="add">Add drive</button>'
pcp_table_end
echo '</form>'

# ---- notes: LMS wiring + credentials warning
pcp_table_top "Notes"
pcp_row_start even
echo '   <p>Lyrion</p>'
pcp_row_mid
echo '   <p>After mounting, add the mount path (/mnt/<name>) as a media folder in Lyrion (Settings > Media folders) and rescan - the library does not pick it up automatically</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Credentials</p>'
pcp_row_mid
echo '   <p>CIFS user/password are stored in plain text on this card (/etc/default, root-only readable) - the LAN web UI password gate protects this page, not the card</p>'
pcp_row_end
echo '   <p>Local disks: ext4/vfat/exFAT work; NTFS is untested</p>'
pcp_row_close
pcp_row_start even
echo '   <p>At boot</p>'
pcp_row_mid
echo '   <p>a20-drives.service remounts every configured drive after the network is up; a drive that fails is logged and skipped, it never blocks the boot</p>'
pcp_row_end
echo '   <p>Log: /var/log/a20-drives.log</p>'
pcp_row_close
# Cross-link: this page mounts storage the board CONSUMES. The board's own
# MUSIC card is EXPORTED over SMB from the Main Page - opposite direction,
# fixed hardware with its own lifecycle - so it does not belong in the
# per-drive add/mount/remove table above.
pcp_row_start odd
echo '   <p>Music card</p>'
pcp_row_mid
echo '   <p>The MUSIC SD card is shared OUT over SMB from the Main Page ("Music Card Share (SMB)") - this page only mounts storage IN (network shares and local disks)</p>'
pcp_row_end
echo '   <p><a href="/cgi-bin/main.cgi">Go to Main Page &gt; Music Card Share (SMB)</a></p>'
pcp_row_close
pcp_table_end

# No "Back" fieldset: the nav bar at the top of every page already links to
# Main Page and the other tabs (user report 2027-01-01: a "Go to Main Page"
# button here was useless - the main page is just another tab).

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
