#!/bin/sh
# Lyrion tab (pCP lms.cgi equivalent): local Lyrion Music Server operations.
# The board is a PLAYER by default; this optional local server is controlled
# here, exactly where pCP keeps it (separate tab, not on Main Page).
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form
pcp_load_config

did_action=""

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    lms_on)
      # Start the local Lyrion Music Server and enable it at every boot.
      systemctl enable --now lyrionmusicserver.service >/dev/null 2>&1
      did_action=1 ;;
    lms_off)
      # Stop the local LMS and disable it (stays off across reboots).
      systemctl disable --now lyrionmusicserver.service >/dev/null 2>&1
      did_action=1 ;;
    lms_restart)
      # Restart (or start) the local LMS.
      if [ -e /etc/systemd/system/lyrionmusicserver.service ]; then
        systemctl restart lyrionmusicserver.service >/dev/null 2>&1
      fi
      did_action=1 ;;
    lms_boot_on)
      # Local LMS starts at boot; service state unchanged.
      systemctl enable lyrionmusicserver.service >/dev/null 2>&1
      did_action=1 ;;
    lms_boot_off)
      # Local LMS does NOT start at boot; service state unchanged.
      systemctl disable lyrionmusicserver.service >/dev/null 2>&1
      did_action=1 ;;
    lms_rescan)
      # Ask the LOCAL server to rescan the library (media folder /media/music).
      pcp_lms_query rescan '' 127.0.0.1 >/dev/null 2>&1
      did_action=1 ;;
    *)
      if pcp_do_system_actions; then
        pcp_redirect "/cgi-bin/lms.cgi"
      fi
      ;;
  esac
  if [ "$did_action" = "1" ]; then
    pcp_redirect "/cgi-bin/lms.cgi"
  fi
fi

lms_svc_state=$(pcp_get_lms_service_state)
lms_svc_html=$(pcp_status_html "$lms_svc_state")
lms_boot_state=$(pcp_get_lms_boot_state)
lms_conn=$(pcp_get_lms_connection)
lms_ver=$(pcp_get_lms_version)
[ -n "$lms_ver" ] || lms_ver="-"
board_ip=$(pcp_get_ip)

pcp_page_start "Lyrion" lms

echo '<form method="post" action="/cgi-bin/lms.cgi">'
pcp_table_top "Lyrion Media Server (LMS) operations"
pcp_row_start even
echo "$(pcp_indicator_html "$lms_svc_state")"
pcp_row_mid
echo '   <p>Local Lyrion Music Server (optional, port 9000) - '"$(pcp_status_html "$lms_svc_state")"'</p>'
pcp_row_end
echo '   <p>the board is a PLAYER by default - only one server is needed on the LAN</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS version</p>'
pcp_row_mid
echo "   <p>$lms_ver</p>"
pcp_row_end
echo '   <p>shown when the local server is running</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Start at boot</p>'
pcp_row_mid
echo "   <p>$lms_boot_state</p>"
pcp_row_end
echo '   <p>disabled = player-only board (typical setup)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LAN LMS server</p>'
pcp_row_mid
echo "   <p><a href=\"http://$SERVER_IP:9000/\" target=\"_blank\">$SERVER_IP</a> - $lms_conn</p>"
pcp_row_end
echo '   <p>the squeezelite player connects to this server (Squeezelite Settings to change)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>LMS Interface</p>'
pcp_row_mid
echo "   <p><a href=\"http://$board_ip:9000/\" target=\"_blank\">local ($board_ip)</a> &nbsp;-&nbsp; <a href=\"http://$SERVER_IP:9000/\" target=\"_blank\">LAN ($SERVER_IP)</a></p>"
pcp_row_end
echo '   <p>open the Lyrion web UI - local or the LAN server</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="lms_on">Start LMS</button> <button type="submit" name="action" value="lms_off">Stop LMS</button> <button type="submit" name="action" value="lms_restart">Restart LMS</button>'
pcp_buttons_row '<button type="submit" name="action" value="lms_boot_on">ENABLE at boot</button> <button type="submit" name="action" value="lms_boot_off">DISABLE at boot</button> <button type="submit" name="action" value="lms_rescan">Rescan library</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$(pcp_get_status)" "$(pcp_get_lms_status)" "$SERVER_IP"
exit 0
