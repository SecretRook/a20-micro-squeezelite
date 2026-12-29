#!/bin/sh
# theme.cgi - toggle the web UI theme (Light <-> Dark), then go back to the
# page the user came from. No-JS equivalent of pCP's switchtheme() +
# writetopcpconfig.cgi pair: the footer "Light/Dark Theme" tab (tab14b) links
# here on every page. Theme is a UI-only setting (THEME in /etc/default/
# squeezelite); pcp_html_head adds /css/Dark.css after the base stylesheet
# when it is Dark.
. "$(dirname "$0")/pcp_lib.sh"
pcp_load_config

if [ "$THEME" = "Dark" ]; then
  THEME=Light
else
  THEME=Dark
fi
pcp_write_config

# Back to the referring page. Only same-site http(s) URLs are accepted
# (busybox httpd exposes the Referer header as HTTP_REFERER); anything else
# falls back to the Main page. The accepted value is also restricted to plain
# URL characters - it is interpolated into the meta-refresh page, so quotes
# or angle brackets in a crafted Referer must never reach the HTML.
ref="${HTTP_REFERER:-}"
case "$ref" in
  http://*/cgi-bin/*|https://*/cgi-bin/*)
    case "$ref" in
      *[!A-Za-z0-9:/?._~-]*) ref="/cgi-bin/main.cgi" ;;
    esac
    ;;
  *) ref="/cgi-bin/main.cgi" ;;
esac
pcp_redirect "$ref"
