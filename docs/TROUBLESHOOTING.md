# Troubleshooting

## No sound card / no audio

**Symptom:** `aplay -l` says nothing, `squeezelite -l` lists only `null`, the
web UI shows "NONE - squeezelite -l returned no devices", squeezelite exits in
a crash loop.

**Cause (specific to the A20-MICRO):** the board has no detection EEPROM, so
U-Boot falls back to the **LIME** FIT configuration, whose device-tree has the
analog codec **disabled**. The kernel then has no sound hardware at all.

**Fix (baked into this image):** `/boot/uEnv.txt` must contain

```
boot_config=config-4614
```

Check over SSH: `cat /boot/uEnv.txt`. Also confirm the codec driver is loaded:
`grep sun4i /proc/asound/` or `lsmod | grep sun4i` — this image also
force-loads it via `/etc/modules`. After any change: reboot.

## Can't find the board on the network

- The HDMI console prints the IP ~30 s after power-on
  (`Web UI: http://<ip>/`).
- Check your router's DHCP lease list.
- The board requests DHCP on `eth0` — confirm the cable/link.
- No mDNS/Avahi: there is no `something.local` name by design.

## LMS unreachable / player missing in Lyrion

- The player only looks at the LMS IP baked into
  `/etc/default/squeezelite` (default `10.1.1.30`). Set your own server's IP:
  **Squeezelite Settings > LMS server IP > Save**.
- The Main page status bar and the HDMI banner both show whether the LMS web
  port answers.
- Restart the player: Main > **Restart player**, or
  `systemctl restart squeezelite`.

## Config changes don't survive a reboot

Root must be writable. Check: `grep ' / ' /proc/mounts` — it must say `rw`.
This image fixes the base image's fstab (which pointed at a UUID that no
longer exists after the rootfs is rebuilt, leaving `/` read-only). If you
rebuild the image yourself, keep the fstab patch.

## Windows says the card is "RAW / needs formatting"

Normal — Windows cannot read ext4. The card is fine. Do not format it.

## Reading logs

Over SSH (`root` / `a20micro`):

```
systemctl status squeezelite        # is the player running?
journalctl -u squeezelite -n 100    # player log
journalctl -u squeezelite-web -n 50 # web server log
```

The Diagnostics page shows all of these without SSH.

## Web UI shows something odd

- **White page after a button:** older images had a busybox httpd quirk
  (CGI `Location:` sent as HTTP 200, which browsers ignore). Fixed in image 4
  — if you see it, you are running an old card; reflash.
- **Diagnistics sections overlapping:** fixed in image 4 (the section links
  used nav-bar CSS classes). Reflash.
- **"Devices seen: NONE":** fixed in image 4 (the parser expected the old
  squeezelite 1.9 output format). Reflash — or check Diagnostics > audio
  devices to see what squeezelite actually reports.

## Expand rootfs

The button is **grow-only**: it extends partition 1 to the end of the card and
grows the ext4 filesystem online. It skips itself if the partition already
fills the card. There is no shrink. If it seems to do nothing, the filesystem
already fills the card.
