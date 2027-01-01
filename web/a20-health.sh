#!/bin/sh
# Health collector (image 14): appends one sample line
#   epoch|temp_mC|load1|lms_ms|wifi_pct
# to the health log per run. a20-health.timer fires it 5 min after boot and
# then every 10 min; the log is rotated to the last 1100 samples (~7 days),
# which the Diagnostics page turns into sparklines (pcp_health_spark).
# Every source fails soft: a field stays empty when its tool or data is
# unavailable (no wifi adapter, LMS down) and the sparkline skips the gap.
# Test overrides: A20_HEALTH_LOG, A20_HEALTH_TEMP, PCP_STUB_DIR (+ the usual
# CONFIG override). Env beats the config file for SB_SERVER_IP/LMS_WEB_PORT,
# like everywhere else.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ -n "$PCP_STUB_DIR" ] && PATH="$PCP_STUB_DIR:$PATH"

log="${A20_HEALTH_LOG:-/var/lib/a20-health/samples.log}"

# CPU temperature in milli-Celsius (raw thermal_zone0 reading)
temp="${A20_HEALTH_TEMP:-}"
if [ -z "$temp" ] && [ -r /sys/class/thermal/thermal_zone0/temp ]; then
  temp=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null)
fi
case "$temp" in ''|*[!0-9]*) temp="" ;; esac

# 1-minute load average
load=$(cut -d ' ' -f1 /proc/loadavg 2>/dev/null)
case "$load" in ''|*[!0-9.]*) load="" ;; esac

# LMS round-trip in ms: timed wget of the configured server's jsonrpc
# "version ?" (same call shape as pcp_lms_query). Empty on any failure.
srv="${SB_SERVER_IP:-}"
port="${LMS_WEB_PORT:-}"
_cf="${CONFIG:-/etc/default/squeezelite}"
if [ -r "$_cf" ]; then
  [ -n "$srv" ] || srv=$(sed -n 's/^SB_SERVER_IP="\(.*\)"$/\1/p' "$_cf" 2>/dev/null | head -n 1)
  [ -n "$port" ] || port=$(sed -n 's/^LMS_WEB_PORT="\(.*\)"$/\1/p' "$_cf" 2>/dev/null | head -n 1)
fi
case "$port" in ''|*[!0-9]*) port=9000 ;; esac
lms_ms=""
if [ -n "$srv" ]; then
  t0=$(date +%s%3N 2>/dev/null)
  case "$t0" in *[!0-9]*|'') t0="" ;; esac
  ans=$(wget -q --timeout=3 --tries=1 -O- \
    --post-data='{"id":1,"method":"slim.request","params":["-",["version","?"]]}' \
    "http://$srv:$port/jsonrpc.js" 2>/dev/null)
  if [ -n "$ans" ] && [ -n "$t0" ]; then
    t1=$(date +%s%3N 2>/dev/null)
    case "$t1" in *[!0-9]*|'') t1="" ;; esac
    [ -n "$t1" ] && lms_ms=$((t1 - t0))
  fi
fi

# WiFi signal of the connected AP in percent (empty on wired / no adapter).
# nmcli -t prints the in-use AP as "*:62"; -f IN-USE,SIGNAL.
wifi=$(nmcli -t -f IN-USE,SIGNAL dev wifi list 2>/dev/null \
  | grep -m1 '^\*:' | cut -d: -f2 | tr -d ' \r')
case "$wifi" in ''|*[!0-9]*) wifi="" ;; esac

mkdir -p "$(dirname "$log")" 2>/dev/null
printf '%s|%s|%s|%s|%s\n' "$(date +%s)" "$temp" "$load" "$lms_ms" "$wifi" \
  >> "$log" 2>/dev/null

# Rotate to the last 1100 samples (~7 days at 10 min intervals)
if [ -f "$log" ] && [ "$(wc -l < "$log" 2>/dev/null | tr -d ' ')" -gt 1100 ]; then
  tail -n 1100 "$log" > "$log.tmp" 2>/dev/null && mv -f "$log.tmp" "$log"
fi
exit 0
