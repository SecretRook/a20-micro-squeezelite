# Building the image from source

The build runs on Windows (it was developed there) and is scripted. It
produces `a20-micro-squeezelite.img` (~1.2 GB) in three steps from a working
directory that holds the inputs below.

## What is in this repo, what you supply

The repo carries the two build scripts plus everything that is original to
this project:

- `build/build_tar.py` – rootfs overlay + patching (the big one)
- `build/build_final.py` – splices the bootloader area and the new rootfs
- `build/slstart.sh` – squeezelite command-line launcher (installed to `/usr/local/bin`)
- `web/` – every web UI page + assets, plus the image-11 helpers:
  `wifi-country.sh` + `wifi-country.service` (boot-time WiFi country re-apply)
  and the power-loss package `a20-backup.sh` + `a20-backup.service` +
  `a20-backup.timer` + `a20-journald-volatile.conf` (RAM journal drop-in),
  and the image-12 Drives page helpers `drives.cgi` + `a20-drives.sh` +
  `a20-drives.service` (generic disk mounts: CIFS shares + SATA/USB devices
  at /mnt/<name>, per-drive generated units, boot remount)
- `extra/` – binaries that ship as-is: `pcp` (pCP-style CLI), `pcpd_cli`
  (piCorePlayer UDP-50435 discovery client, both armhf), `alsacap` (ALSA
  hardware-parameter dump tool, armhf — Diagnostics audio view) and
  `lmsdiscovery` (perl UDP-3483 Slim discovery client used by the LMS server
  picker on Squeezelite Settings)
- `pcp-assets/css/` — piCorePlayer 11.1.0 stylesheets

Everything else is third-party and is **not** in the repo. `build_tar.py`
expects them under the working directory `WORK` (paths at the top of the
script):

