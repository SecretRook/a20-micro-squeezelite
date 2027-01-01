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
    lms_random) pcp_lms_query randomplay tracks >/dev/null 2>&1; did_action=1 ;;
    update_sl)
      # pCP Main "Update Squeezelite Extensions" row -> same updater as the
      # Squeezelite Settings page; land there for the log banner.
      pcp_load_config
      systemctl start squeezelite-web >/dev/null 2>&1 || true
      /usr/local/bin/slupdate.sh >/dev/null 2>&1 &
      sleep 1
      pcp_redirect "/cgi-bin/squeezelite.cgi?updated=1"
      ;;
    goto_diag)
      pcp_redirect "/cgi-bin/diagnostics.cgi"
      ;;
    goto_backup)
      # pCP Main > Additional functions has a [Backup] button (its backup
      # writes to the SD card; ours downloads a config archive).
      pcp_redirect "/cgi-bin/backup.cgi"
      ;;
    vol_up)
      v=$(pcp_get_lms_volume); [ -n "$v" ] || v=0
      v=$((v + 5)); pcp_set_lms_volume "$v"; did_action=1 ;;
    vol_dn)
      v=$(pcp_get_lms_volume); [ -n "$v" ] || v=0
      v=$((v - 5)); pcp_set_lms_volume "$v"; did_action=1 ;;
    vol_set)
      pcp_set_lms_volume "$FRM_volume"; did_action=1 ;;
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
    ntp_on)
      systemctl enable --now chrony >/dev/null 2>&1
      did_action=1 ;;
    ntp_off)
      systemctl disable --now chrony >/dev/null 2>&1
      did_action=1 ;;
    time_save)
      pcp_time_apply "$FRM_tzone" "$FRM_ntpservers"
      did_action=1 ;;
    samba_on)
      # Share the music card over SMB (guest RW). Name from the config or
      # hostname. smb.conf is always (re)written so a foreign config cannot
      # block the start.
      name=$(pcp_sanitize_smb_name "$SMB_NAME")
      pcp_smb_conf_write "$name"
      systemctl enable --now smbd.service nmbd.service >/dev/null 2>&1
      did_action=1 ;;
    samba_off)
      # Stop sharing and disable at boot (smb.conf is kept).
      systemctl disable --now smbd.service nmbd.service >/dev/null 2>&1
      did_action=1 ;;
    samba_save)
      # Change the SMB name; rewrites smb.conf and bounces the daemons so
      # nmbd re-registers the new NetBIOS name (only when running).
      name=$(pcp_sanitize_smb_name "$FRM_smbname")
      SMB_NAME="$name"
      pcp_write_config
      pcp_smb_conf_write "$name"
      if systemctl is-active --quiet smbd.service 2>/dev/null; then
        systemctl restart smbd.service nmbd.service >/dev/null 2>&1
      fi
      did_action=1 ;;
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

# The LMS controls toolbar is emitted above the banner by pcp_page_start
# (on every page).
pcp_page_start "Main Page" main
expanded=""
[ "$FRM_expanded" = "1" ] && expanded='<p style="color:#008800;">Root filesystem expanded to fill the SD card.</p>'
echo "$expanded"
if [ "$FRM_welcome" = "1" ]; then
  echo '<p style="color:#008800;">First-time setup complete - welcome! Every setting can be changed later on the Squeezelite Settings, Network Settings and Tweaks pages.</p>'
fi

# Local Lyrion Music Server lives on its own tab (lms.cgi), like pCP.
lms_conn=$(pcp_get_lms_connection)

echo '<form method="post" action="/cgi-bin/main.cgi">'
pcp_table_top "Main player functions"
# Indicator rows in the pCP style: tick/cross in the narrow cell, text right.
pcp_row_start even
echo "$(pcp_indicator_html "$status")"
pcp_row_mid
echo "   <p>Squeezelite is $(pcp_status_html "$status")</p>"
pcp_row_end
echo '   <p>systemd service: squeezelite</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LAN LMS server</p>'
pcp_row_mid
echo "   <p><a href=\"http://$SERVER_IP:$LMS_WEB_PORT/\" target=\"_blank\">$SERVER_IP</a> - $lms_conn</p>"
pcp_row_end
echo '   <p>The player uses this server; local server lives on the Lyrion tab</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Player name</p>'
pcp_row_mid
echo "   <p>$PLAYER_NAME</p>"
pcp_row_end
echo '   <p>Name sent to LMS (-n)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Now playing</p>'
pcp_row_mid
# Small cover art (image 14): only while something is actually playing or
# paused - a stopped player has no current track, so no cover. Served by
# LMS itself (/music/current/cover.jpg?player=NAME). URL is HTML-escaped
# (player names may contain & etc.).
cover=""
case "$lms_mode" in
  play|pause)
    cover_url=$(printf 'http://%s:%s/music/current/cover.jpg?player=%s' \
      "$SERVER_IP" "${LMS_WEB_PORT:-9000}" "$PLAYER_NAME")
    cover="<img src=\"$(pcp_html_escape "$cover_url")\" width=\"72\" height=\"72\" style=\"object-fit:cover; vertical-align:middle; margin-right:8px;\" alt=\"\">"
    ;;
