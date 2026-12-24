#!/bin/sh
# Network Settings: DHCP or static IP for eth0, with a 3-minute DHCP rollback
# safety net: after applying, the board reverts to the previous config unless
# this page is opened again (at the new address) before the timer fires.
. "$(dirname "$0")/pcp_lib.sh"

IFACE=eth0
IFFILE="${IFFILE:-/etc/network/interfaces.d/$IFACE}"
IFBACKUP="${IFBACKUP:-/etc/network/interfaces.d/$IFACE.last}"
PENDING="${PENDING:-/run/netapply.pending}"
OLDIPFILE="${OLDIPFILE:-/run/netapply.oldip}"
RESOLV_FILE="${RESOLV_FILE:-/etc/resolv.conf}"

pcp_net_mode() {
  if grep -q "inet static" "$IFFILE" 2>/dev/null; then
    echo "static"
  else
    echo "dhcp"
  fi
}

pcp_net_apply() {
  # schedule: wait, then restart networking; rollback if page not re-visited
  cur=$(pcp_get_ip)
  printf '%s' "$cur" > "$OLDIPFILE"
  rm -f "$PENDING"
  cp -a "$IFFILE" "$IFBACKUP" 2>/dev/null
  ( sleep 2; ifdown "$IFACE" >/dev/null 2>&1; sleep 1; ifup "$IFACE" >/dev/null 2>&1;
    sleep 3; touch "$PENDING";
    sleep 180;
    if [ -f "$PENDING" ]; then
      cp -a "$IFBACKUP" "$IFFILE" 2>/dev/null
      ifdown "$IFACE" >/dev/null 2>&1; sleep 1; ifup "$IFACE" >/dev/null 2>&1
      rm -f "$PENDING" "$OLDIPFILE"
    fi ) &
}

pcp_net_cancel_rollback() {
  # called on every successful page view: if an apply is pending and we can
  # see the page, the board is reachable -> confirm the new config
  if [ -f "$PENDING" ]; then
    rm -f "$PENDING" "$OLDIPFILE"
  fi
}

pcp_parse_form

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    apply)
      [ -n "$FRM_address" ] && ADDRESS=$(pcp_clean_value "$FRM_address")
      [ -n "$FRM_netmask" ] && NETMASK=$(pcp_clean_value "$FRM_netmask")
      [ -n "$FRM_gateway" ] && GATEWAY=$(pcp_clean_value "$FRM_gateway")
      [ -n "$FRM_dns" ] && DNS=$(pcp_clean_value "$FRM_dns")
      NETMODE=$(pcp_clean_value "$FRM_netmode")
      if [ "$NETMODE" = "static" ]; then
        cat > "$IFFILE" <<NETEOF
auto $IFACE
iface $IFACE inet static
    address $ADDRESS
    netmask $NETMASK
    gateway $GATEWAY
NETEOF
        if [ -n "$DNS" ]; then
          : > "$RESOLV_FILE"
          OLDIFS="$IFS"; IFS=','
          for d in $DNS; do
            echo "nameserver $d" >> "$RESOLV_FILE"
          done
          IFS="$OLDIFS"
        fi
      else
        cat > "$IFFILE" <<NETEOF
allow-hotplug $IFACE
iface $IFACE inet dhcp
NETEOF
      fi
      pcp_net_apply
      pcp_redirect "/cgi-bin/network.cgi?applied=1"
      ;;
    restore)
      if [ -f "$IFBACKUP" ]; then
        cp -a "$IFBACKUP" "$IFFILE"
        rm -f "$PENDING"
        ( sleep 2; ifdown "$IFACE" >/dev/null 2>&1; sleep 1; ifup "$IFACE" >/dev/null 2>&1 ) &
      fi
      pcp_redirect "/cgi-bin/network.cgi?restored=1"
      ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)
