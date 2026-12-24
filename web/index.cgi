#!/bin/sh
# Legacy entry point: redirect to the Main Page.
# NOTE: do NOT use a bare "Location:" header here. busybox httpd sends 200 OK
# (not 302) when the CGI also emits a Content-Type, and an empty 200 body is
# a white screen - the browser never follows it. Serve a real HTML page with
# a meta refresh and a manual link instead.
echo 'Content-Type: text/html; charset=utf-8'
echo ''
cat <<'HTMLEOF'
<!DOCTYPE html>
<html lang="en-US">
<head>
 <meta charset="UTF-8">
 <meta http-equiv="refresh" content="0;url=/cgi-bin/main.cgi">
 <title>A20 MICRO Squeezelite</title>
</head>
<body>
 <p><a href="/cgi-bin/main.cgi">Continue to the Main Page</a></p>
</body>
</html>
HTMLEOF
exit 0
