#!/bin/sh
# Squeezelite Settings: name, LMS IP, output device, extra args, update button.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    save)
      pcp_load_config
      [ -n "$FRM_name" ] && PLAYER_NAME=$(pcp_clean_value "$FRM_name")
      [ -n "$FRM_server" ] && SERVER_IP=$(pcp_clean_value "$FRM_server")
      [ -n "$FRM_output" ] && OUTPUT_DEVICE=$(pcp_clean_value "$FRM_output")
      # Only overwrite extra args when the page posted the field
      [ "${FRM_extra+set}" = "set" ] && EXTRA_ARGS=$(pcp_clean_value "$FRM_extra")
      pcp_write_config
      systemctl daemon-reload 2>/dev/null
      systemctl restart squeezelite 2>/dev/null
      pcp_redirect "/cgi-bin/squeezelite.cgi"
      ;;
    restart)
      systemctl restart squeezelite 2>/dev/null
      pcp_redirect "/cgi-bin/squeezelite.cgi"
      ;;
    lms_scan)
      # Phase D server picker: re-render with the discovery results.
      pcp_redirect "/cgi-bin/squeezelite.cgi?scan=1"
      ;;
    lms_use)
      # Use a discovered server: set SB_SERVER_IP only (leaves every other
      # field alone) and restart the player.
      pcp_load_config
      SRV=$(pcp_clean_value "$FRM_lmsip")
      ok=$(printf '%s' "$SRV" | awk -F. 'NF == 4 { ok = 1; for (i = 1; i <= 4; i++) { if ($i !~ /^[0-9]+$/ || $i + 0 > 255) ok = 0 } print ok; exit } END { if (NF != 4) print 0 }')
      [ "$ok" = "1" ] || pcp_redirect "/cgi-bin/squeezelite.cgi?err=ip"
      SERVER_IP="$SRV"
      pcp_write_config
      systemctl daemon-reload 2>/dev/null
      systemctl restart squeezelite 2>/dev/null
      pcp_redirect "/cgi-bin/squeezelite.cgi?serverused=1&scan=1"
      ;;
    extra_reset)
      pcp_load_config
      EXTRA_ARGS=""
      ALSA_BUFFER=""; ALSA_PERIOD=""; SL_MAXRATE=""; SL_CODECS=""; SL_LOGLEVEL=""
      pcp_write_config
      systemctl daemon-reload 2>/dev/null
      systemctl restart squeezelite 2>/dev/null
      pcp_redirect "/cgi-bin/squeezelite.cgi"
      ;;
    update)
      pcp_load_config
      systemctl start squeezelite-web >/dev/null 2>&1 || true
      /usr/local/bin/slupdate.sh >/dev/null 2>&1 &
      sleep 1
      did_update=1
      ;;
    speakertest)
      pcp_load_config
      if pcp_speaker_test "$OUTPUT_DEVICE"; then
        pcp_redirect "/cgi-bin/squeezelite.cgi?test=ok"
      else
        pcp_redirect "/cgi-bin/squeezelite.cgi?test=fail"
      fi
      ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)
lms_st=$(pcp_get_lms_status)
options=$(pcp_device_options)
devcount=$(pcp_list_devices | wc -l)
# LMS Servers Found (Phase D server picker): discovery runs ONLY when the
# user pressed "Scan for LMS servers" (?scan=1) - a ~3 s UDP broadcast
# otherwise would slow every page load.
scan_msg=""
servers_html=""
if [ "$FRM_scan" = "1" ]; then
  found=$(pcp_lms_servers_found)
  if [ -n "$found" ]; then
    while IFS="$(printf '\t')" read -r sname sip; do
      [ -n "$sname" ] || continue
      es=$(pcp_html_escape "$sname")
      servers_html="$servers_html<tr class=\"even\"><td class=\"column150\"><p>$es</p></td><td class=\"column210\"><p>$sip</p></td><td><form method=\"post\" action=\"/cgi-bin/squeezelite.cgi\" style=\"display:inline;\"><input type=\"hidden\" name=\"action\" value=\"lms_use\"><input type=\"hidden\" name=\"lmsip\" value=\"$sip\"><button type=\"submit\" name=\"go\" value=\"1\">Use</button></form> <span style=\"font-size:11px;\">player reconnects to this server</span></td></tr>"
    done <<EOF
$found
EOF
  else
    scan_msg="<p style=\"color:#cc0000;\">No LMS servers answered the discovery broadcast - they may be off, or the network blocks UDP broadcasts.</p>"
  fi
fi
[ "$FRM_serverused" = "1" ] && scan_msg="<p style=\"color:#008800;\">Player updated: it now connects to $SERVER_IP (restart issued).</p>"
[ "$FRM_err" = "ip" ] && scan_msg="<p style=\"color:#cc0000;\">Invalid server IP - nothing was changed.</p>"
updated=""
if [ "$FRM_updated" = "1" ] || [ "${did_update:-}" = "1" ]; then
  updated="<p style=\"color:#008800;\">Update attempted - see the log below.</p>"
fi

update_html=""
if [ -r "$UPDATE_LOG" ]; then
  update_html="<pre style=\"background:#f4f4f4; padding:6px; overflow-x:auto;\">$(tail -n 12 "$UPDATE_LOG" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')</pre>"
else
  update_html="<p>No update log yet.</p>"
fi

pcp_page_start "Squeezelite Settings" squeezelite

