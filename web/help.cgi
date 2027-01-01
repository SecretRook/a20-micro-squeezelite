#!/bin/sh
# help.cgi - local Help page: what every page and option on this player does
# (user request 2027-01-01: pCP's Help tab links to picoreplayer.org - we
# cannot follow it there, ours describes THIS board's options instead).
# Read-only; same optional UI-password gate as every other page.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

pcp_load_config

status=$(pcp_get_status)
pcp_page_start "Help" ""

pcp_table_top "How this web UI is organised"
pcp_row_start even
echo '   <p>Player tabs (top)</p>'
pcp_row_mid
echo '   <p>One tab per piCorePlayer found on the LAN (from the LMS player list + pCP discovery) - the highlighted tab is this board. Click a tab to open that player</p>'
pcp_row_end
echo '   <p>This is the same list a real piCorePlayer shows; this board appears in THEIR tab lists too</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS tab</p>'
pcp_row_mid
echo '   <p>Opens the web UI of the LMS server this player streams from (hover shows its version). The tab appears when the server answers</p>'
pcp_row_end
echo '   <p>The label stays "LMS" - the version is only on hover (deliberate difference from pCP, which writes "LMS 9.1.1" in the tab)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Help tab</p>'
pcp_row_mid
echo '   <p>This page. pCP links Help to picoreplayer.org - ours stays on the board because the options differ</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Controls bar</p>'
pcp_row_mid
echo '   <p>Random, Volume Up/Down, Previous, Next, Play, Stop - sent to LMS for this player. Works on every page</p>'
pcp_row_end
echo '   <p>Same 7 buttons in the same order as piCorePlayer</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Nav tabs</p>'
pcp_row_mid
echo '   <p>Main Page, Squeezelite Settings, Network Settings, Tweaks, Drives, Lyrion, About. Diagnostics is a button on the Main Page (pCP does the same)</p>'
pcp_row_end
echo '   <p>Lyrion (nav, with the Lyrion logo) owns the LOCAL LMS server; the "LMS" tab in the player-tabs row above opens the SERVER the player streams from - two different things, named differently on purpose</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Footer (bottom bar)</p>'
pcp_row_mid
echo '   <p>player name | product + image version | kernel | squeezelite version | LMS connection state | date/time. Each segment stays unbroken when the bar wraps</p>'
pcp_row_end
echo '   <p>The image version segment tells you which build the card was flashed with (also on About)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Theme</p>'
pcp_row_mid
echo '   <p>The Light/Dark tab below the footer switches the whole UI (no JavaScript). Also on Tweaks &gt; Web UI Theme</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_table_end

pcp_table_top "Main Page"
pcp_row_start even
echo '   <p>Status rows</p>'
pcp_row_mid
echo '   <p>Squeezelite state, LAN LMS server + connection, player name, now playing, volume, output device</p>'
pcp_row_end
echo '   <p>A check mark means the service is up; a cross means it is not</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Additional functions</p>'
pcp_row_mid
echo '   <p>Update Squeezelite (download + install a new build), Diagnostics (dmesg/alsacap/service state), Backup (config download), Restart player, Stop, Reboot, Shutdown, Expand rootfs (fill the whole card)</p>'
pcp_row_end
echo '   <p>Reboot/Shutdown take a few seconds; the page keeps working when the player restarts</p>'
pcp_row_close
pcp_row_start even
echo '   <p>System information</p>'
pcp_row_mid
echo '   <p>CPU temperature, uptime, memory, disk usage, IP/MAC</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Music Card Share (SMB)</p>'
pcp_row_mid
echo '   <p>Shares the MUSIC SD card to Windows: \\name\music, guest read/write. Share ON/OFF and the share name live here</p>'
pcp_row_end
echo '   <p>The card auto-mounts on insert (label must be MUSIC). This is storage the board EXPORTS - drives the board consumes live on the Drives tab</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Date &amp; Time</p>'
pcp_row_mid
echo '   <p>Timezone dropdown and custom NTP servers (chrony), NTP ON/OFF</p>'
pcp_row_end
echo '   <p>The board has no battery clock - time comes from the network at boot, so set the timezone once</p>'
pcp_row_close
pcp_table_end

