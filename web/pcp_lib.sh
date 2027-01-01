#!/bin/sh
# pcp_lib.sh - shared pCP-style CGI helpers for the A20 MICRO Squeezelite player.
# Sourced (never executed) by the pages in /var/www/squeezelite/cgi-bin.
# Uses only busybox/Debian tools present on the image. No curl on the image -> wget.

PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
[ -n "$PCP_STUB_DIR" ] && PATH="$PCP_STUB_DIR:$PATH"
export PATH

CONFIG="${CONFIG:-/etc/default/squeezelite}"
TIMEZONE_FILE="${TIMEZONE_FILE:-/etc/timezone}"
CHRONY_CONF="${CHRONY_CONF:-/etc/chrony/chrony.conf}"
ZONEINFO_DIR="${ZONEINFO_DIR:-/usr/share/zoneinfo}"
VERSION_FILE="${VERSION_FILE:-/etc/a20-image-version}"
UPDATE_LOG="${UPDATE_LOG:-/var/log/slupdate.log}"
SQ_BIN="${SQ_BIN:-/usr/bin/squeezelite}"
WGET="${WGET:-/usr/bin/wget}"
AMIXER="${AMIXER:-amixer}"
# Cache-buster fallback for the stylesheet links when the image stamp is
# unreadable. Normally pcp_asset_version reads "image N" from VERSION_FILE.
WWW_BUILD="${WWW_BUILD:-0}"
# First-boot wizard marker (NOT baked into the image: a fresh card runs the
# wizard on its first web visit; wizard.cgi writes the file when finished).
WIZARD_MARKER="${WIZARD_MARKER:-/etc/a20-setup-done}"
# Boot-time auto-start (pCP AUTOSTARTFAV / AUTOSTARTLMS parity). Defaults
# mirror pCP's retry loop (5 tries, 1 s apart); log is env-overridable for
# the test harness.
AUTOSTART_LOG="${AUTOSTART_LOG:-/var/log/a20-autostart.log}"
AUTOSTART_TRIES="${AUTOSTART_TRIES:-5}"
AUTOSTART_DELAY="${AUTOSTART_DELAY:-1}"
# Update check (Phase C item 10): compares the image number in VERSION_FILE
# with the latest GitHub release tag (one GET to the Releases API, cached in
# UPDATE_CACHE for UPDATE_TTL seconds). Read-only: it never downloads or
# installs anything - updating is still "download the zip and flash a card".
UPDATE_API="${UPDATE_API:-https://api.github.com/repos/SecretRook/a20-micro-squeezelite/releases/latest}"
UPDATE_CACHE="${UPDATE_CACHE:-/var/lib/a20-update-check}"
UPDATE_TTL="${UPDATE_TTL:-43200}"
UPDATE_TIMEOUT="${UPDATE_TIMEOUT:-8}"
RELEASES_URL="${RELEASES_URL:-https://github.com/SecretRook/a20-micro-squeezelite/releases}"
# systemd unit paths (harness safety; Jivelite = image 10).
JIVELITE_UNIT="${JIVELITE_UNIT:-/etc/systemd/system/jivelite.service}"
LMS_UNIT="${LMS_UNIT:-/etc/systemd/system/lyrionmusicserver.service}"
# alsacap (Phase D item 22): tiny ALSA capability lister from the pCP 11.1
# armhf image (links only libasound + libc, runs on this board unchanged).
ALSACAP="${ALSACAP:-/usr/local/bin/alsacap}"
# lmsdiscovery: Slim Discovery Protocol helper (perl, UDP 3483 broadcast) -
# prints "name<TAB>ip" per LMS server on the LAN (Phase D server picker).
LMSDISCOVER="${LMSDISCOVER:-/usr/local/bin/lmsdiscovery}"
# Generic disk mounts (image 12): /etc/default/a20-drives.conf holds one
# pipe-separated line per drive, type|name|target|user|pass|options. Each
# drive gets a oneshot unit a20-drive-<name>.service that runs a generated
# wrapper (a20-drive-<name>.sh); the boot wrapper a20-drives.sh regenerates
# missing units and starts them after network-online. CIFS credentials for
# non-guest shares live in a 0600 side file (never inside a world-readable
# wrapper/unit). Mount point base is /mnt/<name> - deliberately NOT /media
# (that is the music-card territory).
A20_DRIVES_CONF="${A20_DRIVES_CONF:-/etc/default/a20-drives.conf}"
DRIVES_LOG="${DRIVES_LOG:-/var/log/a20-drives.log}"
DRIVE_MOUNT_BASE="${DRIVE_MOUNT_BASE:-/mnt}"
DRIVE_UNIT_DIR="${DRIVE_UNIT_DIR:-/etc/systemd/system}"
DRIVE_BIN_DIR="${DRIVE_BIN_DIR:-/usr/local/bin}"
DRIVE_CRED_DIR="${DRIVE_CRED_DIR:-/etc/default}"
BLKID="${BLKID:-/usr/sbin/blkid}"
# Config backup destination (image 14): a20-backup.sh writes its archive here
# unless A20_BACKUP_DIR in the config points elsewhere (internal by default -
# "not every olimex will use one, or sd may be full"; the MUSIC card fills up
# and dies with the OS card). Mount guards for /mnt/<name> and /media/music
# trees live in a20-backup.sh itself (before mkdir).
A20_BACKUP_DEFAULT_DIR="${A20_BACKUP_DEFAULT_DIR:-/var/lib/a20-backup}"
A20_BACKUP_SCRIPT="${A20_BACKUP_SCRIPT:-/usr/local/bin/a20-backup.sh}"
# Health log (image 14): a20-health.sh appends "epoch|temp_mC|load1|lms_ms|
# wifi_pct" every 10 min (a20-health.timer); the Diagnostics page renders
# sparklines from it. 1100 samples ~= 7 days.
HEALTH_LOG="${HEALTH_LOG:-/var/lib/a20-health/samples.log}"

# ----------------------------------------------------------------- form input

pcp_urldecode() {
  # URL-decode an argument: '+' -> space, %XX -> byte.
  # awk does the byte output: /bin/sh is dash on this image and dash's
  # printf %b has no \xHH escape (only octal), which broke %XX decoding
  # (found live 2026-12-28: restore + login 'next' fell through).
  printf '%s' "$1" | awk '{
    gsub(/\+/, " ");
    while (match($0, /%[0-9A-Fa-f][0-9A-Fa-f]/)) {
      printf "%s", substr($0, 1, RSTART - 1);
      hex = substr($0, RSTART + 1, 2);
      $0 = substr($0, RSTART + 3);
      n = 0;
      for (i = 1; i <= 2; i++)
        n = n * 16 + index("0123456789abcdef", tolower(substr(hex, i, 1))) - 1;
      printf "%c", n;
    }
    printf "%s", $0;
  }'
}

pcp_parse_query() {
  # Parse a=b&c=d into FRM_* shell vars. Keys restricted to A-Za-z0-9_.
  OLDIFS="$IFS"
  IFS='&'
  for pair in $1; do
    [ -n "$pair" ] || continue
    key="${pair%%=*}"
    val="${pair#*=}"
    [ "$key" != "$pair" ] || val=""
    case "$key" in
      *[!A-Za-z0-9_]*) continue ;;
    esac
    [ -n "$key" ] || continue
    dkey="$key"
    case "$dkey" in *%*|*+*) dkey=$(pcp_urldecode "$dkey") ;; esac
    dval="$val"
    case "$dval" in *%*|*+*) dval=$(pcp_urldecode "$dval") ;; esac
    case "$dkey" in
      *[!A-Za-z0-9_]*) continue ;;
    esac
    eval "FRM_${dkey}=\$dval"
  done
  IFS="$OLDIFS"
}

pcp_parse_form() {
  FRM_action=""
  FRM_name=""
  FRM_server=""
  FRM_output=""
  FRM_extra=""
  FRM_volume=""
  FRM_address=""
  FRM_netmask=""
  FRM_gateway=""
  FRM_dns=""
  FRM_netmode=""
  FRM_ssid=""
  FRM_psk=""
  FRM_smbname=""
  FRM_tzone=""
  FRM_ntpservers=""
  FRM_close=""
  FRM_buffers=""
  FRM_next=""
  FRM_user=""
  FRM_pw=""
  FRM_pw2=""
  FRM_pick=""
  FRM_backup_data=""
  FRM_msg=""
  FRM_tabs=""
  FRM_controls=""
  FRM_footer=""
  FRM_ui_tabs=""
  FRM_ui_controls=""
  FRM_ui_footer=""
  FRM_host=""
  FRM_port=""
  FRM_welcome=""
  FRM_autostartfav=""
  FRM_a_s_fav=""
  FRM_autostartlms=""
  FRM_a_s_lms=""
  FRM_wifi_country=""
  FRM_dname=""
  FRM_dtype=""
  FRM_dserver=""
  FRM_dshare=""
  FRM_duser=""
  FRM_dpass=""
  FRM_dopts=""
  FRM_ddrive=""
  if [ "$REQUEST_METHOD" = "POST" ] && [ -n "$CONTENT_LENGTH" ]; then
    body=$(head -c "$CONTENT_LENGTH" 2>/dev/null)
    pcp_parse_query "$body"
  fi
  pcp_parse_query "$QUERY_STRING"
}

# ------------------------------------------------------------------ page frame

pcp_get_theme() {
  # UI theme: "Light" (default) or "Dark". Read straight from the config file
  # so it works even before pcp_load_config (the auth gate renders a page at
  # source time). THEME is a UI-only setting - squeezelite never sees it.
  if [ -z "$THEME" ]; then
    THEME=$(grep '^THEME=' "$CONFIG" 2>/dev/null | head -n 1 | tr -d '"')
    THEME="${THEME#THEME=}"
  fi
  [ "$THEME" = "Dark" ] || THEME=Light
}

pcp_asset_version() {
  # Cache-buster for the stylesheet links (pCP appends its version, e.g.
  # ?11.1.001, to the CSS hrefs). We use the image number from the stamp file
  # ("A20 MICRO Squeezelite image 9 ..." -> "img9"), so a fresh image gets
  # fresh URLs and browsers drop their cached stylesheets. WWW_BUILD is the
  # fallback when the stamp is missing or has no image number.
  v=""
  if [ -r "$VERSION_FILE" ]; then
    v=$(head -n 1 "$VERSION_FILE" 2>/dev/null | sed -n 's/.*[Ii][Mm][Aa][Gg][Ee] \([0-9][0-9]*\).*/\1/p')
  fi
  [ -n "$v" ] || v="$WWW_BUILD"
  echo "img$v"
}

pcp_html_head() {
  title="$1"
  pcp_get_theme
  cssv=$(pcp_asset_version)
  echo 'Content-Type: text/html; charset=utf-8'
  echo ''
  cat <<HEAD
<!DOCTYPE html>
<html lang="en-US">
<head>
 <meta charset="UTF-8">
 <meta name="description" content="$title">
 <title>A20 MICRO - $title</title>
 <link rel="stylesheet" type="text/css" href="/css/piCorePlayer.css?$cssv">
 <link rel="stylesheet" type="text/css" href="/css/pCP_widths.css?$cssv">
HEAD
  # pCP model (pcp-functions pcp_html_head): the Dark theme is the SAME
  # stylesheet with Dark.css overrides appended after it.
  [ "$THEME" = "Dark" ] && echo " <link rel=\"stylesheet\" type=\"text/css\" href=\"/css/Dark.css?$cssv\">"
  echo ' <link rel="icon" href="/images/favicon.png" type="image/png">'
  echo '</head>'
  echo '<body>'
}

pcp_banner() {
  # Header image (Olimex A20 MICRO banner) inside the pCP-style banner table.
  cat <<'BANNER'
<table class="banner">
 <tr>
  <td style="padding:0; text-align:center; vertical-align:middle;">
   <!-- pCP's banner hotspots link the logo to about.cgi -->
   <a href="/cgi-bin/about.cgi" title="A20 MICRO - About">
    <img src="/images/olimex-header.jpg" alt="A20 MICRO Squeezelite" style="width:956px; max-width:100%; height:auto; display:block; margin:0 auto;">
   </a>
  </td>
 </tr>
</table>
BANNER
}

pcp_navigation() {
  active="$1"
  cat <<'NAVSTART'
<table class="navigation">
 <tr>
  <td>
   <p>
NAVSTART
  # Order matches pCP 11.1.0 (10.1.1.63) nav: Main Page / Squeezelite Settings /
  # Wifi Settings / Tweaks / Drives / About. Network takes the Wifi slot, our
  # Lyrion tab (local LMS operations, the pCP LMS extension's page) sits
  # before About with the Lyrion logo, and Diagnostics is NOT a tab: like pCP
  # it is a button on the Main Page ("Go to Diagnostics page"). 7 tabs use
  # the .nav7/.nav7a widths (133px, already in piCorePlayer.css): 7 x 133 =
  # 931px fits the 956px nav row, and "Squeezelite Settings" stays on one
  # line (the 8-tab .nav8 115px width made it wrap).
  for item in main squeezelite network tweaks drives lms about; do
    if [ "$item" = "$active" ]; then
      cls="nav7a"
    else
      cls="nav7"
    fi
    case "$item" in
      main)        echo "<a class=\"$cls\" href=\"/cgi-bin/main.cgi\" title=\"A20 MICRO - Main Page\">Main Page</a>" ;;
      squeezelite) echo "<a class=\"$cls\" href=\"/cgi-bin/squeezelite.cgi\" title=\"A20 MICRO - Squeezelite Settings\">Squeezelite Settings</a>" ;;
      network)     echo "<a class=\"$cls\" href=\"/cgi-bin/network.cgi\" title=\"A20 MICRO - Network Settings\">Network Settings</a>" ;;
      tweaks)      echo "<a class=\"$cls\" href=\"/cgi-bin/tweaks.cgi\" title=\"A20 MICRO - Tweaks\">Tweaks</a>" ;;
      drives)      echo "<a class=\"$cls\" href=\"/cgi-bin/drives.cgi\" title=\"A20 MICRO - Drives\">Drives</a>" ;;
      # NAV tab = "Lyrion" with the Lyrion logo - exactly like real pCP's nav
      # (10.1.1.30/.73 audit 2027-01-01). Do NOT rename it "LMS": the TOOLBAR
      # player-tabs row already has an "LMS" tab (the server tab next to the
      # player names) and two LMS-labelled tabs confused them
      # (user 2027-01-01: "the tab in between Drives and About should be
      # called Lyrion. the player tab NEXT TO Kitchen and Patio ... LMS").
      lms)         echo "<a style=\"text-align:center;\" class=\"$cls\" href=\"/cgi-bin/lms.cgi\" title=\"A20 MICRO - Lyrion\"><img style=\"width:20px;height:20px;vertical-align:middle;\" src=\"/images/lyrion.png\" alt=\"Lyrion\">Lyrion</a>" ;;
      about)       echo "<a class=\"$cls\" href=\"/cgi-bin/about.cgi\" title=\"A20 MICRO - About\">About</a>" ;;
    esac
  done
  cat <<'NAVEND'
   </p>
  </td>
 </tr>
