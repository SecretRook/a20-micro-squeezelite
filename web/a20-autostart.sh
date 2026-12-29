#!/bin/sh
# A20 boot-time auto-start (pCP AUTOSTARTFAV / AUTOSTARTLMS parity).
# Called by a20-autostart.service after squeezelite is up. pcp_autostart_run
# retries until LMS reports the player connected (see pcp_lib.sh); this wrapper
# always exits 0 so an unavailable LMS or missing favourite never fails boot.
PCP_LIB="${PCP_LIB:-/var/www/squeezelite/cgi-bin/pcp_lib.sh}"
. "$PCP_LIB"
pcp_load_config
pcp_autostart_run || true
exit 0
