#!/bin/sh
# Tweaks: ALSA buffer/period, max sample rate, codecs, log level.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    save)
      pcp_load_config
      [ "${FRM_buffer+set}" = "set" ] && ALSA_BUFFER=$(pcp_clean_value "$FRM_buffer")
      [ "${FRM_period+set}" = "set" ] && ALSA_PERIOD=$(pcp_clean_value "$FRM_period")
      [ "${FRM_maxrate+set}" = "set" ] && SL_MAXRATE=$(pcp_clean_value "$FRM_maxrate")
      [ "${FRM_codecs+set}" = "set" ] && SL_CODECS=$(pcp_clean_value "$FRM_codecs")
      [ "${FRM_loglevel+set}" = "set" ] && SL_LOGLEVEL=$(pcp_clean_value "$FRM_loglevel")
      [ "${FRM_close+set}" = "set" ] && SL_CLOSE=$(pcp_clean_value "$FRM_close")
      [ "${FRM_buffers+set}" = "set" ] && SL_BUFFERS=$(pcp_clean_value "$FRM_buffers")
      pcp_compose_extra_args
      pcp_write_config
      systemctl restart squeezelite 2>/dev/null
      pcp_redirect "/cgi-bin/tweaks.cgi?saved=1"
      ;;
    cpu_pin_on)
      pcp_set_cpu_pin 1
      pcp_redirect "/cgi-bin/tweaks.cgi?cpu=1"
      ;;
    cpu_pin_off)
      pcp_set_cpu_pin off
      pcp_redirect "/cgi-bin/tweaks.cgi?cpu=1"
      ;;
    theme_light)
      pcp_load_config
      THEME=Light
      pcp_write_config
      pcp_redirect "/cgi-bin/tweaks.cgi?theme=1"
      ;;
    theme_dark)
      pcp_load_config
      THEME=Dark
      pcp_write_config
      pcp_redirect "/cgi-bin/tweaks.cgi?theme=1"
      ;;
    ui_save)
      # Display options (pCP: Display piCorePlayer Tabs / LMS Controls
      # Toolbar / Footer). Unchecked checkboxes are not posted -> 0.
      pcp_load_config
      SL_UI_TABS=0; [ "$FRM_ui_tabs" = "1" ] && SL_UI_TABS=1
      SL_UI_CONTROLS=0; [ "$FRM_ui_controls" = "1" ] && SL_UI_CONTROLS=1
      SL_UI_FOOTER=0; [ "$FRM_ui_footer" = "1" ] && SL_UI_FOOTER=1
      pcp_write_config
      pcp_redirect "/cgi-bin/tweaks.cgi?display=1"
      ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)
saved=""
[ "$FRM_saved" = "1" ] && saved="<p style=\"color:#008800;\">Settings saved and player restarted.</p>"

logsel=""
for lv in off error warn info debug sdebug; do
  if [ "$lv" = "$SL_LOGLEVEL" ]; then
    logsel="$logsel<option value=\"$lv\" selected>$lv</option>"
  else
    logsel="$logsel<option value=\"$lv\">$lv</option>"
  fi
done

pcp_page_start "Tweaks" tweaks

echo '<form method="post" action="/cgi-bin/tweaks.cgi">'
pcp_table_top "Audio Tweaks"
echo "$saved"
pcp_row_start even
echo '   <p>ALSA buffer (ms)</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"buffer\" value=\"$ALSA_BUFFER\">"
pcp_row_end
echo '   <p>-a buffer time (80 recommended for analog out)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>ALSA periods</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"period\" value=\"$ALSA_PERIOD\">"
pcp_row_end
echo '   <p>-a period count (4 recommended)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Max sample rate (Hz)</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"maxrate\" value=\"$SL_MAXRATE\" placeholder=\"e.g. 96000\">"
pcp_row_end
echo '   <p>-r resampling limit (empty = card default)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Codecs</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"codecs\" value=\"$SL_CODECS\" placeholder=\"flac,pcm,mp3,ogg,aac\">"
pcp_row_end
echo '   <p>-c codec list (empty = all built in)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Log level</p>'
pcp_row_mid
echo "   <select class=\"large13\" name=\"loglevel\"><option value=\"\">default</option>$logsel</select>"
pcp_row_end
echo '   <p>-d all=level (debug writes to journal)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Close output idle (s)</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"close\" value=\"$SL_CLOSE\" placeholder=\"e.g. 10\">"
pcp_row_end
echo '   <p>-C seconds idle before closing the device (empty = keep open)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Buffers (KB)</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"buffers\" value=\"$SL_BUFFERS\" placeholder=\"stream:output e.g. 2048:3445\">"
pcp_row_end
echo '   <p>-b internal buffers (empty = squeezelite default)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Composed options</p>'
pcp_row_mid
echo "   <p>$EXTRA_ARGS</p>"
pcp_row_end
echo '   <p>Sent as SB_EXTRA_ARGS at player start</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="save">Save</button>'
pcp_table_end
echo '</form>'

