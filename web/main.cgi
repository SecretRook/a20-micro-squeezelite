#!/bin/sh
# Main Page: player status/controls, volume, system info.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form
pcp_load_config   # BEFORE actions: LMS queries need $PLAYER_NAME / $SERVER_IP

PLAYER_ID="$PLAYER_NAME"
did_action=""

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    lms_play)  pcp_lms_query play   '' >/dev/null 2>&1; did_action=1 ;;
    lms_pause) pcp_lms_query pause  '' >/dev/null 2>&1; did_action=1 ;;
    lms_stop)  pcp_lms_query stop   '' >/dev/null 2>&1; did_action=1 ;;
    lms_prev)  pcp_lms_query button '"jump_rew"' >/dev/null 2>&1; did_action=1 ;;
    lms_next)  pcp_lms_query button '"jump_fwd"' >/dev/null 2>&1; did_action=1 ;;
    vol_up)
      v=$(pcp_get_lms_volume); [ -n "$v" ] || v=0
      v=$((v + 5)); pcp_set_lms_volume "$v"; did_action=1 ;;
    vol_dn)
      v=$(pcp_get_lms_volume); [ -n "$v" ] || v=0
      v=$((v - 5)); pcp_set_lms_volume "$v"; did_action=1 ;;
    vol_set)
      pcp_set_lms_volume "$FRM_volume"; did_action=1 ;;
    lms_mute)
      pcp_lms_query mixer '"mute","1"'   >/dev/null 2>&1
      pcp_lms_query mixer '"muting","1"' >/dev/null 2>&1
      did_action=1 ;;
    lms_unmute)
      pcp_lms_query mixer '"mute","0"'   >/dev/null 2>&1
      pcp_lms_query mixer '"muting","0"' >/dev/null 2>&1
      did_action=1 ;;
    expandfs)
      # grow-only: extend partition 1 to the end of the card, then resize ext4.
      # Skips when the partition already fills the card.
      partend=$(blockdev --getsize64 /dev/mmcblk0p1 2>/dev/null)
      diskend=$(blockdev --getsize64 /dev/mmcblk0 2>/dev/null)
      if [ -n "$partend" ] && [ -n "$diskend" ] && [ $((partend + 10485760)) -lt "$diskend" ]; then
        echo ', +' | sfdisk -N1 -f /dev/mmcblk0 >/dev/null 2>&1
        command -v partprobe >/dev/null 2>&1 && partprobe /dev/mmcblk0 >/dev/null 2>&1
        resize2fs /dev/mmcblk0p1 >/dev/null 2>&1
      fi
      pcp_redirect "/cgi-bin/main.cgi?expanded=1"
      ;;
    *)
      if pcp_do_system_actions; then
        pcp_redirect "/cgi-bin/main.cgi"
      fi
      ;;
  esac
  if [ "$did_action" = "1" ]; then
    pcp_redirect "/cgi-bin/main.cgi"
  fi
fi

status=$(pcp_get_status)
lms_st=$(pcp_get_lms_status)
lms_mode=$(pcp_get_lms_mode)
[ -n "$lms_mode" ] || lms_mode="-"
lms_title=$(pcp_get_lms_title)
[ -n "$lms_title" ] || lms_title="-"
lms_volume=$(pcp_get_lms_volume)
[ -n "$lms_volume" ] || lms_volume="-"
lms_muting=$(pcp_get_lms_muting)
[ "$lms_muting" = "1" ] && lms_volume="$lms_volume (muted)"

pcp_page_start "Main Page" main
expanded=""
[ "$FRM_expanded" = "1" ] && expanded='<p style="color:#008800;">Root filesystem expanded to fill the SD card.</p>'
echo "$expanded"

pcp_table_top "Player Information"
pcp_row_start even
echo '   <p>Player name</p>'
pcp_row_mid
echo "   <p>$PLAYER_NAME</p>"
pcp_row_end
echo '   <p>Name sent to LMS (-n)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS server</p>'
pcp_row_mid
echo "   <p><a href=\"http://$SERVER_IP:9000/\" target=\"_blank\">$SERVER_IP</a></p>"
pcp_row_end
echo "   <p>Web UI $(pcp_status_html "$lms_st") - click IP to open</p>"
pcp_row_close
pcp_row_start even
echo '   <p>Player status</p>'
pcp_row_mid
echo "   <p>$(pcp_status_html "$status")</p>"
pcp_row_end
echo '   <p>systemd service: squeezelite</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS mode / track</p>'
pcp_row_mid
echo "   <p>$lms_mode &nbsp;/&nbsp; $lms_title</p>"
pcp_row_end
echo '   <p>Reported by LMS</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Volume</p>'
pcp_row_mid
echo "   <p>$lms_volume</p>"
pcp_row_end
echo '   <p>LMS player volume (0-100)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Output device</p>'
pcp_row_mid
echo "   <p>$OUTPUT_DEVICE</p>"
pcp_row_end
echo '   <p>ALSA device (-o)</p>'
pcp_row_close
pcp_table_end

echo '<form method="post" action="/cgi-bin/main.cgi">'
pcp_table_top "Player Control"
pcp_row_start even
echo '   <p>Transport</p>'
pcp_row_mid
echo '   <p></p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="lms_prev">|&lt;&lt; Prev</button> <button type="submit" name="action" value="lms_play">Play</button> <button type="submit" name="action" value="lms_pause">Pause</button> <button type="submit" name="action" value="lms_stop">Stop</button> <button type="submit" name="action" value="lms_next">Next &gt;&gt;|</button>'
pcp_row_start odd
echo '   <p>Volume</p>'
pcp_row_mid
echo '   <p></p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="vol_dn">- 5</button> <input class="large13" type="text" name="volume" value="" size="4" maxlength="3" placeholder="0-100"> <button type="submit" name="action" value="vol_set">Set</button> <button type="submit" name="action" value="vol_up">+ 5</button> <button type="submit" name="action" value="lms_mute">Mute</button> <button type="submit" name="action" value="lms_unmute">Unmute</button>'
pcp_table_end
echo '</form>'

echo '<form method="post" action="/cgi-bin/main.cgi">'
pcp_table_top "System"
pcp_row_start even
echo '   <p>CPU temperature</p>'
pcp_row_mid
echo "   <p>$(pcp_get_cpu_temp)</p>"
pcp_row_end
echo '   <p>A20 SoC</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Uptime</p>'
pcp_row_mid
echo "   <p>$(pcp_get_uptime)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>Memory</p>'
pcp_row_mid
echo "   <p>$(pcp_get_memory)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Disk</p>'
pcp_row_mid
echo "   <p>$(pcp_get_disk)</p>"
pcp_row_end
echo '   <p>root filesystem - "Expand rootfs" fills the whole card</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Kernel</p>'
pcp_row_mid
echo "   <p>$(pcp_get_kernel)</p>"
pcp_row_end
echo "   <p>IP $(pcp_get_ip) / MAC $(pcp_get_mac)</p>"
pcp_row_close
pcp_row_start odd
echo '   <p>Squeezelite</p>'
pcp_row_mid
echo "   <p>$(pcp_get_squeezelite_version)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="expandfs">Expand rootfs</button> <button type="submit" name="action" value="restart">Restart player</button> <button type="submit" name="action" value="reboot">Reboot</button> <button type="submit" name="action" value="shutdown">Shutdown</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$status" "$lms_st" "$SERVER_IP"
exit 0