</table>
NAVEND
}

pcp_footer() {
  # pCP-format footer bar: NAME | product | linux (arch) | Squeezelite v
  # | LMS state | timestamp. Each |-separated segment is a <span class="fseg">
  # with white-space:nowrap, so a segment can NEVER be cut in half across two
  # visual lines (user report 2026-12-31: "LMS 10.1.1.30" was split with "LMS"
  # on one line and the IP on the next). The trailing "|" lives INSIDE the span
  # (glued by &nbsp;) so it travels with its segment; a real space between spans
  # is the only break opportunity, so when the row is too narrow WHOLE segments
  # wrap to the next line instead of breaking mid-segment.
  name="$1"
  lms="$3"
  lmsip="$4"
  seg=""
  if [ -n "$lms" ]; then
    if [ "$lms" = "reachable" ]; then
      seg="LMS ${lmsip:-}: <b style=\"color:#00cc00;\">connected</b>"
    else
      seg="LMS ${lmsip:-}: <b style=\"color:#ff5050;\">unreachable</b>"
    fi
  fi
  slv=$(pcp_get_squeezelite_version 2>/dev/null)
  [ -n "$slv" ] || slv="-"
  upd=$(pcp_update_notice 2>/dev/null)
  ts=$(date '+%Y-%m-%d %H:%M %Z' 2>/dev/null)
  # Image stamp segment (user report 2027-01-01: "i cannot see which version
  # of the build im using when im on the main page" - the About page shows it
  # but the footer did not). pcp_asset_version yields "imgN"; show "image N".
  imgnum=$(pcp_asset_version 2>/dev/null | sed 's/^img//')
  if [ -n "$imgnum" ] && [ "$imgnum" != "0" ]; then
    segs="$name|A20 MICRO Squeezelite image $imgnum|linux $(uname -r) ($(uname -m))|Squeezelite v$slv$upd"
  else
    segs="$name|A20 MICRO Squeezelite|linux $(uname -r) ($(uname -m))|Squeezelite v$slv$upd"
  fi
  [ -n "$seg" ] && segs="$segs|$seg"
  segs="$segs|$ts"
  # Emit one <span class="fseg"> per segment, each carrying its own trailing
  # "|" (except the last), separated by a real space = the break opportunity.
  # Split with parameter expansion, NOT `read`: `IFS='|' read -r one` slurps
  # the WHOLE line into $one (read only splits when given multiple vars),
  # which collapsed the footer into a single span (bug found 2026-12-31).
  foot=""
  while [ -n "$segs" ]; do
    one="${segs%%|*}"        # text before the first |
    if [ "$segs" = "$one" ]; then
      rest=""                # no more | : this is the last segment
    else
      rest="${segs#*|}"      # everything after the first |
    fi
    if [ -n "$foot" ]; then
      foot="$foot <span class=\"fseg\">$one&nbsp;|</span>"
    else
      foot="<span class=\"fseg\">$one&nbsp;|</span>"
    fi
    segs="$rest"
  done
  # Drop the trailing "|" of the last segment (it has no successor).
  foot="${foot%&nbsp;|</span>}</span>"
  cat <<FOOTER
<table class="bgblack">
 <tr>
  <td><p class="footer">$foot</p></td>
 </tr>
</table>
FOOTER
}

pcp_mode_bar() {
  # pCP's bottom "mode toolbar" (pcp-functions pcp_mode), emitted after the
  # footer on every page. pCP renders four tabs there: Player / Player-Server
  # (debug.cgi mode switch - we have no pCP modes, we are always a player),
  # the THEME toggle and the tcz Repo switcher (we have no tcz repos). Only
  # the Theme tab applies: server-side Light/Dark toggle, no JavaScript.
  pcp_get_theme
  if [ "$THEME" = "Dark" ]; then
    cur="Dark"; next="Light"; title="Click to use Light Theme"
  else
    cur="Light"; next="Dark"; title="Click to use Dark Theme"
  fi
  cat <<MODEBAR
<!-- Start of mode toolbar -->
<p>
  <a id="Theme" class="tab14b" href="/cgi-bin/theme.cgi" title="$title">$cur Theme</a>
</p>
<div class="tab7end">A20 MICRO</div>
<!-- End of mode toolbar -->
MODEBAR
}

pcp_copyright() {
  # pCP's warranty line (pcp-functions pcp_copyright) - same text, bottom of
  # every page. Matches the published repo's "provided as-is" stance.
  cat <<'CR'
<!-- Start of pcp_copyright -->
<table class="copyright">
 <tr>
  <td class="column150">
  </td>
  <td>
   <p class="copyright">The Software is provided "as is" without warranty of any kind, either express or implied,
      including without limitation any implied warranties of condition, uninterrupted use,
      merchantability, fitness for a particular purpose, or non-infringement.</p>
  </td>
  <td class="column150">
  </td>
 </tr>
</table>
<!-- End of pcp_copyright -->
CR
}

pcp_controls() {
  # pCP-style LMS controls toolbar (pcp-lms-functions pcp_controls) rendered
  # as a plain form so it works without JavaScript. Same ctrlbutton classes
  # and the same 7 buttons in pCP's order (Random, Volume Up, Volume Down,
  # Previous, Next, Play, Stop). .ctrlbutton is 132px float:left with
  # margin-top:-12px: 7 x 132 = 924px fits the 956px row (the old overlap was
  # the 9-button version). Mute/Unmute stay dropped - LMS owns muting and the
  # volume row still shows "(muted)".
  cat <<'CTRL'
<table class="lmscontrols">
 <tr>
  <td>
   <p>
    <form method="post" action="/cgi-bin/main.cgi" style="display:inline;">
     <button class="ctrlbutton" type="submit" name="action" value="lms_random">Random</button>
     <button class="ctrlbutton" type="submit" name="action" value="vol_up">Volume Up &#9650;</button>
     <button class="ctrlbutton" type="submit" name="action" value="vol_dn">Volume Down &#9660;</button>
     <button class="ctrlbutton" type="submit" name="action" value="lms_prev">&#9668;&#9668; Previous Track</button>
     <button class="ctrlbutton" type="submit" name="action" value="lms_next">Next Track &#9658;&#9658;</button>
     <button class="ctrlbutton" type="submit" name="action" value="lms_play">Play &#9658;</button>
     <button class="ctrlbutton" type="submit" name="action" value="lms_stop">Stop &#9724;</button>
    </form>
   </p>
  </td>
 </tr>
</table>
CTRL
}

pcp_ui_opt() {
  # Display option on/off (Tweaks > Display Options). 1 = show, 0 = hide.
  # Uses the loaded config var when present, otherwise reads the config file
  # directly (same trick as pcp_get_theme) so the page frame always honours it.
  case "$1" in
    tabs)     _n=SL_UI_TABS ;;
    controls) _n=SL_UI_CONTROLS ;;
    footer)   _n=SL_UI_FOOTER ;;
    *)        echo 1; return ;;
  esac
  eval "_v=\${$_n:-}"
  if [ -z "$_v" ]; then
    _v=$(grep "^$_n=" "$CONFIG" 2>/dev/null | head -n 1 | tr -d '"' | sed "s/^$_n=//")
  fi
  case "$_v" in
    0|no|off|false) echo 0 ;;
    *) echo 1 ;;
  esac
}

pcp_wizard_pending() {
  # First-boot wizard (pCP guide.cgi / INITPCP model): true while the marker
  # file is absent and the current script is not wizard.cgi itself.
  [ -f "$WIZARD_MARKER" ] && return 1
  case "${SCRIPT_NAME:-}" in */wizard.cgi) return 1 ;; esac
  case "$0" in *wizard.cgi) return 1 ;; esac
  return 0
}

pcp_page_start() {
  # pcp_page_start <title> <nav-active>
  # pCP page order: player-tabs toolbar (Help + detected pCP players + LMS),
  # the LMS controls bar, the banner, then the nav - and ALL of it on every
  # page, not only on the Main page.
  # Until the first-boot setup is finished (marker file), every page redirects
  # to the setup wizard. Display options (Tweaks) can hide the tabs / controls.
  if pcp_wizard_pending; then
    pcp_redirect "/cgi-bin/wizard.cgi"
  fi
  pcp_html_head "$1"
  [ "$(pcp_ui_opt tabs)" = "1" ] && pcp_player_tabs
  [ "$(pcp_ui_opt controls)" = "1" ] && pcp_controls
  pcp_banner
  pcp_navigation "$2"
}

pcp_page_end() {
  # pcp_page_end <player-name> <status-text> [lms-status] [lms-ip]
  # pCP page order at the bottom: footer, mode/theme toolbar, copyright.
  # Display option "footer" hides the black footer bar; the mode bar (theme
  # toggle) and the copyright line stay so those controls are never lost.
  [ "$(pcp_ui_opt footer)" = "1" ] && pcp_footer "$1" "$2" "$3" "$4"
  pcp_mode_bar
  pcp_copyright
  echo '</body>'
  echo '</html>'
}

# -------------------------------------------------------------- fieldset bits

pcp_table_top() {
  legend="$1"
  cat <<TOP
<table class="bggrey">
 <tr>
  <td>
   <div class="row">
    <fieldset>
     <legend>$legend</legend>
     <table class="bggrey percent100">
TOP
}

pcp_table_end() {
  cat <<'ENDT'
     </table>
    </fieldset>
   </div>
  </td>
 </tr>
</table>
ENDT
}

pcp_row_start() {
  shade="$1"
  echo " <tr class=\"$shade\">"
  echo '  <td class="column150">'
}

pcp_row_mid() {
  echo '  </td>'
  echo '  <td class="column210">'
}

pcp_row_end() {
  echo '  </td>'
  echo '  <td>'
}

pcp_row_close() {
  echo '  </td>'
  echo ' </tr>'
}

pcp_buttons_row() {
  # one full-width row with arbitrary HTML buttons
  html="$1"
  echo ' <tr class="even">'
  echo '  <td class="column150"><p></p></td>'
  echo '  <td class="column210"><p></p></td>'
  echo "  <td>$html</td>"
  echo ' </tr>'
}

# ---------------------------------------------------------------- config file

pcp_clean_value() {
  # strip quotes and newlines from user-supplied config values
  printf '%s' "$1" | sed 's/"//g' | tr -d '\r\n'
}

pcp_autostart_clean() {
  # Auto-start values are written inside double quotes in the config file,
  # which is sourced by sh at player/boot start. Strip quotes/newlines plus
  # backtick, $ and backslash so a pasted value can never execute code or
  # corrupt the file; cap at pCP's 254-character limit.
  printf '%s' "$1" | tr -d '\r\n"' | sed 's/`//g; s/\$//g; s/\\//g' | cut -c 1-254
}

pcp_country_clean() {
  # WiFi regulatory country code (Phase D item 15): "00" = world (default) or
  # an ISO 3166-1 alpha-2 code such as AU. Anything else falls back to 00.
  c=$(printf '%s' "$1" | tr 'a-z' 'A-Z' | tr -d ' \r\n')
  case "$c" in
    00) echo 00 ;;
    [A-Z][A-Z]) echo "$c" ;;
    *) echo 00 ;;
  esac
}

