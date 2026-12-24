#!/bin/sh
# ipissue.sh - show the player's IP on the HDMI console (tty1/tty2) and in
# /etc/issue. Waits up to 30 s for a global IPv4 address (DHCP), then checks
# the LMS server (with a short retry - LMS may lag the player at boot).
# Runs as ipshow.service (oneshot, after network-online).

maxwait=30
ip=""
n=0
while [ $n -lt $maxwait ]; do
  ip=$(ip -4 addr show scope global 2>/dev/null | awk '/inet / { sub(/\/.*/, "", $2); print $2; exit }')
  [ -n "$ip" ] && break
  n=$((n + 1))
  sleep 1
done

name=$(hostname 2>/dev/null || cat /etc/hostname 2>/dev/null || echo "A20-Micro")

# Player name + LMS server from the player config (banner matches Lyrion)
pname="$name"
lmsip=""
[ -r /etc/default/squeezelite ] && . /etc/default/squeezelite
pname="${SL_NAME:-$name}"
lmsip="${SB_SERVER_IP:-10.1.1.30}"

if [ -z "$ip" ]; then
  line1="A20 MICRO Squeezelite player"
  line2="no IP address yet (DHCP timeout) - check the LAN cable"
  line3=""
else
  line1="A20 MICRO Squeezelite player: $pname"
  line2="Web UI:  http://$ip/"
  line3="LMS $lmsip: checking..."
fi

draw() {
  for tty in /dev/tty1 /dev/tty2; do
    if [ -w "$tty" ]; then
      printf '\033[H\033[2J' > "$tty" 2>/dev/null
      printf '%s\n%s\n%s\n\n' "$line1" "$line2" "$line3" > "$tty" 2>/dev/null
    fi
  done
}

# first draw shows the IP immediately; LMS state lands after the probe
draw

if [ -n "$ip" ]; then
  n=0
  while [ $n -lt 10 ]; do
    if wget -q --timeout=3 --tries=1 -O- "http://$lmsip:9000/" >/dev/null 2>&1; then
      lms_state="connected"
      break
    fi
    n=$((n + 1))
    sleep 2
  done
  [ -n "$lms_state" ] || lms_state="NOT reachable (player keeps retrying)"
  line3="LMS $lmsip: $lms_state"
  draw
fi

# /etc/issue (shown by getty at the login prompt) gets the final state
cat > /etc/issue <<ISSUE
$line1
$line2
$line3

ISSUE
cp /etc/issue /etc/issue.net 2>/dev/null
exit 0
