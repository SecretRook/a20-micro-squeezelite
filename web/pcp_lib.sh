#!/bin/sh
# pcp_lib.sh - shared pCP-style CGI helpers for the A20 MICRO Squeezelite player.
# Sourced (never executed) by the pages in /var/www/squeezelite/cgi-bin.
# Uses only busybox/Debian tools present on the image. No curl on the image -> wget.

PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
[ -n "$PCP_STUB_DIR" ] && PATH="$PCP_STUB_DIR:$PATH"
export PATH

CONFIG="${CONFIG:-/etc/default/squeezelite}"
TIMEZONE_FILE=/etc/timezone
VERSION_FILE="${VERSION_FILE:-/etc/a20-image-version}"
UPDATE_LOG="${UPDATE_LOG:-/var/log/slupdate.log}"
SQ_BIN="${SQ_BIN:-/usr/bin/squeezelite}"
WGET="${WGET:-/usr/bin/wget}"
AMIXER="${AMIXER:-amixer}"

# ----------------------------------------------------------------- form input

pcp_urldecode() {
  # URL-decode an argument: '+' -> space, %XX -> byte. busybox-safe.
  s="$1"
  printf '%b' "$(printf '%s' "$s" | sed 's/+/ /g; s/%\([0-9A-Fa-f][0-9A-Fa-f]\)/\\x\1/g')"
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
    dkey=$(pcp_urldecode "$key")
    dval=$(pcp_urldecode "$val")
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
  if [ "$REQUEST_METHOD" = "POST" ] && [ -n "$CONTENT_LENGTH" ]; then
    body=$(head -c "$CONTENT_LENGTH" 2>/dev/null)
    pcp_parse_query "$body"
  fi
  pcp_parse_query "$QUERY_STRING"
}

# ------------------------------------------------------------------ page frame

pcp_html_head() {
  title="$1"
  echo 'Content-Type: text/html; charset=utf-8'
  echo ''
  cat <<HEAD
<!DOCTYPE html>
<html lang="en-US">
<head>
 <meta charset="UTF-8">
 <title>A20 MICRO - $title</title>
 <link rel="stylesheet" type="text/css" href="/css/piCorePlayer.css">
 <link rel="stylesheet" type="text/css" href="/css/pCP_widths.css">
</head>
<body>
HEAD
}

pcp_banner() {
  # Header image (Olimex A20 MICRO banner) inside the pCP-style banner table.
  cat <<'BANNER'
<table class="banner">
 <tr>
  <td style="padding:0; text-align:center; vertical-align:middle;">
   <img src="/images/olimex-header.jpg" alt="A20 MICRO Squeezelite" style="width:956px; max-width:100%; height:auto; display:block; margin:0 auto;">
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
  for item in main squeezelite tweaks network diagnostics about; do
    if [ "$item" = "$active" ]; then
      cls="nav6a"
    else
      cls="nav6"
    fi
    case "$item" in
      main)        echo "<a class=\"$cls\" href=\"/cgi-bin/main.cgi\">Main Page</a>" ;;
      squeezelite) echo "<a class=\"$cls\" href=\"/cgi-bin/squeezelite.cgi\">Squeezelite Settings</a>" ;;
      tweaks)      echo "<a class=\"$cls\" href=\"/cgi-bin/tweaks.cgi\">Tweaks</a>" ;;
      network)     echo "<a class=\"$cls\" href=\"/cgi-bin/network.cgi\">Network Settings</a>" ;;
      diagnostics) echo "<a class=\"$cls\" href=\"/cgi-bin/diagnostics.cgi\">Diagnostics</a>" ;;
      about)       echo "<a class=\"$cls\" href=\"/cgi-bin/about.cgi\">About</a>" ;;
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
  name="$1"
  status="$2"
  lms="$3"
  lmsip="$4"
  seg=""
  if [ -n "$lms" ]; then
    if [ "$lms" = "reachable" ]; then
      seg=" &nbsp;|&nbsp; LMS ${lmsip:-}: <b style=\"color:#00cc00;\">connected</b>"
    else
      seg=" &nbsp;|&nbsp; LMS ${lmsip:-}: <b style=\"color:#ff5050;\">unreachable</b>"
    fi
  fi
  cat <<FOOTER
<table class="bgblack">
 <tr>
  <td><p class="footer">$name &nbsp;|&nbsp; status: $status$seg &nbsp;|&nbsp; A20 MICRO Squeezelite</p></td>
 </tr>
</table>
</body>
</html>
FOOTER
}

pcp_page_start() {
  # pcp_page_start <title> <nav-active>
  pcp_html_head "$1"
  pcp_banner
  pcp_navigation "$2"
}

pcp_page_end() {
  # pcp_page_end <player-name> <status-text> [lms-status] [lms-ip]
  pcp_footer "$1" "$2" "$3" "$4"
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

pcp_load_config() {
  . "$CONFIG"
  PLAYER_NAME=$(pcp_clean_value "${SL_NAME:-A20-Micro}")
  SERVER_IP=$(pcp_clean_value "${SB_SERVER_IP:-10.1.1.30}")
  OUTPUT_DEVICE=$(pcp_clean_value "${SL_SOUNDCARD:-default}")
  EXTRA_ARGS=$(pcp_clean_value "${SB_EXTRA_ARGS:-}")
  ALSA_BUFFER=$(pcp_clean_value "${ALSA_BUFFER:-80}")
  ALSA_PERIOD=$(pcp_clean_value "${ALSA_PERIOD:-4}")
  SL_MAXRATE=$(pcp_clean_value "${SL_MAXRATE:-}")
  SL_CODECS=$(pcp_clean_value "${SL_CODECS:-}")
  SL_LOGLEVEL=$(pcp_clean_value "${SL_LOGLEVEL:-}")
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
  EXTRA_ARGS="$args"
}

pcp_write_config() {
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
  # LMS reachable on the web port? (uses wget; no /dev/tcp, no nc)
  resp=$("$WGET" -q --timeout=3 --tries=1 -O- "http://${SERVER_IP}:9000/" 2>/dev/null | head -c 200)
  [ -n "$resp" ] && echo "reachable" || echo "unreachable"
}

# ------------------------------------------------------------------ LMS JSON-RPC

pcp_json_escape() {
  printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

pcp_lms_query() {
  # pcp_lms_query <command> [params-fragment]
  # The fragment is raw JSON for the params array, e.g. '"volume","?"'.
  cmd="$1"
  frag="$2"
  body="{\"id\":1,\"method\":\"slim.request\",\"params\":[\"$(pcp_json_escape "$PLAYER_NAME")\",[\"$cmd\"${frag:+,$frag}]]}"
  "$WGET" -q --timeout=3 --tries=1 -O- --post-data="$body" "http://${SERVER_IP}:9000/jsonrpc.js" 2>/dev/null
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