pcp_backup_dir_clean() {
  # Backup destination (Backup page, image 14): an absolute path using only
  # A-Za-z0-9/_.- and at most 100 characters; anything else (and empty) means
  # the internal default A20_BACKUP_DEFAULT_DIR. Relative paths are rejected
  # (they would resolve against httpd's cwd). The value is written inside
  # double quotes in the config file, so no quotes/newlines may survive.
  v=$(printf '%s' "$1" | tr -d '\r\n"' | cut -c 1-100)
  case "$v" in
    /*) ;;
    *) v="" ;;
  esac
  case "$v" in
    *[!A-Za-z0-9/_.-]*) v="" ;;
  esac
  printf '%s' "$v"
}

# ------------------------------------------------------- health (image 14)
# Fields in HEALTH_LOG lines "epoch|temp_mC|load1|lms_ms|wifi_pct":
#   1=epoch 2=temp_mC 3=load1 4=lms_ms 5=wifi_pct. Blank fields are
# legitimate (a source failed) - the helpers skip them.

pcp_health_field() {
  # pcp_health_field <n>: current (last-line) value of field n; "" when the
  # log is absent/empty or the field is blank.
  [ -r "$HEALTH_LOG" ] || return 0
  awk -F'|' -v f="$1" 'END { printf "%s", $f }' "$HEALTH_LOG" 2>/dev/null
}

pcp_health_range() {
  # pcp_health_range <n>: "cur|min|max" over the numeric values of field n
  # in the spark window (last 180 samples); empty parts when absent.
  # Numbers only, so the output is safe to split/eval in the CGI.
  [ -r "$HEALTH_LOG" ] || return 0
  tail -n 180 "$HEALTH_LOG" 2>/dev/null | awk -F'|' -v f="$1" '
    $f ~ /^-?[0-9]+([.][0-9]+)?$/ {
      c = $f
      if (m1 == "" || c + 0 < m1 + 0) m1 = c
      if (m2 == "" || c + 0 > m2 + 0) m2 = c
    }
    END { printf "%s|%s|%s", c, m1, m2 }
  ' 2>/dev/null
}

pcp_health_spark() {
  # pcp_health_spark <n>: server-side SVG polyline (180x36) of field n over
  # the last 180 samples. Gaps (blank fields) are skipped - the remaining
  # points are spread across the width; a flat series pads to the mid line
  # so a spark with data is never invisible. Prints nothing without data.
  [ -r "$HEALTH_LOG" ] || return 0
  pts=$(tail -n 180 "$HEALTH_LOG" 2>/dev/null | awk -F'|' -v f="$1" '
    $f ~ /^-?[0-9]+([.][0-9]+)?$/ { v[++n] = $f + 0 }
    END {
      if (n < 1) exit 0
      min = v[1]; max = v[1]
      for (i = 2; i <= n; i++) {
        if (v[i] < min) min = v[i]
        if (v[i] > max) max = v[i]
      }
      pts = ""
      for (i = 1; i <= n; i++) {
        x = (n == 1) ? 0 : (i - 1) * 179 / (n - 1)
        if (max > min) y = 34 - (v[i] - min) * 32 / (max - min)
        else y = 18
        pts = pts sprintf("%.1f,%.1f ", x, y)
      }
      printf "%s", pts
    }' 2>/dev/null)
  [ -n "$pts" ] || return 0
  printf '<svg class="spark" width="180" height="36" viewBox="0 0 180 36" aria-hidden="true"><polyline fill="none" stroke="currentColor" stroke-width="1.5" points="%s"/></svg>' "$pts"
}

pcp_default_player_name() {
  # Default player name: Olimex-pCP-<last 4 hex of the wired MAC> - keeps
  # several boards distinct on one LMS with zero configuration (user request
  # 2026-12-29; "A20-Micro" on every fresh card would collide). The same
  # logic lives in slstart.sh so the player and the UI always agree.
  mac=$(cat /sys/class/net/end0/address 2>/dev/null)
  [ -n "$mac" ] || mac=$(cat /sys/class/net/wlx*/address 2>/dev/null | head -n 1)
  [ -n "$mac" ] || mac="00:00:00:00:00:00"
  sfx=$(printf '%s' "$mac" | tr -d ':\n' | cut -c 9-12 | tr 'a-f' 'A-F')
  echo "Olimex-pCP-$sfx"
}

pcp_load_config() {
  # Auto-start defaults before sourcing so a config without them never keeps
  # values from an earlier load in the same shell. A20_BACKUP_DIR is captured
  # pre-source: env (harness / pcp bs/br per-run overrides) must beat an
  # older config line ("env override wins for tests"); on the board the CGI
  # env never sets it, so the config value rules there.
  AUTOSTARTFAV=""
  AUTOSTARTLMS=""
  A_S_FAV="Disabled"
  A_S_LMS="Disabled"
  _env_bd="${A20_BACKUP_DIR:-}"
  . "$CONFIG"
  PLAYER_NAME=$(pcp_clean_value "${SL_NAME}")
  [ -n "$PLAYER_NAME" ] || PLAYER_NAME=$(pcp_default_player_name)
  SERVER_IP=$(pcp_clean_value "${SB_SERVER_IP:-10.1.1.30}")
  OUTPUT_DEVICE=$(pcp_clean_value "${SL_SOUNDCARD:-default}")
  EXTRA_ARGS=$(pcp_clean_value "${SB_EXTRA_ARGS:-}")
  ALSA_BUFFER=$(pcp_clean_value "${ALSA_BUFFER:-80}")
  ALSA_PERIOD=$(pcp_clean_value "${ALSA_PERIOD:-4}")
  SL_MAXRATE=$(pcp_clean_value "${SL_MAXRATE:-}")
  SL_CODECS=$(pcp_clean_value "${SL_CODECS:-}")
  SL_LOGLEVEL=$(pcp_clean_value "${SL_LOGLEVEL:-}")
  SL_CLOSE=$(pcp_clean_value "${SL_CLOSE:-}")
  SL_BUFFERS=$(pcp_clean_value "${SL_BUFFERS:-}")
  SMB_NAME=$(pcp_clean_value "${SMB_NAME:-}")
  # WiFi regulatory country code (Network page): 00 = world or ISO alpha-2
  WIFI_COUNTRY=$(pcp_country_clean "${WIFI_COUNTRY:-00}")
  # LMS web port (pCP LMSWEBPORT): web UI + JSON-RPC port of the LAN server.
  LMS_WEB_PORT=$(pcp_clean_value "${LMS_WEB_PORT:-9000}")
  case "$LMS_WEB_PORT" in ''|*[!0-9]*) LMS_WEB_PORT=9000 ;; esac
  { [ "$LMS_WEB_PORT" -ge 1 ] && [ "$LMS_WEB_PORT" -le 65535 ]; } 2>/dev/null || LMS_WEB_PORT=9000
  # Display options (1 = show, 0 = hide)
  SL_UI_TABS=$(pcp_clean_value "${SL_UI_TABS:-1}")
  SL_UI_CONTROLS=$(pcp_clean_value "${SL_UI_CONTROLS:-1}")
  SL_UI_FOOTER=$(pcp_clean_value "${SL_UI_FOOTER:-1}")
  # Boot auto-start (pCP AUTOSTARTFAV/AUTOSTARTLMS). Enabling one disables
  # the other; favourite wins if a hand-edited file has both enabled.
  AUTOSTARTFAV=$(pcp_autostart_clean "${AUTOSTARTFAV:-}")
  AUTOSTARTLMS=$(pcp_autostart_clean "${AUTOSTARTLMS:-}")
  A_S_FAV=$(pcp_clean_value "${A_S_FAV:-Disabled}")
  [ "$A_S_FAV" = "Enabled" ] || A_S_FAV=Disabled
  A_S_LMS=$(pcp_clean_value "${A_S_LMS:-Disabled}")
  [ "$A_S_LMS" = "Enabled" ] || A_S_LMS=Disabled
  if [ "$A_S_FAV" = "Enabled" ] && [ "$A_S_LMS" = "Enabled" ]; then
    A_S_LMS=Disabled
  fi
  # Backup destination (Backup page): env (captured above) beats the config
  # file; empty result = internal default (/var/lib/a20-backup).
  _cfg_bd=$(sed -n 's/^A20_BACKUP_DIR="\(.*\)"$/\1/p' "$CONFIG" 2>/dev/null | head -n 1)
  A20_BACKUP_DIR=$(pcp_backup_dir_clean "${_env_bd:-$_cfg_bd}")
  pcp_get_theme
}

pcp_squeezelite_cmdline() {
  # The full effective squeezelite command line (pCP shows the "Squeezelite
  # command string" at the top of its settings fieldset). Mirrors slstart.sh:
  # squeezelite -o <out> -n <name> -s <server> <extra args>.
  name="${PLAYER_NAME:-}"
  [ -n "$name" ] || name=$(pcp_default_player_name)
  printf '%s -o %s -n %s -s %s %s' "$SQ_BIN" "${OUTPUT_DEVICE:-default}" "$name" "${SERVER_IP:-}" "${EXTRA_ARGS:-}"
}

pcp_compose_extra_args() {
  # Rebuild SB_EXTRA_ARGS from the tweak fields. Keep original if all empty.
  args=""
  if [ -n "$ALSA_BUFFER" ] || [ -n "$ALSA_PERIOD" ]; then
    args="-a ${ALSA_BUFFER:-80}:${ALSA_PERIOD:-4}::1:"
  fi
  if [ -n "$SL_MAXRATE" ]; then
    args="$args -r $SL_MAXRATE"
  fi
  if [ -n "$SL_CODECS" ]; then
    args="$args -c $SL_CODECS"
  fi
  if [ -n "$SL_LOGLEVEL" ]; then
    args="$args -d all=$SL_LOGLEVEL"
  fi
  if [ -n "$SL_CLOSE" ]; then
    args="$args -C $SL_CLOSE"
  fi
  if [ -n "$SL_BUFFERS" ]; then
    args="$args -b $SL_BUFFERS"
  fi
  EXTRA_ARGS="$args"
}

pcp_write_config() {
  [ "$THEME" = "Dark" ] || THEME=Light
  case "$LMS_WEB_PORT" in ''|*[!0-9]*) LMS_WEB_PORT=9000 ;; esac
  { [ "$LMS_WEB_PORT" -ge 1 ] && [ "$LMS_WEB_PORT" -le 65535 ]; } 2>/dev/null || LMS_WEB_PORT=9000
  [ -n "$SL_UI_TABS" ] || SL_UI_TABS=1
  [ -n "$SL_UI_CONTROLS" ] || SL_UI_CONTROLS=1
  [ -n "$SL_UI_FOOTER" ] || SL_UI_FOOTER=1
  WIFI_COUNTRY=$(pcp_country_clean "${WIFI_COUNTRY:-00}")
  AUTOSTARTFAV=$(pcp_autostart_clean "${AUTOSTARTFAV:-}")
  AUTOSTARTLMS=$(pcp_autostart_clean "${AUTOSTARTLMS:-}")
  [ "$A_S_FAV" = "Enabled" ] || A_S_FAV=Disabled
  [ "$A_S_LMS" = "Enabled" ] || A_S_LMS=Disabled
  if [ "$A_S_FAV" = "Enabled" ] && [ "$A_S_LMS" = "Enabled" ]; then
    A_S_LMS=Disabled
  fi
  A20_BACKUP_DIR=$(pcp_backup_dir_clean "${A20_BACKUP_DIR:-}")
  cat > "$CONFIG" <<CFGEOF
# Defaults for squeezelite (A20-OLinuXino-MICRO player)
# Managed by the A20 MICRO web UI (cgi-bin pages)

# Player name shown in LMS
SL_NAME="$PLAYER_NAME"

# ALSA output device
SL_SOUNDCARD="$OUTPUT_DEVICE"

# Lyrion Media Server
SB_SERVER_IP="$SERVER_IP"

# Extra squeezelite options (built by the Tweaks page; editable on Squeezelite Settings)
SB_EXTRA_ARGS="$EXTRA_ARGS"

# Tweaks fields (source of SB_EXTRA_ARGS above)
ALSA_BUFFER="$ALSA_BUFFER"
ALSA_PERIOD="$ALSA_PERIOD"
SL_MAXRATE="$SL_MAXRATE"
SL_CODECS="$SL_CODECS"
SL_LOGLEVEL="$SL_LOGLEVEL"
SL_CLOSE="$SL_CLOSE"
SL_BUFFERS="$SL_BUFFERS"

# Samba share name for the music card (Main page "Music Card Share")
SMB_NAME="$SMB_NAME"

# Web UI theme: Light (default) or Dark (ui look only, not used by squeezelite)
THEME="$THEME"

# LMS web UI / JSON-RPC port of the LAN server (default 9000; the local bundled
# Lyrion server always listens on 9000)
LMS_WEB_PORT="$LMS_WEB_PORT"

# Web UI display options: 1 = show, 0 = hide (Tweaks page)
SL_UI_TABS="$SL_UI_TABS"
SL_UI_CONTROLS="$SL_UI_CONTROLS"
SL_UI_FOOTER="$SL_UI_FOOTER"

# WiFi regulatory country code (Network page): "00" world, or ISO 3166-1
# alpha-2 (e.g. AU). Applied with wpa_cli now and at boot (wifi-country.service).
WIFI_COUNTRY="$WIFI_COUNTRY"

# Auto-start at boot (Tweaks page, pCP AUTOSTARTFAV / AUTOSTARTLMS parity):
# one top-level LMS favourite name OR one LMS CLI command, Enabled/Disabled.
# Enabling one disables the other.
AUTOSTARTFAV="$AUTOSTARTFAV"
A_S_FAV="$A_S_FAV"
AUTOSTARTLMS="$AUTOSTARTLMS"
A_S_LMS="$A_S_LMS"

# Config backup destination (Backup page): absolute dir; empty = internal
# default ($A20_BACKUP_DEFAULT_DIR). a20-backup.sh skips /mnt/<name> and
# /media/music destinations while that mount is absent.
A20_BACKUP_DIR="$A20_BACKUP_DIR"
CFGEOF
}

# -------------------------------------------------------------------- status

pcp_get_status() {
  # capture once: "is-active" prints the state AND exits non-zero when not
  # active, so `cmd || echo unknown` used to emit two words (e.g.
  # "activating" + "unknown")
  st=$(systemctl is-active squeezelite 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

pcp_indicator_html() {
  # pCP's running/not-running glyph for the narrow indicator cell
  # (pcp_green_tick / pcp_red_cross: HEAVY_CHECK_MARK / HEAVY_BALLOT_X with
  # the indicator_green / indicator_red classes from piCorePlayer.css).
  st="$1"
  case "$st" in
    active|reachable|running)
      echo '<p class="indicator_green">&#10004;</p>' ;;
    *)
      echo '<p class="indicator_red">&#10008;</p>' ;;
  esac
}

