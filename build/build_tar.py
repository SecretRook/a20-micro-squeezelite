import io
import tarfile
import pathlib
import time

import pytsk3

# mtime for every file we stage into the rootfs (image 11 fix): 0 (epoch,
# "Jan 1 1970") broke Lyrion's Template::Provider - it treats a source with
# mtime 0 as nonexistent, so EVERY LMS web page rendered 0 bytes ("file
# error - ...: not found"). Use the build time; also makes the image sane
# for any other mtime-based freshness check.
BUILD_MTIME = int(time.time())

WORK = pathlib.Path(r'C:\Users\Phil\AppData\Local\Temp\opencode\a20-squeezelite')
IMG = WORK / 'A20-OLinuXino-bookworm-minimal-20261125-115700.img'
OUT = WORK / 'rootfs.tar.gz'
SQ = WORK / 'squeezelite' / 'extract' / 'squeezelite'
PCP_ASSETS = WORK / 'pcp-assets'
WEB = WORK / 'web'
EXTRA = WORK / 'extra'
# Image 10 (Phase C item 11): Xorg stack tarred from the live board
# (session 2026-12-30d) and the Jivelite 8 staging tree.
XORG_FILES = WORK / 'xorg_files.tar'
JL_STAGE = WORK / 'jivelite' / 'jl_stage' / 'opt' / 'jivelite'

ROOT_PASSWORD_HASH = '$6$2n94IUGV2EW2lUHd$gleeUMzLsnG0Nz9LY62.cY2pdsUjzScscKiFjhCSZ9ex.ohNl4ETxt0slSGVozodLBwEeGXRj7fNzVcXcGDh.0'  # 'a20micro'

etc_default = '''# Defaults for squeezelite (A20-OLinuXino-MICRO player)
# Managed by the A20 MICRO web UI (/var/www/squeezelite/cgi-bin)

# Player name shown in LMS. EMPTY = Olimex-pCP-<last 4 hex of the wired MAC>
# (computed by slstart.sh / pcp_lib.sh) so several boards on one LMS never
# collide. Set a fixed name here or on the Squeezelite Settings page to override.
SL_NAME=""

# ALSA output device
SL_SOUNDCARD="plughw:CARD=sun4icodec,DEV=0"

# Lyrion Media Server
SB_SERVER_IP="10.1.1.30"

# Extra squeezelite options (built by the Tweaks page; editable on Squeezelite Settings)
SB_EXTRA_ARGS="-a 80:4::1:"

# Tweaks fields (source of SB_EXTRA_ARGS above)
ALSA_BUFFER="80"
ALSA_PERIOD="4"
SL_MAXRATE=""
SL_CODECS=""
SL_LOGLEVEL=""
SL_CLOSE=""
SL_BUFFERS=""

# Web UI theme: Light (default) or Dark (Tweaks page / footer tab toggle)
THEME="Light"

# LMS web UI / JSON-RPC port of the LAN server (default 9000; the local
# bundled Lyrion server always listens on 9000)
LMS_WEB_PORT="9000"

# Web UI display options: 1 = show, 0 = hide (Tweaks page)
SL_UI_TABS="1"
SL_UI_CONTROLS="1"
SL_UI_FOOTER="1"

# WiFi regulatory country code (Network page, Phase D item 15): "00" = world
# (default) or an ISO 3166-1 alpha-2 code (e.g. AU). Applied with wpa_cli now
# and at boot (wifi-country.service).
WIFI_COUNTRY="00"

# Auto-start at boot (Tweaks page, pCP AUTOSTARTFAV/AUTOSTARTLMS parity):
# one top-level LMS favorite name OR one LMS CLI command, Enabled/Disabled.
# Enabling one disables the other.
AUTOSTARTFAV=""
A_S_FAV="Disabled"
AUTOSTARTLMS=""
A_S_LMS="Disabled"
'''

systemd_unit = '''[Unit]
Description=Squeezelite audio player
After=network-online.target
Wants=network-online.target
RequiresMountsFor=/boot

[Service]
Type=simple
EnvironmentFile=/etc/default/squeezelite
ExecStart=/usr/local/bin/slstart.sh
Restart=always
RestartSec=5
User=root

[Install]
WantedBy=multi-user.target
'''

web_unit = '''[Unit]
Description=Squeezelite web setup page
After=network.target
Wants=network.target

[Service]
Type=simple
ExecStart=/usr/bin/busybox httpd -f -p 80 -h /var/www/squeezelite
Restart=always
RestartSec=3
User=root

[Install]
WantedBy=multi-user.target
'''

index_html = '''<!DOCTYPE html>
<html lang="en-US">
<head>
 <meta charset="UTF-8">
 <meta http-equiv="refresh" content="1;url=/cgi-bin/main.cgi">
 <script>
 window.location.href = "/cgi-bin/main.cgi";
 </script>
 <title>A20 MICRO Squeezelite</title>
</head>
<body>
</body>
</html>
'''