| Input under `WORK` | What it is | Where to get it |
|---|---|---|
| `A20-OLinuXino-bookworm-minimal-20261125-115700.img` | Olimex base image (rootfs source + first 10 MiB U-Boot) | [Olimex wiki](https://www.olimex.com/wiki/A20-OLinuXino-MICRO) |
| `squeezelite/extract/squeezelite` | squeezelite 2.0.0-1612 armhf binary | [Ralphy's SourceForge builds](https://sourceforge.net/projects/lmsclients/files/squeezelite/) |
| `slstart.sh` | copy of `build/slstart.sh` | this repo |
| `web/`, `pcp-assets/`, `extra/` | copy of the repo directories | this repo |
| `lms_extract/data.tar` | Lyrion Media Server 9.1.1 armhf `.deb` unpacked `data.tar` (the script keeps only what LMS needs: the armhf arch tree + pure-perl `CPAN/` modules, drops docs/other CPU archs) | [Lyrion downloads](https://lyrion.org/downloads/) |
| `lms_perl/` | perl XS runtime libs copied out of the same LMS `.deb` (207 files) | same `.deb` |
| `lms_unit_patched.service` | `lyrionmusicserver.service` from the `.deb` with `User=` changed to the service user (the script LF-normalizes it, forces `User=squeezeboxserver` and injects the `wait-clock.sh` `ExecStartPre`) | same `.deb` |
| `img5_files/` | Samba + SD/exFAT + CIFS files staged file-wise from Debian 12 **armhf** debs: `samba`, `samba-libs`, `samba-common-bin` (only what is needed), `libtalloc2`, `libtevent0`, `libtdb1`, `libldb2`, `libwbclient0`, `libavahi-client3`, `libavahi-common3`, `dosfstools`, `exfat-fuse`, `libfuse2`, `cifs-utils`, `libcap-ng0` | deb.debian.org (bookworm armhf) |
| `xorg_files.tar` | Xorg stack tarred file-wise from a live board after `apt install xserver-xorg-core xserver-xorg-input-libinput xinit xauth libsdl1.2debian x11-xkb-utils xkb-data` (86 packages; docs, `/usr/share/doc` and the 102 MB `libLLVM-15.so.1` dropped; ~55 MB, 1048 files) | built on the board (`stage_xorg.sh` pattern) |
| `jivelite/jl_stage/opt/jivelite` | Jivelite 8.0.0-r220 staging tree extracted from piCorePlayer 11.1.0 armhf tczs (`pcp-jivelite.tcz` + `pcp-jivelite_hdskins.tcz` + `pcp-lua.tcz`), 2093 files; the build renames the bundled fbcon-only `libSDL-1.2.so.0.11.4` to `*.fbcon` so Debian's X11-enabled libSDL is used instead | [piCorePlayer](https://www.picoreplayer.org) |
| `pcp-assets/css/` | piCorePlayer 11.1.0 stylesheets | [pCP](https://www.picoreplayer.org) |

Tools: Python 3.10+ with `pytsk3` (`pip install pytsk3`), `mke2fs.exe`
(e2fsprogs 1.47.x Windows build), Git for Windows (`bash.exe`) for `sh -n`
syntax checks.

> `img5_files` is staged with paths like `lib/...` and `sbin/...`;
> `build_tar.py` remaps those to `usr/lib` and `usr/sbin` (the base image is
> usrmerged with `/lib` and `/sbin` as symlinks) and creates the 4 SONAME
> symlinks the file-wise staging loses (`libldb.so.2`, `libwbclient.so.0`,
> `libavahi-client.so.3`, `libavahi-common.so.3`).

## Step 1 — build the rootfs tar

```
python build/build_tar.py
```

What it does:

1. Opens the Olimex base image with pytsk3 and **walks the entire rootfs**
   into a tar archive.
2. Patches base files:
   - `/etc/shadow` — root password hash (default `a20micro`)
   - `/etc/ssh/sshd_config` — `PermitRootLogin yes`, `PasswordAuthentication yes`
   - `/etc/modules` — force-loads `sun4i-codec` (the analog codec)
   - `/etc/fstab` — root points at `/dev/mmcblk0p1`; adds the music card
     entry `LABEL=MUSIC /media/music auto nofail,x-systemd.device-timeout=15s,uid=0,gid=0`
   - `/boot/uEnv.txt` — `boot_config=config-4614`. **This is the important
     one**: the A20-MICRO has no detection EEPROM, so U-Boot falls back to the
     LIME FIT configuration, whose device-tree has the analog codec *disabled*
     — no sound card at all. Forcing the MICRO config fixes audio.
3. Adds the overlay:
   - web UI under `/var/www/squeezelite/` (all pages in `web/`, including
     `lms.cgi`, `backup.cgi`, `security.cgi`, `login.cgi`, `wizard.cgi`,
     `drives.cgi`), stylesheets, header image, Lyrion logo. The Settings
     Wizard's marker `/etc/a20-setup-done` is **not** staged: the wizard
     creates it on first use, so every fresh card runs the wizard once.
   - systemd units: `squeezelite.service`, `squeezelite-web.service`,
     `ipshow.service`, `lyrionmusicserver.service` (installed but **not**
     enabled – player-only default), `lms-setup.service` (enabled; creates
     the LMS service user + dirs), `a20-autostart.service` (enabled oneshot;
     runs `/usr/local/bin/a20-autostart.sh` after squeezelite/LMS at boot),
     `jivelite.service` (image 10; installed but **not** enabled – the HDMI
     on-screen UI is opt-in from Tweaks), `wifi-country.service` (image 11;
     oneshot, re-applies `WIFI_COUNTRY` to wpa_supplicant at boot, no-op for
     `00`), `a20-backup.service` + `a20-backup.timer` (image 11; config + LMS
     prefs backup to the MUSIC card at boot + weekly, newest 4 kept),
     `a20-drives.service` (image 12; enabled oneshot, runs
     `/usr/local/bin/a20-drives.sh` after network-online: regenerates any
     missing per-drive unit from `/etc/default/a20-drives.conf` and mounts
     every configured drive at `/mnt/<name>`, one retry, never blocks boot;
     the per-drive `a20-drive-<name>.service` units + their
     `/usr/local/bin/a20-drive-<name>.sh` wrappers are GENERATED on the
     device by the Drives page — only the empty 0600 conf ships)
   - helpers: `slstart.sh`, `slupdate.sh`, `ipissue.sh`, `wait-clock.sh`,
     `lms-setup.sh`, `music-card-mount.sh`, `a20-autostart.sh`,
     `jivelite-start.sh` (waits for an HDMI display, then `xinit` + Xorg on
     VT1; always exits 0 so systemd never marks a clean stop as failed),
     `wifi-country.sh` (image 11), `a20-backup.sh` (image 11),
     `a20-drives.sh` (image 12)
   - udev rule `95-music-card.rules` (mount/unmount on card insert/remove),
     tmpfiles entry for `/run/samba`, `/etc/default/squeezelite`,
     `/etc/default/lyrionmusicserver`, journald drop-in, empty
     `/etc/default/a20-drives.conf` (image 12, mode 0600, comment header —
     the Drives page appends one
     `type|name|target|user|pass|options` line per drive)
     `/etc/systemd/journald.conf.d/a20-volatile.conf` (image 11;
     `Storage=volatile` RAM journal)
   - version stamp `/etc/a20-image-version` (shown on the About page)
4. Merges Lyrion Media Server (`lms_extract/data.tar` + `lms_perl`), the
   Samba/exFAT/CIFS files (`img5_files`), the Xorg stack (`xorg_files.tar`,
   `lib/`→`usr/lib/`, `sbin/`→`usr/sbin/` remapped) and the Jivelite stage
   (`/opt/jivelite` with the bundled fbcon SDL renamed `*.fbcon`), creates
   runtime directories and enablement symlinks.
5. Writes `rootfs.tar.gz` (~356 MB).

## Step 2 — create the ext4 filesystem

```
python -c "open('rootfs.img','wb').truncate(1189085184)"
mke2fs.exe -F -t ext4 -b 4096 -d rootfs.tar.gz -L rootfs rootfs.img
```

290304 × 4 KiB blocks = 1,189,085,184 bytes. `-d` unpacks the tar directly
into the fresh filesystem — no loop mounts, no Linux required. (Pre-creating
the file avoids mke2fs asking about an existing image; the
`ext2fs_check_if_mount` warning about a missing mtab is harmless.)

## Step 3 — splice the bootloader

```
python build/build_final.py
```

The Olimex card layout starts the rootfs partition at offset 10 MiB; the first
10 MiB hold the MBR + U-Boot (SPL, FIT kernel loader). `build_final.py` copies
those first 10 MiB from the Olimex base image and appends the new rootfs,
producing `a20-micro-squeezelite.img` (1,199,570,944 bytes).

## Step 4 — write it to a card

- balenaEtcher, or Rufus in DD image mode (any card ≥ 2 GB).
- From Windows, elevated PowerShell: `flash_d5.ps1` (targets the USB SD/MMC
  reader: diskpart clean → raw write → SHA verify) and `verify_h.ps1`. These
  are not in the repo; any raw-image writer works.

## After flashing (optional)

Grow the rootfs to fill the card: **Expand rootfs** on the web UI Main page,
or over SSH as root:

```
echo ", +" | sfdisk -N1 -f /dev/mmcblk0 && resize2fs /dev/mmcblk0p1
```