pcp_status_html() {
  # one arg: raw state; colours it like pCP does
  st="$1"
  case "$st" in
    active|reachable)
      echo "<b style=\"color:#008800;\">$st</b>" ;;
    activating|unknown|inactive|failed|unreachable)
      echo "<b style=\"color:#cc0000;\">$st</b>" ;;
    *)
      echo "<b style=\"color:#cc6600;\">$st</b>" ;;
  esac
}

pcp_get_lms_status() {
  # LMS reachable on its web port? (LMS_WEB_PORT, default 9000; uses wget -
  # no /dev/tcp, no nc)
  resp=$("$WGET" -q --timeout=3 --tries=1 -O- "http://${SERVER_IP}:${LMS_WEB_PORT:-9000}/" 2>/dev/null | head -c 200)
  [ -n "$resp" ] && echo "reachable" || echo "unreachable"
}

pcp_get_server_is_pcp() {
  # piCorePlayer serves its admin UI on port 80. Detect it so the SMB
  # fieldset can show the exact mount route for this kind of LMS server.
  # pCP 7+ "/" is a meta-refresh page titled "pCP - Page Redirection" with NO
  # "piCorePlayer" text on it, so a bare grep of / says "no" for real pCP
  # (verified live: 10.1.1.30 IS pCP 11). Follow the meta-refresh once and
  # grep the real page (about.cgi/main.cgi) for the marker.
  resp=$("$WGET" -q --timeout=3 --tries=1 -O- "http://${SERVER_IP}/" 2>/dev/null | head -c 4000)
  case "$resp" in
    *[Pp]i[Cc]ore[Pp]layer*) echo "yes"; return ;;
  esac
  case "$resp" in
    *"PCP - Page Redirection"*|*"pCP - Page Redirection"*) : ;;
    *) echo "no"; return ;;
  esac
  next=$(printf '%s' "$resp" | sed -n 's/.*url=\([^">]*\).*/\1/p' | head -n 1)
  case "$next" in
    http://*|https://*) tgt="$next" ;;
    /*)                 tgt="http://${SERVER_IP}${next}" ;;
    "")                 tgt="http://${SERVER_IP}/cgi-bin/main.cgi" ;;
    *)                  tgt="http://${SERVER_IP}/${next}" ;;
  esac
  resp=$("$WGET" -q --timeout=3 --tries=1 -O- "$tgt" 2>/dev/null | head -c 4000)
  case "$resp" in
    *[Pp]i[Cc]ore[Pp]layer*) echo "yes" ;;
    *) echo "no" ;;
  esac
}

pcp_get_lms_service_state() {
  # Local Lyrion Music Server systemd unit (image 5). Returns the unit's
  # active state; "absent" when the unit is not installed (pre-image-5).
  if [ ! -e "$LMS_UNIT" ]; then
    echo "absent"
    return
  fi
  st=$(systemctl is-active lyrionmusicserver.service 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

pcp_get_lms_boot_state() {
  # Local LMS start-at-boot state; "absent" when the unit is not installed.
  if [ ! -e "$LMS_UNIT" ]; then
    echo "absent"
    return
  fi
  st=$(systemctl is-enabled lyrionmusicserver.service 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

# Jivelite on HDMI (image 10). The unit is optional: "absent" when the
# board predates it, so every caller degrades gracefully.
pcp_get_jivelite_state() {
  # jivelite.service active state; "absent" when the unit is not installed.
  if [ ! -e "$JIVELITE_UNIT" ]; then
    echo "absent"
    return
  fi
  st=$(systemctl is-active jivelite.service 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

pcp_get_jivelite_boot_state() {
  # jivelite.service start-at-boot state; "absent" when not installed.
  if [ ! -e "$JIVELITE_UNIT" ]; then
    echo "absent"
    return
  fi
  st=$(systemctl is-enabled jivelite.service 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

pcp_get_hdmi_status() {
  # DRM connector status for the HDMI output (connected/disconnected/
  # unknown). The sysfs path is env-overridable (JIVELITE_HDMI_STATUS) so
  # the preview harness can point it at a fake file.
  f="${JIVELITE_HDMI_STATUS:-/sys/class/drm/card0-HDMI-A-1/status}"
  if [ ! -r "$f" ]; then
    echo "unknown"
    return
  fi
  st=$(cat "$f" 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

pcp_get_hdmi_mode() {
  # Current HDMI mode as "WxH@R" (e.g. 1920x1080@60) via xrandr on :0, or
  # "-" when X is not running. Env-overridable X display (JIVELITE_DISPLAY).
  d="${JIVELITE_DISPLAY:-:0}"
  m=$(xrandr --display "$d" 2>/dev/null \
      | awk '/[0-9]+x[0-9]+ +[0-9.]+\*?\+?/ { print $1 "@" $2; exit }' \
      | sed 's/@\([0-9]*\)\..*/@\1/')
  [ -n "$m" ] || m="-"
  echo "$m"
}

pcp_get_lms_connection() {
  # Player <-> LAN LMS server TCP 3483 state (squeezelite's control link).
  # "connected to <server-ip>" or "not connected".
  peer=$(netstat -tnp 2>/dev/null \
         | awk '/:3483[[:space:]]/ && /ESTABLISHED/ { print $5; exit }' \
         | sed 's/:3483$//')
  if [ -n "$peer" ]; then
    echo "connected to $peer"
  else
    echo "not connected"
  fi
}

pcp_get_lms_version() {
  # LOCAL Lyrion Music Server version via its own JSON-RPC (127.0.0.1).
  # Empty when the local server is off.
  v=$(pcp_json_val "$(pcp_lms_query version '"?"' 127.0.0.1)" _version)
  [ -n "$v" ] && echo "$v"
}

pcp_get_server_lms_version() {
  # CONFIGURED LAN LMS server version (SERVER_IP:LMS_WEB_PORT). pCP's
  # playerstabs.cgi queries its configured server - NOT localhost - so its
  # LMS tab shows on player-only boxes. Ours reused the local-only query,
  # and with the local server inactive (the default) it never answered and
  # the toolbar LMS tab vanished (user report 2027-01-01: "put the lms tab
  # back - just call it LMS, not LMS 9.1.1": label stays "LMS", version in
  # the hover tooltip only).
  v=$(pcp_json_val "$(pcp_lms_query version '"?"')" _version)
  [ -n "$v" ] && echo "$v"
}

pcp_lms_servers_found() {
  # LMS servers on the LAN (Phase D server picker): runs the lmsdiscovery
  # helper (UDP 3483 "eNAME?" broadcast) and emits one validated
  # "name<TAB>ip" line per answering server. rc 1 when the helper is
  # missing or nothing answered.
  [ -x "$LMSDISCOVER" ] || return 1
  out=$("$LMSDISCOVER" 2>/dev/null)
  [ -n "$out" ] || return 1
  printf '%s\n' "$out" | awk -F'\t' '
    NF == 2 && length($1) <= 40 && $1 ~ /^[A-Za-z0-9 ._-]+$/ {
      n = split($2, o, "."); ok = (n == 4)
      for (i = 1; i <= 4 && ok; i++) if (o[i] !~ /^[0-9]+$/ || o[i] + 0 > 255) ok = 0
      if (ok) print
    }'
  return 0
}

pcp_lms_players_list() {
  # Connected players from the LAN LMS: JSON-RPC "players 0 999", parsed with
  # awk (mawk-safe: RS is the single char '}'). Emits one NAME<TAB>IP<TAB>
  # FIRMWARE line per squeezelite player whose firmware ends with pCP -
  # exactly the filter pCP's playerstabs.cgi applies (case "*pCP"), so this
  # list agrees with the tabs a real piCorePlayer shows. Our own player
  # qualifies because the image patches the helo firmware to '2.0.0-pCP'
  # (see build_tar.py patch_squeezelite_firmware).
  pcp_lms_query players '"0","999"' | awk '
    BEGIN { RS = "}" }
    {
      n = ""; ip = ""; mo = ""; fw = "";
      if (match($0, /"name"[ \t]*:[ \t]*"[^"]*"/)) {
        n = substr($0, RSTART, RLENGTH); sub(/^[^:]*:[ \t]*"/, "", n); sub(/"$/, "", n);
      }
      if (match($0, /"ip"[ \t]*:[ \t]*"[^"]*"/)) {
        ip = substr($0, RSTART, RLENGTH); sub(/^[^:]*:[ \t]*"/, "", ip);
        sub(/"$/, "", ip); sub(/:[0-9]+$/, "", ip);
      }
      if (match($0, /"model"[ \t]*:[ \t]*"[^"]*"/)) {
        mo = substr($0, RSTART, RLENGTH); sub(/^[^:]*:[ \t]*"/, "", mo); sub(/"$/, "", mo);
      }
      if (match($0, /"firmware"[ \t]*:[ \t]*"[^"]*"/)) {
        fw = substr($0, RSTART, RLENGTH); sub(/^[^:]*:[ \t]*"/, "", fw); sub(/"$/, "", fw);
      }
      gsub(/[<>&"]/, "", n);
      if (mo == "squeezelite" && fw ~ /pCP$/) printf "%s\t%s\t%s\n", n, ip, fw;
    }'
}

pcp_player_tabs() {
  # pCP-style top toolbar (pCP order: this row, then the controls bar, then
  # the banner): Help tab + one tab per detected pCP player + an LMS tab
  # (pCP style: label "LMS", version on hover). Rendered server-side - no
  # JavaScript needed. The active tab (this
  # box's own IP) gets the tab7a style, like pCP. Names are clipped at 20
  # chars and HTML-stripped, mirroring pCP's playerstabs.cgi.
  #
  # Player tabs come from TWO sources, exactly like pCP's playerstabs.cgi:
  # 1. LMS "players" list (model=squeezelite, firmware ~ pCP$) via
  #    pcp_lms_players_list.
  # 2. pCP's own discovery daemon (pcpd, UDP 50435) via pCP's pcpd_cli -p -t 1
  #    (NAME,IP,1 lines) - this finds pCP boards whose squeezelite is not
  #    connected to our LMS (verified live 2026-12-29: Kitchen 10.1.1.63's
  #    squeezelite was down but Patio and 10.1.1.30 still showed it).
  # IPs already listed from LMS are skipped in the discovery pass (pCP does
  # the same grep-dedupe). pcpd_cli is optional: no binary -> LMS tabs only.
  echo '<!-- Start of player tabs toolbar -->'
  echo '<p style="margin-top: -12px;">'
  myips=" $(hostname -I 2>/dev/null) "
  # Build the combined candidate list: LMS entries first (they win the
  # dedupe), then pcpd-discovered entries. One awk pass drops repeated IPs
  # and keeps document order, like pCP's playerstabs.cgi dedupe.
  tabs=$(
    pcp_lms_players_list | while IFS="$(printf '\t')" read -r name ip fw; do
      [ -n "$ip" ] || continue
      printf '%s\t%s\tlms\n' "$name" "$ip"
    done
    if [ -x /usr/local/bin/pcpd_cli ]; then
      pcpd_list=$(timeout 3 /usr/local/bin/pcpd_cli -p -t 1 2>/dev/null)
      printf '%s\n' "$pcpd_list" | while IFS=',' read -r dname dip rest; do
        case "$dip" in *.*) ;; *) continue ;; esac
        case "$dname" in *[!A-Za-z0-9._-]*) continue ;; esac
        [ -n "$dname" ] || continue
        printf '%s\t%s\tpcpd\n' "$dname" "$dip"
      done
    fi
  )
  printf '%s\n' "$tabs" | awk -F'\t' '$2 != "" && !seen[$2]++' | \
  while IFS="$(printf '\t')" read -r name ip src; do
    st=tab7
    case "$myips" in *" $ip "*) st=tab7a ;; esac
    short=$(printf '%s' "$name" | cut -c 1-20)
    echo "  <a class=\"$st\" href=\"http://$ip/cgi-bin/main.cgi\" title=\"$ip\">$short</a>"
  done
  lmsv=$(pcp_get_server_lms_version)
  if [ -n "$lmsv" ]; then
    # pCP style: the tab just says "LMS" (user: NOT "LMS 9.1.1"); the
    # version lives in the hover tooltip. The query targets the CONFIGURED
    # server, like pCP's playerstabs.cgi - the local query never answered
    # on a player-only box and the tab used to vanish.
    echo "  <a class=\"tab20\" href=\"http://$SERVER_IP:${LMS_WEB_PORT:-9000}/\" title=\"LMS v$lmsv - $SERVER_IP\" target=\"_blank\">LMS</a>"
  fi
  # Update-available badge (image 14): reads the CACHED update check only -
  # pcp_update_available never fetches here (the footer notice via
  # pcp_update_notice stays; this is the second, always-visible surface).
  # Links to About, where the update info lives.
  upd=$(pcp_update_available)
  if [ -n "$upd" ]; then
    echo "  <a class=\"tab20\" href=\"/cgi-bin/about.cgi\" title=\"image $upd available - see About\" style=\"color:#b36b00;\">Update: image $upd</a>"
  fi
  # Help tab LAST, like pCP (its PlayerTabsAfter slot follows the player
  # tabs + LMS tab; audit 2027-01-01 against 10.1.1.63). pCP links Help to
  # picoreplayer.org - we cannot (and should not: our options differ), so
  # ours opens the LOCAL help page (help.cgi) describing every setting.
  echo ' <a class="tab20" href="/cgi-bin/help.cgi" title="Help">Help</a>'
  echo '</p>'
  echo '<div class="tab7end">A20 MICRO</div>'
  echo '<!-- End of player tabs toolbar -->'
}

# ------------------------------------------------------------------ samba share

pcp_sanitize_smb_name() {
  # NetBIOS-safe share/server name: [A-Za-z0-9-] only, max 15 chars.
  # Falls back to the system hostname when the input is empty.
  n=$(printf '%s' "$1" | tr -cs 'A-Za-z0-9-' '-' | sed 's/^-*//; s/-*$//')
  [ -n "$n" ] || n=$(hostname 2>/dev/null)
  [ -n "$n" ] || n="A20-Micro"
  printf '%s' "$n" | cut -c 1-15
}