mode=$(pcp_net_mode)
curip=$(pcp_get_ip)
curmac=$(pcp_get_mac)
curgw=$(pcp_get_gateway)
curmask=$(ip -4 addr show "$IFACE" 2>/dev/null | awk '/inet / { print $4 }')
dnslist=$(grep '^nameserver' "$RESOLV_FILE" 2>/dev/null | awk '{ print $2 }' | tr '\n' ' ')
pcp_net_cancel_rollback

msg=""
[ "$FRM_applied" = "1" ] && msg="<p style=\"color:#cc6600;\">Applying... The board restarts its network. Wait ~10 seconds, then go to <b>http://<i>new-address</i>/</b>. If the new settings do not work the board automatically reverts to the previous config after 3 minutes.</p>"
[ "$FRM_restored" = "1" ] && msg="<p style=\"color:#008800;\">Previous config restored and network restarted.</p>"
[ "$mode" = "static" ] && modetxt="Static IP" || modetxt="DHCP"

pcp_page_start "Network Settings" network

pcp_table_top "Current Network"
pcp_row_start even
echo '   <p>Interface</p>'
pcp_row_mid
echo "   <p>$IFACE</p>"
pcp_row_end
echo "   <p>MAC $curmac</p>"
pcp_row_close
pcp_row_start odd
echo '   <p>IP address</p>'
pcp_row_mid
echo "   <p><b>$curip</b></p>"
pcp_row_end
echo "   <p>CIDR $curmask</p>"
pcp_row_close
pcp_row_start even
echo '   <p>Gateway</p>'
pcp_row_mid
echo "   <p>$curgw</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>DNS servers</p>'
pcp_row_mid
echo "   <p>$dnslist</p>"
pcp_row_end
echo '   <p>/etc/resolv.conf</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Config mode</p>'
pcp_row_mid
echo "   <p>$modetxt</p>"
pcp_row_end
echo "   <p>from $IFFILE</p>"
pcp_row_close
pcp_table_end

echo "$msg"

echo '<form method="post" action="/cgi-bin/network.cgi">'
pcp_table_top "Network Settings"
pcp_row_start even
echo '   <p>Mode</p>'
pcp_row_mid
sel_dhcp=""; sel_static=""
[ "$mode" = "dhcp" ] && sel_dhcp=" selected"
[ "$mode" = "static" ] && sel_static=" selected"
echo "   <select class=\"large13\" name=\"netmode\"><option value=\"dhcp\"$sel_dhcp>DHCP (automatic)</option><option value=\"static\"$sel_static>Static IP</option></select>"
pcp_row_end
echo '   <p>DHCP needs a server on the LAN</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>IP address</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"address\" value=\"$curip\">"
pcp_row_end
echo '   <p>Static mode only (e.g. 10.1.1.50)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>Netmask</p>'
pcp_row_mid
echo '   <input class="large13" type="text" name="netmask" value="255.255.255.0">'
pcp_row_end
echo '   <p>Static mode only</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Gateway</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"gateway\" value=\"$curgw\">"
pcp_row_end
echo '   <p>Static mode only (e.g. 10.1.1.1)</p>'
pcp_row_close
pcp_row_start even
echo '   <p>DNS servers</p>'
pcp_row_mid
echo "   <input class=\"large15\" type=\"text\" name=\"dns\" value=\"$dnslist\" placeholder=\"comma separated\">"
pcp_row_end
echo '   <p>Static mode only (e.g. 10.1.1.1,1.1.1.1)</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="apply">Apply</button>'
pcp_table_end
echo '</form>'

echo '<form method="post" action="/cgi-bin/network.cgi">'
pcp_table_top "Recovery"
pcp_row_start even
echo '   <p>Previous config</p>'
pcp_row_mid
if [ -f "$IFBACKUP" ]; then
  echo '   <p>backup exists</p>'
else
  echo '   <p>none yet</p>'
fi
pcp_row_end
echo '   <p>Restores the config saved before the last Apply</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="restore">Restore previous config</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