# NOTE (image 14, 2027-01-01): bakes EVERYTHING that lived as live patches on
# the board after image 13 was built (everything since commit a24ab15: the
# audit round vs real pCP + the feature round). The image 13 notes stay below
# as history ("Release notes for image 13"); image 12/11/10 notes stay below
# those.
version_text = '''A20 MICRO Squeezelite image 14 (2027-01-01)
Base: Olimex A20-OLinuXino Debian Bookworm minimal 20261125
UI: pCP-style CGI pages (pcp_lib.sh) on busybox httpd
NEW in image 14 (everything since image 13 was built, 2027-01-01):
pCP audit round (compared page-by-page against real pCP 11.0.0/11.1.0
boxes): the toolbar gains the LMS tab on player-only boards (it queries the
CONFIGURED LMS server, not localhost), Help moved after the player tabs and
now opens a LOCAL Help page (help.cgi: 8 fieldsets describing every page
and option on this board - the real pCP links to picoreplayer.org, which an
offline board cannot do), the nav keeps the Lyrion tab with the Lyrion
logo, and the controls-bar glyphs are byte-identical to pCP (prev/next/
play/stop). Footer: each |-separated footer segment is an unbreakable
span (fseg) so "LMS 10.1.1.30: connected" can never split across two
lines, and the footer gained an "A20 MICRO Squeezelite image N" segment.
Feature round: Backup destination is configurable (Backup page fieldset:
internal /var/lib/a20-backup by default - off the MUSIC card - or a
mounted drive from a dropdown; mount guards run before any mkdir; "Back up
now" runs the backup and reports the result; help text updated). Cover
art: the Main page now-playing row shows a 72x72 cover-art thumbnail when
a track is playing or paused. Update badge: the toolbar shows
"Update: image N" when the update cache sees a newer release (links to
About). Health sparklines: a20-health.sh collects one sample every
10 minutes (systemd timer) into /var/lib/a20-health/samples.log
(epoch|temp_mC|load1|lms_ms|wifi_pct); the Diagnostics page gained a
"Health (7 days)" fieldset with CPU temperature, LMS response time, load
average and WiFi signal plus SVG sparklines (last 180 samples, styled for
both themes). Main page wording: the Music Card Share fieldset now says
"Mount it on the board first: Drives tab > Add a drive (CIFS, target
//server/share), then Lyrion > Media folders" and links to Drives; the
Drives page gained a matching Music card row (the music card is shared OUT
over SMB from the Main page) and lost its useless "Go to Main Page"
button fieldset; the Drives Options help documents the CIFS options recipe
vers=3.0,uid=1001,gid=50,rw for NAS servers that reject the default
read-only mount.
Release notes for image 13 (Phase E bug-fix pass, 2026-12-31):
Nav bar back to 7 tabs (Main Page, Squeezelite Settings, Network Settings,
Tweaks, Drives, Lyrion, About) using the .nav7 widths: "Squeezelite
Settings" now renders on ONE line (the image-12 8-tab .nav8 widths made it
wrap). Diagnostics is no longer a tab - like pCP 11.1.0 it is a button on
the Main Page ("Go to Diagnostics page"). Samba boot fix:
/var/lib/samba/private (secrets.tdb dir) is part of the image, so smbd
starts cleanly on a fresh card even when no Share ON/Save action has run
yet (image 12 failed with "smbd can not open secrets.tdb" after a config
restore). Drives page fix: removing a drive rewrites
/etc/default/a20-drives.conf via awk+mv, which dropped the file mode to
644 - the conf holds plain-text share credentials; the remove action now
restores mode 600 and cleans up the emptied /mnt/<name> directory.
Release notes for image 12 (Drives page - generic disk mounts, 2026-12-31):
a Drives tab (piCorePlayer parity) mounts network shares and local disks
at /mnt/<name> and remounts them at boot. CIFS shares (//server/share,
user/password or guest; mount.cifs + cifs.ko are already on the board)
and local block devices (SATA or USB; a /dev/sdXN path is stored as its
stable UUID via blkid) both work. Each drive gets a oneshot systemd unit
(a20-drive-<name>.service) running a generated wrapper; the boot wrapper
a20-drives.sh regenerates missing units after a config restore, starts
everything after network-online and retries a flaky mount once. The
Drives page lists each drive with its mount state and size/free space,
offers Mount/Unmount/Remove, and warns that CIFS credentials are stored
in plain text on the card (/etc/default/a20-drives.conf, root-only
readable). The nav bar had 8 tabs (.nav8 widths) in image 12; image 13
returns to 7 tabs. After mounting, add the mount path in Lyrion as a media
folder and rescan - the library does not pick it up automatically. NFS is
out of scope (no mount.nfs on this board); NTFS on a local drive is
untested.
Release notes for image 11 (Phase D + LMS fixes + power-loss package, 2026-12-30):
the Lyrion web UI works out of the box. Earlier images staged every file
with mtime 0 (epoch) and Lyrion's Template::Provider treats mtime-0
templates as nonexistent, so every LMS web page returned 200 with 0 bytes
("file error - ...: not found" in server.log) until the files were
touched by hand. The build now stamps real mtimes, so the first-boot
setup wizard at http://<board>:9000 renders immediately.
LMS server picker: the Squeezelite Settings page has a "LMS Servers
Found" fieldset - "Scan for LMS servers" broadcasts the Slim discovery
query (UDP 3483, /usr/local/bin/lmsdiscovery) and lists every answering
server with name and IP; a "Use" button per server re-points the player
at that server (only the server IP changes) and restarts squeezelite.
WiFi extras (piCorePlayer parity, Network Settings): WiFi radio on/off
buttons, a WiFi country-code selector (00 = world plus the 10 most common
ISO codes; saved to the config and applied to the running wpa_supplicant,
with a boot-time oneshot wifi-country.service re-applying it), DHCP or
static IP for the WiFi adapter (same 3-minute rollback safety as wired),
and a Recovery snapshot row that restores the previous WiFi profile after
a bad apply. SSH Access on the Security page: Turn SSH off/on buttons
(disable --now ssh.service / enable --now ssh.service; the web UI keeps
working either way).
Diagnostics audio view gained an alsacap section (the pCP 11.1 armhf
ALSA capability lister at /usr/local/bin/alsacap) dumping the card's
hardware params ("busy" is normal while squeezelite holds the device).
LMS playlists folder fix: the first-boot wizard defaulted the playlist
directory to the read-only music card, so the wizard warned it could not
write there; playlists now live in /var/lib/squeezeboxserver/playlists
(writable by the LMS user, survives music-card swaps).
Power-loss resilience (piCorePlayer-style read-only-lite): a20-backup.sh
saves the config, LMS prefs and playlists to the MUSIC card
(/media/music/a20-backup, keeps the newest 4, exits silently when no
card) on a systemd timer at boot + weekly; the journal is RAM-only
(Storage=volatile - the biggest idle SD writer is gone; app logs stay on
card); the root filesystem is fsck'd at every boot. Lost board = reflash
this image + restore the newest backup tarball + reboot. The web UI
password file is deliberately NOT in the backup (the music card is
guest-readable over SMB; removing /etc/a20-ui-auth is the password
reset).
Power button: a short press of the board's power key does a clean
systemd shutdown (logind HandlePowerKey=poweroff) - services stop and
the rootfs is remounted read-only before the board halts (~4 s hold =
PMIC hardware off). Safe to unplug once the board is halted.
Release notes for image 10 (Phase C item 11 - Jivelite on HDMI, 2026-12-30):
the Squeezebox Touch style on-screen UI now runs on the HDMI output. The
Xorg stack (xserver-xorg-core, xinit, libinput driver, libsdl1.2debian,
libdrm/libgl/libxcb deps) and Jivelite 8 (/opt/jivelite) are baked in;
jivelite.service starts it through a minimal X11 session (xinit + Xorg
on VT1, modesetting driver picks the TV's preferred mode automatically -
1080p TVs show 1920x1080). Jivelite's bundled fbcon-only SDL is renamed
*.fbcon so Debian's X11-enabled libSDL-1.2 wins; the rest (SDL_gfx/image/
ttf, lua, fonts, applets) comes from /opt/jivelite. The wrapper
(/usr/local/bin/jivelite-start.sh) waits while HDMI reports "disconnected"
so a headless board does not crash-loop, then starts X on hotplug; it
always exits 0 so a clean stop is not marked failed by systemd. New
"Display (Jivelite on HDMI)" fieldset on Tweaks: Jivelite state, HDMI
status + mode, Start at boot, and Start/Stop/Restart + ENABLE/DISABLE at
boot buttons; resolution/skin are chosen on the screen after Jivelite
starts (no setting here). The service is NOT enabled at boot by default
(the board stays a player-only out of the box); enable it from Tweaks or
"systemctl enable jivelite". Verified live on the board 2026-12-30:
service lifecycle (start/stop/restart/enable/disable), getty@tty1
hand-off, headless wait path, log rotation, and the Tweaks UI actions.
Release notes for image 9 (Phase B UX completion + Phase C auto-start, 2026-12-29):
Base: Olimex A20-OLinuXino Debian Bookworm minimal 20261125
UI: pCP-style CGI pages (pcp_lib.sh) on busybox httpd
NEW in image 9 (Phase B UX completion + Phase C auto-start, 2026-12-29):
first-boot setup wizard (wizard.cgi): until /etc/a20-setup-done exists every
page redirects to a one-form guide for player name, LMS server, timezone,
theme and optional web UI password (the marker is NOT baked into the image);
stylesheet links now carry ?imgN cache-busters (piCorePlayer.css, pCP_widths.css,
Dark.css) so a new image drops stale CSS; new "LMS web port" setting on the
Lyrion page (LMS_WEB_PORT, default 9000) for LMS servers not on port 9000;
new "Display Options" on Tweaks (SL_UI_TABS/SL_UI_CONTROLS/SL_UI_FOOTER) to
hide the player tabs, controls bar and footer for kiosk displays; new "System
Hostname" setting on Network Settings; pcp CLI gained "pcp bs" (backup then
shutdown) and "pcp br" (backup then reboot). Auto-start at boot (pCP parity):
new "Auto Start" fieldset on Tweaks using AUTOSTARTFAV/A_S_FAV and
AUTOSTARTLMS/A_S_LMS - play one top-level LMS favorite at boot, or send any
LMS CLI command (e.g. playlist play <URL>, randomplay tracks); enabling one
disables the other; the boot service a20-autostart.service waits for the
player to connect to LMS (5 tries x 1 s) and logs to /var/log/a20-autostart.log.
Release notes for image 8 (piCorePlayer parity + theme + CLI, verified live on the
board 2026-12-29): a page-by-page parity audit against a real
piCorePlayer 11.1.0 - the Random button is back in the top controls bar
(7 buttons: Random, Volume Up/Down, Previous, Next, Play, Stop - they
fit one row), status rows show pCP's check/cross glyphs, the Main page
gained "Update Squeezelite" and "Diagnostics" rows plus a Stop button,
Squeezelite Settings shows the effective command string as its first
row, the Diagnostics section chooser is a pCP-style button row, every
nav tab carries a tooltip and the banner links to About. pCP discovery:
the player tabs now also list pCP boxes whose squeezelite is NOT
currently connected to the LMS (pCP's own pcpd_cli discovery client,
UDP 50435 - the same source pCP's playerstabs.cgi uses; its libcurl
loader requirement is satisfied with a symlink, and the pcpd responder
is deliberately NOT shipped - it segfaults on this board and other
boards already see us via LMS). Light/Dark theme (pCP model, no
JavaScript): THEME="Light"|"Dark" in /etc/default/squeezelite, Dark.css
is layered after the base stylesheet, a "Light/Dark Theme" tab in the
footer of every page (theme.cgi) and a "Web UI Theme" fieldset on Tweaks
both toggle it; every page also gained the pCP warranty/copyright footer
and a favicon. New pcp CLI (/usr/local/bin/pcp, pCP docs parity) for SSH
users: play/pause/stop/next/prev/rand, up/down/volume, power on|off,
mode, rescan, wipecache, sls/slk/slr/sl, rb, sd, bu, help. The Main page
gained a Backup row. Timekeeping note: the board has no RTC by design -
chrony (NTP) sets the clock from the network at boot; set the timezone
on the Main page (Date & Time).
Release notes for image 7 (feature pack, all verified live on the board): Main page
"Additional functions" gained a "Config pages" row; new Backup & Restore
page (backup.cgi): one click downloads a tar.gz of the player config
(squeezelite settings, SMB name, timezone/NTP, CPU pinning drop-in, UI
password hash, NetworkManager profiles incl. WiFi PSK, LMS server.prefs)
and restores one member by member from a strict whitelist (any other
archive entry rejects the whole restore; nothing is written before the
whitelist passes); new Security page (security.cgi): OPTIONAL web UI
password (cookie session "a20auth", salted SHA-512 crypt hash in
/etc/a20-ui-auth root 0600; busybox httpd here has no .htpasswd and
strips the Authorization header, so the gate lives in pcp_lib.sh and
every CGI shows a login form served by login.cgi; lost password =
ssh root, rm /etc/a20-ui-auth; default = OFF); Squeezelite Settings
gained a Speaker Test (stops squeezelite, plays a bounded 440 Hz sine
with speaker-test on the configured output device, always restarts the
player, shows the speaker-test output tail); Tweaks gained CPU Pinning
(systemd drop-in CPUAffinity=1 pins squeezelite to core 1 of the dual
core A20, shows the running affinity from taskset, Off removes the
drop-in) and Network Settings gained a WiFi scan-picker (nmcli scan,
strongest first, Use fills the SSID field). url-decode fix found live:
/bin/sh is dash, whose printf %b has no \\xHH escape - pcp_urldecode now
decodes %XX in awk (it had silently broken restore uploads and the
login "next" target). Default change: the local Lyrion Media Server is
installed but NOT enabled at boot - the board is a player-only out of the
box; start it and/or ENABLE at boot from the Lyrion tab when you want the
board to be the server. Top controls bar: the Random, Mute and Unmute
buttons are gone - 6 buttons remain (Volume Up, Volume Down, Previous
Track, Next Track, Play, Stop) so the bar always fits on one row (the
pCP ctrlbutton CSS floats 132px buttons with margin-top:-12px; 8+ buttons
wrapped onto a second row and overlapped), and the bar is now shown above
the banner on EVERY page (pcp_page_start), not only on the Main page.
Cross-compatibility with piCorePlayer: every page now opens with pCP's
top toolbar row (Help tab + one tab per detected pCP player + LMS version
tab, same players filter as pCP's playerstabs.cgi: LMS "players" list,
model squeezelite, firmware ending pCP, active tab = this box). To make
the board appear in OTHER pCP boxes' player lists too, the squeezelite
binary's helo firmware literal is patched in place from '2.0.0-1612' to
'v2.0.0-pCP' (pCP's builds carry the same pCP suffix; -v output and the
actual build stay 2.0.0-1612). Player naming: the default name is now
Olimex-pCP-<last 4 hex of the wired MAC> (e.g. Olimex-pCP-908F) instead
of a fixed A20-Micro on every card - several boards never collide on one
server; set a name on Squeezelite Settings to override. The suffix is the
last 4 hex chars of the MAC (cut -c 9-12 after stripping colons).
This text lists the latest release first; the image 6 notes follow.
Release notes for image 6 (pCP-look UI, verified against a live piCorePlayer 11): the
web UI is rearranged to piCorePlayer layout - a transport/controls bar
(Random/Volume/Prev/Next/Play/Stop/Mute/Unmute) sits ABOVE the banner on
every page, the footer is pCP-format, and a new "Lyrion" tab (lms.cgi)
owns the LMS operations: status, version, Start at boot, LMS Interface
links, Start/Stop/Restart LMS + ENABLE/DISABLE at boot + Rescan library.
Nav mirrors pCP slot-for-slot: Main Page / Squeezelite Settings / Network
Settings / Tweaks / Diagnostics / Lyrion (with the Lyrion logo) / About.
Duplicate rows removed: kernel + squeezelite versions are About-only (the
Main page System information block shows CPU temp/Uptime/Memory/Disk/IP/
MAC), and the redundant Diagnostics link is gone from Main (the nav tab
covers it). piCorePlayer server detection fixed: pCP's "/" is a
meta-refresh page with no "piCorePlayer" text, so the SMB fieldset now
follows the redirect once before deciding - a real pCP server shows the
exact Network Disk Mount recipe rows on Main. The board runs the same
pages live (10.1.1.154) and everything was verified against it.
Network Settings static-IP safety-net fix (found by the live 3-minute
rollback test): the previous-config snapshot is now taken BEFORE the
nmcli change - it used to be taken after the modify, so the rollback
"restored" the new static config onto itself and DHCP never came back.
Proven live: static apply (10.1.1.199) answered at the new address, the
timer reverted to DHCP after ~3 min, and viewing the page at the new
address within the window confirms the static config (rollback cancelled).
NEW in image 5: Lyrion Music Server (LMS 9.1.1) baked in as a systemd
service (runs as its own service user, set up by lms-setup.service at
boot), switchable ON/OFF from the web UI; SD library card
support (LABEL=MUSIC at /media/music, exFAT via exfat-fuse + FAT32 via
dosfstools); SMB share of the SD card (minimal C-only Samba: smbd+nmbd,
no python3/ICU closure) with a configurable netbios name; USB WiFi support
(Ralink RT5370 dongle identified on board - firmware already present,
wpa_supplicant + NetworkManager wlan0 config via the web UI).
Live fixes baked in (2026-12-27 board session): network.cgi rewritten
around NetworkManager/nmcli (wired end0 + WiFi SSID/PSK; ifupdown was dead
code; CGI background jobs detach stdio - busybox httpd used to hang ~185 s
on every Apply); Main page gained the "Music Card Share (SMB)" fieldset
(share ON/OFF, netbios name field, card status); music card mounts on
insert via udev + LABEL=MUSIC (x-systemd.automount removed - it hung smbd
when no card was present; FAT32 works via 'auto' fstype, cards must be
labelled MUSIC); lms-setup.service creates the LMS service user and fixes
its dirs (incl. /var/log/squeezeboxserver - the scanner dies without it);
LMS ships its full CPAN .pm set (arch/5.36/DBI.pm must match the armhf
DBI.so); no --quiet (crashes Log4perl here); Samba SONAME symlinks +
tmpfiles.d for /run/samba + patched smbd/nmbd units (ExecCondition/
ExecStartPre helpers are not staged).
Fresh-card first-boot fixes (2026-12-27, found on the first real boot):
LMS unit runs as User=squeezeboxserver (with User=root the LogsDirectory=
stanza chowned /var/log/squeezeboxserver back to root at every start and
the scanner could not write); LMS waits for NTP before starting
(wait-clock.sh ExecStartPre - the fake-to-real clock jump on a fresh
card's first boot killed Log4perl); music-card fstab device-timeout
15s (the by-label udev symlink appeared after the 5s timeout, so the
boot-time mount failed).
Web UI update (2026-12-28, reboot-tested same day): Main page
"Local LMS Server (optional)" now shows the LAN LMS server + player
connection state, LMS ON/OFF/RESTART and ENABLE/DISABLE-at-boot buttons;
new "Date & Time" fieldset (timezone dropdown incl. Australia/* zones,
custom NTP servers via chrony, NTP ON/OFF - chrony is the NTP client,
there is no systemd-timesyncd); Tweaks gained -C idle-close and -b
buffer-size fields and the mixer row lists squeezelite -L controls;
About links the squeezelite option docs.
Fixes in image 4 (web UI): meta-refresh redirects everywhere (busybox httpd
sends CGI Location: as 200 -> white screens), Main page action handlers now
run AFTER config load (transport/volume/mute buttons were silent no-ops),
mute/unmute buttons + (muted) state via LMS "mixer muting", diagnostics
summary is a real overview, Tweaks device list shows descriptions one per
line (squeezelite 2.x format), extra-args help + Restore default, LMS IP
links to http://IP:9000/, muted-green header banner (L7), status bar shows
LMS server + connected state on Main/Squeezelite pages, HDMI boot banner
shows player name + "LMS <ip>: connected/unreachable" (with retry),
Expand-rootfs button on Main (grows partition + ext4 to fill the card).
Fixes in image 4 (boot): boot the MICRO FIT config (U-Boot default was LIME
whose DTB has the analog codec disabled - no sound card), fstab points at
/dev/mmcblk0p1, root filesystem writable, status shows one word.
Fixes in image 3: forced sun4i-codec load, SSH root login enabled,
HDMI console IP banner (ipshow.service), squeezelite update button,
static IP page with DHCP rollback safety.
'''

