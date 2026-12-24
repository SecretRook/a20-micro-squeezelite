# Building the image from source

The build runs on Windows (it was developed there) and is fully scripted.
It produces `a20-micro-squeezelite.img` (~1.2 GB) in three steps.

## Prerequisites

| Tool | Used for | Where |
|---|---|---|
| Python 3.10+ with `pytsk3` (`pip install pytsk3`) | reading the Olimex rootfs out of the base image | pip |
| `mke2fs.exe` (e2fsprogs 1.47.x Windows build) | creating the ext4 rootfs and unpacking the tar into it | e2fsprogs for Windows |
| Git for Windows (`bash.exe`) | `sh -n` syntax checks of the web UI | git-scm.com |
| Olimex base image `A20-OLinuXino-bookworm-minimal-20261125-115700.img` | the rootfs source | [Olimex wiki](https://www.olimex.com/wiki/A20-OLinuXino-MICRO) |
| squeezelite 2.0.0 armhf binary | the player | [Ralphy's SourceForge builds](https://sourceforge.net/projects/lmsclients/files/squeezelite/) |
| piCorePlayer 11.1.0 stylesheets (`piCorePlayer.css`, `pCP_widths.css`, `Dark.css`) | web UI look | [pCP](https://www.picoreplayer.org) |

Paths are set at the top of `build/build_tar.py` (`WORK`, `IMG`, `SQ`,
`PCP_ASSETS`, `WEB`) — adjust them to where you put the files.

## Step 1 — build the rootfs overlay

```
python build/build_tar.py
```

What it does:

1. Opens the Olimex base image with pytsk3 and **walks the entire rootfs**
   into a tar archive.
2. Applies patches:
   - `/etc/shadow` — root password hash (default `a20micro`)
   - `/etc/ssh/sshd_config` — `PermitRootLogin yes`, `PasswordAuthentication yes`
   - `/etc/modules` — force-loads `sun4i-codec` (the analog codec)
   - `/etc/fstab` — points root at `/dev/mmcblk0p1` (the Olimex image's UUID
     vanishes when mke2fs makes the new rootfs; without this, root mounts
     read-only and every config save silently fails)
   - `/boot/uEnv.txt` — `boot_config=config-4614`. **This is the important
     one**: the A20-MICRO has no detection EEPROM, so U-Boot falls back to the
     LIME FIT configuration, whose device-tree has the analog codec *disabled*
     — no sound card at all. Forcing the MICRO config fixes audio.
3. Adds the overlay: web UI (`/var/www/squeezelite/...`), systemd units
   (`squeezelite.service`, `squeezelite-web.service`, `ipshow.service`),
   `slstart.sh`, `slupdate.sh`, `ipissue.sh`, and the version stamp
   `/etc/a20-image-version`.
4. Writes `rootfs.tar.gz` (~282 MB).

## Step 2 — create the ext4 filesystem

```
mke2fs.exe -F -t ext4 -b 4096 -d rootfs.tar.gz -L rootfs rootfs.img 290304
```

290304 × 4 KiB blocks = 1,188,957,184 bytes. `-d` unpacks the tar directly
into the fresh filesystem — no loop mounts, no Linux required.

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
- From the build PC, elevated PowerShell: `flash_d5.ps1` (targets the USB
  SD/MMC reader, diskpart clean → raw write → SHA verify) and `verify_h.ps1`.

## After flashing (optional)

Grow the rootfs to fill the card (over SSH as root):

```
echo ", +" | sfdisk -N1 -f /dev/mmcblk0 && resize2fs /dev/mmcblk0p1
```

or press **Expand rootfs** on the web UI Main page.
