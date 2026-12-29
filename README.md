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

## What's new in image 7 (2026-12-28)

- **Backup & Restore** (Main > Config pages > Backup & Restore): downloads a
  `tar.gz` of the player configuration (squeezelite settings, SMB name,
  timezone/NTP, CPU pinning, UI password hash, NetworkManager profiles
  including the WiFi password, LMS prefs). Restore happens in the browser
  (base64, nothing uploaded), validates every archive member against a strict
  whitelist, and re-applies the affected services.
- **Web UI Password** (Main > Config pages > UI Password): optional login
  (off by default). Salted SHA-512 crypt hash in `/etc/a20-ui-auth` (root
  0600, never in the image); HttpOnly session cookie (30 days). Forgotten
  password: SSH in and `rm /etc/a20-ui-auth`.
- **Speaker Test** (Squeezelite Settings): plays a short bounded 440 Hz tone
  on the configured output device, restarts squeezelite afterwards, shows the
  `speaker-test` output.
- **CPU Pinning** (Tweaks): "Pin to core 1" writes a systemd drop-in
  (`CPUAffinity=1`) for squeezelite; "Off (all cores)" removes it. Shows the
  running affinity.
- **WiFi scan-picker** (Network Settings): scans with `nmcli`, lists SSIDs
  strongest first, "Use" fills the SSID field.
- **Fix:** URL `%XX` decoding rewritten in awk (dash's `printf %b` has no
  `\xHH`), which also repairs restore uploads and the login `next` target.
- **LMS is off by default:** the local Lyrion server is installed but not
  started or enabled at boot — the board is a player-only out of the box.
  Enable it on the Lyrion tab on the one board that should be the server.
- **piCorePlayer cross-compatibility:** every page opens with pCP's top
  toolbar — Help tab, one tab per detected pCP player (same filter as pCP's
  `playerstabs.cgi`), and the LMS version tab. The board also appears **in
  other pCP boxes' player lists**: the squeezelite helo firmware literal is
  patched in place to `v2.0.0-pCP` (pCP only lists players whose firmware
  ends with pCP; the actual build stays 2.0.0-1612).
- **Distinct default player name:** `Olimex-pCP-<last 4 hex of the MAC>`
  (e.g. `Olimex-pCP-908F`) instead of a fixed name on every card — several
  boards never collide on one LMS. Override on Squeezelite Settings.
- **Controls bar:** a single clean row of 6 buttons — Volume Up/Down,
  Previous, Next, Play, Stop — shown above the banner on **every** page
  (not just Main). Random, Mute and Unmute were dropped (the old 9 buttons
  wrapped and overlapped); mute/unmute stays available from LMS itself and
  the volume row still shows "(muted)".

Image 6 brought the piCorePlayer-style layout (top controls bar, pCP-format
footer, Lyrion tab, slot-for-slot nav), piCorePlayer server detection and a
static-IP rollback fix. Image 5 added the baked-in LMS, SD music card
handling, Samba sharing and NetworkManager WiFi. All of it is still here.

## Features

| Page | What it does |
|---|---|
| **Main** | Controls bar above the banner on every page (Volume Up/Down, Previous/Next, Play, Stop), player info (name, LMS server + link, status, mode/track, volume, output), volume ±5, **Restart player / Reboot / Shutdown / Expand rootfs**, Config pages links, system info (CPU temp, uptime, memory, disk, IP/MAC), **Music Card Share (SMB)** on/off + share name, **Date & Time** (timezone, NTP servers, NTP on/off) |
| **Squeezelite Settings** | Player name, LMS server IP, output-device dropdown, extra arguments with help and **Restore default**, **Speaker Test**, squeezelite self-update from SourceForge (armhf, integrity-checked) |
| **Network Settings** | Wired DHCP or static IP with a **3-minute automatic rollback**, WiFi (SSID/PSK, **Scan for networks** picker), current-network info |
| **Tweaks** | ALSA buffer/period, idle close (`-C`), buffers (`-b`), max sample rate, codecs, log level, **CPU pinning**, "Devices seen" list with descriptions, mixer controls (`squeezelite -L`) |
| **Diagnostics** | Live summary, squeezelite status/log, audio devices, kernel audio messages, network, web server log, update log, system |
| **Lyrion** | Local LMS status + version, start at boot, LMS interface links, Start/Stop/Restart, enable/disable at boot, Rescan library |
| **About** | Versions (image, kernel, squeezelite, busybox), LMS link, option docs links, credits, security note |
| **Config pages** (from Main) | **Backup & Restore**, **UI Password** |

## Quick start

1. Download `a20-micro-squeezelite-image7.zip` from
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

First boot: the root filesystem occupies ~1.1 GB. Press **Expand rootfs** on
the Main page to grow partition + filesystem to fill the whole card.

## Connecting to your LMS

The image ships pointing at the external LMS `10.1.1.30` (the author's
server). On your LAN:

**Squeezelite Settings > LMS server IP** → enter your Lyrion server's IP (or
`127.0.0.1` to use the local LMS baked into the board) → **Save** (the player
restarts automatically). The player then appears in LMS as `A20-Micro`.

## Local LMS

Lyrion Media Server is installed on the board and controlled from the
**Lyrion** tab (start/stop/restart, enable/disable at boot, rescan). It runs
as its own service user. Local web UI: `http://<board-ip>:9000/`.

**Off by default:** the board ships player-only. LMS is not started or enabled
at boot until you press **Start** and/or **ENABLE at boot** on the Lyrion tab
— so with several A20 boards on one LAN they all stay players until you pick
the one that should be the server.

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
