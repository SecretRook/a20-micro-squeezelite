#!/bin/sh
# Diagnostics: log viewer and command output, pCP-style.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

view="$FRM_view"
[ -n "$view" ] || view="summary"

esc() {
  printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'
}

run_view() {
  case "$1" in
    slstatus)
      systemctl status squeezelite --no-pager -l 2>&1 | head -n 40 ;;
    sllog)
      journalctl -u squeezelite -n 100 --no-pager 2>&1 | tail -n 100 ;;
    audio)
      echo '===== aplay -l ====='
      aplay -l 2>&1
      echo
      echo '===== squeezelite -l ====='
      /usr/bin/squeezelite -l 2>&1
      echo
      echo '===== squeezelite -L (volume controls) ====='
      /usr/bin/squeezelite -L 2>&1
      echo
      echo '===== /proc/asound/cards ====='
      cat /proc/asound/cards 2>&1
      echo
      echo '===== ls -la /dev/snd ====='
      ls -la /dev/snd 2>&1
      echo
      echo '===== loaded sound modules ====='
      lsmod 2>/dev/null | grep -E '^(snd|sun4i)' || echo '(none)'
      echo
      echo '===== amixer -c 0 scontrols ====='
      amixer -c 0 scontrols 2>&1
      echo
      # alsacap (Phase D item 22, pCP parity): dumps the ALSA hw params of
      # every card ("busy" is expected on cards a player is holding).
      if [ -x "$ALSACAP" ]; then
        echo '===== alsacap (ALSA hardware capabilities) ====='
        "$ALSACAP" 2>&1
        echo
      fi
      ;;
    dmesg)
      dmesg 2>/dev/null | grep -iE 'sun4i|codec|alsa|asoc|snd|audio' | tail -n 50
      [ -n "$(dmesg 2>/dev/null | grep -iE 'sun4i|codec|alsa|asoc|snd|audio' | tail -n 50)" ] || echo '(no audio-related kernel messages)' ;;
    network)
      echo '===== ip addr ====='
      ip addr 2>&1
      echo
      echo '===== ip route ====='
      ip route 2>&1
      echo
      echo '===== /etc/resolv.conf ====='
      cat /etc/resolv.conf 2>&1
      echo
      echo '===== /etc/network/interfaces.d/eth0 ====='
      cat /etc/network/interfaces.d/eth0 2>&1
      ;;
    web)
      journalctl -u squeezelite-web -n 50 --no-pager 2>&1 | tail -n 50 ;;
    update)
      if [ -r "$UPDATE_LOG" ]; then
        tail -n 60 "$UPDATE_LOG"
      else
        echo '(no update log yet)'
      fi ;;
    system)
      echo '===== uptime ====='
      uptime 2>&1
      echo
      echo '===== free -m ====='
      free -m 2>&1
      echo
      echo '===== df -h ====='
      df -h 2>&1
      echo
      echo '===== vcgencmd-free temperature ====='
      cat /sys/class/thermal/thermal_zone0/temp 2>&1
      ;;
    summary)
      echo "Player:    $PLAYER_NAME ($(pcp_get_status))"
      echo "LMS:       $SERVER_IP - web UI $(pcp_get_lms_status)"
      echo "Mode:      $(pcp_get_lms_mode) / $(pcp_get_lms_title)"
      echo "Volume:    $(pcp_get_lms_volume)"
      echo "Output:    $OUTPUT_DEVICE"
      echo "IP / MAC:  $(pcp_get_ip) / $(pcp_get_mac)"
      echo "Uptime:    $(pcp_get_uptime)"
      echo "Version:   $(pcp_get_squeezelite_version)"
      echo "Kernel:    $(pcp_get_kernel)"
      ;;
    *)
      echo 'Pick a section above.' ;;
  esac
}

pcp_load_config
status=$(pcp_get_status)

pcp_page_start "Diagnostics" diagnostics

# pCP-style secondary nav for the diagnostic sections (pCP's diagnostics.cgi
# has a nav7 button row: Main Page / Diagnostics / RPi / Network / Boot /
# Sound / Logs). We have 9 sections -> pCP's own nav9 class (9 x 103px =
# 927px, one row inside the 956px container).
cat <<'DIAGNAV'
<table class="navigation">
 <tr>
  <td>
   <p>
