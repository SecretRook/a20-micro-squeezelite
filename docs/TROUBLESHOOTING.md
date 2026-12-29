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

**Player silent but sound card exists:** run **Squeezelite Settings >
Speaker Test** (plays a bounded 440 Hz tone and restarts squeezelite). Check
the output device on Squeezelite Settings / Tweaks > Devices seen. If your
LMS volume shows a muted state, press Unmute in the top controls bar.

## Can't find the board on the network

- The HDMI console prints the IP ~30 s after power-on (`Web UI: http://<ip>/`).
- Check your router's DHCP lease list. If a USB WiFi dongle is connected the
  board answers on both wired and WiFi addresses.
- Wired DHCP is the default. If you set a static address and lock yourself
  out, wait 3 minutes: the rollback timer restores the previous config (do not
  power-cycle during those 3 minutes).
- No mDNS/Avahi: there is no `something.local` name by design.

## LMS unreachable / player missing in Lyrion

- The player points at the LMS IP in `/etc/default/squeezelite` (default
  `10.1.1.30`, the author's server). Set your own server's IP:
  **Squeezelite Settings > LMS server IP > Save** — or `127.0.0.1` to use the
  local LMS baked into the board.
- The status bar on every page and the HDMI banner show whether the LMS web
  port answers.
- Restart the player: **Main > Restart player** or `systemctl restart squeezelite`.

## Local LMS (Lyrion tab)

- **Off by default:** `lyrionmusicserver.service` is installed but not
  enabled at boot, so every freshly flashed board is a player only. On the
  board that should be the server: **Lyrion > Start** and, to keep it across
  reboots, **ENABLE at boot** (or over SSH:
  `systemctl enable --now lyrionmusicserver`).
- Runs as systemd unit `lyrionmusicserver.service` under the service user
  `squeezeboxserver` (created at boot by `lms-setup.service`). Data lives in
  `/var/lib/squeezeboxserver`, logs in the journal
  (`journalctl -u lyrionmusicserver`).
- **First boot is slow** (~1 min): the board has no RTC, so the clock starts at
  the image build time and jumps when NTP syncs. `wait-clock.sh` (ExecStartPre)
  holds LMS back until the clock is sane; this prevents the Log4perl crash
  seen on earlier images. If LMS still fails on a brand-new card, reboot once
  (fake-hwclock then remembers real time).
- Web UI: `http://<board-ip>:9000/`. The web UI shows the running version on
  the Lyrion tab.
- Local library: point LMS at `/media/music` (the music card) and press
  **Rescan library** on the Lyrion tab.
- `--quiet` in `/etc/default/lyrionmusicserver` (`SLIMOPTIONS`) **crashes LMS
  on this board** — do not add it; logs go to the journal instead.

## Music card not seen / Samba share empty

- The card must carry the volume label **MUSIC** (`fatlabel X: MUSIC` on
  Windows, or label it in Explorer). Format FAT32 or exFAT — **not NTFS**.
- Insert it into the board's second (full-size) SD slot; it mounts at
  `/media/music` via a udev rule on insert (give it a couple of seconds) and
  at boot (`LABEL=MUSIC` in `/etc/fstab`, `nofail`, 15 s device timeout).
- Check: `ls /media/music`, `mount | grep music`, `journalctl -t music-card`.
- Samba: **Main > Music Card Share (SMB) > ON**. Test from Windows:
  `\\<name>\music`. Windows 11 24H2 refuses guest SMB by default — run once in
  an elevated PowerShell on the **client PC**:
  `Set-SmbClientConfiguration -RequireSecuritySignature $false`.
- No card inserted is a supported state: the share serves an empty folder.

## WiFi

- Needs a USB dongle supported by `rt2800usb` (e.g. Ralink RT5370); firmware
  is on the image. `nmcli device status` shows the interface (`wlx...`).
- Network Settings > WiFi: **Scan for networks** → **Use** → enter the PSK →
  Connect. DHCP only. A wrong PSK simply fails to connect; the existing wired
  connection is untouched.

## Web UI password / locked out

- Login for the web UI is **optional and off by default**. Enable/change it at
  **Main > Config pages > UI Password**. Sessions last 30 days (HttpOnly
  cookie); changing the password logs other browsers out.
- **Forgot the password / locked out:** SSH in as root and
  `rm /etc/a20-ui-auth` — the UI is open again immediately.
- The UI is plain HTTP on the LAN; the login prevents casual control, it is
  not encryption. If you forget the username too, look at `/etc/a20-ui-auth`
  as root.

## Backup & Restore

- A backup `tar.gz` contains squeezelite settings, SMB name, timezone/NTP,
  CPU pinning drop-in, the UI password hash, NetworkManager profiles
  (**including the WiFi password**) and LMS prefs when present. Keep it
  private.
- Restore rejects the whole archive if it contains any unexpected entry —
  only archives created by this image's Backup page are accepted.
- After restoring, squeezelite (and LMS/Samba/chrony if they were running)
  are restarted for you. A restored UI password applies to the next login.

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
journalctl -u lyrionmusicserver -n 100
journalctl -t music-card -n 20
```

The Diagnostics page shows most of these without SSH. Speaker Test output is
shown on the Squeezelite Settings page (last lines of `speaker-test`).

## Web UI shows something odd

- **White page after a button:** older images had a busybox httpd quirk
  (CGI `Location:` sent as HTTP 200, which browsers ignore). Fixed in image 4
  — if you see it, you are running an old card; reflash.
- **"Devices seen: NONE":** fixed in image 4 (the parser expected the old
  squeezelite 1.9 output format). Reflash — or check Diagnostics > audio
  devices to see what squeezelite actually reports.
- **URL-encoded values broken (restore failed, login redirects to Main):**
  fixed in image 7 — `/bin/sh` is dash, whose `printf %b` has no `\xHH`
  escape; `pcp_urldecode` now decodes in awk. Reflash.

## Expand rootfs

The button is **grow-only**: it extends partition 1 to the end of the card and
grows the ext4 filesystem online. It skips itself if the partition already
fills the card. There is no shrink. If it seems to do nothing, the filesystem
already fills the card.

## squeezelite options not in the UI

Options that need hardware this board does not have, or that interact badly
with the built-in defaults, are not exposed on the Tweaks page — but any of
them can be pasted into **Squeezelite Settings > Extra arguments**:

- `-G <ms>` / `-S <ms>` — amp power-on delay / power-off sequence, for
  external amplifiers that pop at idle.
- `-m <mac>` — override the player's MAC address; only needed when two
  players collide on the same ID.
- `-N <name>` — rename the player in the server's list without changing the
  local hostname.

The full option list is linked from the About page.
