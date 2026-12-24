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
      pcp_compose_extra_args
      pcp_write_config
      systemctl restart squeezelite 2>/dev/null
      pcp_redirect "/cgi-bin/tweaks.cgi?saved=1"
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
mix=$(amixer -c 0 scontrols 2>/dev/null | sed -n "s/.*'\([^']*\)'.*/\1/p" | tr '\n' ' ')
if [ -n "$mix" ]; then
  echo "   <p>$mix</p>"
else
  echo '   <p style="color:#cc0000;">No ALSA mixer on card 0 (card missing or not loaded).</p>'
fi
pcp_row_end
echo '   <p>amixer -c 0 scontrols</p>'
pcp_row_close
pcp_table_end

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