pcp_table_top "Squeezelite Settings"
pcp_row_start even
echo '   <p>Command string</p>'
pcp_row_mid
echo '   <p>First row: the exact squeezelite command line in effect - what the fields below produce</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Player name / LMS server IP</p>'
pcp_row_mid
echo '   <p>Name shown in LMS and on every player tab; server IP this player connects to. Save restarts the player</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>Output device / Extra arguments</p>'
pcp_row_mid
echo '   <p>ALSA device picker (the board analog codec plus plug/dmix variants) and free-form squeezelite options (-C idle close, -b buffers, ...)</p>'
pcp_row_end
echo '   <p>Restore default resets the extra arguments</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS Servers Found</p>'
pcp_row_mid
echo '   <p>Scan broadcasts the Slim discovery query (UDP 3483) and lists every LMS on the LAN; Use re-points the player at that server</p>'
pcp_row_end
echo '   <p>Only the server IP changes - player name and audio settings are kept</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Speaker Test</p>'
pcp_row_mid
echo '   <p>Plays a 440 Hz test tone for 3 seconds on the configured output, then restarts the player</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Update Squeezelite</p>'
pcp_row_mid
echo '   <p>Downloads and installs the Ralphy armhf build shown, then restarts the player</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_table_end

pcp_table_top "Network Settings"
pcp_row_start even
echo '   <p>Current Network</p>'
pcp_row_mid
echo '   <p>Read-only: interface, IP, gateway, DNS, MAC, DHCP/static mode</p>'
pcp_row_end
echo '   <p>pCP calls this tab "Wifi Settings" - ours also owns the wired adapter, hostname and recovery, hence the name</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>System Hostname</p>'
pcp_row_mid
echo '   <p>Sets the OS hostname (shown in the router and on SSH login)</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>WiFi</p>'
pcp_row_mid
echo '   <p>Radio on/off, SSID + password, Connect, Scan for networks (strongest first), Disconnect</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>WiFi Country Code</p>'
pcp_row_mid
echo '   <p>00 = world set plus the common country codes; applied to the running WiFi and re-applied at boot</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>WiFi IP Settings</p>'
pcp_row_mid
echo '   <p>DHCP (automatic) or a static IP for the WiFi adapter</p>'
pcp_row_end
echo '   <p>A bad static apply rolls itself back after 3 minutes so you cannot lock yourself out</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Recovery</p>'
pcp_row_mid
echo '   <p>One click restores the previous wired or WiFi configuration after a bad change</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_table_end

pcp_table_top "Tweaks"
pcp_row_start even
echo '   <p>Audio Tweaks</p>'
pcp_row_mid
echo '   <p>ALSA buffer (ms) and periods, max sample rate, codec list, log level, close-output idle time, network buffers, composed options preview</p>'
pcp_row_end
echo '   <p>Defaults suit the analog codec; change only for a reason</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Output Device</p>'
pcp_row_mid
echo '   <p>Everything ALSA sees (Devices seen) and the mixer controls squeezelite can use</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>CPU Pinning</p>'
pcp_row_mid
echo '   <p>Pins squeezelite to core 1 of the dual-core A20 (Off = all cores)</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Web UI Theme / Display Options</p>'
pcp_row_mid
echo '   <p>Light/Dark theme; hide the player tabs, controls bar or footer for kiosk screens (URL still reaches every page)</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>Display (Jivelite on HDMI)</p>'
pcp_row_mid
echo '   <p>Start/Stop/Restart the Squeezebox-Touch-style on-screen UI on the HDMI output, and whether it starts at boot</p>'
pcp_row_end
echo '   <p>Resolution and skin are chosen on the TV screen after it starts. Needs an HDMI display; headless it waits, it does not crash</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Auto Start</p>'
pcp_row_mid
echo '   <p>At boot: play one top-level LMS favorite, or send any LMS CLI command (e.g. randomplay tracks). Enabling one disables the other</p>'
pcp_row_end
echo '   <p>The player waits for the LMS connection (5 tries) before sending</p>'
pcp_row_close
pcp_table_end