cmdline=$(pcp_squeezelite_cmdline | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
echo '<form method="post" action="/cgi-bin/squeezelite.cgi">'
pcp_table_top "Squeezelite Settings"
# pCP shows the effective command string as the first row of the fieldset.
pcp_row_start even
echo '   <p>Squeezelite command string</p>'
pcp_row_mid
echo "   <p>$cmdline</p>"
pcp_row_end
echo '   <p>The exact command the player service runs (slstart.sh)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Player name</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"name\" value=\"$PLAYER_NAME\">"
pcp_row_end
echo '   <p>Specify the player name (-n). Default when empty: Olimex-pCP-&lt;last 4 of the board MAC&gt; (e.g. Olimex-pCP-908F), so several boards never collide on one server</p>'
pcp_row_close
pcp_row_start even
echo '   <p>LMS server IP</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"server\" value=\"$SERVER_IP\">"
pcp_row_end
echo "   <p>Lyrion Media Server IP (-s). Currently $(pcp_status_html "$lms_st") - <a href=\"http://$SERVER_IP:$LMS_WEB_PORT/\" target=\"_blank\">open LMS</a></p>"
pcp_row_close
pcp_row_start odd
echo '   <p>Output device</p>'
pcp_row_mid
echo "   <select class=\"large16\" name=\"output\">$options</select>"
pcp_row_end
if [ "$devcount" = "0" ]; then
  echo '   <p style="color:#cc0000;">No ALSA devices listed by squeezelite -l! Check Diagnostics &gt; Audio devices.</p>'
else
  echo "   <p>$devcount device(s) found (-o)</p>"
fi
pcp_row_close
pcp_row_start even
echo '   <p>Extra arguments</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"extra\" value=\"$EXTRA_ARGS\">"
pcp_row_end
echo '   <p>Extra command-line options ADDED to squeezelite. Default = EMPTY, which means the built-in defaults (ALSA buffer/period 80:4, all codecs, LMS-controlled volume). Normally filled by the Tweaks page; examples: -a 200:4::1: -r 96000 -C 5. "Restore default" clears this AND the Tweaks fields, then restarts the player.</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Status</p>'
pcp_row_mid
echo "   <p>$(pcp_status_html "$status")</p>"
pcp_row_end
echo '   <p>Current squeezelite status</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="save">Save</button> <button type="submit" name="action" value="restart">Restart player</button> <button type="submit" name="action" value="extra_reset">Restore default</button>'
pcp_table_end
echo '</form>'

# LMS Servers Found (Phase D server picker): scan button +, after a scan,
# one row per discovered server with a Use button (standalone table so the
# per-row Use forms are never nested inside the scan form).
echo '<form method="post" action="/cgi-bin/squeezelite.cgi">'
pcp_table_top "LMS Servers Found"
echo "$scan_msg"
pcp_row_start even
echo '   <p>Scan</p>'
pcp_row_mid
echo '   <p><button type="submit" name="action" value="lms_scan">Scan for LMS servers</button></p>'
pcp_row_end
echo '   <p>Broadcasts on the LAN (UDP 3483), takes about 3 seconds - "Use" makes the player reconnect to that server</p>'
pcp_row_close
pcp_table_end
echo '</form>'
if [ "$FRM_scan" = "1" ] && [ -n "$servers_html" ]; then
  echo '<table class="bggrey"><tr><td><div class="row"><fieldset><legend>Servers Answering</legend><table class="bggrey percent100">'
  echo "$servers_html"
  echo '</table></fieldset></div></td></tr></table>'
fi

test_msg=""
case "$FRM_test" in
  ok)   test_msg="<p style=\"color:#008800;\">Test tone played (440 Hz, about 3 seconds). The player was restarted.</p>" ;;
  fail) test_msg="<p style=\"color:#cc0000;\">Test tone failed - the output device could not be opened. Output:</p>" ;;
esac
test_log="${SPEAKER_TEST_LOG:-/tmp/a20-speaker-test.log}"
if [ -n "$test_msg" ] && [ -r "$test_log" ]; then
  test_msg="$test_msg<pre style=\"background:#f4f4f4; padding:6px; overflow-x:auto;\">$(tail -n 12 "$test_log" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')</pre>"
fi
echo '<form method="post" action="/cgi-bin/squeezelite.cgi">'
pcp_table_top "Speaker Test"
echo "$test_msg"
pcp_row_start even
echo '   <p>Test tone</p>'
pcp_row_mid
echo "   <p>Plays a 440 Hz sine on <b>$OUTPUT_DEVICE</b></p>"
pcp_row_end
echo '   <p>Stops the player for a few seconds (the player is restarted afterwards) - raise the volume on the Main page first if needed</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="speakertest">Play test tone (3 s)</button>'
pcp_table_end
echo '</form>'

echo '<form method="post" action="/cgi-bin/squeezelite.cgi">'
pcp_table_top "Update Squeezelite"
pcp_row_start even
echo '   <p>Installed version</p>'
pcp_row_mid
echo "   <p>$(pcp_get_squeezelite_version)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Source</p>'
pcp_row_mid
echo '   <p>Ralphy LMS clients (SourceForge), armhf build 2.0.0.1612</p>'
pcp_row_end
echo '   <p>Downloads, replaces /usr/bin/squeezelite, restarts the player</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="update">Download and install</button>'
pcp_table_end
echo '</form>'
echo "$update_html"

pcp_page_end "$PLAYER_NAME" "$status" "$lms_st" "$SERVER_IP"
exit 0
