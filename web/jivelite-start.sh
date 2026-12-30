#!/bin/sh
# jivelite-start.sh - start Jivelite (Squeezebox Touch style on-screen UI) on
# the A20-OLinuXino-MICRO HDMI output through a minimal X11 session.
#
# Display: Xorg "modesetting" on /dev/dri/card0 (sun4i-drm). The Olimex Xorg
# package ships /usr/share/X11/xorg.conf.d/91-olinuxino-sun4i-drm.conf which
# sets AccelMethod "none" (the A20 has no GPU accel Xorg can use) - the
# monitor's preferred mode is used automatically (1080p TVs show 1920x1080).
# Input: USB keyboard/mouse through libinput (xserver-xorg-input-libinput).
#
# Jivelite's bundled SDL 1.2 is fbcon-only, so the dynamic loader is pointed
# at Debian's X11-enabled libSDL-1.2 (the bundled fbcon copy is kept beside it
# as *.fbcon, not loaded). The rest (SDL_gfx/image/ttf, lua, fonts, applets)
# comes from /opt/jivelite.
#
# Run by jivelite.service. Exits when Jivelite/X exits (systemd restarts).
# Log: /var/log/a20-jivelite.log. Not enabled at boot by default; toggle on
# the Tweaks page (Tweaks > Display (Jivelite on HDMI)).

LOG="${JIVELITE_LOG:-/var/log/a20-jivelite.log}"
HDMI_STATUS="${JIVELITE_HDMI_STATUS:-/sys/class/drm/card0-HDMI-A-1/status}"

export HOME=/root
export JIVE_DIR="${JIVE_DIR:-/root/.jivelite}"
export LD_LIBRARY_PATH=/opt/jivelite/lib
export SDL_VIDEODRIVER=x11
export JIVE_FRAMERATE="${JIVE_FRAMERATE:-22}"

log() {
  echo "$(date '+%Y-%m-%d %H:%M:%S') jivelite-start: $*" >> "$LOG" 2>/dev/null
}

mkdir -p "$JIVE_DIR" 2>/dev/null

# Trim the log across restarts so a missing display cannot fill the card.
if [ -f "$LOG" ]; then
  sz=$(wc -c < "$LOG" 2>/dev/null || echo 0)
  [ "${sz:-0}" -gt 262144 ] 2>/dev/null && mv -f "$LOG" "$LOG.1"
fi

log "starting (HDMI: $(cat "$HDMI_STATUS" 2>/dev/null || echo unknown))"

# With no TV/monitor on HDMI the DRM connector reports "disconnected". Wait
# here (service stays active) until a display is plugged in - the kernel
# updates the connector status on hotplug. Never exit, so the service does
# not crash-loop while the board runs headless.
if [ -r "$HDMI_STATUS" ] && [ "$(cat "$HDMI_STATUS" 2>/dev/null)" != "connected" ]; then
  log "HDMI output disconnected - waiting for a monitor/TV on HDMI"
  while [ "$(cat "$HDMI_STATUS" 2>/dev/null)" != "connected" ]; do
    sleep 2
  done
  log "HDMI output connected - starting X"
fi

# xinit runs Xorg on VT1 with an X auth cookie and tears X down as soon as
# the client (Jivelite) exits. Xorg picks the modesetting driver for
# sun4i-drm automatically (91-olinuxino-sun4i-drm.conf). Output of both goes
# to the log.
#
# Exit status: Jivelite/X exit non-zero when the session ends (e.g. a stop
# request), which would make systemd mark the unit "failed" and crash-loop
# against Restart=always. Always exit 0 so a clean shutdown is treated as a
# normal stop; a real crash still restarts after RestartSec because the
# process dies while the service is expected to be running.
xinit /opt/jivelite/bin/jivelite -- /usr/lib/xorg/Xorg :0 -nolisten tcp -keeptty vt1 >> "$LOG" 2>&1
rc=$?
log "jivelite/xinit exited with status $rc"
exit 0