uenv_txt = '''# A20 MICRO Squeezelite player - u-boot env overrides
# boot_config FORCES the FIT configuration for THIS board. Without it U-Boot
# falls back to config-7739 (LIME) because the A20 MICRO has no detection
# EEPROM - and the LIME DTB has the analog codec DISABLED (no sound card).
boot_config=config-4614

# Overlays (none used)
fdtoverlays=
'''


def fs_read(path: str) -> bytes:
    f = fs.open(path)
    meta = f.info.meta
    return f.read_random(0, meta.size)


def patch_shadow(data: bytes) -> bytes:
    text = data.decode('utf-8', 'replace')
    lines = text.split('\n')
    for i, line in enumerate(lines):
        if line.startswith('root:'):
            fields = line.split(':')
            fields[1] = ROOT_PASSWORD_HASH
            lines[i] = ':'.join(fields)
            break
    return '\n'.join(lines).encode()


def patch_sshd(data: bytes) -> bytes:
    text = data.decode('utf-8', 'replace')
    kept = []
    for line in text.split('\n'):
        stripped = line.strip()
        if stripped.startswith('PermitRootLogin') or stripped.startswith('PasswordAuthentication'):
            continue  # drop active occurrences; sshd uses first-value-wins
        kept.append(line)
    kept.append('')
    kept.append('# Added by A20 image build 3')
    kept.append('PermitRootLogin yes')
    kept.append('PasswordAuthentication yes')
    return '\n'.join(kept).encode()


