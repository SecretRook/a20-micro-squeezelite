#!/bin/sh
# Network Settings, rewritten around NetworkManager/nmcli (image 5).
# The board's wired interface is end0 (NOT eth0); NM ignores ifupdown
# interfaces.d entirely, so the old file-based code was dead.
#   wired : nmcli modify ipv4.* on the interface's active profile + re-up,
#           with the 3-minute rollback safety net (snapshot of the profile
#           props taken before the change; restored unless this page is
#           opened again at the new address before the timer fires).
#   wifi  : SSID/PSK -> nmcli wifi profile (key-mgmt wpa-psk, verified on
#           the board), iface found via /sys/class/net/*/phy80211 (the
#           dongle renames itself to wlX..., never assume wlan0). DHCP only.
. "$(dirname "$0")/pcp_lib.sh"

PENDING="${PENDING:-/run/netapply.pending}"
NMBACKUP="${NMBACKUP:-/run/netapply.nmbak}"
RESOLV_FILE="${RESOLV_FILE:-/etc/resolv.conf}"
WIFI_SYS="${WIFI_SYS:-/sys/class/net}"

pcp_net_dev() {
  # first non-lo, non-wifi interface (end0 on the board)
  for d in "$WIFI_SYS"/*; do
    [ -e "$d" ] || continue
    dev=${d##*/}
    [ "$dev" = "lo" ] && continue
    [ -e "$d/phy80211" ] && continue
    echo "$dev"
    return 0
  done
  echo ""
}

pcp_net_wifi() {
  # first wireless interface (wlX... for the RT5370 dongle)
  for d in "$WIFI_SYS"/*; do
    [ -e "$d/phy80211" ] || continue
    echo "${d##*/}"
    return 0
  done
  echo ""
}

pcp_net_active_profile() {
  # NAME of the active connection on device $1 ("" if none)
  [ -n "$1" ] || return 0
  lines=$(nmcli -t -f NAME,DEVICE,STATE connection show --active 2>/dev/null)
  oldifs="$IFS"; IFS='
'
  for line in $lines; do
    case "$line" in
      *":$1:"*)
        IFS="$oldifs"
        name=${line%:*}
        echo "${name%:*}"
        return 0 ;;
    esac
  done
  IFS="$oldifs"
}

pcp_net_prop() {
  # single property of a connection profile, "prop:value" -> "value"
  nmcli -t -f "$1" connection show "$2" 2>/dev/null | head -n 1 | sed 's/^[^:]*://'
}

pcp_net_snapshot() {
  # save the ipv4 props of profile $1 into file $2 (rollback source)
  : > "$2"
  for p in ipv4.method ipv4.addresses ipv4.gateway ipv4.dns; do
    printf '%s=%s\n' "$p" "$(pcp_net_prop "$p" "$1")" >> "$2"
  done
}

pcp_net_restore() {
  # put a snapshot back and re-up the profile
  [ -f "$2" ] || return 0
  m=""; a=""; g=""; d=""
  while IFS= read -r line; do
    key=${line%%=*}
    val=${line#*=}
    case "$key" in
      ipv4.method)    m=$val ;;
      ipv4.addresses) a=$val ;;
      ipv4.gateway)   g=$val ;;
      ipv4.dns)       d=$val ;;
    esac
  done < "$2"
  nmcli connection modify "$1" ipv4.method "${m:-auto}" ipv4.addresses "$a" \
      ipv4.gateway "$g" ipv4.dns "$d" >/dev/null 2>&1
  nmcli connection up "$1" >/dev/null 2>&1
}

pcp_net_apply() {
  # schedule: re-up, then rollback if the page is not re-visited in 3 minutes
  # NB: the caller snapshots the ORIGINAL config into $NMBACKUP BEFORE the
  # nmcli modify (a snapshot taken here would capture the NEW config and the
  # "rollback" would restore the broken settings - proven live 2026-12-28).
  rm -f "$PENDING"
  ( sleep 2; nmcli connection up "$PROFILE" >/dev/null 2>&1;
    sleep 3; touch "$PENDING";
    sleep 180;
    if [ -f "$PENDING" ]; then
      pcp_net_restore "$PROFILE" "$NMBACKUP"
      rm -f "$PENDING"
    fi ) >/dev/null 2>&1 </dev/null &
}

pcp_net_cancel_rollback() {
  # called on every successful page view: if an apply is pending and we can
  # see the page, the board is reachable -> confirm the new config
  if [ -f "$PENDING" ]; then
    rm -f "$PENDING"
  fi
}

pcp_parse_form