pcp_smb_conf_write() {
  # Write /etc/samba/smb.conf: guest-only RW share of the music card.
  # $1 = netbios name (already sanitized). Config proven live 2026-12-27.
  name="$1"
  mkdir -p /etc/samba /var/lib/samba/private /var/cache/samba \
           /var/log/samba /run/samba /var/spool/samba
  cat > /etc/samba/smb.conf <<SMBCFG
[global]
   workgroup = WORKGROUP
   server string = A20 MICRO Squeezelite
   netbios name = $name
   map to guest = Bad User
   log file = /var/log/samba/log.%m
   max log size = 1000
   load printers = no
   printing = bsd
   printcap name = /dev/null
   disable spoolss = yes

[music]
   comment = Music library card
   path = /media/music
   browseable = yes
   writable = yes
   guest ok = yes
   guest only = yes
   force user = root
   force group = root
   create mask = 0666
   directory mask = 0777
SMBCFG
}

pcp_get_samba_state() {
  # smbd service state; "absent" when the binaries are not installed.
  if [ ! -e /usr/sbin/smbd ]; then
    echo "absent"
    return
  fi
  st=$(systemctl is-active smbd.service 2>/dev/null)
  [ -n "$st" ] || st=unknown
  echo "$st"
}

pcp_get_music_status() {
  # Music library card state at /media/music: "no card" or size/free.
  if mountpoint -q /media/music 2>/dev/null; then
    df -h /media/music 2>/dev/null | tail -1 | awk '{print $2" total, "$4" free"}'
  else
    echo "no card"
  fi
}

# ------------------------------------------------------------------ date & time

pcp_get_datetime() {
  date '+%a %Y-%m-%d %H:%M:%S %Z' 2>/dev/null || date
}

pcp_get_timezone() {
  z=$(timedatectl show -p Timezone --value 2>/dev/null)
  [ -n "$z" ] || z=$(readlink /etc/localtime 2>/dev/null | sed 's|.*/zoneinfo/||')
  [ -n "$z" ] || z=$(cat /etc/timezone 2>/dev/null)
  [ -n "$z" ] || z=unknown
  echo "$z"
}

pcp_get_ntp_summary() {
  # chrony is the NTP client on this image (no systemd-timesyncd installed).
  ac=$(systemctl is-active chrony 2>/dev/null);   [ -n "$ac" ] || ac=absent
  en=$(systemctl is-enabled chrony 2>/dev/null);  [ -n "$en" ] || en=unknown
  sync=$(timedatectl 2>/dev/null | sed -n 's/^System clock synchronized: //p')
  [ -n "$sync" ] || sync=unknown
  echo "$ac, start at boot: $en, clock synchronized: $sync"
}

pcp_get_ntp_servers() {
  # Current chrony sources as one space-separated string (for the form field).
  awk '/^(pool|server)[[:space:]]/ { print $2 }' "$CHRONY_CONF" 2>/dev/null \
    | tr '\n' ' ' | sed 's/ $//'
}

pcp_timezone_options() {
  # Curated <option> list (keeps the dropdown readable); current zone selected.
  cur="$1"
  opts=""
  for z in Australia/Sydney Australia/Melbourne Australia/Brisbane \
           Australia/Adelaide Australia/Perth Australia/Darwin Australia/Hobart \
           Pacific/Auckland Asia/Singapore Asia/Tokyo Asia/Kolkata Asia/Dubai \
           Europe/London Europe/Paris Europe/Berlin Europe/Moscow \
           US/Eastern US/Central US/Mountain US/Pacific UTC; do
    if [ "$z" = "$cur" ]; then sel=" selected"; else sel=""; fi
    opts="$opts<option value=\"$z\"$sel>$z</option>"
  done
  printf '%s' "$opts"
}

pcp_time_apply() {
  # pcp_time_apply <timezone> <ntp-servers>
  # Timezone: strict whitelist (letters/digits/_ + / - no dots -> no ".."),
  # must exist under /usr/share/zoneinfo. Servers: blank = Debian pool default.
  tz="$1"
  case "$tz" in
    ''|/*|*[!A-Za-z0-9_+/-]*) tz="" ;;
  esac
  if [ -n "$tz" ] && [ -f "$ZONEINFO_DIR/$tz" ]; then
    timedatectl set-timezone "$tz" >/dev/null 2>&1
    printf '%s\n' "$tz" > "$TIMEZONE_FILE" 2>/dev/null
  fi
  srv=""
  for h in $2; do
    case "$h" in
      *[*]*|[!A-Za-z0-9._-]*) ;;              # drop anything not a plain host/IP
      *) srv="$srv $h" ;;
    esac
  done
  srv=$(printf '%s' "$srv" | sed 's/^ //')
  if [ -f "$CHRONY_CONF" ]; then
    tmp="$CHRONY_CONF.a20tmp"
    {
      grep -vE '^(pool|server)[[:space:]]' "$CHRONY_CONF" 2>/dev/null
      if [ -n "$srv" ]; then
        for h in $srv; do echo "server $h iburst"; done
      else
        echo 'pool 2.debian.pool.ntp.org iburst'
      fi
    } > "$tmp" && cat "$tmp" > "$CHRONY_CONF" && rm -f "$tmp"
    systemctl restart chrony >/dev/null 2>&1
  fi
}

# ------------------------------------------------------------------ LMS JSON-RPC

pcp_json_escape() {
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

pcp_lms_query() {
  # pcp_lms_query <command> [params-fragment] [server-ip] [player]
  # The fragment is raw JSON for the params array, e.g. '"volume","?"'.
  # Optional 3rd arg targets another LMS (default: the LAN server). Optional
  # 4th arg overrides the player name; "-" is LMS's server-wide player for
  # queries such as "favorites items 0 100" (pCP pcp_lms_favorites_list).
  cmd="$1"
  frag="$2"
  qip="${3:-$SERVER_IP}"
  qplayer="${4:-$PLAYER_NAME}"
  # the bundled local server (127.0.0.1) always listens on 9000; the LAN
  # server uses the configured LMS_WEB_PORT
  qport="${LMS_WEB_PORT:-9000}"
  [ "$qip" = "127.0.0.1" ] && qport=9000
  body="{\"id\":1,\"method\":\"slim.request\",\"params\":[\"$(pcp_json_escape "$qplayer")\",[\"$cmd\"${frag:+,$frag}]]}"
  "$WGET" -q --timeout=3 --tries=1 -O- --post-data="$body" "http://${qip}:${qport}/jsonrpc.js" 2>/dev/null
}

pcp_json_val() {
  # First value of "key" in JSON text (string or number).
  json="$1"
  key="$2"
  v=$(printf '%s' "$json" | grep -o "\"$key\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" | head -n 1 | sed 's/.*:[[:space:]]*"//; s/"$//')
  if [ -z "$v" ]; then
    v=$(printf '%s' "$json" | grep -o "\"$key\"[[:space:]]*:[[:space:]]*[-0-9][0-9.]*" | head -n 1 | sed 's/.*:[[:space:]]*//')
  fi
  printf '%s' "$v"
}

pcp_get_lms_mode() {
  # LMS prefixes direct-query result keys with "_" ("_mode":"play")
  pcp_json_val "$(pcp_lms_query mode '"?"')" _mode
}

pcp_get_lms_volume() {
  # LMS prefixes direct-query result keys with "_" ("_volume":"37")
  pcp_json_val "$(pcp_lms_query mixer '"volume","?"')" _volume
}

pcp_get_lms_muting() {
  # "mixer muting ?" -> "_muting"; note "mixer mute" is NOT a valid LMS token
  pcp_json_val "$(pcp_lms_query mixer '"muting","?"')" _muting
}

pcp_get_lms_title() {
  st=$(pcp_lms_query status '"-","1","tags:g"')
  t=$(printf '%s' "$st" | grep -o '"title":"[^"]*"' | head -n 1 | sed 's/.*:"//; s/"$//')
  printf '%s' "$t"
}

pcp_set_lms_volume() {
  vol="$1"
  case "$vol" in
    ''|*[!0-9]*) return 1 ;;
  esac
  if [ "$vol" -gt 100 ]; then vol=100; fi
  pcp_lms_query mixer "\"volume\",\"$vol\"" >/dev/null 2>&1
}

# ------------------------------------------------------------------ auto-start

pcp_autostart_log() {
  # Append one line to the auto-start log (pCP logs to LOGDIR). Silent if the
  # log path is unavailable so boot and the web UI never fail on logging.
  [ -n "${AUTOSTART_LOG:-}" ] || return 0
  printf '%s\n' "$1" >> "$AUTOSTART_LOG" 2>/dev/null
}

pcp_lms_player_connected() {
  # True when LMS reports this player as connected ("connected ?" -> _connected).
  v=$(pcp_json_val "$(pcp_lms_query connected '"?"')" _connected)
  case "$v" in
    1|true|yes) return 0 ;;
    *) return 1 ;;
  esac
}

pcp_lms_favorites_list() {
  # Top-level playable LMS favourites, one "ID<TAB>NAME" line each
  # (pCP pcp_lms_favorites_list: server-wide "favorites items 0 100",
  # filter isaudio=1; folders are skipped, max 100 entries).
  # The JSON-RPC result has a "loop_loop" array; mawk-safe manual scan.
  pcp_lms_query favorites '"items","0","100"' "$SERVER_IP" '-' | awk '
    BEGIN { RS = "}"; started = 0 }
    {
      chunk = $0
      if (!started) {
        i = index(chunk, "\"loop_loop\"")
        if (i > 0) { chunk = substr(chunk, i); started = 1 } else next
      }
      id = ""; name = ""; isaudio = ""
      if (match(chunk, /"id"[ \t]*:[ \t]*"[^"]*"/)) {
        id = substr(chunk, RSTART, RLENGTH)
        sub(/^[^:]*:[ \t]*"/, "", id); sub(/"$/, "", id)
      } else if (match(chunk, /"id"[ \t]*:[ \t]*[0-9]+/)) {
        id = substr(chunk, RSTART, RLENGTH)
        sub(/^[^:]*:[ \t]*/, "", id)
      }
      if (match(chunk, /"name"[ \t]*:[ \t]*"[^"]*"/)) {
        name = substr(chunk, RSTART, RLENGTH)
        sub(/^[^:]*:[ \t]*"/, "", name); sub(/"$/, "", name)
      } else if (match(chunk, /"title"[ \t]*:[ \t]*"[^"]*"/)) {
        name = substr(chunk, RSTART, RLENGTH)
        sub(/^[^:]*:[ \t]*"/, "", name); sub(/"$/, "", name)
      }
      if (match(chunk, /"isaudio"[ \t]*:[ \t]*"?[0-9]+"?/)) {
        isaudio = substr(chunk, RSTART, RLENGTH)
        sub(/^[^:]*:[ \t]*"?/, "", isaudio); sub(/"$/, "", isaudio)
      }
      if (id != "" && name != "" && isaudio == "1") {
        gsub(/\t/, " ", name)
        print id "\t" name
      }
    }'
}

pcp_autostart_favorite_id() {
  # pcp_autostart_favorite_id <favorite-name>: print the LMS item id of the
  # matching top-level playable favourite (empty when not found).
  want="$1"
  [ -n "$want" ] || return 0
  pcp_lms_favorites_list | awk -F '\t' -v want="$want" '
    $2 == want { print $1; exit }'
}

pcp_autostart_send_fav() {
  # pcp_autostart_send_fav <item-id>: "favorites playlist play item_id:<id>"
  fid="$1"
  case "$fid" in ''|*[!0-9.]*) return 1 ;; esac
  pcp_lms_query favorites "\"playlist\",\"play\",\"item_id:$fid\"" >/dev/null 2>&1
}