def patch_modules(data: bytes) -> bytes:
    text = data.decode('utf-8', 'replace')
    if 'sun4i-codec' in text:
        return data
    if not text.endswith('\n'):
        text += '\n'
    text += '# Analog audio codec (no udev coldplug on this image)\nsun4i-codec\n'
    return text.encode()


def patch_fstab(data: bytes) -> bytes:
    # The Olimex image's fstab references the ORIGINAL rootfs UUID, which no
    # longer exists after mke2fs creates our new rootfs -> boot-time rw remount
    # fails and root stays read-only (config saves break). Point at the device.
    text = data.decode('utf-8', 'replace')
    text = text.replace(
        'UUID=86c76014-45a1-4f19-9b1e-1d150ba6444c',
        '/dev/mmcblk0p1')
    return text.encode()


def safe_name(name: str) -> str:
    return name.lstrip('/')


# Paths already emitted into the tar as directories, so we never duplicate
# them. Populated by add_tar_member()/add_entry(); cleared at build start.
_emitted_dirs = set()

# Paths emitted as symlinks (e.g. lib -> usr/lib, sbin -> usr/sbin from the
# usrmerge base image). A real directory must NEVER be emitted beneath a
# symlink path: mke2fs would try to mkdir through the symlink and abort with
# "Ext2 inode is not a directory". Instead we rely on the symlink target
# (usr/lib, usr/sbin) already having the real directory.
_emitted_symlinks = set()


def _ancestor_is_symlink(name: str) -> bool:
    """True if any strict ancestor of `name` was emitted as a symlink."""
    parts = [p for p in name.split('/') if p]
    acc = ''
    for part in parts[:-1]:
        acc = (acc + '/' + part) if acc else part
        if acc in _emitted_symlinks:
            return True
    return False


def ensure_parent_dirs(name: str):
    """Emit DIRTYPE entries for every missing ancestor of `name`.

    mke2fs populates the filesystem from the tar in order and aborts with
    "File not found by ext2_lookup ... cannot find directory X to create Y"
    when a file/dir references a parent that was never emitted. The LMS
    data.tar has its top-level dir entries filtered out by lms_keep(), which
    left usr/share/perl5/Slim (and others) missing while their children were
    present. Call this before adding any entry so all ancestors exist.

    Ancestors that are symlinks (lib, sbin, bin) are skipped: the real
    directory lives at the symlink target and must not be re-created under
    the link path."""
    name = safe_name(name)
    if name in ('', '.', '/'):
        return
    if _ancestor_is_symlink(name):
        return
    parts = [p for p in name.split('/') if p]
    # Walk ancestors from the top down, emitting each one not yet seen.
    acc = ''
    for i, part in enumerate(parts[:-1]):  # exclude the final component
        acc = (acc + '/' + part) if acc else part
        full = acc
        if full not in _emitted_dirs:
            add_tar_member(full, tarfile.DIRTYPE, 0o755)


class TskReader:
    def __init__(self, fobj, size):
        self.fobj = fobj
        self.size = size
        self.pos = 0

    def read(self, size=-1):
        if size < 0:
            size = self.size - self.pos
        if size <= 0:
            return b''
        size = min(size, self.size - self.pos)
        if size <= 0:
            return b''
        data = self.fobj.read_random(self.pos, size)
        self.pos += len(data)
        return data

    def seek(self, offset, whence=0):
        if whence == 0:
            self.pos = offset
        elif whence == 1:
            self.pos += offset
        elif whence == 2:
            self.pos = self.size + offset
        return self.pos

    def tell(self):
        return self.pos

    def close(self):
        pass


def add_entry(tf: tarfile.TarFile, entry, path: str, read: bool = True):
    meta = entry.info.meta
    name = safe_name(path)
    if name in ('', '.'):
        return
    mode = meta.mode & 0o7777
    uid = meta.uid
    gid = meta.gid
    mtime = meta.mtime
    mtype = meta.type
    link = getattr(meta, 'link', None)
    if link is not None:
        link = link.decode('utf-8', 'replace') if isinstance(link, bytes) else str(link)
    if mtype == pytsk3.TSK_FS_META_TYPE_DIR:
        info = tarfile.TarInfo(name)
        info.type = tarfile.DIRTYPE
        info.mode = mode
        info.uid = uid
        info.gid = gid
        info.mtime = mtime
        tf.addfile(info)
        _emitted_dirs.add(name)
        return
    if mtype == pytsk3.TSK_FS_META_TYPE_LNK:
        info = tarfile.TarInfo(name)
        info.type = tarfile.SYMTYPE
        info.mode = mode
        info.uid = uid
        info.gid = gid
        info.mtime = mtime
        info.linkname = link or ''
        tf.addfile(info, io.BytesIO(b''))
        return
    if mtype == pytsk3.TSK_FS_META_TYPE_REG:
        info = tarfile.TarInfo(name)
        info.type = tarfile.REGTYPE
        info.mode = mode
        info.uid = uid
        info.gid = gid
        info.mtime = mtime
        info.size = meta.size
        fobj = fs.open(path)
        reader = TskReader(fobj, meta.size)
        if read:
            tf.addfile(info, reader)
        else:
            tf.addfile(info)
        return
    # Ignore char/block/fifo/socket for now.


def _name_is_sane(name: str) -> bool:
    """True if `name` is a usable path component.

    The source Olimex image contains a corrupt directory entry literally
    named '\\x01' inside /usr/lib/arm-linux-gnueabihf (a 9800-byte regular
    file masquerading as a dir name). mke2fs aborts on it with
    'Ext2 inode is not a directory'. Reject any component carrying control
    characters or the replacement char, so such damage is skipped rather
    than baked into the image."""
    if not name:
        return False
    if '\ufffd' in name:  # undecodable byte -> replacement char
        return False
    for ch in name:
        if ord(ch) < 0x20 or ord(ch) == 0x7f:
            return False
    return True


def walk(path: str):
    try:
        entry = fs.open(path)
    except Exception:
        return
    add_entry(tf, entry, path)
    try:
        d = fs.open_dir(path)
    except Exception:
        return
    for e in d:
        name = e.info.name.name.decode('utf-8', 'replace') if e.info.name else None
        if not name or name in ('.', '..'):
            continue
        if not _name_is_sane(name):
            try:
                print(f'  walk: skipping corrupt entry {name!r} under {path}')
            except UnicodeEncodeError:
                print('  walk: skipping corrupt (unprintable) entry')
            continue
        child = (path.rstrip('/') + '/' + name).lstrip('/')
        walk('/' + child)


def add_dir(path: str, mode: int = 0o755):
    name = safe_name(path)
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.mtime = BUILD_MTIME
    tf.addfile(info)


def add_from_bytes(path: str, data: bytes, mode: int):
    name = safe_name(path)
    info = tarfile.TarInfo(name)
    info.type = tarfile.REGTYPE
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.mtime = BUILD_MTIME
    info.size = len(data)
    tf.addfile(info, io.BytesIO(data))


def add_from_file(path: str, src: pathlib.Path, mode: int):
    add_from_bytes(path, src.read_bytes(), mode)


def add_symlink(path: str, target: str):
    name = safe_name(path)
    info = tarfile.TarInfo(name)
    info.type = tarfile.SYMTYPE
    info.mode = 0o777
    info.uid = 0
    info.gid = 0
    info.mtime = BUILD_MTIME
    info.linkname = target
    tf.addfile(info, io.BytesIO(b''))


