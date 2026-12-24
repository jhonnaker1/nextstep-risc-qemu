# nextstep-risc-qemu downloads

QEMU 11.1.4 with the patches from
[nextstep-risc-qemu](https://github.com/jhonnaker1/nextstep-risc-qemu), built
for macOS on Apple silicon (`-macos-arm64`), Linux on x86-64
(`-linux-x86_64`) or Windows on x86-64 (`-windows-x86_64`, a `.zip`). It runs
NEXTSTEP 3.3 RISC on an emulated HP 715 (PA-RISC), NEXTSTEP 3.3 RISC and
OPENSTEP 4.2 on a Sun SPARCstation 20, 10, 5 and 4, and SunOS 4.1.4 and most
Solaris releases from 2.1 to 9 on the SPARCstation 20. The repository's README
has the full notes and the tested versions.

| Folder | Contents |
| --- | --- |
| `bin/` | `qemu-system-sparc`, `qemu-system-hppa`, `qemu-img`; on Windows also their DLLs, and in `bin/share/` the firmware (what `share/qemu/` holds elsewhere), where QEMU on Windows looks for it |
| `lib/` | macOS: the libraries they need (from Homebrew), so nothing else has to be installed; Linux: the ones a desktop may lack (see below) |
| `share/qemu/` | firmware: QEMU's own, plus the patched `hppa-firmware-nextstep.img` (HP 715) and OpenBIOS (`openbios-sparc32-nextstep.elf`, also installed as QEMU's default `openbios-sparc32`, since QEMU's stock OpenBIOS doesn't start on the patched SS-5) |
| `scripts/` | `boot-715.sh` and `boot-ss20.sh` (Windows: `boot-715.ps1` and `boot-ss20.ps1`), which use the QEMU and firmware in this download |
| `licenses/` | licenses of QEMU, the firmware, this project and the bundled libraries |

Not included: NEXTSTEP, OPENSTEP or Solaris media, disk images, and Sun's
OpenBoot PROMs. You need your own.

## First start

**macOS:** the binaries are signed ad hoc, not notarized. If macOS blocks
them, remove the download's quarantine flag once:

```sh
xattr -dr com.apple.quarantine nextstep-risc-qemu-*-macos-arm64
```

**Linux:** built on Ubuntu 22.04, so it needs glibc 2.35 or newer (Ubuntu
22.04, Debian 12, Fedora 36 and later). It uses the system's GTK 3 for the
window, PulseAudio (or PipeWire's PulseAudio service) or ALSA for sound, and
glib; `lib/` has the rest. The scripts need `zsh` and `python3`:

```sh
sudo apt install zsh libgtk-3-0 libpulse0    # Debian/Ubuntu, if not there yet
```

The scripts use PulseAudio by default; `AUDIO=alsa` or `AUDIO=none` changes
that. The HP 715 opens a GTK window by itself; the SPARCstations need
`DISP=gtk`, as below.

**Windows:** 64-bit Windows 10 or 11. Unzip it anywhere; nothing needs
installing. The window uses SDL and the sound DirectSound (`$env:AUDIO =
'none'` for silence). The PowerShell scripts take the same settings as the
macOS/Linux ones, as environment variables. Install each system from its CD
first, onto a new disk (the sections below have the details):

```powershell
bin\qemu-img.exe create -f raw C:\path\to\ns33-hppa.img 2G
$env:ISO  = 'C:\path\to\NeXTSTEP-3.3-RISC.iso'
$env:DISK = 'C:\path\to\ns33-hppa.img'
powershell -ExecutionPolicy Bypass -File scripts\boot-715.ps1 cd     # then: ... disk
```

```powershell
bin\qemu-img.exe create -f raw C:\path\to\ns33-sparc.img 2G
$env:ISO  = 'C:\path\to\NeXTSTEP-3.3-RISC.iso'
$env:DISK = 'C:\path\to\ns33-sparc.img'
$env:ROM  = 'C:\path\to\ss20_v2.25_rom'     # or leave it out for OpenBIOS
$env:VGA  = 'tcx'; $env:GFX = '1024x768x24'
powershell -ExecutionPolicy Bypass -File scripts\boot-ss20.ps1
```

The QEMU monitor (HP 715) or the SPARC's serial console is in the
PowerShell window; on the SPARC, Ctrl-A C switches between the console and
the monitor and Ctrl-A X quits. The macOS/Linux scripts' file bridges
(`cmd.txt`, `mon.txt`, `kbd.py`) for scripting the guests aren't in the
Windows version. Windows may warn about an unsigned download the first time
a program runs.

The scripts change into `scripts/` and keep their logs, NVRAM files and
default disks there, so give `ISO=`, `DISK=` and `ROM=` as absolute paths.

## HP 715

```sh
# install from CD onto a new disk, then boot the disk
ISO=/path/to/NeXTSTEP-3.3-RISC.iso DISK=/path/to/ns33-hppa.img scripts/boot-715.sh cd
ISO=/path/to/NeXTSTEP-3.3-RISC.iso DISK=/path/to/ns33-hppa.img scripts/boot-715.sh disk
```

Create the disk first with `bin/qemu-img create -f raw /path/to/ns33-hppa.img 2G`.
The script uses the patched firmware automatically.

## SPARCstation 20

Create the disk first with `bin/qemu-img create -f raw /path/to/ns33-sparc.img 2G`.
Then start it with Sun's OpenBoot 2.25 PROM (`ROM=`), or without `ROM=` to use
the bundled OpenBIOS:

```sh
ISO=/path/to/NeXTSTEP-3.3-RISC.iso DISK=/path/to/ns33-sparc.img ROM=/path/to/ss20_v2.25_rom \
  VGA=tcx GFX=1024x768x24 DISP=cocoa scripts/boot-ss20.sh   # Linux: DISP=gtk
ISO=/path/to/NeXTSTEP-3.3-RISC.iso DISK=/path/to/ns33-sparc.img \
  VGA=tcx GFX=1024x768x24 DISP=cocoa scripts/boot-ss20.sh   # Linux: DISP=gtk
```

The SPARC script shows nothing unless `DISP=` is set (`cocoa` on macOS,
`gtk` on Linux). With Sun's PROM, at `ok` type `boot cdrom` to install; on the
first boot from disk type `setenv boot-device disk` and
`setenv diag-switch? false`. With OpenBIOS it boots the disk; to install, add
`OPENBIOS_BOOT=/iommu/sbus/espdma/esp/sd@6,0` to boot the CD, and leave it out
again once the CD stage is done.

The SS-5, SS-10 and SS-4 take `MACH=SS-5`, `MACH=SS-10` or `MACH=SS-4` with
their own PROM (`ROM=`) and NVRAM file (`NVRAM=`). The SS-5 and SS-4 also need
`MEM=256` or less, since the script's default is 512. Solaris and SunOS need the settings described in the
repository's README.

## Source

`BUILD-INFO.txt` names the repository commit this was built from. The source
is QEMU 11.1.4 (https://download.qemu.org/qemu-11.1.4.tar.xz) with the
repository's `patches/` applied; the release also has the patched source
tree as a download.