esac
echo "   <p>$cover$lms_mode &nbsp;/&nbsp; $lms_title</p>"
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
pcp_buttons_row '<button type="submit" name="action" value="vol_dn">- 5</button> <input class="large13" type="text" name="volume" value="" size="4" maxlength="3" placeholder="0-100"> <button type="submit" name="action" value="vol_set">Set</button> <button type="submit" name="action" value="vol_up">+ 5</button>'
pcp_row_start odd
echo '   <p>Output device</p>'
pcp_row_mid
echo "   <p>$OUTPUT_DEVICE</p>"
pcp_row_end
echo '   <p>ALSA device (-o)</p>'
pcp_row_close
# pCP Main also carries Update Squeezelite Extensions + Diagnostics here.
pcp_row_start even
echo '   <p><button type="submit" name="action" value="update_sl">Update</button></p>'
pcp_row_mid
echo '   <p>Update Squeezelite</p>'
pcp_row_end
echo "   <p>Update the squeezelite binary from SourceForge (armhf) - version $(pcp_get_squeezelite_version)</p>"
pcp_row_close
pcp_row_start odd
echo '   <p><button type="submit" name="action" value="goto_diag">Diagnostics</button></p>'
pcp_row_mid
echo '   <p>Go to Diagnostics page</p>'
pcp_row_end
echo '   <p>Player status, logs, audio devices, network, system</p>'
pcp_row_close
pcp_row_start even
echo '   <p><button type="submit" name="action" value="goto_backup">Backup</button></p>'
pcp_row_mid
echo '   <p>Backup your changes</p>'
pcp_row_end
echo '   <p>Download a config archive (tar.gz of every setting) - Backup &amp; Restore page</p>'
pcp_row_close
pcp_table_end
echo '</form>'

echo '<form method="post" action="/cgi-bin/main.cgi">'
pcp_table_top "Additional functions"
pcp_buttons_row '<button type="submit" name="action" value="restart">Restart player</button> <button type="submit" name="action" value="stop_player">Stop</button> <button type="submit" name="action" value="reboot">Reboot</button> <button type="submit" name="action" value="shutdown">Shutdown</button> <button type="submit" name="action" value="expandfs">Expand rootfs</button>'
pcp_row_start even
echo '   <p>Config pages</p>'
pcp_row_mid
echo '   <p><a href="/cgi-bin/backup.cgi">Backup &amp; Restore</a> &nbsp;-&nbsp; <a href="/cgi-bin/security.cgi">UI password</a></p>'
pcp_row_end
echo '   <p>Save/restore all settings; optional web UI login</p>'
pcp_row_close
pcp_table_end
echo '</form>'

# System information (info-only rows, pCP keeps version info on Main too).
pcp_table_top "System information"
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
echo '   <p>Root filesystem - "Expand rootfs" fills the whole card</p>'
pcp_row_close
pcp_row_start even
echo '   <p>IP / MAC</p>'
pcp_row_mid
echo "   <p>$(pcp_get_ip) / $(pcp_get_mac)</p>"
pcp_row_end
echo '   <p>As assigned by the network (Network Settings for static)</p>'
pcp_row_close
pcp_table_end

