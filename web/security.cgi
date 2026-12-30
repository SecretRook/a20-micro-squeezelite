#!/bin/sh
# security.cgi - optional web UI password (image 7).
# Writes /etc/a20-ui-auth (user / sha-512 crypt hash / session token). All
# CGIs are gated by pcp_lib.sh's pcp_auth_gate once that file exists.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    set_pw)
      user=$(pcp_clean_value "$FRM_user")
      pw=$(pcp_clean_value "$FRM_pw")
      pw2=$(pcp_clean_value "$FRM_pw2")
      printf '%s' "$user" | grep -Eq '^[A-Za-z0-9._-]{1,32}$' || pcp_redirect "/cgi-bin/security.cgi?err=user"
      [ ${#pw} -ge 6 ] || pcp_redirect "/cgi-bin/security.cgi?err=short"
      [ "$pw" = "$pw2" ] || pcp_redirect "/cgi-bin/security.cgi?err=mismatch"
      pcp_auth_write "$user" "$pw" || pcp_redirect "/cgi-bin/security.cgi?err=write"
      # the new hash carries a NEW token: log this browser in with it
      pcp_auth_load
      echo "Set-Cookie: a20auth=$AUTH_TOKEN; Path=/; Max-Age=2592000; HttpOnly"
      pcp_redirect "/cgi-bin/security.cgi?msg=saved"
      ;;
    del_pw)
      rm -f "$A20_AUTH_FILE"
      pcp_redirect "/cgi-bin/security.cgi?msg=disabled"
      ;;
    ssh_off)
      # SSH on/off toggle (Phase D item 16): stop + do not start at boot
      systemctl disable --now ssh.service >/dev/null 2>&1 \
        || pcp_redirect "/cgi-bin/security.cgi?err=ssh"
      pcp_redirect "/cgi-bin/security.cgi?msg=sshoff"
      ;;
    ssh_on)
      systemctl enable --now ssh.service >/dev/null 2>&1 \
        || pcp_redirect "/cgi-bin/security.cgi?err=ssh"
      pcp_redirect "/cgi-bin/security.cgi?msg=sshon"
      ;;
    logout)
      pcp_redirect "/cgi-bin/login.cgi?action=logout"
      ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)

if pcp_auth_enabled && pcp_auth_load; then
  enabled=1
  cur_user="$AUTH_USER"
else
  enabled=0
  cur_user=""
fi

msg=""
case "$FRM_msg" in
  saved)    msg="<p style=\"color:#008800;\">Password set. The web UI now asks for these credentials.</p>" ;;
  disabled) msg="<p style=\"color:#008800;\">Password protection disabled - the web UI is open again.</p>" ;;
  sshoff)   msg="<p style=\"color:#008800;\">SSH turned off: the service is stopped and will not start at boot. Turn it back on below whenever you need it.</p>" ;;
  sshon)    msg="<p style=\"color:#008800;\">SSH turned on: the service is enabled at boot and running again (port 22).</p>" ;;
esac
case "$FRM_err" in
  user)     msg="<p style=\"color:#cc0000;\">Username must be 1-32 characters: letters, digits, dot, dash, underscore.</p>" ;;
  short)    msg="<p style=\"color:#cc0000;\">Password must be at least 6 characters.</p>" ;;
  mismatch) msg="<p style=\"color:#cc0000;\">The two passwords do not match.</p>" ;;
  write)    msg="<p style=\"color:#cc0000;\">Could not write the password file (openssl missing?).</p>" ;;
  ssh)      msg="<p style=\"color:#cc0000;\">systemctl could not change the SSH service state.</p>" ;;
esac
SSH_ACTIVE=$(systemctl is-active ssh 2>/dev/null)
[ -n "$SSH_ACTIVE" ] || SSH_ACTIVE=unknown
SSH_BOOT=$(systemctl is-enabled ssh 2>/dev/null)
[ -n "$SSH_BOOT" ] || SSH_BOOT=unknown

pcp_page_start "Security" ""
echo "$msg"

pcp_table_top "Web UI Password"
pcp_row_start even
echo '   <p>Protection</p>'
pcp_row_mid
if [ "$enabled" = "1" ]; then
  echo "   <p>$(pcp_status_html active) - user <b>$cur_user</b></p>"
else
  echo '   <p>off - no password (open web UI)</p>'