pcp_table_top "Output Device"
pcp_row_start even
echo '   <p>Devices seen</p>'
pcp_row_mid
devs=$(pcp_list_devices_full)
if [ -n "$devs" ]; then
  printf '%s\n' "$devs" | while IFS="$(printf '\t')" read -r dv dd; do
    [ -n "$dv" ] || continue
    dv=$(printf '%s' "$dv" | sed 's/&/\&amp;/g; s/</\&lt;/g')
    dd=$(printf '%s' "$dd" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
    echo "   <p><b>$dv</b> &mdash; <span style=\"font-size:11px;\">$dd</span></p>"
  done
else
  echo '   <p style="color:#cc0000;">NONE - squeezelite -l returned no devices. Check Diagnostics.</p>'
fi
pcp_row_end
echo '   <p>squeezelite -l</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Mixer controls</p>'
pcp_row_mid
mix=$(pcp_list_mixer_controls | tr '\n' ' ' | sed 's/ $//')
if [ -z "$mix" ]; then
  mix=$(amixer -c 0 scontrols 2>/dev/null | sed -n "s/.*'\([^']*\)'.*/\1/p" | tr '\n' ' ' | sed 's/ $//')
fi
if [ -n "$mix" ]; then
  echo "   <p>$mix</p>"
else
  echo '   <p style="color:#cc0000;">No mixer controls found (squeezelite -L / amixer empty).</p>'
fi
pcp_row_end
echo '   <p>squeezelite -L (controls usable with -V)</p>'
pcp_row_close
pcp_table_end

cpu_msg=""
[ "$FRM_cpu" = "1" ] && cpu_msg="<p style=\"color:#008800;\">CPU pinning updated and player restarted.</p>"
pin=$(pcp_get_cpu_pin)
aff=$(pcp_cpu_affinity_now)
echo '<form method="post" action="/cgi-bin/tweaks.cgi">'
pcp_table_top "CPU Pinning"
echo "$cpu_msg"
pcp_row_start even
echo '   <p>Configured</p>'
pcp_row_mid
if [ -n "$pin" ]; then
  echo "   <p>CPU core $pin (CPUAffinity=$pin)</p>"
else
  echo '   <p>off - all cores (no CPUAffinity)</p>'
fi
pcp_row_end
echo '   <p>systemd drop-in: squeezelite.service.d/cpu.conf</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Running affinity</p>'
pcp_row_mid
if [ -n "$aff" ]; then
  echo "   <p>$aff</p>"
else
  echo '   <p>n/a</p>'
fi
pcp_row_end
echo '   <p>taskset mask of the squeezelite process (0,1 = both cores, 1 = core 1 only)</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="cpu_pin_on">Pin to core 1</button> <button type="submit" name="action" value="cpu_pin_off">Off (all cores)</button>'
pcp_table_end
echo '</form>'

# Web UI theme (pCP: THEME=Light/Dark -> Dark.css link in the page head; the
# footer tab on every page toggles the same setting).
theme_msg=""
[ "$FRM_theme" = "1" ] && theme_msg="<p style=\"color:#008800;\">Theme applied.</p>"
echo '<form method="post" action="/cgi-bin/tweaks.cgi">'
pcp_table_top "Web UI Theme"
echo "$theme_msg"
pcp_row_start even
echo '   <p>Current theme</p>'
pcp_row_mid
if [ "$THEME" = "Dark" ]; then
  echo '   <p>Dark - Dark.css overrides on top of the pCP stylesheet</p>'
else
  echo '   <p>Light (default)</p>'
fi
pcp_row_end
echo '   <p>also toggled from the "Theme" tab at the bottom of every page</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="theme_light">Light</button> <button type="submit" name="action" value="theme_dark">Dark</button>'
pcp_table_end
echo '</form>'

# Display options (pCP Tweaks: Display piCorePlayer Tabs / LMS Controls
# Toolbar / Footer): hide the player-tabs bar, the LMS controls bar and/or the
# black footer bar. UI only - no player restart needed; SL_UI_TABS /
# SL_UI_CONTROLS / SL_UI_FOOTER in /etc/default/squeezelite (1 = show).
disp_msg=""
[ "$FRM_display" = "1" ] && disp_msg="<p style=\"color:#008800;\">Display options saved.</p>"
chk_tabs=""; [ "$SL_UI_TABS" != "0" ] && chk_tabs=" checked"
chk_ctrl=""; [ "$SL_UI_CONTROLS" != "0" ] && chk_ctrl=" checked"
chk_foot=""; [ "$SL_UI_FOOTER" != "0" ] && chk_foot=" checked"
echo '<form method="post" action="/cgi-bin/tweaks.cgi">'
pcp_table_top "Display Options"
echo "$disp_msg"
pcp_row_start even
echo '   <p>Player tabs</p>'
pcp_row_mid
echo "   <p><input type=\"checkbox\" name=\"ui_tabs\" value=\"1\"$chk_tabs> show the top player-tabs bar (Help, detected players, LMS version)</p>"
pcp_row_end
echo '   <p>untick to hide the bar on every page</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Controls bar</p>'
pcp_row_mid
echo "   <p><input type=\"checkbox\" name=\"ui_controls\" value=\"1\"$chk_ctrl> show the LMS controls bar (Random, Volume, Previous/Next, Play, Stop)</p>"
pcp_row_end
echo '   <p>untick for a kiosk-style display without the transport buttons</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Footer</p>'
pcp_row_mid
echo "   <p><input type=\"checkbox\" name=\"ui_footer\" value=\"1\"$chk_foot> show the black footer bar (player name, version, LMS state, time)</p>"
pcp_row_end
echo '   <p>the bottom Theme tab and the copyright line always stay</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="ui_save">Save display options</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
