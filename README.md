# A20 MICRO Squeezelite

> **Provided as-is.** No support, no feature requests — Issues are disabled.
> Use it, fork it, enjoy it.

A headless, Squeezebox-style music player for the **Olimex A20-OLinuXino-MICRO**,
with a piCorePlayer-style web management UI.

Base: Olimex Debian Bookworm minimal + squeezelite 2.0.0 (armhf) + Lyrion Media
Server 9.1.1 (optional, baked in) + Samba + a busybox-httpd CGI web UI written
in plain POSIX shell. No Python, no Node, no containers.

```
A20-OLinuXino-MICRO ──Ethernet / USB WiFi──> Lyrion Media Server (LMS)
        │
        ├─ analog out (sun4i-codec), or any ALSA device squeezelite can see
        ├─ SD music card (label MUSIC) -> /media/music, shared over SMB
        └─ optional local LMS on the board itself (port 9000)
```

## What's new in image 14 (2027-01-01)

Release zip: `a20-micro-squeezelite-image14.zip` (GitHub release
[olimex-a20-image14](https://github.com/SecretRook/a20-micro-squeezelite/releases/tag/olimex-a20-image14)).

Bakes everything that lived as live UI patches on the board since image 13
was built (everything since commit `a24ab15`): the pCP audit round + the
feature round.

- **pCP audit round** (page-by-page comparison against real pCP 11.0.0/11.1.0
  players):
  - **LMS toolbar tab on player-only boards** — it queries the *configured*
    LMS server (not localhost), so the tab shows even without a local LMS.
    Label stays "LMS"; the version is in the tooltip.
  - **Local Help page** (`help.cgi`) — the toolbar Help tab now opens 8
    fieldsets describing every page and option on this board. Real pCP links
    to picoreplayer.org, which an offline board cannot.
  - **Controls-bar glyphs byte-identical to pCP** (prev/next/play/stop); nav
    keeps the Lyrion tab with the Lyrion logo.
- **Footer**: each `|`-separated segment is an unbreakable `fseg` span, so
  "LMS 10.1.1.30: connected" can never split across two lines; the footer
  gained an "A20 MICRO Squeezelite image N" stamp segment.
- **Backup destination is configurable** (Backup page): internal
  `/var/lib/a20-backup` by default — *off* the MUSIC card — or a mounted
  drive from a dropdown. Mount guards run BEFORE any `mkdir` (a destination
  under an unmounted `/mnt/<name>` or `/media/music` is skipped silently).
  "Back up now" reports the result.
- **Cover art**: 72×72 thumbnail on the Main page now-playing row while a
  track is playing or paused.
- **Update badge**: the toolbar shows "Update: image N" when the update
  cache sees a newer release (links to About; cache-only, no network on page
  render).
- **Health sparklines**: `a20-health.sh` samples every 10 minutes (systemd
  timer) into `/var/lib/a20-health/samples.log`; the Diagnostics page gained
  a **Health (7 days)** fieldset — CPU temperature, LMS response time, load
  average, WiFi signal — with SVG sparklines over the last 180 samples,
  styled for both themes.
- **Wording/cross-links**: the Main Music Card Share fieldset points at the
  Drives tab; Drives gained a Music card row and lost its useless "Go to
  Main Page" button; the Drives Options help documents the CIFS recipe
  `vers=3.0,uid=1001,gid=50,rw` for NAS servers that reject the default
  read-only mount.

## What's new in image 13 (2026-12-31)

Release zip: `a20-micro-squeezelite-image13.zip` (GitHub release
[olimex-a20-image13](https://github.com/SecretRook/a20-micro-squeezelite/releases/tag/olimex-a20-image13)).

Phase E bug-fix pass on image 12:

- **Nav bar back to 7 tabs** (`.nav7` widths): Main Page, Squeezelite
  Settings, Network Settings, Tweaks, Drives, Lyrion, About. "Squeezelite
  Settings" renders on one line again (the image-12 `.nav8` widths made it
  wrap), and **Diagnostics is no longer a tab** — like pCP 11.1.0 it is a
  button on the Main Page ("Go to Diagnostics page").
- **Samba boot fix**: `/var/lib/samba/private` (the `secrets.tdb` directory)
  is now part of the image, so `smbd` starts cleanly on a fresh card even
  when no Share ON/Save action has run yet. Image 12 failed with
  "smbd can not open secrets.tdb" after a config restore.
- **Drives page fix**: removing a drive rewrites
  `/etc/default/a20-drives.conf` via awk+mv, which dropped the file mode to
  644 — the conf holds plain-text share credentials. The remove action now
  restores mode 600 and cleans up the emptied `/mnt/<name>` directory.

## What's new in image 12 (2026-12-31)

Release zip: `a20-micro-squeezelite-image12.zip` (GitHub release
[olimex-a20-image12](https://github.com/SecretRook/a20-micro-squeezelite/releases/tag/olimex-a20-image12)).

- **Drives page — generic disk mounts** (piCorePlayer parity): a new
  **Drives** tab mounts network shares and local disks at `/mnt/<name>` and
  remounts them at boot.
  - **CIFS shares** (`//server/share`) with a username/password or as a guest;
    `mount.cifs` + `cifs.ko` are already in the image.
  - **Local block devices** (SATA or USB): pick `/dev/sdXN` from the blkid
    list (or type `UUID=...` / `PARTUUID=...` / `/dev/...`). A `/dev/sdXN`
    path is stored as its stable `UUID=` via blkid so it survives
    device-name changes.
  - Each drive gets a generated oneshot unit `a20-drive-<name>.service`
    running a wrapper. The boot service `a20-drives.service` runs
    `a20-drives.sh`: it regenerates missing units after a config restore,
    starts everything after `network-online.target` and retries a flaky
    mount once (log: `/var/log/a20-drives.log`). A failed drive is skipped —
    it never blocks boot.
  - Each drive shows its mount state and size/free space, with
    **Mount / Unmount / Remove**.
  - CIFS credentials are stored in plain text on the card
    (`/etc/default/a20-drives.conf`, root-only, mode 600) — the page warns
    about it.
  - After mounting, add the mount path in Lyrion as a media folder and
    rescan (the library does not pick it up automatically).
  - Not included: SMB network browsing (add shares by path), NFS (no
    `mount.nfs` on this board), NTFS on local drives (untested).
- **8-tab nav bar**: Main, Squeezelite, Network, Tweaks, Diagnostics,
  Drives, LMS, About with narrower tab widths (`.nav8`).
- Carried over from image 11: Lyrion web UI works out of the box (real
  mtimes), LMS server picker, WiFi extras, SSH on/off, Diagnostics alsacap,
  LMS playlists folder fix, power-loss backup package, clean power-button
  shutdown. Image 10: Jivelite 8 on HDMI.

## What's new in image 11 (2026-12-30)

Release zip: `a20-micro-squeezelite-image11.zip` (GitHub release
[olimex-a20-image11](https://github.com/SecretRook/a20-micro-squeezelite/releases/tag/olimex-a20-image11)).

- **The Lyrion web UI works out of the box.** Earlier images staged every file
  with mtime 0 (epoch) and Lyrion's Template::Provider treats mtime-0 templates
  as nonexistent, so every LMS web page returned 200 with 0 bytes until the
  files were touched by hand. The build now stamps real mtimes, so the
  first-boot setup wizard at `http://<board>:9000` renders immediately.
- **LMS server picker** (Squeezelite Settings): an "LMS Servers Found"
  fieldset — "Scan for LMS servers" broadcasts the Slim discovery query (UDP
  3483) and lists every answering server with name and IP; a **Use** button per
  server re-points the player at that server (only the server IP changes) and
  restarts squeezelite.
- **WiFi extras** (Network Settings, piCorePlayer parity): WiFi radio on/off
  buttons, a WiFi country-code selector (`00` = world plus the 10 most common
  ISO codes; saved to the config and applied to the running wpa_supplicant,
  with a boot-time oneshot `wifi-country.service` re-applying it), DHCP or
  static IP for the WiFi adapter (same 3-minute rollback safety as wired), and
  a Recovery snapshot row that restores the previous WiFi profile after a bad
  apply.
- **SSH Access** on the Security page: Turn SSH off/on buttons (the web UI
  keeps working either way).
- **Diagnostics audio view gained an alsacap section** dumping the card's ALSA
  hardware params ("busy" is normal while squeezelite holds the device).
- **LMS playlists folder fix**: playlists now live in
  `/var/lib/squeezeboxserver/playlists` (writable by the LMS user, survives
  music-card swaps) instead of the read-only music card.
- **Power-loss resilience**: `a20-backup.sh` saves the config, LMS prefs and
  playlists to the MUSIC card (`/media/music/a20-backup`, keeps the newest 4,
  exits silently when no card) on a systemd timer at boot + weekly; the journal
  is RAM-only (`Storage=volatile`); the root filesystem is fsck'd at every
  boot. Lost board = reflash this image + restore the newest backup tarball +
  reboot. The web UI password file is deliberately NOT in the backup (the music
  card is guest-readable over SMB).
- **Power button**: a short press of the board's power key does a clean systemd
  shutdown (services stop, rootfs remounted read-only before halt; ~4 s hold =
  PMIC hardware off). Safe to unplug once halted.
- Carried over from image 10: Jivelite 8 on the HDMI output (Tweaks > Display
  (Jivelite on HDMI)), headless-safe wrapper, Xorg modesetting.

## What's new in image 10 (2026-12-30)

- **Jivelite on HDMI** (Tweaks > Display (Jivelite on HDMI)): the Squeezebox
  Touch-style on-screen UI now ships in the image and runs on a TV/monitor
  through a minimal X11 session (Xorg modesetting on sun4i-drm picks the
  monitor's preferred mode automatically - 1080p TVs show 1920x1080; input
  via USB keyboard/mouse). The board stays a **player-only headless box out
  of the box**: the `jivelite.service` unit is baked but NOT enabled at
  boot; start it from the Tweaks page (Start Jivelite / Stop / Restart /
  ENABLE / DISABLE at boot). The page shows the Jivelite state, the HDMI
  connector status and the current mode. With no display connected the
  wrapper waits (service stays active, no crash-loop) and starts X the
  moment a screen is plugged in. Resolution/skin are chosen on the screen
  after Jivelite starts - there is no setting for it in the web UI.

Image 9 (2026-12-29) added boot auto-start, the first-boot Setup Wizard,
stylesheet cache-busting, the LMS web port setting, display options and the
hostname setter:

- **Boot auto-start** (Tweaks > Auto Start): at boot, play one top-level LMS
  favourite or send an LMS CLI command (e.g. `randomplay tracks` or
  `playlist play http://...`) once LMS reports the player connected — up to 5
  tries, 1 s apart, logged to `/var/log/a20-autostart.log`. Enabling one
  disables the other; Save/Test/Clear work from the Tweaks page. The saved
  values are sanitized and never evaluated by a shell.
- **First-boot Setup Wizard** (`wizard.cgi`): a freshly flashed card sends
  every page to one guided form until setup is finished — player name
  (prefilled `Olimex-pCP-<mac>`), **LMS server IP**, timezone, Light/Dark
  theme and an optional web UI password. Finishing writes the config, applies
  the timezone and restarts squeezelite. The `/etc/a20-setup-done` marker is
  created by the wizard (never baked into the image).
- **Stylesheet cache-busting**: CSS links carry `?imgN` (the image number),
  so a new image is never styled with a stale cached stylesheet.
- **LMS web port setting** (`LMS_WEB_PORT`, default 9000): the Lyrion tab
  gained an "LMS web port" field; all LMS links, status checks and JSON-RPC
  calls use it (the local bundled LMS always stays on 9000).
- **Display options** (Tweaks): untick **Player tabs**, **Controls bar**
  and/or **Footer** to hide those bars on every page (kiosk-style);
  the bottom theme tab and copyright line stay.
- **Hostname setter** (Network Settings): set the Linux hostname
  (`hostnamectl`, RFC 1123 label) — separate from the LMS player name.
- **`pcp bs` / `pcp br`**: write a config backup, then shut down / reboot
  (the command aborts if the backup fails).

Also shipped in image 10 (deployed to the source tree after image 9):

- **Boot auto-start** (Tweaks > Auto Start): at boot, play one top-level LMS
  favourite or send an LMS CLI command (e.g. `randomplay tracks` or
  `playlist play http://...`) once LMS reports the player connected — up to 5
  tries, 1 s apart, logged to `/var/log/a20-autostart.log`. Enabling one
  disables the other; Save/Test/Clear work from the Tweaks page. The saved
  values are sanitized and never evaluated by a shell.
- **First-boot Setup Wizard** (`wizard.cgi`): a freshly flashed card sends
  every page to one guided form until setup is finished — player name
  (prefilled `Olimex-pCP-<mac>`), **LMS server IP**, timezone, Light/Dark
  theme and an optional web UI password. Finishing writes the config, applies
  the timezone and restarts squeezelite. The `/etc/a20-setup-done` marker is
  created by the wizard (never baked into the image).
- **Stylesheet cache-busting**: CSS links carry `?imgN` (the image number),
  so a new image is never styled with a stale cached stylesheet.
- **LMS web port setting** (`LMS_WEB_PORT`, default 9000): the Lyrion tab
  gained an "LMS web port" field; all LMS links, status checks and JSON-RPC
  calls use it (the local bundled LMS always stays on 9000).
- **Display options** (Tweaks): untick **Player tabs**, **Controls bar**
  and/or **Footer** to hide those bars on every page (kiosk-style);
  the bottom theme tab and copyright line stay.
- **Hostname setter** (Network Settings): set the Linux hostname
  (`hostnamectl`, RFC 1123 label) — separate from the LMS player name.
- **`pcp bs` / `pcp br`**: write a config backup, then shut down / reboot
  (the command aborts if the backup fails).

In the source tree after image 9 (next image build):

- **Software update check** (About page): compares the installed image number
  with the latest GitHub release tag using one read-only request to the GitHub
  Releases API (cached 12 h in `/var/lib/a20-update-check`, 8 s timeout; last
  good result is kept when GitHub is unreachable). The About page shows
  "update available: image N - see <release link>", "up to date" or a failure
  message, with a **Check now** button; when a newer image exists the footer of
  every page adds a highlighted `update available: image N` link. Nothing is
  downloaded or installed from the web UI - updating is still downloading the
  zip and flashing a card.
- **Lyrion "Start at boot" verified** (no code change): enabling the local LMS
  with **ENABLE at boot** on the Lyrion tab survives a reboot - LMS 9.1.1 comes
  up clean through the `wait-clock` guard with all services active.

Image 8 (2026-12-29) added the Light/Dark theme and footer theme tab, the
`pcp` command-line tool, the piCorePlayer parity audit (Random button, 7
controls, ✔/✘ glyphs, Update Squeezelite / Diagnostics / Stop rows, command
string, section buttons, tooltips), deeper pCP discovery via `pcpd_cli`,
the pCP-style favicon and warranty/copyright footer.

Image 7 (2026-12-28) added Backup & Restore (browser-side restore with a
strict archive whitelist), the optional Web UI Password, Speaker Test, CPU
pinning, the WiFi scan-picker, piCorePlayer cross-compatibility (player tabs
on every page + `v2.0.0-pCP` firmware patch so real pCP boxes list this
player), the `Olimex-pCP-<mac>` default name, the 6-button controls bar on
every page, and LMS-off-by-default. Image 6 brought the piCorePlayer-style
layout (top controls bar, pCP-format footer, Lyrion tab, slot-for-slot nav),
piCorePlayer server detection and a static-IP rollback fix. Image 5 added the
baked-in LMS, SD music card handling, Samba sharing and NetworkManager WiFi.
All of it is still here.

## Features

| Page | What it does |
|---|---|
| **Main** | Controls bar above the banner on every page (Volume Up/Down, Previous/Next, Play, Stop), player info (name, LMS server + link, status, mode/track, volume, output), volume ±5, **Restart player / Reboot / Shutdown / Expand rootfs**, Config pages links, system info (CPU temp, uptime, memory, disk, IP/MAC), **Music Card Share (SMB)** on/off + share name, **Date & Time** (timezone, NTP servers, NTP on/off) |
| **Squeezelite Settings** | Player name, LMS server IP, output-device dropdown, extra arguments with help and **Restore default**, **Speaker Test**, squeezelite self-update from SourceForge (armhf, integrity-checked) |
| **Network Settings** | Wired DHCP or static IP with a **3-minute automatic rollback**, WiFi (SSID/PSK, **Scan for networks** picker), current-network info, **System Hostname** setter |
| **Tweaks** | ALSA buffer/period, idle close (`-C`), buffers (`-b`), max sample rate, codecs, log level, **CPU pinning**, **Web UI Theme (Light/Dark)**, **Display Options** (hide player tabs / controls bar / footer), **Auto Start** (boot favourite / LMS CLI command), **Display (Jivelite on HDMI)** (state, HDMI status/mode, start/stop/restart, enable/disable at boot), "Devices seen" list with descriptions, mixer controls (`squeezelite -L`) |
| **Diagnostics** | Live summary, squeezelite status/log, audio devices, kernel audio messages, network, web server log, update log, system |
| **Drives** | **Generic disk mounts** (piCorePlayer parity): mount CIFS network shares (`//server/share`, user/password or guest) and local block devices (SATA/USB; a `/dev/sdXN` path is stored as its stable UUID) at `/mnt/<name>`, with per-drive Mount/Unmount/Remove, live mount state + size/free, a blkid device list, and a plain-text-credentials warning. Each drive gets a generated oneshot systemd unit; the boot service `a20-drives.service` regenerates missing units and remounts everything after the network is up (one retry, never blocks boot). After mounting, add `/mnt/<name>` as a media folder in Lyrion and rescan |
| **Lyrion** | Local LMS status + version, start at boot, LMS interface links, **LMS web port** setting, Start/Stop/Restart, enable/disable at boot, Rescan library |
| **About** | Versions (image, kernel, squeezelite, busybox), LMS link, **Software Update** check (GitHub latest release, read-only; "Check now"), option docs links, credits, security note |
| **Config pages** (from Main) | **Backup & Restore**, **UI Password** |

## Command line (SSH)

The image ships a pCP-style `pcp` tool at `/usr/local/bin/pcp`, mirroring
piCorePlayer's [pcp CLI](https://docs.picoreplayer.org/information/pcp_cli/):

```
pcp play | pause | stop | next | prev | rand      # transport (via LMS)
pcp up | down | volume 50                         # volume
pcp power on | off                                # player power
pcp mode                                          # current play mode
pcp rescan | wipecache                            # LMS library
pcp sls | slk | slr | sl                          # squeezelite start/kill/restart/status
pcp rb | sd                                       # reboot / shutdown
pcp bu                                            # config backup (same archive as the web UI)
pcp bs | br                                       # config backup, then shutdown / reboot
pcp help
```

## Quick start

1. Download the latest image zip (`a20-micro-squeezelite-image14.zip`) from
   [Releases](https://github.com/SecretRook/a20-micro-squeezelite/releases) and
   extract the `.img`.
2. Write it to an SD card with **balenaEtcher**, or **Rufus in DD image mode**.
   Any card 2 GB or larger works (8 GB+ recommended). Afterwards Windows calls
   the card "RAW / Unknown" — that is just Windows not reading ext4. **Do not
   format it.**
3. Insert the card (the board's full-size SD slot at the edge of the board),
   Ethernet, optional USB WiFi dongle (Ralink RT5370-class), optional music
   card in the second full-size SD slot, and power. The board requests a DHCP
   address and prints it on the HDMI console (~30 s); it is also in your
   router's DHCP lease list.
4. Open `http://<board-ip>/`. SSH: `root` / `a20micro`.

First web visit: a **Setup Wizard** asks for the player name, LMS server IP,
timezone, theme and an optional UI password, then opens the Main page. On
image 8 and earlier, set the LMS IP on **Squeezelite Settings** instead (see
below).

First boot: the root filesystem occupies ~1.1 GB. Press **Expand rootfs** on
the Main page to grow partition + filesystem to fill the whole card.

## Connecting to your LMS

The image ships pointing at the external LMS `10.1.1.30` (the author's
server). On your LAN:

**Squeezelite Settings > LMS server IP** → enter your Lyrion server's IP (or
`127.0.0.1` to use the local LMS baked into the board) → **Save** (the player
restarts automatically). The player then appears in LMS as `A20-Micro`.

If your LMS web UI runs on a non-default port, set it on the **Lyrion** tab
("LMS web port", default 9000) — the LMS links, status checks and JSON-RPC
calls across the UI use it. The local bundled LMS always listens on 9000.

## Local LMS

Lyrion Media Server is installed on the board and controlled from the
**Lyrion** tab (start/stop/restart, enable/disable at boot, rescan). It runs
as its own service user. Local web UI: `http://<board-ip>:9000/`.

**Off by default:** the board ships player-only. LMS is not started or enabled
at boot until you press **Start** and/or **ENABLE at boot** on the Lyrion tab
— so with several A20 boards on one LAN they all stay players until you pick
the one that should be the server. **ENABLE at boot** survives a reboot: the
service starts cleanly through its `wait-clock` guard (no RTC on the board).

## Music card and Samba share

- The second full-size SD slot takes a music card that must carry the volume
  label **MUSIC** (FAT32: `fatlabel X: MUSIC`; exFAT also works, NTFS does
  not). It mounts automatically at `/media/music` on insert and at boot.
- **Main > Music Card Share (SMB)**: turn sharing on and the card is
  available as `\\<name>\music` (guest read/write, no password; default name
  is the hostname).
- Windows 11 24H2 blocks guest SMB by default — one-time elevated toggle on
  the *client*: `Set-SmbClientConfiguration -RequireSecuritySignature $false`.

## Networking

- Wired default is DHCP (NetworkManager). Static mode applies immediately and
  starts a **3-minute rollback timer**: if the board is unreachable at the new
  address it reverts to the previous configuration. Opening any page at the
  new address confirms it.
- WiFi: USB dongle (rt2800usb family, firmware included). Network Settings >
  WiFi: type SSID/PSK or **Scan for networks** → **Use** → Connect. DHCP only.
  The board answers on both wired and WiFi addresses.
- No mDNS/Avahi: there is no `something.local` name by design.

## Audio

Default output is the A20's analog codec: `plughw:CARD=sun4icodec,DEV=0`.
**Tweaks > Devices seen** lists every device squeezelite reports; pick one in
the Squeezelite Settings dropdown. Volume is handled by LMS, not the ALSA
mixer. Use **Speaker Test** to check the selected output.

## Credentials / security

- SSH: `root` / `a20micro` — **change the password** if your LAN is shared:
  `passwd`.
- The web UI has **no password by default**. To enable one: Main > Config
  pages > UI Password (username + password, min 6 chars). Note the UI is
  plain HTTP on the LAN: the login stops casual access, it is not encryption.
  Forgotten password: SSH in and `rm /etc/a20-ui-auth`.
- A backup archive contains the WiFi password and the UI password hash —
  treat it as sensitive.
- The image itself contains no password hash and no WiFi credentials.

## Building the image from source

See **[docs/BUILDING.md](docs/BUILDING.md)** for the tool list, extra input
files and steps. Short version: `build/build_tar.py` extracts the Olimex
rootfs (pytsk3) and overlays the web UI, services, LMS and Samba →
`mke2fs.exe` turns the tar into an ext4 image → `build/build_final.py`
prepends the Olimex MBR/U-Boot. Everything is scripted and repeatable.

## Troubleshooting

See **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)** — covers "no sound
card" (the U-Boot FIT/DTB trap specific to the A20-MICRO), "can't find the
board", "LMS unreachable", first-boot LMS/clock issues, music card/Samba
gotchas, and how to read the logs over SSH.

## Credits & licenses

- **squeezelite** by Adrian Smith (triode) and Ralph Irving — GPL-2.0+
  (https://github.com/ralph-irving/squeezelite)
- **piCorePlayer** by paul-, greg, Ralphy and the pCP community — the
  stylesheets included here come from piCorePlayer, and the layout is
  inspired by it. No affiliation, no pCP images or branding.
  (https://www.picoreplayer.org)
- **Lyrion Media Server** — GPL-2.0+ (https://lyrion.org)
- **Olimex** — base Debian image, board support, open hardware.
  (https://www.olimex.com)
- **Debian** (https://www.debian.org)
- Everything else in this repo (build scripts, web UI, image build chain):
  **GPL-3.0** — see [LICENSE](LICENSE).

This project is not affiliated with, endorsed by, or connected to the
piCorePlayer project, Olimex, or Logitech.