def add_tar_member(name: str, mtype, mode: int, data: bytes = None, linkname: str = None):
    """Add a single tar entry (dir / reg / symlink) by explicit type."""
    name = safe_name(name)
    if name in ('', '.'):
        return
    info = tarfile.TarInfo(name)
    info.type = mtype
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.mtime = BUILD_MTIME
    if mtype == tarfile.DIRTYPE:
        if name in _emitted_dirs:
            return  # already emitted; never duplicate a directory entry
        tf.addfile(info)
        _emitted_dirs.add(name)
    elif mtype == tarfile.SYMTYPE:
        if name in _emitted_symlinks or name in _emitted_dirs:
            return  # don't shadow an existing symlink or directory
        info.linkname = linkname or ''
        tf.addfile(info, io.BytesIO(b''))
        _emitted_symlinks.add(name)
    else:
        info.type = tarfile.REGTYPE
        info.size = len(data or b'')
        tf.addfile(info, io.BytesIO(data or b''))


def lms_keep(name: str) -> bool:
    """Decide whether an LMS data.tar member belongs in the armhf image 5 rootfs.
    Keeps: armhf CPAN arch, arm-linux Bin, all arch-independent squeezeboxserver
    data (Graphics/HTML/lib/SQL/IR/Firmware/*.dat), Slim CPAN, sbin wrappers,
    etc/, var/ dirs, lintian overrides. Skips: docs, other CPAN/Bin arches,
    lib/systemd (handled separately with a User=root patch)."""
    n = name.lstrip('./')
    if not n or n == '.':
        return False
    if n.startswith('usr/share/doc/'):
        return False
    if n.startswith('lib/systemd/'):
        return False  # installed separately, patched to User=root
    if n.startswith('usr/share/squeezeboxserver/CPAN/'):
        # Keep the pure-perl modules beside arch/ AND the per-perl-version
        # trees under arch/<ver>/ (LMS's @INC prefers arch/5.36 over CPAN/,
        # and those .pm versions must match the armhf .so files). Drop ONLY
        # the compiled trees of other CPU arches (the deb also carries
        # aarch64-linux-thread-multi).
        rest = n[len('usr/share/squeezeboxserver/CPAN/'):]
        parts = rest.split('/')
        if parts[0] == 'arch' and len(parts) >= 4 and parts[3] == 'auto' \
                and parts[2] != 'arm-linux-gnueabihf-thread-multi-64int':
            return False
        return True
    if n.startswith('usr/share/squeezeboxserver/Bin/'):
        return n.startswith('usr/share/squeezeboxserver/Bin/arm-linux/')
    if n.startswith('usr/share/squeezeboxserver/'):
        return True
    if (n.startswith('usr/share/perl5/Slim/') or n.startswith('usr/sbin/squeezeboxserver')
            or n.startswith('etc/') or n.startswith('var/')
            or n.startswith('usr/share/lintian/')):
        return True
    return False


def merge_lms_data_tar(tf, tar_path):
    """Merge the armhf subset of lms_extract/data.tar into the rootfs tar."""
    import tarfile as _tf
    added = 0
    with _tf.open(tar_path, 'r') as src:
        for m in src.getmembers():
            name = m.name
            if not lms_keep(name):
                continue
            clean = name.lstrip('./').lstrip('/')
            if not clean:
                continue
            mode = m.mode & 0o777
            ensure_parent_dirs(clean)
            if m.type == _tf.DIRTYPE:
                add_tar_member(clean, _tf.DIRTYPE, mode)
            elif m.type == _tf.SYMTYPE:
                add_tar_member(clean, _tf.SYMTYPE, mode, linkname=m.linkname)
            elif m.type == _tf.REGTYPE:
                fobj = src.extractfile(m)
                data = fobj.read()
                fobj.close()
                # executables and .so need 0755; keep tar mode otherwise
                add_tar_member(clean, _tf.REGTYPE, mode, data)
                added += 1
    print(f'  LMS data.tar: {added} files merged')
    return added


def patch_squeezelite_firmware(data: bytes) -> bytes:
    """pCP compatibility marker. pCP's playerstabs.cgi (top player-tab bar,
    fetched by setplayertabs() in piCorePlayer.js) only lists players whose
    LMS 'firmware' field ends with pCP (case "*pCP"). pCP's own squeezelite
    builds report e.g. '2.0.0-1524-pCP'; our Ralphy generic build reports
    '2.0.0-1612' and is silently excluded. The helo firmware comes from the
    binary literal 'Firmware=2.0.0-1612' (slimproto capabilities) - patch it
    IN PLACE, same length (no NUL games: squeezelite sends the capability
    buffer with its original size, so an embedded NUL would reach LMS -
    found live 2026-12-29), so the player reports 'v2.0.0-pCP' and appears
    in every pCP instance's player list (and in our own top bar via
    pcp_lms_players_list). Reversible: only this literal changes."""
    old = b'Firmware=2.0.0-1612'
    new = b'Firmware=v2.0.0-pCP'
    if old in data:
        return data.replace(old, new, 1)
    print('WARNING: squeezelite Firmware literal not found - no pCP marker patch')
    return data


def _unix_mode(rel: str) -> int:
    """Unix mode for a staged file. Windows stat() modes are useless (0666
    for everything writable, learned live 2026-12-27: staged binaries had no
    exec bit -> smbd 'Permission denied'), so decide by path:
    anything under a bin/ or sbin/ dir -> 0755, everything else -> 0644."""
    low = rel.lower()
    if '/bin/' in low or '/sbin/' in low or low.startswith('bin/') \
            or low.startswith('sbin/'):
        return 0o755
    return 0o644


def merge_local_tree(tf, rootdir, remap=None):
    """Merge a local staging tree file-wise into the rootfs tar, preserving modes.
    remap: optional function(relpath)->newpath or None to keep relpath."""
    import os
    rootdir = str(rootdir)
    added = 0
    for dirpath, dirnames, filenames in os.walk(rootdir):
        # ensure directories exist as tar entries too (apply remap to dirs as
        # well as files, otherwise a remapped lib/ tree would still emit a
        # real 'lib' directory over the base image's lib -> usr/lib symlink)
        rel_dir = os.path.relpath(dirpath, rootdir).replace('\\', '/')
        if rel_dir != '.':
            d_rel = remap(rel_dir) if remap is not None else rel_dir
            if d_rel is not None:
                add_tar_member(d_rel, tarfile.DIRTYPE, 0o755)
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, rootdir).replace('\\', '/')
            if remap is not None:
                newrel = remap(rel)
                if newrel is None:
                    continue
                rel = newrel
            else:
                rel = rel
            try:
                data = open(full, 'rb').read()
                ensure_parent_dirs(rel)
                add_tar_member(rel, tarfile.REGTYPE, _unix_mode(rel), data)
                added += 1
            except OSError as e:
                print(f'  merge_local_tree skip {rel}: {e}')
    print(f'  local tree {rootdir}: {added} files merged')
    return added


def _xorg_remap(rel: str):
    """Remap a staged Xorg-stack path into the usrmerged rootfs.
    The base image has /lib -> usr/lib and /sbin -> usr/sbin as SYMLINKS, so
    lib/... and sbin/... trees must land under usr/ (same reason as the img5
    remap). Everything else keeps its path."""
    if rel.startswith('lib/'):
        return 'usr/' + rel
    if rel.startswith('sbin/'):
        return 'usr/' + rel
    return rel


def merge_xorg_tar(tf, tar_path):
    """Merge the board-tarred Xorg stack (xorg_files.tar) into the rootfs tar.
    Members are regular files and symlinks only (dirs excluded - mke2fs
    creates parents via ensure_parent_dirs). lib/ and sbin/ trees are remapped
    under usr/ (usrmerged base image)."""
    added = 0
    skipped = 0
    with tarfile.open(tar_path, 'r') as src:
        for m in src.getmembers():
            name = m.name.lstrip('./').lstrip('/')
            if not name:
                continue
            clean = _xorg_remap(name)
            mode = m.mode & 0o777
            ensure_parent_dirs(clean)
            if m.type == tarfile.DIRTYPE:
                skipped += 1
                continue
            if m.type == tarfile.SYMTYPE:
                add_tar_member(clean, tarfile.SYMTYPE, mode, linkname=m.linkname)
                added += 1
            elif m.type == tarfile.REGTYPE:
                fobj = src.extractfile(m)
                data = fobj.read()
                fobj.close()
                add_tar_member(clean, tarfile.REGTYPE, mode, data)
                added += 1
    print(f'  Xorg tar: {added} files merged, {skipped} dirs skipped')
    return added


