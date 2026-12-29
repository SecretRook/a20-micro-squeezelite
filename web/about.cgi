#!/bin/sh
# About: version info and credits, pCP-style.
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

pcp_load_config
status=$(pcp_get_status)
image_ver="(unknown)"
[ -r "$VERSION_FILE" ] && image_ver=$(cat "$VERSION_FILE")
bb_ver=$(/usr/bin/busybox 2>&1 | head -n 1 | sed 's/v\([0-9.]*\).*/v\1/')

pcp_page_start "About" about

pcp_table_top "System Information"
pcp_row_start even
echo '   <p>Player name</p>'
pcp_row_mid
echo "   <p>$PLAYER_NAME</p>"
pcp_row_end
echo '   <p>Player name sent to LMS (-n)</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Hostname</p>'
pcp_row_mid
echo "   <p>$(pcp_get_hostname)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>Image</p>'
pcp_row_mid
echo "   <p>$image_ver</p>"
pcp_row_end
echo '   <p>Base: Olimex A20-OLinuXino Debian Bookworm minimal</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Kernel</p>'
pcp_row_mid
echo "   <p>$(pcp_get_kernel)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start even
echo '   <p>Squeezelite</p>'
pcp_row_mid
echo "   <p>$(pcp_get_squeezelite_version)</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>BusyBox</p>'
pcp_row_mid
echo "   <p>$bb_ver</p>"
pcp_row_end
echo '   <p>web server: busybox httpd on port 80</p>'
pcp_row_close
pcp_row_start even
echo '   <p>LMS server</p>'
pcp_row_mid
echo "   <p>$SERVER_IP</p>"
pcp_row_end
echo "   <p>web UI: <a href=\"http://$SERVER_IP:$LMS_WEB_PORT/\" target=\"_blank\">http://$SERVER_IP:$LMS_WEB_PORT/</a></p>"
pcp_row_close
pcp_table_end

pcp_table_top "Credits"
pcp_row_start even
echo '   <p>Squeezelite</p>'
pcp_row_mid
echo '   <p>Adrian Smith (triode) and Ralph Irving</p>'
pcp_row_end
echo '   <p>GPLv3 - github.com/ralph-irving/squeezelite</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Option docs</p>'
pcp_row_mid
echo '   <p><a href="https://ralph-irving.github.io/squeezelite.html" target="_blank">squeezelite man page</a> &nbsp;-&nbsp; <a href="https://wiki.lyrion.org/index.php/Squeezelite" target="_blank">Lyrion wiki</a> &nbsp;-&nbsp; <a href="https://docs.picoreplayer.org/components/squeezelite" target="_blank">pCP docs</a></p>'
pcp_row_end
echo '   <p>all squeezelite command-line options</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>UI inspiration</p>'
pcp_row_mid
echo '   <p>piCorePlayer by paul-, greg, Ralphy and the pCP community</p>'
pcp_row_end
echo '   <p>Includes the piCorePlayer stylesheet (GPL). Layout inspired by piCorePlayer - no affiliation, no pCP images or branding.</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Board</p>'
pcp_row_mid
echo '   <p>Olimex A20-OLinuXino-MICRO (Allwinner A20, analog sun4i-codec)</p>'
pcp_row_end
echo '   <p>linux-sunxi community kernel work</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Note</p>'
pcp_row_mid
echo '   <p>By default this web UI has no authentication - keep it on a trusted LAN, or set a password on the UI password page (Main Page &gt; Config pages).</p>'
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_table_end

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