pcp_table_top "Drives"
pcp_row_start even
echo '   <p>Add Drive</p>'
pcp_row_mid
echo '   <p>Type CIFS (//server/share) or Local device (SATA/USB, stored as its stable UUID). Pick a name - the mount point is /mnt/name</p>'
pcp_row_end
echo '   <p>User/password for protected shares; leave empty for guest</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Options</p>'
pcp_row_mid
echo '   <p>Defaults to ro (read-only). Common working set for a NAS: vers=3.0,uid=1001,gid=50,rw - older servers reject the default dialect or deny writes without uid/gid</p>'
pcp_row_end
echo '   <p>Mount/Unmount/Remove per drive; Remove forgets the drive (files on the server are never touched)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>At boot</p>'
pcp_row_mid
echo '   <p>Configured drives remount after the network is up; a drive that fails is logged and skipped, it never blocks boot</p>'
pcp_row_end
echo '   <p>Log: /var/log/a20-drives.log</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Lyrion wiring</p>'
pcp_row_mid
echo '   <p>After mounting: Lyrion &gt; Settings &gt; Media folders &gt; add /mnt/name, then rescan - the library does not pick it up by itself</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>Credentials</p>'
pcp_row_mid
echo '   <p>CIFS user/password are stored in plain text on the card, root-only readable (/etc/default/a20-drives.conf)</p>'
pcp_row_end
echo '   <p>The MUSIC card is the opposite direction - the board shares it OUT (Main Page &gt; Music Card Share)</p>'
pcp_row_close
pcp_table_end

pcp_table_top "LMS (Lyrion)"
pcp_row_start even
echo '   <p>Local server</p>'
pcp_row_mid
echo '   <p>The board ships Lyrion Music Server but starts as a PLAYER only - one server on the LAN is enough. Start/Stop/Restart and ENABLE at boot live here</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>LMS Interface</p>'
pcp_row_mid
echo '   <p>Links to the local server (when running) and to the LAN server the player is connected to</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>LMS web port</p>'
pcp_row_mid
echo '   <p>Change only if your server does not use 9000</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Rescan library</p>'
pcp_row_mid
echo '   <p>Asks the connected server to rescan - use after mounting a new drive or adding files</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_table_end

pcp_table_top "About, Backup, Security"
pcp_row_start even
echo '   <p>About</p>'
pcp_row_mid
echo '   <p>Versions (image stamp, kernel, squeezelite, BusyBox) and the update check against the GitHub releases</p>'
pcp_row_end
echo '   <p>Updates are a zip download + reflash, never an in-place upgrade</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Backup &amp; Restore (Main Page &gt; Config pages)</p>'
pcp_row_mid
echo '   <p>One click downloads a tar.gz of the configuration (player settings, SMB name, timezone/NTP, CPU pinning, UI password, network profiles incl. WiFi, LMS server prefs); Restore takes a previous file back, checking every member against a whitelist first</p>'
pcp_row_end
echo '   <p>A power-loss package also saves the config weekly (a20-backup) to the configured destination - internal /var/lib/a20-backup by default, pick a Drives mount or the music card on the Backup page (Backup destination fieldset, with a Back up now button); destinations under a Drives mount or the music card are skipped while that mount is absent. The journal is RAM-only to spare the card</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Security</p>'
pcp_row_mid
echo '   <p>Optional web UI password (off by default - keep the board on a trusted LAN) and SSH on/off</p>'
pcp_row_end
echo '   <p>Lost UI password: ssh in and delete /etc/a20-ui-auth. SSH off + web UI unreachable = reflash to recover</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>First boot</p>'
pcp_row_mid
echo '   <p>A fresh card walks through a setup wizard: player name, LMS server, timezone, theme, optional UI password</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>pcp CLI (over SSH)</p>'
pcp_row_mid
echo '   <p>play, pause, stop, next, prev, rand, up/down/volume N, power on|off, mode, rescan, wipecache, sls/slk/slr/sl (server select), rb (reboot), sd (shutdown), bu (backup), bs/br (backup then shutdown/reboot), help</p>'
pcp_row_end
echo '   <p>SSH login: root (password is in the image README)</p>'
pcp_row_close
pcp_table_end

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
