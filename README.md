# NEXTSTEP 3.3 RISC and OPENSTEP 4.2 on QEMU

Patches for [QEMU](https://www.qemu.org/) 11.1.4, and
[ready-built downloads](#downloads) for macOS, Linux and Windows, that run
NeXT's RISC systems to the desktop, with sound and networking:

| Machine | QEMU | Runs |
|---|---|---|
| **HP 9000/715** (PA-RISC) | `qemu-system-hppa -M 715` | NEXTSTEP 3.3 |
| **Sun SPARCstation 20** | `qemu-system-sparc -M SS-20` | NEXTSTEP 3.3, OPENSTEP 4.2, SunOS 4.1.4, Solaris 2.1, 2.2, 2.5.1, 2.6, 7, 8 and 9 |
| **Sun SPARCstation 10** | `qemu-system-sparc -M SS-10` | NEXTSTEP 3.3, OPENSTEP 4.2 (the SS-20's disks) |
| **Sun SPARCstation 5** | `qemu-system-sparc -M SS-5` | NEXTSTEP 3.3, OPENSTEP 4.2 (the SS-20's disks), SunOS 4.1.4, Solaris 2.3 and 2.4 |
| **Sun SPARCstation 4** | `qemu-system-sparc -M SS-4` | NEXTSTEP 3.3, OPENSTEP 4.2 (the SS-20's disks) |

These are the combinations that were tested. SunOS and Solaris were mostly
tested only as far as booting to their login; see [Running](#running).

This is a personal fork, published as a patch set. It is **not** an upstream
QEMU submission. See [About these patches](#about-these-patches).

## Status

The two main machines; for the SS-10, SS-5 and SS-4 see the tips under
[Running](#running).

| | HP 715 | SPARCstation 20 |
|---|---|---|
| Install from CD | yes | yes |
| Boot to the desktop | yes | yes |
| Graphics | Artist, 1024 × 768 × 24 by default (`WIDTH=`/`HEIGHT=` up to 2048 × 1536); 256 colours and greyscale also work (Configure.app: RGB:256/8 or BW:8) | TCX (S24), 1024 × 768 × 24 or 1152 × 900 × 24 (`GFX=`) |
| Keyboard and mouse | PS/2 | Sun Type 5 and Sun mouse |
| Ethernet | i82596; ping works | Lance; ping works |
| Sound | Harmony, works | DBRI + CS4215, works |
| CPU | QEMU's default | SuperSPARC-II by default; `-cpu TI-SuperSparc-40`, `-50`, `-51` and `-60` also boot (not `-61`) |
| Memory | 256 MB by default (`MEM=`) | 512 MB by default (`MEM=`; 256 MB also tested) |
| Firmware | patched SeaBIOS-hppa | Sun OBP 2.25, or the free OpenBIOS (patched) |

### Known problems

- **HP 715 sound:** recording is not emulated.
- **HP 715 gdb:** single-stepping works, but `next` off the end of `main` (back into crt0) never returns; interrupt it with Ctrl-C.
- **Dates after 1999:** stock NEXTSTEP 3.3 can't set or keep a year past 1999 (Preferences falls back to 1995, and the kernel warns about a "preposterous time" in the clock). This is a NEXTSTEP bug, not a QEMU one. NeXT's RISC User Patch 3 fixes it; both machines run with it installed, and the date survives reboots. On the HP 715, User Patch 3 also needs `hppa/09-hppa-fpu-ccr-trap.patch`.
- **SS-20 with `-cpu TI-SuperSparc-61`:** NEXTSTEP's boot stops with "Unsupported module type: IMPL=0x0 VERS=0x1". QEMU's 61 differs from its 51 only in the CPU version number (4 instead of 0); use `-cpu TI-SuperSparc-51` instead, since QEMU doesn't emulate clock speed.
- **Solaris 2.1 install:** one run (of several) stopped with "Data Access Error … while interrupts disabled" just after the IP address was entered; it didn't happen again, and the cause is unknown.
- **SPARC sound:** recording is not emulated (the DBRI and CS4231 emulations have no input path; CS4231 capture returns silence).
- **Linux and Windows downloads:** they pass automated checks (register-level tests, and each machine's firmware starting), but nobody has reported on running a guest with them on a real desktop yet. Guests are tested on macOS.

## Patches

All patches apply with `patch -p1` to an unmodified `qemu-11.1.4` tree, in
the order below.

### All machines (`patches/common/`)

| Patch | What it does |
|---|---|
| `01-qemu-timer-submillisecond.patch` | On macOS, wait accurately for timers due in under a millisecond, so short emulated hardware delays (such as the 200 µs SCSI interrupt delay) aren't stretched to a millisecond or more |
| `02-ptimer-wrap-on-late-read.patch` | New `PTIMER_POLICY_WRAP_ON_LATE_READ`: a periodic timer read after it expired, but before QEMU ran its tick, returns where the counter would be instead of 0. Used by the SS-20 timer (next section). |
| `03-nextstep-risc-qtests.patch` | Tests only: `tests/qtest/nextstep-risc-test`, register-level checks of patches hppa/02, 04, 07 and sparc/03, 06, 14-15, 21, 24 (see Testing) |

### HP 715 (`patches/hppa/`)

| Patch | What it does |
|---|---|
| `01-seabios-hppa-bootin-align.patch` | SeaBIOS-hppa firmware: allow boot reads aligned to the device block size instead of 2 KB (NEXTSTEP's loader reads 1 KB UFS fragments from 512-byte-sector disks). Needs the firmware rebuilt. |
| `02-lasi-ncr710-mirror.patch` | LASI SCSI register mirror |
| `03-ncr53c710-nextstep.patch` | NCR 53C710 SCSI behavior NEXTSTEP depends on |
| `04-hppa-cmd-global-reset.patch` | Reboot through `COMMAND_GLOBAL` |
| `05-artist-nextstep.patch` | Artist graphics: FIFO status, NeXT's RGB bitmap mode (0xbba0), direct-color display |
| `06-i82596-nextstep.patch` | i82596 Ethernet: PORT command decode, flexible-mode TCB data, throttling no longer blocking TX/RX, IRQ dropped on acknowledge |
| `07-lasi-harmony-audio.patch` | LASI interrupt acknowledge and re-delivery, plus Harmony audio emulation (4 KB buffers via PNXTADD, u-law, A-law and 16-bit) |
| `08-hppa-nextstep-idle.patch` | NEXTSTEP's idle loop polls its soft-interrupt word and run queues without ever halting. QEMU recognizes the loop's instructions and halts until the next interrupt (one full pass after each wake-up), so an idle desktop uses about 6% of a host core instead of 88%. Matches both the 3.3 kernel and the User Patch 3 kernel |
| `09-hppa-fpu-ccr-trap.patch` | A floating-point instruction raises the assist emulation trap while the FPU is disabled in the CCR (cr10). The User Patch 3 kernel switches FPU state lazily and relies on that trap; without it processes saw each other's FP registers and Workspace failed at login ("Try to save changes to files in other applications before logging out") |
| `10-artist-24bit-and-blits.patch` | Artist graphics for the User Patch 3 WindowServer: keeps a 24-bit copy of the screen so NEXTSTEP's RGB:888/32 mode shows true color (the real 8-plane Artist, and QEMU before this, reduce it to 256 colors); takes RGB-mode fill colours from TRANSFER_DATA (the desktop was navy 0x000055 instead of 0x555577); adds the block-move source trigger (0x100b08) it uses to move windows; and makes the drawing-state registers (bitmap access, colors, plane mask, raster op) readable, since it saves and restores them. Without the last two, moved windows lost their contents and left copies behind |
| `11-harmony-volume-mute.patch` | HP 715 sound volume: applies the Harmony GAINCTL output attenuation (left bits 6-11, right bits 0-5, 1.5 dB steps) and mutes when the driver turns all outputs off (bits 25-27), so NEXTSTEP's volume, balance and mute work |
| `12-hppa-recovery-counter.patch` | ostrich's recovery counter (their 0030), merged with patches 08 and 09: CR0 counts down while PSW R is set and raises the recovery-counter trap, which NEXTSTEP uses for `PT_STEP`. gdb's `stepi`, `next`, `step` and stepping over calls now work; before, the first step ran the program to its end. Known issue: `next` off the end of `main` into crt0 never returns (Ctrl-C, then `kill`) |
| `13-artist-8bit-modes.patch` | Artist graphics in NEXTSTEP's 8-bit modes (RGB:256/8, BW:8): a reset leaves patch 10's 24-bit mode, so after switching in Configure.app and restarting, colours go through the colour map again (they came out wrong); and bitmap access 0x1360, which NEXTSTEP uses a byte at a time to save and restore the screen under the pointer, can be read and writes only the pixels addressed (whole-word writes left black pointer trails) |

### SPARCstation 20, 10, 5 and 4 (`patches/sparc/`)

| Patch | What it does |
|---|---|
| `01-esp-irq-delay.patch` | ESP SCSI: delay the completion interrupt by 200 µs (`QEMU_ESP_IRQ_DELAY_US`) |
| `02-scsi-disk-mode-page0.patch` | Answer MODE SENSE page 0 for every disk, which stops NEXTSTEP's "Illegal request; FATAL … Mode Sense" messages |
| `03-m48t59-nvram-backing-file.patch` | Optional file-backed NVRAM for the M48T59/M48T08 (used by the next patch) |
| `04-sun4m-ss20-nextstep.patch` | SS-20 board: CPU-module (MXCC) registers, TCX at its standard address, DBRI identity FCode (`intr` in the kernel's 0x30 + PIL encoding), DBRI device wiring, persistent NVRAM from `-drive if=mtd` |
| `05-sun4m-dbri-audio.patch` | New `sun4m-dbri` device: DBRI (T7259) command queue, pipes, interrupt queue and DMA, with a CS4215 codec. Output goes to a QEMU audio backend. Includes 22.5 dB of make-up gain, because NEXTSTEP's loudest setting is −22.5 dB at the codec (`DBRI_GAIN_OFFSET` changes it), and drops an interrupt line nobody claims after 20 ms. |
| `06-tcx-1152x900-and-overlapping-blits.patch` | TCX: 1152×900 under the Sun ROM (`GFX=1152x900x24`), and overlapping blits that no longer corrupt pixels. `TCX_HIDE_8BIT=1` hides the `tcx-8-bit` property for OPENSTEP; NEXTSTEP 3.3 needs it left on, or it draws with only 4 bits per color channel. |
| `07-slavio-timer-late-read.patch` | The sun4m timers use the new ptimer policy. NEXTSTEP's kernel times a busy loop against the processor counter at boot; when a read caught the counter "frozen" at a late tick, it kept doubling its loop count until it overflowed to 0, every short `DELAY()` became a no-op, and the boot hung at "Resetting SCSI Bus" / "Registering: sc0" |
| `08-sun4m-tcx-nextstep-alias.patch` | NEXTSTEP's boot loader and kernel address the TCX the SS-5 way (SBus slot number as the physical space, then space 0), which is empty on an SS-20. QEMU now also answers there, so the graphical startup panel works and an unattended boot no longer stops with "Data Access Error". The space-0 copy is added only when RAM is 512 MB or less. |
| `09-sparc-nextstep-idle.patch` | NEXTSTEP's idle loop polls the run queues without ever halting the CPU. QEMU recognizes the loop's instructions and halts until the next interrupt (one full pass after each wake-up), so an idle desktop uses about 4% of a host core instead of 100% |
| `10-dbri-sbus-level-4.patch` | The DBRI interrupts at SBus level 4 (PIL 7) instead of 6 (PIL 11). NEXTSTEP's `IOSendInterrupt()` silently drops the message when called above IPL 10, so at PIL 11 the audio thread never heard that a buffer had finished: it timed out and played the sound again for about 6 s. Real hardware uses level 5, which clashed with the TCX here; `QEMU_DBRI_SBUS_LEVEL` picks another level |
| `11-pcnet-loopback-length.patch` | LANCE loopback frames come back at the length sent. QEMU padded them to the 60-byte Ethernet minimum, so the OBP `test net` self-test failed with "expected 36, observed 64"; all four loopback tests now pass. Normal traffic is unchanged |
| `12-dbri-fcode-fixed-reg.patch` | The DBRI FCode gives its registers as slot offset 0x10000 instead of the probe address + 0x10000, so the node is the same whichever address the firmware probed the PROM at (Sun OBP: 0, OpenBIOS: 0x1000). Patch 18 makes that offset follow the board's DBRI address (still 0x10000 on the SS-20) |
| `13-microsparc-ii-pte-mask.patch` | ostrich's 0025, unchanged: the microSPARC II (SS-5 CPU) ignores PTE bits 31:27, as its manual specifies. NEXTSTEP's boot loader sets them when it maps the TCX; without this the SS-5 stops with "Data Access Error" when the `boot:` countdown ends. Other CPU models are unchanged |
| `14-sun4m-ss10-onboard-devices.patch` | SS-10 board: the same VSIMM register addresses, parallel port and DBRI as the SS-20. The shared OpenBoot 2.25 code probes the VSIMM addresses as memory banks 4-7, so without them POST stops at "Probing Memory Bank #4 Data Access Error"; without the parallel port and DBRI the NEXTSTEP kernel panics in `sbus_attach` ("Data access exception"). Patch 18 moves the SS-10's DBRI to where its ROM looks for it |
| `15-sun4m-ss4-afx-tcx-vram.patch` | SS-4 board: the SS-5's AFX register and IOMMU padding, and 2 MB of TCX memory (other machines keep 1 MB). OpenBoot 2.20 probes the AFX and writes 1 MB into the TCX's 8-bit plane; without them it prints "Data Access Error" and stops at `ok` |
| `16-cs4231-apc-audio.patch` | SS-4 and SS-5 sound: a CS4231 codec and APC DMA model replace QEMU's register stub (8-bit, µ-law, A-law and 16-bit, mono or stereo, at the codec's rate; output volume and mute; output to `-audiodev` id `snd0`). The interrupt moves to SBus level 5 (PIL 9), the level the ROMs put in the node's `intr`; NEXTSTEP dispatches by that value |
| `17-tcx-fcode-sbus-level-7.patch` | QEMU's TCX FCode also claimed SBus level 5. NEXTSTEP keeps one handler per level, so the TCX driver got the sound chip's interrupt, couldn't clear it, and the SS-5 froze on the first beep. The FCode is patched to level 7 as it loads (QEMU's TCX raises no interrupts) |
| `18-sun4m-ss10-dbri-slot-f.patch` | SS-10 sound: its OpenBoot 2.25 reads the DBRI's FCode at SBus slot f offset 0 and its registers at f,8010000, not the SS-20's e,0 and e,10000, so with the DBRI at the SS-20's place it built no sound node. The SS-10's DBRI moves there; the SS-20 is unchanged |
| `19-sun4m-ss4-afx-cs4231.patch` | SS-4 sound: OpenBoot 2.20 creates its `SUNW,CS4231` node only if the first byte at the AFX address is non-zero, so the SS-4's AFX now reads 0xff there (the SS-5's stays 0). The SS-4 also needs the NVRAM change below |
| `20-sun4m-ecc-empty-simm-slots.patch` | SS-10 and SS-20 with less than 512 MB: their OpenBoot probes all eight SIMM slots (the first 512 MB), and QEMU made the empty ones trap, so POST stopped with "Data Access Error" and a black screen. Empty slots now read as zero, as on machines without ECC. Tested: SS-20 with 256 MB |
| `21-ledma-dvma-base-reset.patch` | Solaris 2.1/2.2: the Ethernet DMA's base-address register, which supplies the top byte of the LANCE's 24-bit addresses, resets to the DVMA base (0xff000000) instead of 0. These releases never set it, so their LANCE rings went to unmapped IOMMU addresses: the `le` driver hung after "Configuring the /dev directory", or IOMMU errors crashed the kernel. NEXTSTEP is unaffected (its 16 MB DVMA window ignores the top byte) |
| `22-srmmu-kernel-context-fallback.patch` | Solaris 2.1/2.2: a kernel-mode access to a kernel address (0xf0000000 and up) that fails in another process's context uses the kernel context's supervisor-only mapping. These kernels switch briefly to a context with no kernel mappings to flush it; a real SuperSPARC keeps the kernel's entries in its TLB, but QEMU flushes its TLB on every context switch, so the boot stopped with "Trap 0x21 … while interrupts disabled" |
| `23-scsi-cd-read-retry-changeable.patch` | Solaris 2.1/2.2: the CD reports the read retry count (mode page 1) as changeable. Their `sd` driver sets it to 0 when it opens the CD and gave up on the root file system when QEMU refused |
| `24-mxcc-stream-ready.patch` | SunOS 4.1.4, Solaris 8 and 9: the SuperSPARC's MXCC stream source and destination registers read back with the ready bit (bit 63) set; the stream data and error registers read back too. QEMU finishes a stream copy as soon as it is started, but read these registers as 0, so kernels that wait for the ready bit after each block copy hung on the SS-20 right after loading |

### OpenBIOS for the SS-20 (`patches/openbios/`)

These patch QEMU's bundled OpenBIOS (`roms/openbios`) so the SS-20 can boot
NEXTSTEP without Sun's PROM. Stock OpenBIOS loads NEXTSTEP's boot loader, which
then crashes when it starts loading the kernel.

| Patch | What it does |
|---|---|
| `01-sparc32-honor-romvec-io-mapping-hints.patch` | By ostrich ([openstep-qemu](https://github.com/ostrich/openstep-qemu) 0001). Treats the romvec map address as a hint. NEXTSTEP's boot loader asks for a mapping at hint 0, and stock OpenBIOS's failed fixed reservation overwrote the loader's own pages |
| `02-sparc32-use-bypass-accesses-for-fw-cfg.patch` | By ostrich (0002). Reaches QEMU's configuration device through the bypass ASI. Needed on the SS-5's microSPARC-II; harmless on the SS-20 |
| `03-sbus-ss20-dbri-probe.patch` | Adds SBus slot 14 (0xe) to the SS-10/20 ranges and probes the on-board DBRI's FCode PROM at `e,1000`, as Sun's OBP does, so NEXTSTEP finds Sun Audio. Also widens the unit-address buffer, which cut `e,1000` to `e,100` |
| `04-build-on-64-bit-arm-hosts.patch` | Build fix: `switch-arch` mapped `arm64` (Apple silicon) to 32-bit `arm`, so the host Forth bootstrap truncated pointers and crashed building `bootstrap.dict` |

## Downloads

[Releases](https://github.com/jhonnaker1/nextstep-risc-qemu/releases) has
ready-built downloads for macOS on Apple silicon, Linux on x86-64 and Windows
on x86-64, all built by GitHub Actions. Each has QEMU with every patch here,
the patched SeaBIOS-hppa and OpenBIOS firmware, the libraries it needs (on
Linux, GTK, PulseAudio and glib come from the system), and the launch scripts. See [docs/bundle.md](docs/bundle.md) for using it and
[docs/release.md](docs/release.md) for how it is made. Guest media and Sun's
PROMs are not included.

## Building

In a clone of this repository, with `qemu-11.1.4.tar.xz` from
[download.qemu.org](https://download.qemu.org/qemu-11.1.4.tar.xz) in it (on a
Mac, use `make -j"$(sysctl -n hw.ncpu)"`):

```sh
tar xf qemu-11.1.4.tar.xz
cd qemu-11.1.4
for p in ../patches/common/*.patch ../patches/hppa/*.patch ../patches/sparc/*.patch ../patches/openbios/*.patch; do patch -p1 < "$p"; done
./configure --target-list=hppa-softmmu,sparc-softmmu
make -j"$(nproc)"
```

The HP 715 also needs the patched firmware: rebuild `roms/seabios-hppa` with
an `hppa-linux-gnu-` cross compiler (step 3 of
[docs/release.md](docs/release.md) has the commands) and pass the resulting
`hppa-firmware.img` to `boot-715.sh` as `FW=`.

To run the SS-20 without Sun's PROM, build the patched OpenBIOS. It needs a
`sparc-linux-gnu-` (or `sparc-elf-`) cross gcc and `toke` from
[fcode-utils](https://github.com/openbios/fcode-utils) on the `PATH`:

```sh
cd roms/openbios
./config/scripts/switch-arch sparc32
make
# result: obj-sparc32/openbios-builtin.elf
```

## Testing

- `tests/qtest/nextstep-risc-test` (from `patches/common/03`): register-level
  checks (ten tests) with no guest needed, each failing on unpatched QEMU.
  GitHub Actions runs them with QEMU's own SPARC and HPPA tests on every
  change; locally: `make check-qtest-sparc check-qtest-hppa` (QEMU's SPARC
  tests need the patched OpenBIOS in place of
  `build/qemu-bundle/usr/local/share/qemu/openbios-sparc32`, see
  [docs/release.md](docs/release.md)).
- [docs/regress.md](docs/regress.md): `scripts/regress.py` boots your own
  disks hidden (with `-snapshot`), types `-v` at `boot:` and checks the
  screen and serial console for the login panel or prompt, on every machine.

## Running

You need your own copies of:

- the NEXTSTEP 3.3 RISC CD image,
- for the SS-20, either a SPARCstation 20 OpenBoot 2.25 PROM image, or the
  patched OpenBIOS built above,
- for the SS-5, a SPARCstation 5 OpenBoot PROM image (tested: 2.15),
- for the SS-10, a SPARCstation 10 OpenBoot PROM image (tested: 2.25),
- for the SS-4, a SPARCstation 4 OpenBoot PROM image (tested: 2.20).

None of these is included (the downloads do include the patched OpenBIOS).

The scripts change into `scripts/` and keep their logs, NVRAM files and
default disks there, so give every path (`QEMU=`, `ISO=`, `DISK=`, `ROM=`,
`FW=`) in full. In a [download](#downloads) leave out `QEMU=`, `FW=` and
`OPENBIOS=`: the scripts use the bundled ones. Create the disks first:

```sh
B=$PWD/qemu-11.1.4/build      # the folder with the programs you built
$B/qemu-img create -f raw /path/to/ns33-hppa.img 2G
$B/qemu-img create -f raw /path/to/ns33-sparc.img 2G
export ISO=/path/to/NeXTSTEP-3.3-RISC.iso
```

```sh
# HP 715: first boot from CD to install, then from disk
QEMU=$B/qemu-system-hppa DISK=/path/to/ns33-hppa.img FW=/path/to/hppa-firmware.img scripts/boot-715.sh cd
QEMU=$B/qemu-system-hppa DISK=/path/to/ns33-hppa.img FW=/path/to/hppa-firmware.img scripts/boot-715.sh disk
# HP 715, trying changes on a qcow2 overlay so the raw disk stays as it is
$B/qemu-img create -f qcow2 -b /path/to/ns33-hppa.img -F raw /path/to/try.qcow2
QEMU=$B/qemu-system-hppa DISK=/path/to/try.qcow2 DISKFMT=qcow2 FW=/path/to/hppa-firmware.img \
  scripts/boot-715.sh disk

# The Sun machines; on Linux use DISP=gtk
export QEMU=$B/qemu-system-sparc DISK=/path/to/ns33-sparc.img VGA=tcx GFX=1024x768x24 DISP=cocoa
# SS-20
ROM=/path/to/ss20_v2.25_rom scripts/boot-ss20.sh   # or with GFX=1152x900x24
# SS-5, booting the SS-20's NEXTSTEP disk (the SS-5 and SS-4 take at most MEM=256)
ROM=/path/to/ss5.bin MACH=SS-5 MEM=256 NVRAM=ss5-nvram.bin scripts/boot-ss20.sh
# SS-10, booting the SS-20's NEXTSTEP disk
ROM=/path/to/ss10_v2.25.rom MACH=SS-10 NVRAM=ss10-nvram.bin scripts/boot-ss20.sh
# SS-4, booting the SS-20's NEXTSTEP disk
ROM=/path/to/ss4.bin MACH=SS-4 MEM=128 NVRAM=ss4-nvram.bin scripts/boot-ss20.sh
# SS-20 with OpenBIOS instead of Sun's PROM
OPENBIOS=/path/to/openbios-builtin.elf scripts/boot-ss20.sh
```

Both scripts use CoreAudio on macOS and PulseAudio (which PipeWire also
serves) on Linux; `AUDIO=` changes that (e.g. `alsa` or `none`). The HP 715
script opens a Cocoa or GTK window by itself; the Sun script shows nothing
unless `VGA=` and `DISP=` are set. On Linux they need `zsh`. On Windows, use
`boot-715.ps1` and `boot-ss20.ps1`, which take the same settings as
environment variables (see [docs/bundle.md](docs/bundle.md)).

Tips:

- **HP 715:** after the NetInfo fix below, it boots to the desktop on its
  own. Before it, the graphical startup seemed to stall: it was waiting,
  hidden behind the startup panel, for `c` at the NetInfo prompt (boot with
  `-v` to see it).
- **SS-20:** `boot-ss20.sh` keeps the ROM's settings in `ss20-nvram.bin`
  (`NVRAM=` to change). On the first boot, at `ok`, type
  `setenv boot-device disk` and `setenv diag-switch? false`; after that it
  boots from the disk by itself, and with no key typed at `boot:` it goes
  on to the desktop through the graphical startup panel.
- **SS-20 with OpenBIOS:** boots an installed disk to the desktop, with
  sound and networking, and installs NEXTSTEP from CD onto a blank disk.
  It boots by full device path (OpenBIOS's `disk` alias means SCSI target 0):
  the disk by default, the CD with
  `OPENBIOS_BOOT=/iommu/sbus/espdma/esp/sd@6,0`. It uses no NVRAM file, since
  a saved `boot-command` would override the one the script passes. After the
  CD stage says "Press Return to restart", press Return, quit QEMU at the
  OpenBIOS banner, and start again without `OPENBIOS_BOOT`. Keep
  `QEMU_ESP_IRQ_DELAY_US` (the script sets it): without it the SCSI interrupt
  races its driver and the boot hangs.
- **CD at SCSI target 6:** the script puts the CD at target 6, where Sun's
  ROM (`cdrom` alias) and a real Sun expect it, under OpenBIOS too
  (`CDUNIT=` to change). It is attached with
  `-device scsi-cd`, so QEMU adds no empty default CD-ROM at target 2.
  NEXTSTEP numbers SCSI disks in target order, so the hard disk at target 3
  is `sd0` and root in `/etc/fstab` is `/dev/sd0a`. Disks set up with the
  CD at target 2 (earlier versions of this script) have
  `/dev/sd1a`: change that line to `sd0a`, or run them with `CDUNIT=2`.
  To swap CDs from the QEMU monitor: `change cd FILE`. Fresh installs need
  no `fstab` change: tested with NEXTSTEP 3.3 under OpenBIOS and OPENSTEP
  4.2 under Sun's ROM.
- **Fresh install with the CD at target 2 (`CDUNIT=2`):** the installer
  writes `/dev/sd0a` (the CD) as root in `/private/etc/fstab`, but the hard
  disk is `sd1`. Root then
  stays read-only, and startup stalls in every service that writes to disk.
  Change the line to `/dev/sd1a / 4.3 rw,noquota,noauto 0 1` before the
  second stage: in single-user mode (`-s` at `boot:`, then
  `mount -o rw,remount /dev/sd1a /`), or by editing those bytes in the disk
  image with QEMU stopped.
- **OPENSTEP 4.2 on the same SS-20:** the 4.2 User CD installs with Sun's ROM
  (OpenBIOS untested). Pass the CD as `ISO=` and a new `DISK=` (and a separate
  `NVRAM=` copy to keep your NEXTSTEP settings). At `ok`, type `boot cdrom`.
  After the CD stage the ROM boots the disk by itself. With the CD at target
  6 the installer's `/dev/sd0a` is right as it stands (with `CDUNIT=2`, fix
  `fstab` as described above).
- **Solaris on the same SS-20:** Solaris 2.5.1, 2.6 and 7 disks installed
  at SCSI target 0 boot to login and OpenWindows with the patched QEMU and
  OpenBIOS. Pass `DISKUNIT=0 DISKFMT=qcow2` (for qcow2 images) and
  `OPENBIOS_BOOT=/iommu/sbus/espdma/esp/sd@0,0`; add `-snapshot` to leave
  the image unchanged. At target 3 the kernel loads, then hangs looking for
  its root disk. Solaris 2.5.1 printed a few "processor level 12 onboard
  interrupt not serviced" warnings at login; Solaris kept running. Sun's ROM boots
  them too (`DISKUNIT=0`, `boot disk0` at `ok`), as long as the kernel lies
  in the first 2 GB of the disk: OBP 2.x can't read further, and a Solaris 7
  disk with a 5.4 GB root slice stops with "boot: cannot open kernel/unix"
  (as it would on a real SS-20). OpenBIOS has no such limit.
- **Solaris 2.1 and 2.2 on the same SS-20:** both install from CD and run
  OpenWindows with Sun's ROM and patches 21-23. They have no TCX driver, so
  use the cgthree (`VGA=cg3`, which QEMU shows at 1024 × 768), and
  `-cpu "TI SuperSparc 51"`. Install onto a disk that already has a Sun label
  (a blank image fails); give the CD 512-byte blocks and Sun-style mode pages
  with `-global scsi-cd.physical_block_size=512
  -global scsi-cd.quirk_mode_page_vendor_specific_apple=on
  -global scsi-cd.quirk_mode_page_set_block_size=on`; and use an NVRAM with
  `diag-switch?` false (a copy of the NEXTSTEP one works), since a network
  boot attempt leaves the LANCE running into the kernel. At `ok`, type
  `boot cdrom` to install; afterwards the ROM boots the disk. In menus,
  Ctrl-N and Ctrl-P move when the arrow keys don't. Network settings as for
  NEXTSTEP: 10.0.2.15, netmask 255.255.255.0, no name service. The installer
  sets no router: add it as root with `route add default 10.0.2.2 1` (lost on
  reboot). `/usr/sbin/ping 10.0.2.2` then answers "alive". Sound works through the DBRI (`cat
  /usr/demo/SOUND/sounds/*.au > /dev/audio`).

  ```sh
  QEMU=$B/qemu-system-sparc ROM=/path/to/ss20_v2.25_rom ISO=/path/to/solaris_2.1_sparc.iso \
    DISK=/path/to/sol21.qcow2 DISKFMT=qcow2 NVRAM=sol21-nvram.bin VGA=cg3 DISP=cocoa \
    QEMU_ESP_IRQ_DELAY_US=0 scripts/boot-ss20.sh -cpu "TI SuperSparc 51" \
    -global scsi-cd.physical_block_size=512 \
    -global scsi-cd.quirk_mode_page_vendor_specific_apple=on \
    -global scsi-cd.quirk_mode_page_set_block_size=on
  ```
- **SunOS 4.1.4, Solaris 8 and 9 on the same SS-20** boot to login (SunOS)
  and the CDE login (8, 9) with Sun's ROM and patch 24, from disks installed
  elsewhere. SunOS's disk is at target 3 and boots by itself (`DISKFMT=qcow2`,
  `VGA=cg3` or none); the Solaris disks were installed at target 0
  (`DISKUNIT=0`, `VGA=tcx`): type `boot disk0` at `ok`. Solaris 2.3 and
  2.4 disks installed on an SS-5 boot on `MACH=SS-5` (OBP 2.15, 256 MB) the
  same way; on the SS-20 they can't find their devices, since Solaris records
  the machine's device paths at install time. SunOS 4.1.4 also boots on the SS-5.
- **Solaris 2.4 and 2.5.1 CDs:** the kernel can't mount these from a CD drive
  (it does the same on unpatched QEMU). Attach the image as a second hard disk
  too, at target 1, and type `boot disk1:d` at `ok`. `snapshot=on` keeps the
  image unchanged. The script still attaches it as a CD, which needs 512-byte
  blocks, or 2.5.1 stops with esp errors on the SS-20. Tested as far as the
  installer's first screen: 2.5.1 on the SS-20 and 2.4 on the SS-5
  (`MACH=SS-5 MEM=256`, with its own ROM and NVRAM).

  ```sh
  CD=/path/to/solaris_2.5.1_sparc.iso
  QEMU=$B/qemu-system-sparc ROM=/path/to/ss20_v2.25_rom ISO=$CD \
    DISK=/path/to/sol251.qcow2 DISKFMT=qcow2 DISKUNIT=0 NVRAM=sol251-nvram.bin \
    VGA=tcx DISP=cocoa QEMU_ESP_IRQ_DELAY_US=0 scripts/boot-ss20.sh \
    -drive file=$CD,format=raw,if=scsi,bus=0,unit=1,snapshot=on \
    -global scsi-cd.physical_block_size=512
  ```
- **Router for Solaris 2.3 to 2.6:** with a static address the installer
  doesn't set one for QEMU's user networking. Before the first reboot, with
  the new system still mounted on `/a`, type in the installer's root shell:

  ```sh
  echo 10.0.2.2 > /a/etc/defaultrouter
  ```

  On an installed system, write `/etc/defaultrouter` as root and reboot.
  Solaris 9 can use DHCP instead.
- **SS-5:** use its own `NVRAM=` file; the SS-20's is rejected ("Incorrect
  configuration checksum") and reset to defaults. With the defaults,
  `diag-switch?` is true and the ROM tries a network boot first. That
  leaves the LANCE polling memory through the IOMMU, whose level-15 errors
  then overflow the NEXTSTEP kernel stack (QEMU stops with "Trap 0x29 …
  while interrupts disabled"). On the first start, press Stop-A once the
  ROM is past its memory test (QEMU monitor: `sendkey stop-a`), type
  `setenv diag-switch? false` and `setenv boot-device disk`, and quit;
  later starts boot the disk directly (`setenv auto-boot? false` to stop at
  `ok` and type `boot disk`). For verbose startup, type `-v` and Return at the
  boot loader's `boot:` prompt within its 10-second countdown; `boot disk -v`
  at `ok` does not pass it on. Sound (patches 16 and 17) and networking
  work. The SS-20's
  OPENSTEP 4.2 disk also runs the same way, with sound and networking. It needs no
  `-icount`: with it, startup sat for a long time at "Resetting SCSI Bus".
- **SS-10:** needs patch 14 and its own `NVRAM=` file (the SS-20's gives
  "Data Access Error" at once). A fresh NVRAM net-boots, as on the SS-5: press
  Stop-A and set `diag-switch?` false and `boot-device` disk. This ROM's
  reset command is `reset`, not `reset-all`. Tested with 512 MB. Sound
  (patch 18) and networking work. The SS-20's OPENSTEP 4.2 disk also runs,
  with sound and networking, using a copy of the same NVRAM.
- **SS-4:** needs patch 15 (and 16, 17 and 19 for sound). Set up its NVRAM
  as for the SS-5; an SS-5 NVRAM file also works (same machine ID), but
  then POST prints "Invalid sbus slot number 5": at `ok`, type
  `set-default sbus-probe-list` to get the SS-4's own list (40123). Tested
  with 128 MB. Networking and sound work, under both NEXTSTEP and the
  SS-20's OPENSTEP 4.2 disk (same NVRAM). For sound, the NVRAM also needs a
  startup script. The SS-4's TCX is on the board, so its ROM builds the TCX
  node itself (patch 17 can't reach it) with the sound chip's interrupt
  level, and the first beep freezes the machine. At `ok`, type `nvedit` and
  enter these lines, then Ctrl-C, `nvstore` and
  `setenv use-nvramrc? true`:

  ```
  probe-all install-console banner
  " /iommu/sbus/SUNW,tcx" find-device
  h# 3d xdrint 0 xdrint xdr+ " intr" attribute
  7 xdrint " interrupts" attribute
  device-end
  ```

  After `reset`, `cd /iommu/sbus/SUNW,tcx` and `.attributes` should show
  `intr 0000003d` and `interrupts 00000007`. (`setenv nvramrc …` on one line
  gets cut short over the serial console; use `nvedit`.)
- **Console and monitor files (macOS, Linux):** `boot-ss20.sh` exposes the serial console and the QEMU
  monitor as plain files through `conbridge.py`: append to `cmd.txt` or
  `mon.txt`, and read `console.log` or `monitor.log`.
- **Typing:** `kbd.py 'text\r'` (SS-20) and `kbd715.py` (HP 715) type on the
  emulated keyboard through the monitor's `sendkey`.
- **Shutdown:** shut down from NEXTSTEP (Log Out, then Power Off). An unclean
  stop makes the next boot run a long disk check.

### Guest settings that helped

- **Static network:** `/etc/hostconfig` with address 10.0.2.15 and router
  10.0.2.2, for QEMU user networking. NEXTSTEP otherwise waits for a NeXT-style
  BOOTP reply.
- **DNS:** `/etc/resolv.conf` with `nameserver 10.0.2.3`.
- **No NetInfo wait:** the stock local NetInfo domain has
  `serves ../network` on `/machines/broadcasthost`, so at every boot it
  broadcasts for a parent domain, prints "Still searching for parent network
  administration (NetInfo) server" after 30 seconds, and waits until you press
  `c`. Either run SimpleNetworkStarter (`/NextAdmin`, as root), choose "Use the
  network, but don't share administrative data", set the host name and IP
  address, and in Network Options set the router, netmask and broadcast
  address explicitly (an empty broadcast field fails with "Invalid broadcast
  address"), then Configure and reboot; or, as root:
  `niutil -destroyprop . /machines/broadcasthost serves` (used on the HP 715).
  Both methods tested; afterwards
  boot no longer waits, and on the SS-20 `niutil -rparent .` reports
  "root domain: no parent". SimpleNetworkStarter
  also adds a `/machines` entry for the host and drops `TIME=-NO-` from
  `/etc/hostconfig`.
- **Root disk:** `/etc/fstab` with root on the hard disk: `/dev/sd0a` on the
  Sun machines with the CD at target 6 (`/dev/sd1a` with it at target 2), and
  `/dev/sd1a` on the HP 715 (disk at target 0, CD `sd0`).
- **Sun sound:** add "Sun Audio" in Configure.app. The one driver covers the
  DBRI (SS-10, SS-20) and the CS4231 (SS-4, SS-5), so the SS-20 disk has
  sound on all four machines.

### Debug logging

Set these environment variables when starting QEMU:

- `I596_DEBUG=1`: i82596 Ethernet
- `HARMONY_DEBUG=1`: HP 715 audio
- `DBRI_DEBUG=1`: SS-10 and SS-20 audio
- `CS4231_DEBUG=1`: SS-4 and SS-5 audio

For testing, `QEMU_SUN4M_NO_DBRI=1` and `QEMU_SUN4M_NO_BPP=1` leave the Sun
machines' DBRI and parallel port out of the board (patch `sparc/04`).
Leave them unset for NEXTSTEP: without the two devices its kernel panics on
the SS-10 (see patch `sparc/14`).

## Credits

Several SS-20 fixes come from Jade Nekotenshi's
[sparcstep QEMU branch](https://github.com/jadenekotenshi/qemu/tree/sparcstep),
which targets OPENSTEP on the SS-5, SS-10 and SS-20: the DBRI `intr`
encoding and unclaimed-interrupt timeout (commit e7e656e1), persistent NVRAM
(47fe7611), MODE SENSE page 0 (e571d28a) and sub-millisecond timers
(c1f13843), and TCX 1152×900 (23d30369). Their branch also has the unpadded
LANCE loopback fix (c87a6f5a2e); patch `sparc/11` was written independently
and matches it.

From ostrich's openstep-qemu: the TCX overlapping-blit fix (their patch 0024,
in `sparc/06`), the microSPARC II PTE bits (0025, `sparc/13`), the HP
recovery counter (0030, the basis of `hppa/12`) and the first two OpenBIOS
patches (0001 and 0002). For NEXTSTEP and OPENSTEP on Intel, SPARCstation 5
and HP 715, see also
[ostrich/openstep-qemu](https://github.com/ostrich/openstep-qemu).

## About these patches

These patches were written largely with an AI coding assistant (Claude), with
testing and direction by the repository owner. QEMU's
[policy on AI-generated content](https://github.com/qemu/qemu/blob/master/docs/devel/llm-usage.rst)
does not accept large LLM-written functional changes, so this code is **not
suitable for submitting upstream as is**. If you maintain one of these devices
and want to fix the same behavior in QEMU, treat the patches as a description
of what NEXTSTEP expects from the hardware, not as code to merge.

## License

QEMU is licensed under the GNU General Public License, version 2 (see
`COPYING`). These patches modify QEMU and are under the same license.
