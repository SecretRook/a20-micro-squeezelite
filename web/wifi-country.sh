#!/bin/sh
# A20 boot-time WiFi country code (Phase D item 15). Applies WIFI_COUNTRY
# from /etc/default/squeezelite with wpa_cli once the dongle's
# wpa_supplicant is up (pcp_wifi_country_boot waits/retries; the unit caps
# this at 15 x 2 s). World (00, the image default) is a no-op. This wrapper
# always exits 0 so a missing dongle can never fail the boot.
PCP_LIB="${PCP_LIB:-/var/www/squeezelite/cgi-bin/pcp_lib.sh}"
. "$PCP_LIB"
pcp_load_config
pcp_wifi_country_boot || true
exit 0