DEV=$(pcp_net_dev)
WIFI=$(pcp_net_wifi)
PROFILE=$(pcp_net_active_profile "$DEV")

if [ -n "$FRM_action" ]; then
  case "$FRM_action" in
    apply)
      if [ -z "$PROFILE" ]; then
        pcp_redirect "/cgi-bin/network.cgi?err=noprofile"
      fi
      NETMODE=$(pcp_clean_value "$FRM_netmode")
      ADDRESS=""; PREFIX=""; GATEWAY=""; DNSARGS=""
      if [ "$NETMODE" = "static" ]; then
        ADDRESS=$(pcp_clean_value "$FRM_address")
        NETMASK=$(pcp_clean_value "$FRM_netmask")
        GATEWAY=$(pcp_clean_value "$FRM_gateway")
        DNS=$(pcp_clean_value "$FRM_dns")
        PREFIX=$(printf '%s' "$NETMASK" | awk -F. '{ b=0; for (i=1;i<=4;i++){ n=$i+0; while (n){ b+=n%2; n=int(n/2) } } print b }')
        case "$PREFIX" in
          ''|*[!0-9]*) pcp_redirect "/cgi-bin/network.cgi?err=fields" ;;
        esac
        if [ -z "$ADDRESS" ] || [ "$PREFIX" -lt 8 ] || [ "$PREFIX" -gt 32 ]; then
          pcp_redirect "/cgi-bin/network.cgi?err=fields"
        fi
        DNSARGS=$(printf '%s' "$DNS" | tr ',' ' ')
      fi
      # snapshot the CURRENT (pre-change) config BEFORE the modify - the
      # rollback safety net must restore the OLD config, not the new one
      # (taking the snapshot after the modify made rollback a no-op: live
      # 2026-12-28 static-IP test).
      pcp_net_snapshot "$PROFILE" "$NMBACKUP"
      if [ "$NETMODE" = "static" ]; then
        nmcli connection modify "$PROFILE" ipv4.method manual \
            ipv4.addresses "$ADDRESS/$PREFIX" ipv4.gateway "$GATEWAY" \
            ipv4.dns "$DNSARGS" >/dev/null 2>&1
      else
        nmcli connection modify "$PROFILE" ipv4.method auto \
            ipv4.addresses "" ipv4.gateway "" ipv4.dns "" >/dev/null 2>&1
      fi
      pcp_net_apply
      pcp_redirect "/cgi-bin/network.cgi?applied=1"
      ;;
    wifi_scan)
      SCAN=1
      ;;
    wifi_pick)
      PREFILL_SSID=$(pcp_clean_value "$FRM_pick")
      ;;
    wifi_apply)
      SSID=$(pcp_clean_value "$FRM_ssid")
      PSK=$(pcp_clean_value "$FRM_psk")
      if [ -z "$WIFI" ] || [ -z "$SSID" ]; then
        pcp_redirect "/cgi-bin/network.cgi?err=fields"
      fi
      if [ ${#SSID} -gt 32 ]; then
        pcp_redirect "/cgi-bin/network.cgi?err=ssid"
      fi
      if [ ${#PSK} -lt 8 ] || [ ${#PSK} -gt 63 ]; then
        pcp_redirect "/cgi-bin/network.cgi?err=psk"
      fi
      WCON=$(printf '%s' "$SSID" | sed 's/[^A-Za-z0-9._ -]/_/g; s/^ *//; s/ *$//')
      [ -n "$WCON" ] || WCON=wlan
      nmcli connection delete "$WCON" >/dev/null 2>&1
      nmcli connection add type wifi ifname "$WIFI" con-name "$WCON" \
          ssid "$SSID" autoconnect yes -- \
          wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PSK" >/dev/null 2>&1 \
        || pcp_redirect "/cgi-bin/network.cgi?err=wifiadd"
      ( sleep 1; nmcli connection up "$WCON" >/dev/null 2>&1 ) >/dev/null 2>&1 </dev/null &
      pcp_redirect "/cgi-bin/network.cgi?wifiapplied=1"
      ;;
    wifi_off)
      WP=$(pcp_net_active_profile "$WIFI")
      [ -n "$WP" ] && nmcli connection down "$WP" >/dev/null 2>&1
      pcp_redirect "/cgi-bin/network.cgi?wifioff=1"
      ;;
    restore)
      [ -n "$PROFILE" ] && pcp_net_restore "$PROFILE" "$NMBACKUP"
      rm -f "$PENDING"
      pcp_redirect "/cgi-bin/network.cgi?restored=1"
      ;;
    host_save)
      # System hostname (pCP Tweaks > Host name): hostnamectl set-hostname.
      # Independent of the player name (that one uses the board MAC).
      if pcp_set_hostname "$(pcp_clean_value "$FRM_host")"; then
        pcp_redirect "/cgi-bin/network.cgi?host=1"
      fi
      pcp_redirect "/cgi-bin/network.cgi?err=host"
      ;;
  esac
fi

pcp_load_config
status=$(pcp_get_status)
mode=$(pcp_net_prop ipv4.method "$PROFILE")
curip=$(pcp_get_ip)
curmac=$(pcp_get_mac)
curgw=$(pcp_get_gateway)
curmask=$(ip -4 addr show "$DEV" 2>/dev/null | awk '/inet / { print $2 }')
dnslist=$(grep '^nameserver' "$RESOLV_FILE" 2>/dev/null | awk '{ print $2 }' | tr '\n' ' ')
WP=$(pcp_net_active_profile "$WIFI")
wssid=""
[ -n "$WP" ] && wssid=$(pcp_net_prop 802-11-wireless.ssid "$WP")
pcp_net_cancel_rollback

msg=""
[ "$FRM_applied" = "1" ] && msg="<p style=\"color:#cc6600;\">Applying... The board re-ups its connection. Wait ~10 seconds, then go to <b>http://<i>new-address</i>/</b>. If the new settings do not work the board automatically reverts to the previous config after 3 minutes.</p>"
[ "$FRM_restored" = "1" ] && msg="<p style=\"color:#008800;\">Previous config restored and the connection re-upped.</p>"
[ "$FRM_wifiapplied" = "1" ] && msg="<p style=\"color:#cc6600;\">Connecting to the WiFi network... association can take up to ~15 seconds; check the status below.</p>"
[ "$FRM_wifioff" = "1" ] && msg="<p style=\"color:#008800;\">WiFi disconnected.</p>"
[ "$FRM_host" = "1" ] && msg="<p style=\"color:#008800;\">Hostname set to $(pcp_html_escape "$(pcp_get_hostname)").</p>"
case "$FRM_err" in
  noprofile) msg="<p style=\"color:#cc0000;\">No active NetworkManager profile for the wired interface - nothing to modify.</p>" ;;
  fields)    msg="<p style=\"color:#cc0000;\">Missing or invalid fields: static mode needs a valid IP address and netmask.</p>" ;;
  ssid)      msg="<p style=\"color:#cc0000;\">SSID must be 1-32 characters.</p>" ;;
  psk)       msg="<p style=\"color:#cc0000;\">WiFi password must be 8-63 characters (WPA requirement).</p>" ;;
  wifiadd)   msg="<p style=\"color:#cc0000;\">nmcli refused to create the WiFi profile - check the SSID/password.</p>" ;;
  host)      msg="<p style=\"color:#cc0000;\">Invalid hostname: 1-63 characters, letters, digits and dashes only (no leading or trailing dash).</p>" ;;