pcp_autostart_send_lms() {
  # pcp_autostart_send_lms <LMS CLI command>: split on whitespace into LMS CLI
  # tokens (never evaluated by a shell; values arrive URL-decoded once from
  # the form), JSON-escape each token and send it as the configured player.
  cmdline="$1"
  [ -n "$cmdline" ] || return 1
  set -f
  set -- $cmdline
  set +f
  [ $# -gt 0 ] || return 1
  acmd="$1"; shift
  frag=""
  for tok in "$@"; do
    esc=$(pcp_json_escape "$tok")
    [ -n "$frag" ] && frag="$frag,"
    frag="$frag\"$esc\""
  done
  pcp_lms_query "$acmd" "$frag" >/dev/null 2>&1
}

pcp_autostart_run_fav() {
  # pCP pcp_lms_auto_start_fav: retry until LMS says the player is connected,
  # resolve the saved favourite name to its id, then play it.
  [ "${A_S_FAV:-Disabled}" = "Enabled" ] || return 0
  [ -n "${AUTOSTARTFAV:-}" ] || return 0
  tries="${AUTOSTART_TRIES:-5}"
  delay="${AUTOSTART_DELAY:-1}"
  i=1
  while [ "$i" -le "$tries" ]; do
    if pcp_lms_player_connected; then
      pcp_autostart_log "$i. Connected..."
      fid=$(pcp_autostart_favorite_id "$AUTOSTARTFAV")
      if [ -n "$fid" ]; then
        pcp_autostart_log "favorites playlist play item_id:$fid ($AUTOSTARTFAV)"
        pcp_autostart_send_fav "$fid"
        return 0
      fi
      pcp_autostart_log "favorite not found in LMS: $AUTOSTARTFAV"
      return 1
    fi
    pcp_autostart_log "$i. Not connected..."
    i=$((i + 1))
    [ "$i" -le "$tries" ] && sleep "$delay"
  done
  return 1
}

pcp_autostart_run_lms() {
  # pCP pcp_lms_auto_start_lms: retry until LMS says the player is connected,
  # then send the saved LMS CLI command.
  [ "${A_S_LMS:-Disabled}" = "Enabled" ] || return 0
  [ -n "${AUTOSTARTLMS:-}" ] || return 0
  tries="${AUTOSTART_TRIES:-5}"
  delay="${AUTOSTART_DELAY:-1}"
  i=1
  while [ "$i" -le "$tries" ]; do
    if pcp_lms_player_connected; then
      pcp_autostart_log "$i. Connected..."
      pcp_autostart_log "LMS command: $AUTOSTARTLMS"
      pcp_autostart_send_lms "$AUTOSTARTLMS"
      return 0
    fi
    pcp_autostart_log "$i. Not connected..."
    i=$((i + 1))
    [ "$i" -le "$tries" ] && sleep "$delay"
  done
  return 1
}

pcp_autostart_run() {
  # Boot dispatcher used by a20-autostart.service and Tweaks Test buttons.
  # Only one of favourite / CLI command can be Enabled.
  if [ "${A_S_FAV:-Disabled}" = "Enabled" ] && [ -n "${AUTOSTARTFAV:-}" ]; then
    pcp_autostart_run_fav
    return $?
  fi
  if [ "${A_S_LMS:-Disabled}" = "Enabled" ] && [ -n "${AUTOSTARTLMS:-}" ]; then
    pcp_autostart_run_lms
    return $?
  fi
  return 0
}

# ------------------------------------------------------------------ update check

pcp_image_number() {
  # Image number from the first line of a version stamp ("... image 9 ...").
  f="${1:-$VERSION_FILE}"
  [ -r "$f" ] || return 0
  head -n 1 "$f" 2>/dev/null | sed -n 's/.*[Ii][Mm][Aa][Gg][Ee] \([0-9][0-9]*\).*/\1/p'
}

pcp_update_cache_val() {
  # pcp_update_cache_val <image|tag|checked>: one cached field ("" when absent
  # or malformed - the cache file is never trusted for HTML or arithmetic).
  [ -r "$UPDATE_CACHE" ] || return 0
  case "$1" in
    image|tag|checked) : ;;
    *) return 0 ;;
  esac
  _ucv=$(sed -n "s/^$1=//p" "$UPDATE_CACHE" 2>/dev/null | head -n 1)
  case "$1" in
    image|checked) case "$_ucv" in *[!0-9]*) _ucv="" ;; esac ;;
    tag) case "$_ucv" in *[!A-Za-z0-9._-]*) _ucv="" ;; esac ;;
  esac
  printf '%s' "$_ucv"
}

pcp_update_fetch() {
  # One GET to the GitHub Releases API. Parses the latest release tag
  # ("olimex-a20-image9" -> image 9) and caches image/tag/checked. Returns 1
  # on any network/parse problem and leaves an existing cache untouched.
  _uf_resp=$("$WGET" -q --timeout="${UPDATE_TIMEOUT:-8}" --tries=1 -O- "$UPDATE_API" 2>/dev/null)
  [ -n "$_uf_resp" ] || return 1
  _uf_tag=$(printf '%s' "$_uf_resp" | sed -n 's/.*"tag_name"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)
  case "$_uf_tag" in ''|*[!A-Za-z0-9._-]*) return 1 ;; esac
  _uf_latest=$(printf '%s' "$_uf_tag" | sed -n 's/.*image\([0-9][0-9]*\)$/\1/p')
  [ -n "$_uf_latest" ] || return 1
  _uf_dir=$(dirname "$UPDATE_CACHE")
  [ -d "$_uf_dir" ] || mkdir -p "$_uf_dir" 2>/dev/null || return 1
  _uf_tmp="$UPDATE_CACHE.$$"
  printf 'image=%s\ntag=%s\nchecked=%s\n' "$_uf_latest" "$_uf_tag" "$(date +%s)" > "$_uf_tmp" 2>/dev/null || return 1
  mv -f "$_uf_tmp" "$UPDATE_CACHE" 2>/dev/null || { rm -f "$_uf_tmp"; return 1; }
  return 0
}

pcp_update_check() {
  # pcp_update_check [force]: refresh the cached release info when it is
  # missing or older than UPDATE_TTL (or immediately with "force"). Returns 0
  # when a result is available (fresh, refreshed, or a previous cache kept
  # after a failed refresh), 1 when nothing could be obtained.
  _uc_now=$(date +%s 2>/dev/null)
  _uc_checked=$(pcp_update_cache_val checked)
  _uc_latest=$(pcp_update_cache_val image)
  _uc_ttl="${UPDATE_TTL:-43200}"
  case "$_uc_now" in ''|*[!0-9]*) _uc_now=0 ;; esac
  case "$_uc_ttl" in ''|*[!0-9]*) _uc_ttl=43200 ;; esac
  if [ "$1" != "force" ] && [ -n "$_uc_checked" ] && [ -n "$_uc_latest" ]; then
    _uc_age=$((_uc_now - _uc_checked))
    if [ "$_uc_age" -ge 0 ] && [ "$_uc_age" -lt "$_uc_ttl" ]; then
      return 0
    fi
  fi
  pcp_update_fetch && return 0
  # Refresh failed: keep using a previous result when there is one.
  [ -n "$(pcp_update_cache_val image)" ] && return 0
  return 1
}

pcp_update_available() {
  # Print the newer image number when the cached check shows one is released
  # (latest > installed), else print nothing.
  cur=$(pcp_image_number)
  latest=$(pcp_update_cache_val image)
  case "$cur" in ''|*[!0-9]*) return 0 ;; esac
  case "$latest" in ''|*[!0-9]*) return 0 ;; esac
  if [ "$latest" -gt "$cur" ]; then
    printf '%s' "$latest"
  fi
  return 0
}

pcp_update_notice() {
  # Footer notice (cached result only - never fetches in the page frame):
  # empty unless a newer image is available.
  latest=$(pcp_update_available)
  [ -n "$latest" ] || return 0
  printf ' &nbsp;|&nbsp; <a href="%s/latest" target="_blank" title="newer image on GitHub" style="color:#ffd24d;">update available: image %s</a>' "$RELEASES_URL" "$latest"
}

# ------------------------------------------------------------------ system info

pcp_get_cpu_temp() {
  if [ -r /sys/class/thermal/thermal_zone0/temp ]; then
    raw=$(cat /sys/class/thermal/thermal_zone0/temp)
    echo "$((raw / 1000)) C"
  else
    echo "n/a"
  fi
}

pcp_get_uptime() {
  uptime -p 2>/dev/null || uptime
}

pcp_get_memory() {
  free -m | awk '/^Mem:/ { printf "%d MiB used / %d MiB total", $3, $2 }'
}

pcp_get_disk() {
  df -h / | awk 'NR==2 { printf "%s used / %s total (%s free)", $3, $2, $4 }'
}

pcp_get_kernel() {
  uname -r
}

pcp_get_squeezelite_version() {
  "$SQ_BIN" -t 2>/dev/null | head -n 1
}

pcp_get_ip() {
  ip -4 addr show scope global 2>/dev/null | awk '/inet / { sub(/\/.*/, "", $2); print $2; exit }'
}

pcp_get_mac() {
  ip -0 link show 2>/dev/null | awk '/link\/ether/ { print $2; exit }'
}

pcp_get_gateway() {
  ip route 2>/dev/null | awk '/^default/ { print $3; exit }'
}

pcp_get_hostname() {
  hostname 2>/dev/null || cat /etc/hostname 2>/dev/null || echo "unknown"
}

pcp_set_hostname() {
  # pcp_set_hostname <name>: Linux hostname (pCP Tweaks > Host name).
  # RFC 1123 style label: 1-63 chars, letters/digits/dash, no leading or
  # trailing dash. Uses hostnamectl (falls back to /etc/hostname + hostname
  # on systems without systemd-hostnamed) and keeps the 127.0.1.1 line of
  # /etc/hosts in sync. The LMS player name is separate (Olimex-pCP-<MAC4>
  # comes from the MAC address, not the hostname). A20_SYSROOT redirects the
  # file writes for the test harness.
  n="$1"
  case "$n" in
    ''|*[!A-Za-z0-9-]*) return 1 ;;
    -*|*-) return 1 ;;
  esac
  [ ${#n} -le 63 ] || return 1
  root="${A20_SYSROOT:-}"
  if command -v hostnamectl >/dev/null 2>&1; then
    hostnamectl set-hostname "$n" >/dev/null 2>&1 || return 1
  else
    printf '%s\n' "$n" > "$root/etc/hostname" 2>/dev/null || return 1
    command -v hostname >/dev/null 2>&1 && hostname "$n" >/dev/null 2>&1
  fi
  if [ -f "$root/etc/hosts" ] && grep -q '^127\.0\.1\.1' "$root/etc/hosts" 2>/dev/null; then
    sed -i "s/^127\.0\.1\.1[[:space:]].*/127.0.1.1 $n/" "$root/etc/hosts" 2>/dev/null
  fi
  return 0
}

# ------------------------------------------------------------------ audio bits

pcp_list_devices_full() {
  # one "name<TAB>description" per device; handles both output formats:
  # squeezelite 2.x:   "  <dev>   - <desc>"   (no index, no brackets)
  # squeezelite 1.9.x: "  0 - [<dev>] <desc>"
  "$SQ_BIN" -l 2>/dev/null | awk '
    /^Output devices:/     { sec = 1; next }
    /^[A-Za-z][A-Za-z ]*:/ { sec = 0; next }
    sec == 1 && / - / {
      line = $0
      sub(/^[[:space:]]+/, "", line)
      if (line ~ /^[0-9][0-9]* - \[/) {
        name = line
        sub(/^[0-9][0-9]* - \[/, "", name)
        sub(/\].*/, "", name)
        desc = line
        sub(/^[0-9][0-9]* - \[[^]]*\][[:space:]]*/, "", desc)
      } else {
        i = index(line, " - ")
        name = substr(line, 1, i - 1)
        sub(/[[:space:]]+$/, "", name)
        desc = substr(line, i + 3)
      }
      if (name != "") print name "\t" desc
    }'
}

pcp_list_devices() {
  pcp_list_devices_full | sed 's/\t.*//'
}

pcp_list_mixer_controls() {
  # Control names from `squeezelite -L` (the ones -V/-U accept), one per line.
  "$SQ_BIN" -L 2>/dev/null | awk '
    /Volume controls:/ { sec = 1; next }
    /^[A-Za-z][A-Za-z ]*:/ { sec = 0 }
    sec == 1 && NF {
      line = $0
      sub(/^[[:space:]]+/, "", line)
      print line
    }'
}

pcp_device_options() {
  # <option> list; select OUTPUT_DEVICE if present; fall back to "default"
  opts=""
  found=""
  for dev in $(pcp_list_devices); do
    if [ "$dev" = "$OUTPUT_DEVICE" ]; then
      sel=" selected"
      found=1
    else
      sel=""
    fi
    opts="$opts<option value=\"$dev\"$sel>$dev</option>"
  done
  if [ -z "$found" ]; then
    opts="<option value=\"default\" selected>default (autodetect)</option>$opts"
  fi
  printf '%s' "$opts"
}

# ------------------------------------------------------------------- actions

pcp_do_system_actions() {
  # Called after form parse; returns 0 if an action ran (caller should redirect)
  case "$FRM_action" in
    restart)
      systemctl restart squeezelite 2>/dev/null
      return 0 ;;
    stop_player)
      # pCP Main > Additional functions "Stop Squeezelite": stop the service.
      # Bring it back with "Restart player" (status row then shows not running).
      systemctl stop squeezelite 2>/dev/null
      return 0 ;;
    reboot)
      ( sleep 2; systemctl reboot 2>/dev/null || /sbin/reboot ) &
      return 0 ;;
    shutdown)
      ( sleep 2; systemctl poweroff 2>/dev/null || /sbin/poweroff ) &
      return 0 ;;
  esac
  return 1
}

pcp_redirect() {
  # busybox httpd sends CGI "Location:" as 200 (browsers ignore it) -> white page.
  # Emit a meta-refresh page instead (same fix as index.cgi).
  echo 'Content-Type: text/html; charset=utf-8'
  echo ''
  cat <<HTMLEOF
<!DOCTYPE html>
<html lang="en-US"><head>
<meta charset="UTF-8">
<meta http-equiv="refresh" content="0;url=$1">
<title>Redirecting...</title>
</head><body>
<p><a href="$1">Continue</a></p>
</body></html>
HTMLEOF
  exit 0
}

# ------------------------------------------------------------ backup / restore
# Config backup archive layout (fixed member names -> whitelisted restore):
#   backup.info, etc/default/squeezelite, etc/samba/smb.conf, etc/timezone,
#   etc/chrony/chrony.conf, etc/a20-ui-auth,
#   etc/systemd/system/squeezelite.service.d/*.conf (CPU pinning),
#   etc/NetworkManager/system-connections/*.nmconnection,
#   var/lib/squeezeboxserver/prefs/server.prefs
# A20_SYSROOT lets the preview harness / tests run against a fake root.

BACKUP_FILES="etc/default/squeezelite etc/samba/smb.conf etc/timezone etc/chrony/chrony.conf etc/a20-ui-auth var/lib/squeezeboxserver/prefs/server.prefs"

pcp_backup_list() {
  # relative member names that exist under SYSROOT (one per line)
  root="${A20_SYSROOT:-}"
  for rel in $BACKUP_FILES; do
    [ -f "$root/$rel" ] && echo "$rel"
  done
  for f in "$root"/etc/systemd/system/squeezelite.service.d/*.conf; do
    [ -f "$f" ] || continue
    echo "etc/systemd/system/squeezelite.service.d/${f##*/}"
  done
  for f in "$root"/etc/NetworkManager/system-connections/*; do
    [ -f "$f" ] || continue
    echo "etc/NetworkManager/system-connections/${f##*/}"
  done
}