def merge_jivelite_stage(tf, rootdir):
    """Merge the Jivelite 8 staging tree (jl_stage/opt/jivelite) into /opt/
    jivelite. The bundled fbcon-only libSDL-1.2 is renamed *.fbcon so Debian's
    X11-enabled libSDL-1.2 (from the Xorg tar) wins under LD_LIBRARY_PATH -
    the same trick as on the live board (session 2026-12-30d)."""
    import os
    rootdir = str(rootdir)
    added = 0
    # Emit the top-level dirs first (opt, opt/jivelite) so mke2fs can create
    # children beneath them; os.walk yields the root first but rel_dir '.' is
    # skipped, so 'opt' would otherwise never be emitted.
    ensure_parent_dirs('opt/jivelite/bin')
    for dirpath, dirnames, filenames in os.walk(rootdir):
        rel_dir = os.path.relpath(dirpath, rootdir).replace('\\', '/')
        if rel_dir != '.':
            target_dir = 'opt/jivelite/' + rel_dir
            ensure_parent_dirs(target_dir)
            add_tar_member(target_dir, tarfile.DIRTYPE, 0o755)
        for fn in filenames:
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, rootdir).replace('\\', '/')
            target = 'opt/jivelite/' + rel
            # Rename the bundled fbcon SDL so it is never loaded as libSDL.
            if rel == 'lib/libSDL-1.2.so.0.11.4':
                add_tar_member('opt/jivelite/lib/libSDL-1.2.so.0.11.4.fbcon',
                                tarfile.REGTYPE, 0o644, open(full, 'rb').read())
                added += 1
                continue
            try:
                data = open(full, 'rb').read()
                ensure_parent_dirs(target)
                add_tar_member(target, tarfile.REGTYPE, _unix_mode(target), data)
                added += 1
            except OSError as e:
                print(f'  merge_jivelite_stage skip {rel}: {e}')
    # fbcon SDL symlink (libSDL-1.2.so.0.fbcon -> the renamed file), matching
    # the live board layout.
    add_symlink('opt/jivelite/lib/libSDL-1.2.so.0.fbcon',
                'libSDL-1.2.so.0.11.4.fbcon')
    print(f'  Jivelite stage: {added} files merged')
    return added


img_info = pytsk3.Img_Info(str(IMG))
fs = pytsk3.FS_Info(img_info, offset=10485760)

shadow_patched = patch_shadow(fs_read('/etc/shadow'))
sshd_patched = patch_sshd(fs_read('/etc/ssh/sshd_config'))
modules_patched = patch_modules(fs_read('/etc/modules'))
fstab_patched = patch_fstab(fs_read('/etc/fstab'))

