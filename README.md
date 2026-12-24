# A20 MICRO Squeezelite

> **Provided as-is.** No support, no feature requests — Issues are disabled.
> Use it, fork it, enjoy it.

A headless, Squeezebox-style music player for the **Olimex A20-OLinuXino-MICRO**,
with a piCorePlayer-style web management UI.

Base: Olimex Debian Bookworm minimal + squeezelite 2.0.0 (armhf) + a
busybox-httpd CGI web UI written in plain POSIX shell. No Python, no Node, no
containers — it runs in ~80 MB of RAM.

```
A20-OLinuXino-MICRO ──Ethernet──> Lyrion Media Server (LMS)
        │
        └─ analog out (sun4i-codec), or any ALSA device squeezelite can see
```

## Features

| Page | What it does |
|---|---|
| **Main** | Player info (name, LMS server + link, status, mode/track, volume, output device), transport buttons, volume + **Mute/Unmute** (live state shown), system info (CPU temp, uptime, memory, disk, kernel, IP/MAC), **Expand rootfs**, Restart/Reboot/Shutdown |
| **Squeezelite Settings** | Player name, LMS server IP, output-device dropdown (with device count), extra arguments with help text and a **Restore default** button, squeezelite self-update from SourceForge (armhf, integrity-checked) |
| **Tweaks** | ALSA buffer/period, max sample rate, codecs, log level — composed into `SB_EXTRA_ARGS`; "Devices seen" lists every device with its description; mixer controls |
| **Network** | DHCP or static IP with a **3-minute automatic rollback** if you lock yourself out, "restore previous config", current-network info table |
| **Diagnostics** | Live summary, squeezelite status, squeezelite log, audio devices (`aplay -l`, `squeezelite -l`, `/proc/asound`, `/dev/snd`), kernel audio messages, network, web server log, update log, system |
| **About** | Versions (image, kernel, squeezelite, busybox), LMS link, credits, security note |

Also:

- HDMI boot banner: player name, `Web UI: http://<ip>/`, and `LMS <ip>: connected/unreachable`
- Version-stamped image (`/etc/a20-image-version`, shown on the About page)
- Status bar on every page shows the LMS server and whether it is connected

## Quick start

1. Download `a20-micro-squeezelite-image4.zip` from
   [Releases](https://github.com/SecretRook/a20-micro-squeezelite/releases) and extract the `.img`.
2. Write it to an SD card with **balenaEtcher**, or **Rufus in DD image mode**.
   Any card 2 GB or larger works (8 GB+ recommended). Afterwards Windows calls
   the card "RAW / Unknown" — that is just Windows not reading ext4. **Do not
   format it.**
3. Card + Ethernet + power. The board requests a DHCP address and prints it on
   the HDMI console (~30 s); it is also in your router's DHCP lease list.
4. Open `http://<board-ip>/`.

First boot: the root filesystem occupies ~1.1 GB. Press **Expand rootfs** on
the Main page to grow partition + filesystem to fill the whole card.

## Connecting to your LMS

The image ships pointing at `10.1.1.30` (the author's server). On your LAN:

**Squeezelite Settings > LMS server IP** → enter your Lyrion server's IP →
**Save** (the player restarts automatically). The player then appears in LMS
as `A20-Micro` and is controllable/syncable like any Squeezebox.

## Networking details

- Default: DHCP (`/etc/network/interfaces.d/eth0`). Nothing is pinned to a
  subnet — it addresses itself on any LAN.
- Static mode writes the config, restarts networking, and starts a
  **3-minute rollback timer**: if you cannot reach the board at the new
  address, it reverts to the previous config automatically. Reaching any page
  in time cancels the timer.
- There is no mDNS/Avahi, so no `something.local` name — find the board via
  the HDMI banner or your router.

## Audio

Default output is the A20's analog codec: `plughw:CARD=sun4icodec,DEV=0`.
The **Tweaks > Devices seen** list shows every device squeezelite reports,
with descriptions, so you can pick the right `-o` value (or just use the
dropdown on Squeezelite Settings). Volume is handled by LMS (`mixer muting`),
not the ALSA mixer.

## Credentials / security

- SSH: `root` / `a20micro` — **change the password** if your LAN is shared:
  `passwd`
- The web UI has **no authentication** — keep it on a trusted LAN.
- The static-IP page writes only to its own config files; forms are validated
  and shell-metacharacters are stripped.

## Building the image from source

See **[docs/BUILDING.md](docs/BUILDING.md)** for the full tool list and steps.
Short version: `build/build_tar.py` extracts the Olimex rootfs (pytsk3) and
overlays the web UI + services → `mke2fs.exe` turns that into an ext4 image →
`build/build_final.py` prepends the Olimex MBR/U-Boot. Everything is scripted
and repeatable.

## Troubleshooting

See **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)** — covers "no sound
card" (the U-Boot FIT/DTB trap specific to the A20-MICRO), "can't find the
board", "LMS unreachable", and how to read the logs over SSH.

## Credits & licenses

- **squeezelite** by Adrian Smith (triode) and Ralph Irving — GPL-2.0+
  (https://github.com/ralph-irving/squeezelite)
- **piCorePlayer** by paul-, greg, Ralphy and the pCP community — the
  stylesheets included here come from piCorePlayer, and the layout is
  inspired by it. No affiliation, no pCP images or branding.
  (https://www.picoreplayer.org)
- **Olimex** — base Debian image, board support, open hardware.
  (https://www.olimex.com)
- **Debian** (https://www.debian.org)
- Everything else in this repo (build scripts, web UI, image build chain):
  **GPL-3.0** — see [LICENSE](LICENSE).

This project is not affiliated with, endorsed by, or connected to the
piCorePlayer project, Olimex, or Logitech.