pcp_backup_create() {
  # pcp_backup_create <staging-dir> <out.tar.gz>
  # Copies the existing config members into the staging dir and tars them up.
  root="${A20_SYSROOT:-}"
  stage="$1"
  out="$2"
  rm -rf "$stage"
  mkdir -p "$stage" || return 1
  pcp_backup_list | while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    mkdir -p "$stage/$(dirname "$rel")" || exit 1
    cp -p "$root/$rel" "$stage/$rel" || exit 1
  done || return 1
  {
    echo "A20 MICRO Squeezelite config backup"
    echo "created: $(date '+%Y-%m-%d %H:%M:%S %Z' 2>/dev/null)"
    echo "hostname: $(hostname 2>/dev/null)"
    echo "image: $(head -n 1 "$VERSION_FILE" 2>/dev/null)"
  } > "$stage/backup.info"
  set -- backup.info
  [ -d "$stage/etc" ] && set -- "$@" etc
  [ -d "$stage/var" ] && set -- "$@" var
  tar -czf "$out" -C "$stage" "$@" 2>/dev/null || return 1
  return 0
}

pcp_backup_member_ok() {
  # Whitelist check for one archive member name (exact paths only).
  case "$1" in
    backup.info|etc/default/squeezelite|etc/samba/smb.conf|etc/timezone|etc/chrony/chrony.conf|etc/a20-ui-auth|var/lib/squeezeboxserver/prefs/server.prefs)
      return 0 ;;
    etc/systemd/system/squeezelite.service.d/*.conf)
      _n=${1#etc/systemd/system/squeezelite.service.d/}
      printf '%s' "$_n" | grep -Eq '^[A-Za-z0-9._-]+\.conf$' && return 0 ;;
    etc/NetworkManager/system-connections/*.nmconnection)
      _n=${1#etc/NetworkManager/system-connections/}
      printf '%s' "$_n" | grep -Eq '^[A-Za-z0-9._ -]+\.nmconnection$' || return 1
      case "$_n" in *..*) return 1 ;; esac
      return 0 ;;
  esac
  return 1
}

pcp_backup_restore() {
  # pcp_backup_restore <archive.tar.gz> <result-file>
  # Whitelists every member, extracts each one with `tar -xzO` into place.
  # Returns 0 ok, 1 not a readable tar.gz, 2 archive has a non-whitelisted
  # member (nothing is written in that case), 3 nothing restored.
  arc="$1"
  res="${2:-/tmp/a20-restore-result.txt}"
  root="${A20_SYSROOT:-}"
  : > "$res"
  [ -s "$arc" ] || return 1
  names=$(tar -tzf "$arc" 2>/dev/null) || return 1
  [ -n "$names" ] || return 1
  lst="$arc.list"
  badf="$arc.bad"
  : > "$lst"
  : > "$badf"
  # NB: pipe, not a here-doc - a here-doc would expand $/backticks in names
  printf '%s\n' "$names" | while IFS= read -r m; do
    case "$m" in */) continue ;; esac
    m=${m#./}
    [ -n "$m" ] || continue
    if pcp_backup_member_ok "$m"; then
      echo "$m" >> "$lst"
    else
      echo "$m" > "$badf"
    fi
  done
  bad=$(cat "$badf" 2>/dev/null)
  rm -f "$badf"
  if [ -n "$bad" ]; then
    echo "rejected: $bad" > "$res"
    rm -f "$lst"
    return 2
  fi
  while IFS= read -r m; do
    [ -n "$m" ] || continue
    [ "$m" = "backup.info" ] && continue   # metadata only, never extracted
    dest="$root/$m"
    mkdir -p "$(dirname "$dest")" || continue
    if tar -xzOf "$arc" "$m" > "$dest.a20tmp" 2>/dev/null; then
      mv -f "$dest.a20tmp" "$dest" || { rm -f "$dest.a20tmp"; continue; }
      case "$m" in
        etc/NetworkManager/*|etc/a20-ui-auth) chmod 600 "$dest" 2>/dev/null ;;
        *) chmod 644 "$dest" 2>/dev/null ;;
      esac
      echo "$m" >> "$res"
    else
      rm -f "$dest.a20tmp"
    fi
  done < "$lst"
  rm -f "$lst"
  # LMS prefs must stay owned by the LMS service user (board only).
  if [ -z "$root" ] && grep -q '^var/lib/squeezeboxserver/prefs/server.prefs$' "$res"; then
    chown squeezeboxserver:squeezeboxserver "$root/var/lib/squeezeboxserver/prefs/server.prefs" 2>/dev/null
  fi
  # Apply the restored config on the live system.
  if [ -z "$root" ]; then
    if grep -q '^etc/NetworkManager/' "$res"; then
      nmcli connection reload >/dev/null 2>&1
    fi
    if grep -q '^etc/timezone$' "$res"; then
      tz=$(tr -d '\r\n' < "$root/etc/timezone" 2>/dev/null)
      case "$tz" in
        ''|/*|*[!A-Za-z0-9_+/-]*) : ;;
        *) [ -f "/usr/share/zoneinfo/$tz" ] && timedatectl set-timezone "$tz" >/dev/null 2>&1 ;;
      esac
    fi
    grep -q '^etc/chrony/chrony.conf$' "$res" && systemctl restart chrony >/dev/null 2>&1
    if grep -q '^etc/samba/smb.conf$' "$res" && systemctl is-active --quiet smbd.service 2>/dev/null; then
      systemctl restart smbd.service nmbd.service >/dev/null 2>&1
    fi
    if grep -q '^var/lib/squeezeboxserver/prefs/server.prefs$' "$res"; then
      systemctl is-active --quiet lyrionmusicserver.service 2>/dev/null && systemctl restart lyrionmusicserver.service >/dev/null 2>&1
    fi
    systemctl restart squeezelite >/dev/null 2>&1
  fi
  [ -s "$res" ] || return 3
  return 0
}

# ---------------------------------------------------------------- UI password
# Optional web UI login. busybox httpd on this image is compiled WITHOUT
# .htpasswd auth (probed 2026-12-28) and strips the Authorization header, but
# CGIs CAN read HTTP_COOKIE and emit Set-Cookie -> cookie session login.
# /etc/a20-ui-auth (root 0600):  user=... / hash=$6$salt$... / token=<random>
# Every CGI is gated because pcp_lib.sh runs pcp_auth_gate at source time;
# login.cgi sets A20_AUTH_SKIP=1. No file = no password (shipped default).

A20_AUTH_FILE="${A20_AUTH_FILE:-/etc/a20-ui-auth}"
AUTH_USER=""; AUTH_HASH=""; AUTH_TOKEN=""

pcp_auth_load() {
  AUTH_USER=""; AUTH_HASH=""; AUTH_TOKEN=""
  [ -r "$A20_AUTH_FILE" ] || return 1
  while IFS='=' read -r k v; do
    case "$k" in
      user)  AUTH_USER=$v ;;
      hash)  AUTH_HASH=$v ;;
      token) AUTH_TOKEN=$v ;;
    esac
  done < "$A20_AUTH_FILE"
  [ -n "$AUTH_HASH" ] && [ -n "$AUTH_TOKEN" ]
}

pcp_auth_enabled() {
  [ -s "$A20_AUTH_FILE" ]
}

pcp_auth_hash() {
  # pcp_auth_hash <password> <salt> -> sha-512 crypt hash via openssl
  printf '%s\n' "$1" | openssl passwd -6 -salt "$2" -stdin 2>/dev/null
}

pcp_auth_verify() {
  # pcp_auth_verify <user> <password>; loads AUTH_TOKEN on success
  pcp_auth_load || return 1
  [ "$1" = "$AUTH_USER" ] || return 1
  salt=$(printf '%s' "$AUTH_HASH" | awk -F'$' '{print $3}')
  [ -n "$salt" ] || return 1
  calc=$(pcp_auth_hash "$2" "$salt")
  [ -n "$calc" ] && [ "$calc" = "$AUTH_HASH" ]
}

pcp_auth_write() {
  # pcp_auth_write <user> <password> -> new hash + new session token
  salt=$(openssl rand -hex 4 2>/dev/null)
  [ -n "$salt" ] || salt=$(date +%s | cksum | awk '{print $1}')
  hash=$(pcp_auth_hash "$2" "$salt")
  case "$hash" in '$6$'*) : ;; *) return 1 ;; esac
  token=$(openssl rand -hex 16 2>/dev/null)
  [ -n "$token" ] || token=$(date +%s | cksum | awk '{print $1 $2}')
  tmp="$A20_AUTH_FILE.a20tmp"
  printf 'user=%s\nhash=%s\ntoken=%s\n' "$1" "$hash" "$token" > "$tmp" || return 1
  chmod 600 "$tmp" 2>/dev/null
  mv -f "$tmp" "$A20_AUTH_FILE"
}

pcp_html_escape() {
  printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g; s/"/\&quot;/g'
}

pcp_auth_login_page() {
  # pcp_auth_login_page [next] [error]
  next="$1"; err="$2"
  pcp_html_head "Login"
  pcp_banner
  pcp_table_top "Web UI Login"
  if [ -n "$err" ]; then
    echo " <tr class=\"even\"><td colspan=\"3\"><p style=\"color:#cc0000;\">$err</p></td></tr>"
  fi
  echo ' <form method="post" action="/cgi-bin/login.cgi">'
  echo " <input type=\"hidden\" name=\"next\" value=\"$(pcp_html_escape "$next")\">"
  pcp_row_start even
  echo '   <p>Username</p>'
  pcp_row_mid
  echo '   <input class="large13" type="text" name="user" value="" autocomplete="username">'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_row_start odd
  echo '   <p>Password</p>'
  pcp_row_mid
  echo '   <input class="large13" type="password" name="pw" value="" autocomplete="current-password">'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_buttons_row '<button type="submit" name="action" value="login">Log in</button>'
  echo ' </form>'
  pcp_table_end
  echo '<table class="bgblack"><tr><td><p class="footer">A20 MICRO Squeezelite &nbsp;|&nbsp; web UI password protected &nbsp;|&nbsp; lost password: ssh root and remove '"/etc/a20-ui-auth"'</p></td></tr></table>'
  echo '</body>'
  echo '</html>'
}

pcp_auth_gate() {
  # Renders the login form and exits when a password is set and the session
  # cookie is missing/wrong. CGI only: busybox httpd always sets
  # GATEWAY_INTERFACE; CLI tools (e.g. /usr/local/bin/pcp) source this lib and
  # must NOT get the login page printed at them.
  [ -n "$GATEWAY_INTERFACE" ] || return 0
  [ "$A20_AUTH_SKIP" = "1" ] && return 0
  pcp_auth_load || return 0
  case "${HTTP_COOKIE:-}" in
    *"a20auth=$AUTH_TOKEN"*) return 0 ;;
  esac
  next="${SCRIPT_NAME:-/cgi-bin/main.cgi}"
  pcp_auth_login_page "$next" ""
  exit 0
}

# ----------------------------------------------------------------- speaker test

pcp_speaker_test() {
  # pcp_speaker_test <alsa-device>: stop the player, play a bounded 440 Hz
  # test tone, ALWAYS restart the player. Log tail -> $SPEAKER_TEST_LOG.
  dev="$1"
  log="${SPEAKER_TEST_LOG:-/tmp/a20-speaker-test.log}"
  systemctl stop squeezelite >/dev/null 2>&1
  sleep 1
  out=$(timeout 8 speaker-test -D "$dev" -c 2 -t sine -f 440 -l 1 2>&1)
  rc=$?
  [ "$rc" = "124" ] && rc=0     # timeout ended a looping tone: still played
  systemctl start squeezelite >/dev/null 2>&1
  # keep enough output for the page to show the device header + the tail
  printf '%s\n' "$out" | tail -n 30 > "$log"
  return "$rc"
}

# ------------------------------------------------------------------- CPU pinning

CPU_PIN_DIR="${CPU_PIN_DIR:-/etc/systemd/system/squeezelite.service.d}"

pcp_get_cpu_pin() {
  # configured CPUAffinity value from the drop-in ("" = not pinned)
  f="$CPU_PIN_DIR/cpu.conf"
  [ -r "$f" ] || return 0
  sed -n 's/^CPUAffinity=//p' "$f" | head -n 1
}

pcp_cpu_affinity_now() {
  # affinity list of the running squeezelite process (e.g. "0,1" or "1")
  pid=$(pidof squeezelite 2>/dev/null | awk '{print $1}')
  [ -n "$pid" ] || return 0
  taskset -pc "$pid" 2>/dev/null | sed 's/.*: //'
}

pcp_set_cpu_pin() {
  # pcp_set_cpu_pin 1|off : drop-in + daemon-reload + restart player
  if [ "$1" = "off" ]; then
    rm -f "$CPU_PIN_DIR/cpu.conf"
    rmdir "$CPU_PIN_DIR" 2>/dev/null
  else
    mkdir -p "$CPU_PIN_DIR" || return 1
    printf '[Service]\nCPUAffinity=%s\n' "$1" > "$CPU_PIN_DIR/cpu.conf" || return 1
  fi
  systemctl daemon-reload >/dev/null 2>&1
  systemctl restart squeezelite >/dev/null 2>&1
  return 0
}

# -------------------------------------------------------------------- WiFi scan

pcp_wifi_scan() {
  # SSID<TAB>signal<TAB>security, strongest first, duplicates removed
  timeout 20 nmcli -t -f SSID,SIGNAL,SECURITY device wifi list --rescan yes 2>/dev/null | awk -F: '
    $1 != "" {
      ssid = $1; sig = $2 + 0; sec = $3;
      if (sec == "" || sec == "--") sec = "open";
      if (!(ssid in best) || sig > best[ssid]) { best[ssid] = sig; secof[ssid] = sec }
    }
    END { for (s in best) printf "%s\t%d\t%s\n", s, best[s], secof[s] }' \
    | sort -t "$(printf '\t')" -k2,2nr
  }

# ------------------------------------------------- WiFi country code (item 15)
# wpa_cli "set country XX" is the regulatory hint this board understands (iw
# is not installed and the Debian regulatory.db fails the kernel signature
# check, but wpa_supplicant forwards the country to cfg80211 - proven live).

pcp_wifi_iface() {
  # first wireless interface (the RT5370 dongle renames itself wlX...)
  if [ -n "$WIFI_IFACE" ]; then
    echo "$WIFI_IFACE"
    return 0
  fi
  for d in "${WIFI_SYS:-/sys/class/net}"/*; do
    [ -e "$d/phy80211" ] || continue
    echo "${d##*/}"
    return 0
  done
  echo ""
}

