#!/bin/sh
# login.cgi - web UI login / logout (optional password, image 7).
# Sets the a20auth session cookie when the username/password match
# /etc/a20-ui-auth. A20_AUTH_SKIP stops pcp_lib.sh's gate on this page only.
A20_AUTH_SKIP=1
. "$(dirname "$0")/pcp_lib.sh"
pcp_parse_form

# Only allow local CGI pages as the post-login target.
next="/cgi-bin/main.cgi"
case "$FRM_next" in
  /cgi-bin/*.cgi)
    nm=${FRM_next#/cgi-bin/}
    case "$nm" in
      */*|*..*|'') : ;;
      *[!A-Za-z0-9_.-]*) : ;;
      *) next="$FRM_next" ;;
    esac ;;
esac

if [ "$FRM_action" = "logout" ]; then
  echo 'Set-Cookie: a20auth=; Path=/; Max-Age=0; HttpOnly'
  pcp_redirect "/cgi-bin/main.cgi"
fi

if [ -n "$FRM_user" ] || [ -n "$FRM_pw" ]; then
  if pcp_auth_verify "$FRM_user" "$FRM_pw"; then
    echo "Set-Cookie: a20auth=$AUTH_TOKEN; Path=/; Max-Age=2592000; HttpOnly"
    pcp_redirect "$next"
  fi
  pcp_html_head "Login"
  pcp_banner
  pcp_table_top "Web UI Login"
  echo ' <tr class="even"><td colspan="3"><p style="color:#cc0000;">Wrong username or password.</p></td></tr>'
  echo ' <form method="post" action="/cgi-bin/login.cgi">'
  echo " <input type=\"hidden\" name=\"next\" value=\"$(pcp_html_escape "$next")\">"
  pcp_row_start even
  echo '   <p>Username</p>'
  pcp_row_mid
  echo '   <input class="large13" type="text" name="user" value="'"$(pcp_html_escape "$FRM_user")"'" autocomplete="username">'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_row_start odd
  echo '   <p>Password</p>'
  pcp_row_mid
  echo '   <input class="large13" type="password" name="pw" value="" autocomplete="current-password">'
  pcp_row_end
  echo '   <p></p>'
  pcp_row_close
  pcp_buttons_row '<button type="submit" name="action" value="login">Log in</button>'
  echo ' </form>'
  pcp_table_end
  echo '</body>'
  echo '</html>'
  exit 0
fi

# Plain visit: show the form (or go straight to Main when no password is set).
if ! pcp_auth_enabled; then
  pcp_redirect "/cgi-bin/main.cgi"
fi
pcp_auth_login_page "$next" ""
exit 0