esac

[ "$mode" = "manual" ] && modetxt="Static IP" || modetxt="DHCP"
[ -z "$mode" ] && modetxt="no profile"

pcp_page_start "Network Settings" network

pcp_table_top "Current Network"
pcp_row_start even
echo '   <p>Interface</p>'
pcp_row_mid
echo "   <p>$DEV</p>"
pcp_row_end
echo "   <p>profile $PROFILE (NetworkManager)</p>"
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
echo '   <p>MAC</p>'
pcp_row_mid
echo "   <p>$curmac</p>"
pcp_row_end
echo '   <p></p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Config mode</p>'
pcp_row_mid
echo "   <p>$modetxt</p>"
pcp_row_end
echo '   <p>nmcli ipv4.method</p>'
pcp_row_close
pcp_table_end

# System hostname (pCP Tweaks > Host name): hostnamectl set-hostname. This is
# the Linux host name only - the LMS player name is a separate setting.
echo '<form method="post" action="/cgi-bin/network.cgi">'
pcp_table_top "System Hostname"
pcp_row_start even
echo '   <p>Hostname</p>'
pcp_row_mid
echo "   <p><b>$(pcp_get_hostname)</b></p>"
pcp_row_end
echo '   <p>Linux host name (hostnamectl) - e.g. reach the board as http://name/ if your LAN has local DNS</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Set hostname</p>'
pcp_row_mid
echo "   <p><input class=\"large13\" type=\"text\" name=\"host\" value=\"$(pcp_get_hostname)\" size=\"24\" maxlength=\"63\"> <button type=\"submit\" name=\"action\" value=\"host_save\">Save hostname</button></p>"
pcp_row_end
echo '   <p>letters/digits/dash, max 63 chars; the player name shown in LMS is not changed</p>'
pcp_row_close
pcp_table_end
echo '</form>'