fi
pcp_row_end
echo '   <p>cookie login (a20auth), applies to every control page</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Note</p>'
pcp_row_mid
echo '   <p>Plain HTTP on the LAN - the password protects the control pages from casual use, it is not encryption. Style sheets and images stay public.</p>'
pcp_row_end
echo '   <p>forgotten password: ssh root, then "rm /etc/a20-ui-auth"</p>'
pcp_row_close
pcp_table_end

if [ "$enabled" = "1" ]; then
  echo '<form method="post" action="/cgi-bin/security.cgi">'
  pcp_table_top "Change Password"
  pcp_row_start even
  echo '   <p>Username</p>'
  pcp_row_mid
  echo "   <input class=\"large13\" type=\"text\" name=\"user\" value=\"$cur_user\" autocomplete=\"username\">"
  pcp_row_end
  echo '   <p>letters/digits/dot/dash/underscore, max 32</p>'
  pcp_row_close
  pcp_row_start odd
  echo '   <p>New password</p>'
  pcp_row_mid
  echo '   <input class="large13" type="password" name="pw" value="" autocomplete="new-password">'
  pcp_row_end
  echo '   <p>at least 6 characters</p>'
  pcp_row_close
  pcp_row_start even
  echo '   <p>Repeat password</p>'
  pcp_row_mid
  echo '   <input class="large13" type="password" name="pw2" value="" autocomplete="new-password">'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_buttons_row '<button type="submit" name="action" value="set_pw">Change password</button>'
  pcp_table_end
  echo '</form>'
  echo '<form method="post" action="/cgi-bin/security.cgi">'
  pcp_table_top "Turn Off Password"
  pcp_row_start even
  echo '   <p>Disable protection</p>'
  pcp_row_mid
  echo '   <p>The web UI is open to the LAN again (the password file is deleted).</p>'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_buttons_row '<button type="submit" name="action" value="del_pw">Disable password</button> <button type="submit" name="action" value="logout">Log out</button>'
  pcp_table_end
  echo '</form>'
else
  echo '<form method="post" action="/cgi-bin/security.cgi">'
  pcp_table_top "Set Password"
  pcp_row_start even
  echo '   <p>Username</p>'
  pcp_row_mid
  echo '   <input class="large13" type="text" name="user" value="admin" autocomplete="username">'
  pcp_row_end
  echo '   <p>default: admin</p>'
  pcp_row_close
  pcp_row_start odd
  echo '   <p>Password</p>'
  pcp_row_mid
  echo '   <input class="large13" type="password" name="pw" value="" autocomplete="new-password">'
  pcp_row_end
  echo '   <p>at least 6 characters</p>'
  pcp_row_close
  pcp_row_start even
  echo '   <p>Repeat password</p>'
  pcp_row_mid
  echo '   <input class="large13" type="password" name="pw2" value="" autocomplete="new-password">'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_buttons_row '<button type="submit" name="action" value="set_pw">Set password</button>'
  pcp_table_end
  echo '</form>'
fi

# SSH on/off (Phase D item 16): systemctl disable --now / enable --now ssh.service
if [ "$SSH_ACTIVE" = "active" ] || [ "$SSH_BOOT" = "enabled" ]; then
  ssh_btn='<button type="submit" name="action" value="ssh_off">Turn SSH off</button>'
else
  ssh_btn='<button type="submit" name="action" value="ssh_on">Turn SSH on</button>'
fi
echo '<form method="post" action="/cgi-bin/security.cgi">'
pcp_table_top "SSH Access"
pcp_row_start even
echo '   <p>SSH service</p>'
pcp_row_mid
echo "   <p>$(pcp_status_html "$SSH_ACTIVE") - start at boot: $(pcp_status_html "$SSH_BOOT")</p>"
pcp_row_end
echo '   <p>sshd on port 22, root login with the image password</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Note</p>'
pcp_row_mid
echo '   <p>Turn SSH off when you do not need shell access. While SSH is off it can only be turned back on from this web page; if the web UI is also unreachable, recovery needs a re-flash.</p>'
pcp_row_end
echo '   <p>the web UI stays available either way</p>'
pcp_row_close
pcp_buttons_row "$ssh_btn"
pcp_table_end
echo '</form>'

pcp_table_top "Back"
pcp_buttons_row '<a href="/cgi-bin/main.cgi">Go to Main Page</a>'
pcp_table_end

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