# Music card SMB share (image 5): guest RW share of /media/music.
smb_state=$(pcp_get_samba_state)
smb_html=$(pcp_status_html "$smb_state")
music_st=$(pcp_get_music_status)
[ -n "$SMB_NAME" ] || SMB_NAME=$(hostname 2>/dev/null)
echo '<form method="post" action="/cgi-bin/main.cgi">'
pcp_table_top "Music Card Share (SMB)"
pcp_row_start even
echo '   <p>Share status</p>'
pcp_row_mid
echo "   <p>$smb_html &nbsp;- PCs reach \\\\name\\music</p>"
pcp_row_end
echo '   <p>Guest access, no password - drag-drop MP3 folders from Windows</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Music card</p>'
pcp_row_mid
echo "   <p>$music_st</p>"
pcp_row_end
echo '   <p>SD card labelled MUSIC in the full-size slot; auto-mounts on insert</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Share name</p>'
pcp_row_mid
echo "   <p><input class=\"large13\" type=\"text\" name=\"smbname\" value=\"$SMB_NAME\" size=\"16\" maxlength=\"15\"> <button type=\"submit\" name=\"action\" value=\"samba_save\">Save name</button></p>"
pcp_row_end
echo '   <p>Letters/digits/dash only, max 15 chars - PCs reach \\name\music</p>'
pcp_row_close
# When the LMS server runs piCorePlayer, tell the user exactly how to feed
# this card's share into that server's library.
if [ "$(pcp_get_server_is_pcp)" = "yes" ]; then
  board_ip=$(pcp_get_ip)
  pcp_row_start even
  echo '   <p>piCorePlayer server</p>'
  pcp_row_mid
  echo '   <p>detected</p>'
  pcp_row_end
  echo '   <p>To use THIS card as a server library: open the pCP web UI</p>'
  pcp_row_close
  pcp_row_start odd
  echo '   <p>pCP mount settings</p>'
  pcp_row_mid
  echo "   <p>//$board_ip/$SMB_NAME &nbsp;-&nbsp; user: guest, no password, SMB3</p>"
  pcp_row_end
  # pCP calls its equivalent page "Network Disk Mount"; on this board that
  # lives on the Drives tab (user report 2027-01-01: the old text said
  # "Network Disk Mount page" with no hint of where that is here).
  echo '   <p>Mount it on the board first: <a href="/cgi-bin/drives.cgi">Drives tab</a> &gt; Add a drive (CIFS, target //server/share), then Lyrion &gt; Media folders: add the mount path (/mnt/...) + rescan</p>'
  pcp_row_close
fi
pcp_buttons_row '<button type="submit" name="action" value="samba_on">Share ON</button> <button type="submit" name="action" value="samba_off">Share OFF</button>'
# Cross-link: the Drives page mounts storage the board CONSUMES (network
# shares, local SATA/USB disks). This share is the opposite direction -
# storage the board EXPORTS - so it lives here, not in the Drives table.
pcp_row_start odd
echo '   <p>More drives</p>'
pcp_row_mid
echo '   <p>Mount network shares or local disks (SATA/USB) on the board: Drives page</p>'
pcp_row_end
echo '   <p><a href="/cgi-bin/drives.cgi">Go to Drives</a></p>'
pcp_row_close
pcp_table_end
echo '</form>'

# Date & Time: timezone selector + NTP (chrony) control.
tz_cur=$(pcp_get_timezone)
dt_now=$(pcp_get_datetime)
ntp_sum=$(pcp_get_ntp_summary)
ntp_cur=$(pcp_get_ntp_servers)
echo '<form method="post" action="/cgi-bin/main.cgi">'
pcp_table_top "Date & Time"
pcp_row_start even
echo '   <p>Current time</p>'
pcp_row_mid
echo "   <p>$dt_now</p>"
pcp_row_end
echo "   <p>timezone: $tz_cur &nbsp;-&nbsp; NTP (chrony): $ntp_sum</p>"
pcp_row_close
pcp_row_start odd
echo '   <p>Timezone</p>'
pcp_row_mid
echo "   <p><select name=\"tzone\">$(pcp_timezone_options "$tz_cur")</select></p>"
pcp_row_end
echo '   <p>Current zone preselected - AEST/AEDT = Australia/Sydney</p>'
pcp_row_close
pcp_row_start even
echo '   <p>NTP servers</p>'
pcp_row_mid
echo "   <p><input class=\"large13\" type=\"text\" name=\"ntpservers\" value=\"$ntp_cur\" size=\"24\" maxlength=\"200\" placeholder=\"blank = Debian pool\"></p>"
pcp_row_end
echo '   <p>Space-separated hosts/IPs; blank = default Debian pool</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="time_save">Apply date/time</button> <button type="submit" name="action" value="ntp_on">NTP ON</button> <button type="submit" name="action" value="ntp_off">NTP OFF</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$status" "$lms_st" "$SERVER_IP"
exit 0
