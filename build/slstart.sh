#!/bin/sh
# slstart.sh - build the squeezelite command line from /etc/default/squeezelite
# (used by squeezelite.service so the Tweaks page can compose SB_EXTRA_ARGS).

. /etc/default/squeezelite

exec /usr/bin/squeezelite -o "${SL_SOUNDCARD}" -n "${SL_NAME}" -s "${SB_SERVER_IP}" ${SB_EXTRA_ARGS}