pcp_wifi_country_apply() {
  # pcp_wifi_country_apply [code]: apply the country to the running
  # wpa_supplicant. rc 1 when there is no interface / wpa_cli / wpa_supplicant.
  cc=$(pcp_country_clean "${1:-${WIFI_COUNTRY:-00}}")
  iface=$(pcp_wifi_iface)
  [ -n "$iface" ] || return 1
  command -v wpa_cli >/dev/null 2>&1 || return 1
  out=$(wpa_cli -i "$iface" set country "$cc" 2>/dev/null)
  [ "$out" = "OK" ]
}

pcp_wifi_country_boot() {
  # Boot-time apply (wifi-country.service): nothing to do for world (00).
  # Otherwise wait until NetworkManager has started wpa_supplicant on the
  # dongle (wpa_cli status answers with wpa_state=), then set the country.
  # Retries WIFI_COUNTRY_TRIES x WIFI_COUNTRY_DELAY seconds.
  cc=$(pcp_country_clean "${WIFI_COUNTRY:-00}")
  [ "$cc" = "00" ] && return 0
  command -v wpa_cli >/dev/null 2>&1 || return 1
  tries="${WIFI_COUNTRY_TRIES:-30}"
  delay="${WIFI_COUNTRY_DELAY:-2}"
  i=0
  while [ "$i" -lt "$tries" ]; do
    iface=$(pcp_wifi_iface)
    if [ -n "$iface" ]; then
      st=$(wpa_cli -i "$iface" status 2>/dev/null)
      case "$st" in
        *wpa_state=*)
          pcp_wifi_country_apply "$cc" && return 0
          return 1 ;;
      esac
    fi
    i=$((i + 1))
    sleep "$delay"
  done
  return 1
}

# ------------------------------------------------- generic disk mounts (item 17)
# pCP Drives parity: CIFS network shares + local block devices (SATA/USB),
# one pipe-separated line per drive in $A20_DRIVES_CONF:
#   type|name|target|user|pass|options
# type = cifs  -> target //server/share, mounted via "mount -t cifs -o ..."
# type = dev   -> target /dev/sdXN or UUID=/PARTUUID= (blkid-resolved at
#                 add-time when possible), mounted via plain "mount -o ..."
# Per drive the UI writes: a oneshot unit $DRIVE_UNIT_DIR/a20-drive-<name>.service
# (0644) that ExecStart's a generated wrapper $DRIVE_BIN_DIR/a20-drive-<name>.sh
# (0755, runs the real mount command, holds NO secrets), plus - for non-guest
# cifs - a credentials file $DRIVE_CRED_DIR/a20-drive-<name>.cred (0600) that
# mount.cifs reads via credentials=. ExecStop umounts; RemainAfterExit keeps
# "active" = mounted. Units are NOT enabled per-drive: the boot wrapper
# a20-drives.sh (a20-drives.service) regenerates missing units from the conf
# and starts them all after network-online. Mount point: $DRIVE_MOUNT_BASE/<name>.

pcp_drive_valid_name() {
  # name doubles as the systemd unit name and the /mnt dir name
  printf '%s' "$1" | grep -Eq '^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$'
}

pcp_drive_clean_opts() {
  # mount options: letters/digits/commas/dots/dashes/underscores/equals only
  printf '%s' "$1" | tr -d '\r\n' | sed 's/[^A-Za-z0-9,._=-]//g'
}

pcp_drive_clean_target() {
  # cifs target //server/share or dev target /dev/sdXN / UUID=... / PARTUUID=...
  # Strip quotes/newlines and shell metacharacters that could break the mount
  # command line; keep slashes, dots, colons, dashes, underscores, equals.
  printf '%s' "$1" | tr -d '\r\n"' | sed 's/[^A-Za-z0-9\/:._=-]//g'
}

pcp_drive_clean_field() {
  # user/pass for the conf line: the format is pipe-separated, so strip
  # newlines and pipes (a password may contain anything else)
  printf '%s' "$1" | tr -d '\r\n|'
}

pcp_drive_unit() { echo "a20-drive-$1.service"; }

pcp_drive_wrapper() { echo "$DRIVE_BIN_DIR/a20-drive-$1.sh"; }

pcp_drive_credfile() { echo "$DRIVE_CRED_DIR/a20-drive-$1.cred"; }

pcp_drive_mntpoint() { echo "${DRIVE_MOUNT_BASE}/$1"; }

pcp_drive_find() {
  # pcp_drive_find <name>: print the conf line for <name> (rc 1 when absent).
  # awk -F'|' compares fields literally - no regex-escaping traps.
  [ -r "$A20_DRIVES_CONF" ] || return 1
  [ -n "$(awk -F'|' -v n="$1" '$1 ~ /^(cifs|dev)$/ && $2 == n' "$A20_DRIVES_CONF")" ] || return 1
  awk -F'|' -v n="$1" '$1 ~ /^(cifs|dev)$/ && $2 == n' "$A20_DRIVES_CONF"
}

pcp_drives_list() {
  # one "name|type|target|user|state|size|free" per drive, mawk-safe.
  # PIPE-separated like the conf itself: a tab would be IFS WHITESPACE, so
  # "read" would swallow empty fields (e.g. a guest drive's empty user) and
  # shift every later field. state: mounted | not-mounted; size/free from
  # df -h (empty when not mounted). rc 0 even with no conf file.
  [ -r "$A20_DRIVES_CONF" ] || return 0
  while IFS='|' read -r dtype dname dtarget duser dpass dopts; do
    case "$dtype" in cifs|dev) ;; *) continue ;; esac
    st=$(pcp_drive_mount_state "$dname")
    sz=""; fr=""
    if [ "$st" = "mounted" ]; then
      dfline=$(df -h "$(pcp_drive_mntpoint "$dname")" 2>/dev/null | tail -n 1)
      sz=$(printf '%s' "$dfline" | awk '{print $2}')
      fr=$(printf '%s' "$dfline" | awk '{print $4}')
    fi
    printf '%s|%s|%s|%s|%s|%s|%s\n' \
      "$dname" "$dtype" "$dtarget" "$duser" "$st" "$sz" "$fr"
  done < "$A20_DRIVES_CONF"
}

pcp_drive_mount_state() {
  # pcp_drive_mount_state <name>: mounted | not-mounted (mountpoint -q like
  # a20-backup.sh; a missing unit is regenerated by the mount action itself)
  if mountpoint -q "$(pcp_drive_mntpoint "$1")" 2>/dev/null; then
    echo mounted
  else
    echo not-mounted
  fi
}

pcp_drive_write_unit() {
  # pcp_drive_write_unit <line>: (re)generate wrapper + unit for one conf
  # line "type|name|target|user|pass|options". rc 1 on a malformed line.
  IFS='|' read -r dtype dname dtarget duser dpass dopts <<EOF
$1
EOF
  pcp_drive_valid_name "$dname" || return 1
  case "$dtype" in cifs|dev) ;; *) return 1 ;; esac
  mp=$(pcp_drive_mntpoint "$dname")
  wrap=$(pcp_drive_wrapper "$dname")
  unit="$DRIVE_UNIT_DIR/$(pcp_drive_unit "$dname")"
  mkdir -p "$mp" "$DRIVE_UNIT_DIR" "$DRIVE_BIN_DIR" 2>/dev/null
  # cifs: credentials go to a 0600 side file (mount.cifs credentials=),
  # never inside the world-readable wrapper; guest shares need no secrets.
  mopts="$dopts"
  if [ "$dtype" = "cifs" ]; then
    if [ -n "$duser" ]; then
      cred=$(pcp_drive_credfile "$dname")
      (umask 077
       printf 'username=%s\npassword=%s\n' "$duser" "$dpass" > "$cred")
      chmod 600 "$cred" 2>/dev/null
      mopts="$mopts,credentials=$cred"
    else
      case "$mopts" in *guest*) ;; *) mopts="$mopts,guest" ;; esac
    fi
    mcmd="mount -t cifs -o '$mopts' '$dtarget' '$mp'"
  else
    mcmd="mount -o '$mopts' '$dtarget' '$mp'"
  fi
  cat > "$wrap" <<WRAP
#!/bin/sh
# Auto-generated by the A20 MICRO Drives page - do not edit.
# Drive "$dname" ($dtype): $dtarget -> $mp
mkdir -p '$mp' 2>/dev/null
exec $mcmd
WRAP
  chmod 755 "$wrap" 2>/dev/null
  cat > "$unit" <<UNIT
[Unit]
Description=A20 MICRO drive $dname ($dtype: $dtarget)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=$wrap
ExecStop=-/usr/bin/umount $mp
RemainAfterExit=yes
TimeoutStartSec=30

[Install]
WantedBy=multi-user.target
UNIT
  chmod 644 "$unit" 2>/dev/null
  # make the fresh unit visible immediately (systemd only auto-reloads on
  # start for units it can discover; explicit is safer across versions)
  systemctl daemon-reload >/dev/null 2>&1
}

pcp_drive_add() {
  # pcp_drive_add <type> <name> <target> <user> <pass> <opts>
  # Validates, replaces any same-name conf line (awk -F'|' - literal field
  # compare, no regex), writes the unit and tries mounting immediately.
  dtype="$1"; dname="$2"; dtarget="$3"; duser="$4"; dpass="$5"; dopts="$6"
  pcp_drive_valid_name "$dname" || return 1
  case "$dtype" in cifs|dev) ;; *) return 1 ;; esac
  dtarget=$(pcp_drive_clean_target "$dtarget")
  [ -n "$dtarget" ] || return 1
  case "$dtype" in
    cifs) case "$dtarget" in //*) ;; *) return 1 ;; esac ;;
    dev)  case "$dtarget" in
            /dev/*|UUID=*|PARTUUID=*) ;;
            *) return 1 ;;
          esac ;;
  esac
  duser=$(pcp_drive_clean_field "$duser")
  dpass=$(pcp_drive_clean_field "$dpass")
  dopts=$(pcp_drive_clean_opts "$dopts")
  line=$(printf '%s|%s|%s|%s|%s|%s' "$dtype" "$dname" "$dtarget" "$duser" "$dpass" "$dopts")
  if [ -f "$A20_DRIVES_CONF" ]; then
    tmp="$A20_DRIVES_CONF.new"
    awk -F'|' -v n="$dname" '$2 != n' "$A20_DRIVES_CONF" > "$tmp" && mv "$tmp" "$A20_DRIVES_CONF"
  fi
  printf '%s\n' "$line" >> "$A20_DRIVES_CONF"
  chmod 600 "$A20_DRIVES_CONF" 2>/dev/null
  pcp_drive_write_unit "$line" || return 1
  pcp_drive_mount "$dname"
}

pcp_drive_remove() {
  # pcp_drive_remove <name>: unmount, delete conf line + unit + wrapper + cred.
  name="$1"
  pcp_drive_unmount "$name"
  if [ -f "$A20_DRIVES_CONF" ]; then
    tmp="$A20_DRIVES_CONF.new"
    awk -F'|' -v n="$name" '$2 != n' "$A20_DRIVES_CONF" > "$tmp" && mv "$tmp" "$A20_DRIVES_CONF"
    # the awk rewrite lands with the default umask; the conf holds plain-text
    # share credentials, so put the 0600 mode back (Phase E find 2026-12-31)
    chmod 600 "$A20_DRIVES_CONF" 2>/dev/null
  fi
  rm -f "$DRIVE_UNIT_DIR/$(pcp_drive_unit "$name")" \
        "$(pcp_drive_wrapper "$name")" "$(pcp_drive_credfile "$name")"
  rmdir "$(pcp_drive_mntpoint "$name")" 2>/dev/null
}

pcp_drive_mount() {
  # pcp_drive_mount <name>: start the drive's unit (regenerating it first
  # when missing - self-heal after a backup restore). rc 0 when active.
  name="$1"
  if [ ! -f "$DRIVE_UNIT_DIR/$(pcp_drive_unit "$name")" ]; then
    line=$(pcp_drive_find "$name") || return 1
    pcp_drive_write_unit "$line" || return 1
  fi
  systemctl start "$(pcp_drive_unit "$name")" >/dev/null 2>&1
  st=$(systemctl is-active "$(pcp_drive_unit "$name")" 2>/dev/null)
  [ "$st" = "active" ]
}

pcp_drive_unmount() {
  # pcp_drive_unmount <name>: stop the unit (ExecStop umounts) plus a direct
  # umount fallback for a missing unit. Always rc 0.
  name="$1"
  systemctl stop "$(pcp_drive_unit "$name")" >/dev/null 2>&1
  umount "$(pcp_drive_mntpoint "$name")" >/dev/null 2>&1
  return 0
}

# The gate runs at source time: every CGI that sources this file is covered.
pcp_auth_gate