DIAGNAV
for v in summary slstatus sllog audio dmesg network web update system; do
  case "$v" in
    slstatus) lbl="Squeezelite Status" ;;
    sllog)    lbl="Squeezelite Log" ;;
    audio)    lbl="Audio Devices" ;;
    dmesg)    lbl="Kernel Audio Messages" ;;
    network)  lbl="Network" ;;
    web)      lbl="Web Server Log" ;;
    update)   lbl="Update Log" ;;
    system)   lbl="System" ;;
    summary)  lbl="Summary" ;;
  esac
  if [ "$v" = "$view" ]; then
    cls="nav9a"
  else
    cls="nav9"
  fi
  echo "    <a class=\"$cls\" href=\"/cgi-bin/diagnostics.cgi?view=$v\">$lbl</a>"
done
cat <<'DIAGNAVEND'
   </p>
  </td>
 </tr>
</table>
DIAGNAVEND

# Health (7 days) - ALWAYS VISIBLE (user decision 2027-01-01d: health
# trends are diagnostics, not setup, so they live here instead of Main).
# Rows: current value + sparkline (last 180 samples, gaps skipped) + a
# min/max caption over the same window. Blank fields show "-".
h_row() { # <label> <current-html> <caption>
  pcp_row_start "$h_parity"
  echo "   <p>$1</p>"
  pcp_row_mid
  echo "   <p>$2</p>"
  pcp_row_end
  echo "   <p>$3</p>"
  pcp_row_close
  case "$h_parity" in even) h_parity=odd ;; *) h_parity=even ;; esac
}
h_spark() { # <field>: spark svg or ""
  pcp_health_spark "$1"
}
h_num() { # <value>: echo it when numeric, else ""
  case "$1" in ''|*[!0-9]*) echo "" ;; *) echo "$1" ;; esac
}
if [ -s "$HEALTH_LOG" ]; then
  pcp_table_top "Health (7 days)"

  # CPU temperature (field 2, milli-Celsius -> C)
  h_parity=even
  t=$(h_num "$(pcp_health_field 2)")
  r=$(pcp_health_range 2)
  rcur=${r%%|*}; rrest=${r#*|}; rmin=${rrest%%|*}; rmax=${rrest#*|*}
  rmin=$(h_num "$rmin"); rmax=$(h_num "$rmax")
  tcur="-"; [ -n "$t" ] && tcur="$((t / 1000)) C"
  tmin="${rmin:+$((rmin / 1000)) C}"; tmax="${rmax:+$((rmax / 1000)) C}"
  h_row "CPU temp" "$(h_spark 2) $tcur" "min ${tmin:--} / max ${tmax:--}"

  # LMS response (field 4, ms)
  l=$(h_num "$(pcp_health_field 4)")
  r=$(pcp_health_range 4)
  rmin=${r#*|}; rmin=${rmin%%|*}; rmax=${r##*|}
  lcur="-"; [ -n "$l" ] && lcur="$l ms"
  h_row "LMS response" "$(h_spark 4) $lcur" \
    "min ${rmin:--} / max ${rmax:--} ms ($SERVER_IP)"

  # Load average (field 3, 1-minute)
  ld=$(h_num "$(pcp_health_field 3)")
  r=$(pcp_health_range 3)
  rmin=${r#*|}; rmin=${rmin%%|*}; rmax=${r##*|}
  h_row "Load average" "$(h_spark 3) ${ld:--}" "min ${rmin:--} / max ${rmax:--}"

  # WiFi signal (field 5, percent; "-" on wired or no adapter)
  w=$(h_num "$(pcp_health_field 5)")
  r=$(pcp_health_range 5)
  rmin=${r#*|}; rmin=${rmin%%|*}; rmax=${r##*|}
  wcur="-"; [ -n "$w" ] && wcur="$w%"
  h_row "WiFi signal" "$(h_spark 5) $wcur" "min ${rmin:--} / max ${rmax:--} %"
  pcp_table_end
else
  pcp_table_top "Health (7 days)"
  h_parity=even
  h_row "Samples" "no samples yet" "the collector runs every 10 min (a20-health.timer)"
  pcp_table_end
fi

out=$(run_view "$view")
echo '<table class="bggrey">'
echo ' <tr>'
echo '  <td>'
echo '   <div class="row">'
echo '    <fieldset>'
echo "     <legend>Output: $view</legend>"
echo '     <pre style="background:#ffffff; padding:8px; overflow-x:auto; font-size:12px;">'
esc "$out"
echo '     </pre>'
echo '    </fieldset>'
echo '   </div>'
echo '  </td>'
echo ' </tr>'
echo '</table>'

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