echo '<br>'
pcp_table_top "WiFi Adapter"
pcp_row_start even
echo '   <p>Adapter</p>'
pcp_row_mid
if [ -n "$WIFI" ]; then
  echo "   <p>$WIFI</p>"
else
  echo '   <p>none detected</p>'
fi
pcp_row_end
echo '   <p>USB dongle, 2.4 GHz</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Status</p>'
pcp_row_mid
if [ -n "$WP" ]; then
  echo "   <p><b>connected</b> to $wssid (profile $WP)</p>"
else
  echo '   <p>not connected</p>'
fi
pcp_row_end
echo '   <p>DHCP only</p>'
pcp_row_close
pcp_table_end

echo "$msg"

# WiFi scan-picker: "Scan for networks" lists nearby SSIDs (strongest first);
# "Use" re-renders the page with the SSID field prefilled.
scan_html=""
if [ "$SCAN" = "1" ]; then
  sf="${TMPDIR:-/tmp}/a20scan.$$"
  pcp_wifi_scan > "$sf"
  scan_html='<table class="bggrey"><tr><td><div class="row"><fieldset><legend>WiFi Networks Found</legend><table class="bggrey percent100">'
  if [ -s "$sf" ]; then
    while IFS="$(printf '\t')" read -r ssid sig sec; do
      [ -n "$ssid" ] || continue
      es=$(pcp_html_escape "$ssid")
      scan_html="$scan_html<tr class=\"even\"><td class=\"column150\"><p>$es</p></td><td class=\"column210\"><p>${sig}% - $(pcp_html_escape "$sec")</p></td><td><form method=\"post\" action=\"/cgi-bin/network.cgi\" style=\"display:inline;\"><input type=\"hidden\" name=\"action\" value=\"wifi_pick\"><button type=\"submit\" name=\"pick\" value=\"$es\">Use</button></form> <span style=\"font-size:11px;\">fills the SSID field below</span></td></tr>"
    done < "$sf"
  else
    scan_html="$scan_html<tr class=\"even\"><td colspan=\"3\"><p style=\"color:#cc0000;\">No networks found - no WiFi adapter, or the scan timed out. You can still type the SSID below.</p></td></tr>"
  fi
  rm -f "$sf"
  scan_html="$scan_html</table></fieldset></div></td></tr></table>"
fi
echo "$scan_html"

echo '<form method="post" action="/cgi-bin/network.cgi">'
pcp_table_top "WiFi Settings"
pcp_row_start even
echo '   <p>Network name (SSID)</p>'
pcp_row_mid
echo "   <input class=\"large13\" type=\"text\" name=\"ssid\" value=\"$(pcp_html_escape "$PREFILL_SSID")\">"
pcp_row_end
echo '   <p>1-32 characters - or click "Scan for networks" and pick one</p>'
pcp_row_close
pcp_row_start odd
echo '   <p>Password</p>'
pcp_row_mid
echo '   <input class="large13" type="password" name="psk" value="">'
pcp_row_end
echo '   <p>8-63 characters (WPA2)</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="wifi_apply">Connect</button> <button type="submit" name="action" value="wifi_scan">Scan for networks</button> <button type="submit" name="action" value="wifi_off">Disconnect</button>'
pcp_table_end
echo '</form>'

echo '<form method="post" action="/cgi-bin/network.cgi">'
pcp_table_top "Network Settings"
pcp_row_start even
echo '   <p>Mode</p>'
pcp_row_mid
sel_dhcp=""; sel_static=""
[ "$mode" = "auto" ] && sel_dhcp=" selected"
[ "$mode" = "manual" ] && sel_static=" selected"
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
if [ -f "$NMBACKUP" ]; then
  bakmode=$(sed -n 's/^ipv4.method=//p' "$NMBACKUP" | head -n 1)
  bakaddr=$(sed -n 's/^ipv4.addresses=//p' "$NMBACKUP" | head -n 1)
  echo "   <p>snapshot: $bakmode $bakaddr</p>"
else
  echo '   <p>none yet</p>'
fi
pcp_row_end
echo '   <p>Restores the profile saved before the last Apply</p>'
pcp_row_close
pcp_buttons_row '<button type="submit" name="action" value="restore">Restore previous config</button>'
pcp_table_end
echo '</form>'

pcp_page_end "$PLAYER_NAME" "$status"
exit 0