OUT.unlink(missing_ok=True)
_emitted_dirs.clear()
with tarfile.open(OUT, mode='w:gz', compresslevel=6) as tf:
    root = fs.open('/')
    add_entry(tf, root, '/')
    walk('/')

    # --- directory skeleton for the overlay
    add_dir('/var/www')
    add_dir('/var/www/squeezelite')
    add_dir('/var/www/squeezelite/cgi-bin')
    add_dir('/var/www/squeezelite/css')
    add_dir('/var/www/squeezelite/images')
    add_dir('/usr/local/bin')
    add_dir('/etc/systemd/system/multi-user.target.wants')
    add_dir('/etc/systemd/system/getty.target.wants')

    # --- patched base files (replaces the walked originals)
    add_from_bytes('/etc/shadow', shadow_patched, 0o600)
    add_from_bytes('/etc/ssh/sshd_config', sshd_patched, 0o644)
    add_from_bytes('/etc/modules', modules_patched, 0o644)
    add_from_bytes('/etc/fstab', fstab_patched, 0o644)
    add_from_bytes('/etc/default/squeezelite', etc_default.encode(), 0o644)
    add_from_bytes('/etc/a20-image-version', version_text.encode(), 0o644)
    add_from_bytes('/boot/uEnv.txt', uenv_txt.encode(), 0o644)

    # --- services
    add_from_bytes('/etc/systemd/system/squeezelite.service', systemd_unit.encode(), 0o644)
    add_from_bytes('/etc/systemd/system/squeezelite-web.service', web_unit.encode(), 0o644)
    add_from_file('/etc/systemd/system/ipshow.service', WEB / 'ipshow.service', 0o644)
    # Auto-start at boot (pCP AUTOSTARTFAV/AUTOSTARTLMS parity): oneshot
    # service runs the wrapper after squeezelite; the wrapper exits 0 at once
    # when both settings are Disabled.
    add_from_file('/etc/systemd/system/a20-autostart.service', WEB / 'a20-autostart.service', 0o644)

    # --- programs
    add_from_bytes('/usr/bin/squeezelite', patch_squeezelite_firmware(SQ.read_bytes()), 0o755)
    add_from_file('/usr/local/bin/slstart.sh', WORK / 'slstart.sh', 0o755)
    add_from_file('/usr/local/bin/slupdate.sh', WEB / 'slupdate.sh', 0o755)
    add_from_file('/usr/local/bin/ipissue.sh', WEB / 'ipissue.sh', 0o755)
    add_from_file('/usr/local/bin/a20-autostart.sh', WEB / 'a20-autostart.sh', 0o755)
    # pCP's discovery client (from the pCP 11.1.0 image, armhf). pcp_player_tabs
    # runs it to find OTHER pCP boards whose squeezelite is not on our LMS
    # (same source pCP's playerstabs.cgi uses; verified live 2026-12-29 -
    # Kitchen 10.1.1.63 shows up via discovery while absent from the LMS list).
    # pcpd_cli has an unused NEEDED on libcurl.so.4 -> satisfy the loader with
    # a symlink to an installed lib (proven live; pcpd_cli imports no curl
    # symbols). The pcpd RESPONDER itself is NOT shipped: it segfaults on this
    # board (rc=139) and is only needed for OTHER boards to discover us when
    # our squeezelite is stopped - they already see us via LMS.
    add_from_file('/usr/local/bin/pcpd_cli', EXTRA / 'pcpd_cli', 0o755)
    add_symlink('/usr/lib/arm-linux-gnueabihf/libcurl.so.4',
                '/lib/arm-linux-gnueabihf/libz.so.1')
    # pcp CLI (docs.picoreplayer.org/information/pcp_cli/ parity): pCP-style
    # commands for SSH users (play/volume/rescan/rb/sd/bu/...), running on the
    # same pcp_lib.sh the web UI uses.
    add_from_file('/usr/local/bin/pcp', EXTRA / 'pcp', 0o755)
    # alsacap (Phase D item 22, pCP parity): pCP 11.1 armhf binary (links only
    # libasound+libc; verified on this board 2026-12-30 - "busy" is expected
    # while squeezelite holds the card). Diagnostics > Audio dumps it.
    add_from_file('/usr/local/bin/alsacap', EXTRA / 'alsacap', 0o755)
    # lmsdiscovery (Phase D server picker): Slim Discovery Protocol broadcast
    # ("eNAME?" -> UDP 3483), perl; prints "name<TAB>ip" per LMS on the LAN.
    add_from_file('/usr/local/bin/lmsdiscovery', EXTRA / 'lmsdiscovery', 0o755)
    # WiFi country boot apply (Phase D item 15): wrapper + oneshot unit,
    # enabled like a20-autostart (a no-op while WIFI_COUNTRY stays 00).
    add_from_file('/usr/local/bin/wifi-country.sh', WEB / 'wifi-country.sh', 0o755)
    add_from_file('/etc/systemd/system/wifi-country.service', WEB / 'wifi-country.service', 0o644)
    # Generic disk mounts (image 12, item 17): boot wrapper + oneshot unit.
    # Per-drive wrappers/units/cred files are GENERATED on the device by
    # drives.cgi / pcp_lib.sh; only the empty conf ships (0600, comment
    # header - comment lines are skipped by every conf parser).
    add_from_bytes('/usr/local/bin/a20-drives.sh',
                   (WEB / 'a20-drives.sh').read_bytes(), 0o755)
    add_from_bytes('/etc/systemd/system/a20-drives.service',
                   (WEB / 'a20-drives.service').read_bytes(), 0o644)
    add_from_bytes('/etc/default/a20-drives.conf', b'''# A20 MICRO drives (item 17). One line per drive:
# type|name|target|user|pass|options
# type: cifs (target //server/share) or dev (target /dev/sdXN or UUID=...)
# Managed by the Drives page. Credentials here are plain text (mode 600).
''', 0o600)

    # --- web UI
    add_from_bytes('/var/www/squeezelite/index.html', index_html.encode(), 0o644)
    add_from_file('/var/www/squeezelite/css/piCorePlayer.css', PCP_ASSETS / 'css' / 'piCorePlayer.css', 0o644)
    add_from_file('/var/www/squeezelite/css/pCP_widths.css', PCP_ASSETS / 'css' / 'pCP_widths.css', 0o644)
    add_from_file('/var/www/squeezelite/css/Dark.css', PCP_ASSETS / 'css' / 'Dark.css', 0o644)
    add_from_file('/var/www/squeezelite/images/olimex-header.jpg', WEB / 'olimex-header.jpg', 0o644)
    add_from_file('/var/www/squeezelite/images/lyrion.png', WEB / 'lyrion.png', 0o644)
    add_from_file('/var/www/squeezelite/images/favicon.png', WEB / 'favicon.png', 0o644)
    add_from_file('/var/www/squeezelite/cgi-bin/pcp_lib.sh', WEB / 'pcp_lib.sh', 0o644)
    for page in ('main.cgi', 'squeezelite.cgi', 'tweaks.cgi', 'network.cgi',
                 'diagnostics.cgi', 'drives.cgi', 'lms.cgi', 'about.cgi',
                 'help.cgi',
                 'index.cgi', 'backup.cgi', 'security.cgi', 'login.cgi',
                 'theme.cgi', 'wizard.cgi'):
        add_from_file(f'/var/www/squeezelite/cgi-bin/{page}', WEB / page, 0o755)

    # ================= IMAGE 5: LMS + SD/SMB/WiFi =================
    print('--- image 5: merging LMS data.tar (armhf subset) ---')
    merge_lms_data_tar(tf, WORK / 'lms_extract' / 'data.tar')

    print('--- image 5: merging lms_perl (perl XS deps) ---')
    merge_local_tree(tf, WORK / 'lms_perl')

    print('--- image 5: merging img5_files (Samba/SD/WiFi packages) ---')
    # The base image is usrmerged: /lib -> usr/lib and /sbin -> usr/sbin are
    # SYMLINKS. img5_files stages files under lib/... and sbin/..., which
    # would emit real directories over those symlinks and make mke2fs abort
    # ("Ext2 inode is not a directory"). Remap those trees into their real
    # targets so everything lands under usr/.
    def _img5_remap(rel: str):
        if rel.startswith('lib/'):
            return 'usr/' + rel
        if rel.startswith('sbin/'):
            return 'usr/' + rel
        return rel
    merge_local_tree(tf, WORK / 'img5_files', remap=_img5_remap)

    # SONAME symlinks for the staged samba libs. The debs ship them as
    # symlinks; the file-wise staging copies only the real files, so ldd
    # failed on smbd until these were created (fixed live 2026-12-27).
    # Targets match the staged versions exactly (verified on the live board).
    for _lnk, _tgt in (
        ('usr/lib/arm-linux-gnueabihf/libldb.so.2', 'libldb.so.2.6.2'),
        ('usr/lib/arm-linux-gnueabihf/libwbclient.so.0', 'libwbclient.so.0.15'),
        ('usr/lib/arm-linux-gnueabihf/libavahi-client.so.3', 'libavahi-client.so.3.2.9'),
        ('usr/lib/arm-linux-gnueabihf/libavahi-common.so.3', 'libavahi-common.so.3.5.4'),
    ):
        add_symlink('/' + _lnk, _tgt)

    # LMS systemd unit: install to /etc/systemd/system/ (this image has no
    # /lib/systemd). The staged file carries Windows CRLF (breaks $-anchored
    # edits on the board) - normalize to LF. It must run as the SERVICE USER:
    # with User=root, systemd's LogsDirectory= chowns /var/log/squeezeboxserver
    # back to root at EVERY start, so the scanner (self-dropped to
    # squeezeboxserver) cannot write (found on the first fresh-card boot,
    # 2026-12-27). lms-setup.service still creates the user + chowns at boot.
    lms_unit = (WORK / 'lms_unit_patched.service').read_bytes()
    lms_unit = lms_unit.replace(b'\r\n', b'\n')
    lms_unit = lms_unit.replace(b'User=root', b'User=squeezeboxserver')
    if b'wait-clock' not in lms_unit:
        lms_unit = lms_unit.replace(
            b'[Service]\n',
            b'[Service]\nExecStartPre=/usr/local/bin/wait-clock.sh\n', 1)
    add_from_bytes('/etc/systemd/system/lyrionmusicserver.service', lms_unit, 0o644)

    # Clock guard for LMS start: the board has no RTC. On a fresh card's
    # FIRST boot the clock starts at the image-build time and jumps +days
    # when NTP syncs; if the jump lands inside LMS's Log4perl init, LMS dies
    # ("Can't call method log on an undefined value", Appender.pm:189 -
    # reproduced on the first D3E75963 boot 2026-12-27). Wait (max ~90 s)
    # for a sane clock before starting; fake-hwclock makes later boots safe.
    wait_clock_sh = '''#!/bin/sh
# wait until the system clock looks real (NTP synced); max ~90 s, then go.
i=0
while [ "$i" -lt 45 ]; do
  now=$(date +%s)
  [ "$now" -gt 1797000000 ] && break
  sleep 2
  i=$((i + 1))
done
exit 0
'''
    add_from_bytes('/usr/local/bin/wait-clock.sh', wait_clock_sh.encode(), 0o755)

    # /etc/default/lyrionmusicserver: the deb ships SLIMOPTIONS="--quiet",
    # which CRASHES LMS's Log4perl init on this board ("Can't call method
    # log on an undefined value" at Log4perl/Appender.pm, verified live
    # 2026-12-27). Drop --quiet; stdout logging goes to the journal.
    # --user makes LMS drop to its service user (created by lms-setup.service
    # below) instead of falling back to 'nobody' and failing to write prefs.
    lms_etc_default = '''# Lyrion Music Server start options (image 5)
# The systemd unit runs as User=squeezeboxserver (set up by
# lms-setup.service); --user then makes LMS drop to the same user (harmless,
# kept for LMS's root-refusal safety).
# NOTE: do NOT add --quiet here - with --quiet LMS's Log4perl init crashes
# on this board; stdout logging goes to the journal instead.
SLIMUSER=squeezeboxserver
SLIMOPTIONS="--user squeezeboxserver"
'''
    add_from_bytes('/etc/default/lyrionmusicserver', lms_etc_default.encode(), 0o644)

    # lms-setup: create the LMS service user at boot and make its runtime
    # dirs writable, before lyrionmusicserver starts. Without this LMS drops
    # to 'nobody' (user missing) and cannot write /var/lib/squeezeboxserver.
    lms_setup_sh = '''#!/bin/sh
# Create the LMS service user and make its runtime dirs writable (image 5).
# LMS refuses to run as root and drops to the --user argument; without
# this setup it falls back to 'nobody' and fails to write its prefs.
id squeezeboxserver >/dev/null 2>&1 || useradd --system --no-create-home \\
    --home-dir /var/lib/squeezeboxserver --shell /usr/sbin/nologin squeezeboxserver
mkdir -p /var/lib/squeezeboxserver/prefs /var/lib/squeezeboxserver/cache \\
         /var/lib/squeezeboxserver/Plugins /var/lib/squeezeboxserver/playlists \\
         /var/log/squeezeboxserver
chown -R squeezeboxserver:squeezeboxserver /var/lib/squeezeboxserver \\
         /var/log/squeezeboxserver
'''
    add_from_bytes('/usr/local/sbin/lms-setup.sh', lms_setup_sh.encode(), 0o755)
    lms_setup_unit = '''[Unit]
Description=LMS service user + writable dirs (image 5)
Before=lyrionmusicserver.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/lms-setup.sh

[Install]
WantedBy=multi-user.target
'''
    add_from_bytes('/etc/systemd/system/lms-setup.service', lms_setup_unit.encode(), 0o644)
    add_symlink('/etc/systemd/system/multi-user.target.wants/lms-setup.service',
                '/etc/systemd/system/lms-setup.service')

    # LMS runtime dirs (unit expects them; LogsDirectory only works on systemd>=235)
    add_dir('/var/log/squeezeboxserver')
    add_dir('/var/lib/squeezeboxserver')
    add_dir('/var/lib/squeezeboxserver/prefs')
    add_dir('/var/lib/squeezeboxserver/cache')
    add_dir('/var/lib/squeezeboxserver/Plugins')  # real dir (data.tar Plugins is a symlink)

    # SD library card mount point + fstab entry (LABEL=MUSIC, device-agnostic).
    # NOTE (live-verified 2026-12-27): x-systemd.automount is a TRAP - with no
    # card inserted, any access to /media/music triggers a mount attempt that
    # BLOCKS (device timeout), which hung smbd ~90 s per connect and killed
    # the share. Use plain nofail + a short device timeout instead; hotplug
    # insert/remove is handled by the udev rule below. 'auto' fstype covers
    # both FAT32 (vfat) and exFAT (exfat-fuse via the mount.exfat symlink).
    add_dir('/media')
    add_dir('/media/music')
    fstab_music = fstab_patched.decode('utf-8', 'replace')
    if 'LABEL=MUSIC' not in fstab_music:
        # device-timeout 15s (was 5s): on the first fresh-card boot the udev
        # /dev/disk/by-label/MUSIC symlink appeared AFTER the 5s timeout and
        # the boot mount failed (journal: dev-disk-by...MUSIC.device timed
        # out). 15s covers the udev coldplug race; nofail keeps card-less
        # boots moving (found 2026-12-27).
        fstab_music += ('LABEL=MUSIC /media/music auto '
                        'nofail,x-systemd.device-timeout=15s,uid=0,gid=0 0 0\n')
    add_from_bytes('/etc/fstab', fstab_music.encode(), 0o644)

    # udev hotplug rule: mount/unmount on card insert/remove. The card must
    # carry the volume label MUSIC (fatlabel/dosfslabel; verified live).
    music_udev = (
        '# Music library card (LABEL=MUSIC) hotplug mounting for the A20 MICRO\n'
        'ACTION=="add",    SUBSYSTEM=="block", ENV{ID_FS_LABEL}=="MUSIC", '
        'RUN+="/usr/local/bin/music-card-mount.sh add"\n'
        'ACTION=="remove", SUBSYSTEM=="block", ENV{ID_FS_LABEL}=="MUSIC", '
        'RUN+="/usr/local/bin/music-card-mount.sh remove"\n'
    )
    add_from_bytes('/etc/udev/rules.d/95-music-card.rules',
                   music_udev.encode(), 0o644)

    # Hotplug mount helper (exact content proven live on the board)
    music_mount_sh = r'''#!/bin/sh
# Mount/unmount the music library card by LABEL=MUSIC (udev hotplug helper).
# add:    mount the first device carrying LABEL=MUSIC at /media/music
# remove: lazy-unmount /media/music
PATH=/usr/sbin:/usr/bin:/sbin:/bin
case "$1" in
  add)
    # give the kernel a moment to finish partition scanning
    sleep 1
    dev=$(blkid -l -o device -t LABEL=MUSIC 2>/dev/null | head -1)
    [ -n "$dev" ] || exit 0
    mountpoint -q /media/music && exit 0
    mount "$dev" /media/music 2>/dev/null \
      || mount -o uid=0,gid=0 "$dev" /media/music 2>/dev/null \
      || exit 0
    logger -t music-card "mounted $dev at /media/music"
    ;;
  remove)
    mountpoint -q /media/music || exit 0
    umount -l /media/music 2>/dev/null
    logger -t music-card "unmounted /media/music"
    ;;
esac
exit 0
'''
    add_from_bytes('/usr/local/bin/music-card-mount.sh',
                   music_mount_sh.encode(), 0o755)

    # 'auto' fstype probing for exFAT needs the mount.exfat helper name
    add_symlink('/usr/sbin/mount.exfat', '/usr/sbin/mount.exfat-fuse')

    # Power-loss resilience (image 11): config auto-backup to the music card
    # (timer: 2 min after boot + weekly; script also runs by hand; restore =
    # untar the newest archive over /, see the script header) + RAM-only
    # journal (pCP-style, kills the biggest idle card writer). The root
    # power button gives the clean-shutdown ritual; this covers surprise cuts.
    add_from_bytes('/usr/local/bin/a20-backup.sh',
                   (WEB / 'a20-backup.sh').read_bytes(), 0o755)
    add_from_bytes('/etc/systemd/system/a20-backup.service',
                   (WEB / 'a20-backup.service').read_bytes(), 0o644)
    add_from_bytes('/etc/systemd/system/a20-backup.timer',
                   (WEB / 'a20-backup.timer').read_bytes(), 0o644)
    # timers.target.wants exists in the base image (apt-daily etc.) - only
    # the symlink is new, never re-emit the directory.
    add_symlink('/etc/systemd/system/timers.target.wants/a20-backup.timer',
                '/etc/systemd/system/a20-backup.timer')

    # Health collector (image 14): one sample line every 10 min into
    # /var/lib/a20-health/samples.log (temp/load/LMS RTT/wifi); the
    # Diagnostics page renders the last ~7 days as sparklines.
    add_from_bytes('/usr/local/bin/a20-health.sh',
                   (WEB / 'a20-health.sh').read_bytes(), 0o755)
    add_from_bytes('/etc/systemd/system/a20-health.service',
                   (WEB / 'a20-health.service').read_bytes(), 0o644)
    add_from_bytes('/etc/systemd/system/a20-health.timer',
                   (WEB / 'a20-health.timer').read_bytes(), 0o644)
    add_symlink('/etc/systemd/system/timers.target.wants/a20-health.timer',
                '/etc/systemd/system/a20-health.timer')
    add_dir('/var/lib/a20-health')
    add_dir('/etc/systemd/journald.conf.d')
    add_from_bytes('/etc/systemd/journald.conf.d/a20-volatile.conf',
                   (WEB / 'a20-journald-volatile.conf').read_bytes(), 0o644)

    # Samba runtime dirs (the deb's postinst creates these; a file-wise
    # install must do it - smbd/nmbd fail without them). /var/lib/samba/private
    # is where smbd keeps secrets.tdb: without it smbd dies at boot with
    # "smbd can not open secrets.tdb" whenever smb.conf appears without the web
    # UI's Share ON/Save name action having run first (Phase E find
    # 2026-12-31: a20-backup tar restore + reboot on a fresh card failed smbd).
    for d in ('/etc/samba', '/var/lib/samba', '/var/cache/samba',
              '/var/log/samba', '/var/spool/samba'):
        add_dir(d)
    add_dir('/var/lib/samba/private', 0o700)

    # /run is tmpfs: /run/samba (pid + tdb dir) vanishes at every boot.
    # Without this tmpfiles entry smbd/nmbd crash-loop after a reboot
    # (found 2026-12-27 - the live board had the dirs created by hand).
    add_from_bytes('/usr/lib/tmpfiles.d/samba.conf',
                   b'D /run/samba 0755 root root -\n', 0o644)

    # LMS is installed but deliberately NOT enabled at boot: the board ships
    # as a player-only (squeezelite) by default. The Lyrion tab's Start and
    # "ENABLE at boot" buttons create this symlink on demand
    # (systemctl enable lyrionmusicserver). lms-setup.service stays enabled so
    # the service user + dirs exist before LMS is ever started.
    # add_symlink('/etc/systemd/system/multi-user.target.wants/lyrionmusicserver.service',
    #             '/etc/systemd/system/lyrionmusicserver.service')

    print('--- image 5 done ---')

    # ================= IMAGE 10: Jivelite on HDMI (Phase C item 11) =========
    print('--- image 10: merging Xorg stack tar ---')
    merge_xorg_tar(tf, XORG_FILES)

    print('--- image 10: merging Jivelite stage tree ---')
    merge_jivelite_stage(tf, JL_STAGE)

    # jivelite-start.sh wrapper (0755) + jivelite.service unit (0644). The
    # unit is NOT enabled at boot by default (no wants symlink): the board
    # stays a player-only out of the box; enable it from Tweaks or
    # "systemctl enable jivelite".
    add_from_file('/usr/local/bin/jivelite-start.sh', WEB / 'jivelite-start.sh', 0o755)
    add_from_file('/etc/systemd/system/jivelite.service', WEB / 'jivelite.service', 0o644)

    print('--- image 10 done ---')

    # --- enablement symlinks
    add_symlink('/etc/systemd/system/multi-user.target.wants/squeezelite.service',
                '/etc/systemd/system/squeezelite.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/squeezelite-web.service',
                '/etc/systemd/system/squeezelite-web.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/ipshow.service',
                '/etc/systemd/system/ipshow.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/a20-autostart.service',
                '/etc/systemd/system/a20-autostart.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/wifi-country.service',
                '/etc/systemd/system/wifi-country.service')
    add_symlink('/etc/systemd/system/multi-user.target.wants/a20-drives.service',
                '/etc/systemd/system/a20-drives.service')
    add_symlink('/etc/systemd/system/getty.target.wants/getty@tty1.service',
                '/usr/lib/systemd/system/getty@.service')

print('tar built:', OUT, OUT.stat().st_size)
