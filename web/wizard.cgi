#!/bin/sh
# wizard.cgi - guided first-time setup (pCP guide.cgi / INITPCP model).
# While the marker file (WIZARD_MARKER, default /etc/a20-setup-done) does not
# exist, pcp_page_start redirects every page here, so a freshly flashed card
# lands on this wizard on its first web visit. One no-JS form collects the
# settings that matter on a new network:
#   player name (prefilled Olimex-pCP-<last 4 of the MAC>), LMS server IP,
#   timezone, web UI theme and an optional web UI password.
# Finishing writes the config, applies the timezone + optional password,
# restarts squeezelite and creates the marker file, then goes to the Main
# page. Once the marker exists this page is closed (redirect to Main only).
# The marker is NOT baked into the image - every fresh card runs it once.
#
# The auth gate is skipped only so the wizard works before any password
# exists; the marker check below closes the page right after setup.
A20_AUTH_SKIP=1
. "$(dirname "$0")/pcp_lib.sh"

if [ -f "$WIZARD_MARKER" ]; then
  pcp_redirect "/cgi-bin/main.cgi"
fi
pcp_parse_form
pcp_load_config

# default form values (also shown again, kept, when validation fails)
w_name="$PLAYER_NAME"
w_server="$SERVER_IP"
w_tzone=$(pcp_get_timezone)
[ "$w_tzone" = "unknown" ] && w_tzone=UTC
w_theme="$THEME"
w_err=""

if [ "$FRM_action" = "finish" ]; then
  n_name=$(pcp_clean_value "$FRM_name" | cut -c 1-40)
  [ -n "$n_name" ] || n_name=$(pcp_default_player_name)
  n_server=$(pcp_clean_value "$FRM_server")
  n_tzone=$(pcp_clean_value "$FRM_tzone")
  n_theme=$(pcp_clean_value "$FRM_theme")
  [ "$n_theme" = "Dark" ] || n_theme=Light
  n_pw=$(pcp_clean_value "$FRM_pw")
  n_pw2=$(pcp_clean_value "$FRM_pw2")
  w_name="$n_name"; w_server="$n_server"; w_tzone="$n_tzone"; w_theme="$n_theme"

  case "$n_server" in
    ''|*[!A-Za-z0-9.-]*) w_err="Enter the IP address (or host name) of your Lyrion Music Server." ;;
  esac
  if [ -z "$w_err" ]; then
    case "$n_tzone" in
      ''|/*|*[!A-Za-z0-9_+/-]*) w_err="Pick a timezone from the list." ;;
      *) [ -f "$ZONEINFO_DIR/$n_tzone" ] || w_err="Pick a timezone from the list." ;;
    esac
  fi
  if [ -z "$w_err" ] && { [ -n "$n_pw" ] || [ -n "$n_pw2" ]; }; then
    if [ ${#n_pw} -lt 6 ]; then
      w_err="The web UI password must be at least 6 characters (or leave it blank for no password)."
    elif [ "$n_pw" != "$n_pw2" ]; then
      w_err="The two passwords do not match."
    fi
  fi

  if [ -z "$w_err" ]; then
    PLAYER_NAME="$n_name"
    SERVER_IP="$n_server"
    THEME="$n_theme"
    pcp_write_config
    pcp_time_apply "$n_tzone" ""
    if [ -n "$n_pw" ]; then
      if pcp_auth_write "admin" "$n_pw"; then
        # log this browser in with the new session token (like security.cgi)
        pcp_auth_load
        echo "Set-Cookie: a20auth=$AUTH_TOKEN; Path=/; Max-Age=2592000; HttpOnly"
      else
        w_err="The password file could not be written - finish with no password and set one later on the Security page."
      fi
    fi
    if [ -z "$w_err" ]; then
      systemctl restart squeezelite >/dev/null 2>&1
      : > "$WIZARD_MARKER" 2>/dev/null && chmod 644 "$WIZARD_MARKER" 2>/dev/null
      if [ -f "$WIZARD_MARKER" ]; then
        pcp_redirect "/cgi-bin/main.cgi?welcome=1"
      fi
      w_err="Could not write the setup marker file ($WIZARD_MARKER)."
    fi
  fi
fi

# ------------------------------------------------------------------- render
status=$(pcp_get_status)
tz_opts=$(pcp_timezone_options "$w_tzone")
sel_light=""; sel_dark=""
if [ "$w_theme" = "Dark" ]; then sel_dark=" selected"; else sel_light=" selected"; fi

pcp_html_head "Setup Wizard"
pcp_banner
echo '<form method="post" action="/cgi-bin/wizard.cgi">'
pcp_table_top "First-time Setup"
if [ -n "$w_err" ]; then
  echo " <tr class=\"even\"><td colspan=\"3\"><p style=\"color:#cc0000;\">$w_err</p></td></tr>"
fi
echo ' <tr class="odd"><td colspan="3"><p>Welcome! Check these few settings before the player joins your network. They are saved to the player and can be changed any time later on the Squeezelite Settings, Network Settings and Tweaks pages.</p></td></tr>'
pcp_row_start even
echo '   <p>Player name</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"name\" value=\"$(pcp_html_escape "$w_name")\" maxlength=\"40\">"
pcp_row_end
echo '   <p>the name LMS shows for this player (-n); the default Olimex-pCP-&lt;last 4 of the MAC&gt; keeps several boards distinct</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS server IP</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"server\" value=\"$(pcp_html_escape "$w_server")\" maxlength=\"64\">"
pcp_row_end
echo '   <p><b>Important:</b> the address of your Lyrion Media Server on THIS network (the built-in default 10.1.1.30 only works on the network the image was made for)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Timezone</p>'
pcp_row_mid
echo "   <select class=\"large13\" name=\"tzone\">$tz_opts</select>"
pcp_row_end
echo '   <p>the board has no clock battery - the time comes from NTP (chrony) and is shown in this zone</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Web UI theme</p>'
pcp_row_mid
echo "   <select class=\"large13\" name=\"theme\"><option value=\"Light\"$sel_light>Light</option><option value=\"Dark\"$sel_dark>Dark</option></select>"
pcp_row_end
echo '   <p>Light or Dark pages - can also be toggled from the Theme tab at the bottom of every page</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Web UI password (optional)</p>'
pcp_row_mid
echo '   <input class="large13" type="password" name="pw" value="" autocomplete="new-password">'
pcp_row_end
echo '   <p>leave blank for an open UI on a trusted LAN; at least 6 characters (username: admin, changeable later on the Security page)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Repeat password</p>'
pcp_row_mid
echo '   <input class="large13" type="password" name="pw2" value="" autocomplete="new-password">'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="finish">Finish setup</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
