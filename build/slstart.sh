#!/bin/sh
# slstart.sh - build the squeezelite command line from /etc/default/squeezelite
# (used by squeezelite.service so the Tweaks page can compose SB_EXTRA_ARGS).

. /etc/default/squeezelite

# Default player name: Olimex-pCP-<last 4 hex of the wired MAC> - keeps
# several boards distinct on one LMS with zero configuration (matches
# pcp_default_player_name in pcp_lib.sh).
if [ -z "$SL_NAME" ]; then
  mac=$(cat /sys/class/net/end0/address 2>/dev/null)
  [ -n "$mac" ] || mac=$(cat /sys/class/net/wlx*/address 2>/dev/null | head -n 1)
  [ -n "$mac" ] || mac="00:00:00:00:00:00"
  sfx=$(printf '%s' "$mac" | tr -d ':\n' | cut -c 9-12 | tr 'a-f' 'A-F')
  SL_NAME="Olimex-pCP-$sfx"
fi

exec /usr/bin/squeezelite -o "${SL_SOUNDCARD}" -n "${SL_NAME}" -s "${SB_SERVER_IP}" ${SB_EXTRA_ARGS}
