#!/bin/zsh
# NeXTSTEP 3.3 RISC (SPARC) on QEMU's SPARCstation 20, with Sun OBP 2.25 or the free OpenBIOS.
# Serial console ttya is bridged: append text to cmd.txt to type, read console.log.
# QEMU monitor: append commands to mon.txt, read monitor.log; ./kbd.py 'text' types on the Sun keyboard.
HERE=${0:A:h}   # before cd: a relative $0 no longer resolves after it
cd "$HERE"
# Environment: QEMU=path to the patched qemu-system-sparc, ISO=NEXTSTEP 3.3 RISC CD image,
#              ROM=SPARCstation 20 OpenBoot 2.25 PROM image, DISK=hard disk image.
#              OPENBIOS=path to openbios-builtin.elf built with patches/openbios: use it
#              instead of ROM. It uses no NVRAM file and boots OPENBIOS_BOOT, the
#              disk by default (CD: .../sd@6,0).
#              DISKFMT=disk image format (default raw; qcow2 for most Solaris images).
#              DISKUNIT=SCSI target of the disk (default 3, where NEXTSTEP expects
#              it; Solaris disks installed at target 0 need 0, and with OpenBIOS
#              OPENBIOS_BOOT=/iommu/sbus/espdma/esp/sd@0,0).
#              MACH=QEMU machine (default SS-20). MACH=SS-5 runs the same disk on a
#              SPARCstation 5: ROM=its OBP 2.15 image, MEM=256 or less, and an NVRAM
#              with diag-switch? false (see the README). MACH=SS-10 (patch 14) takes
#              ROM=its OBP 2.25 image and its own NVRAM; MACH=SS-4 (patch 15) its
#              OBP 2.20 image and an SS-5-style NVRAM.
# In a release download (this script in scripts/, QEMU in bin/), use the bundled QEMU, and the
# bundled patched OpenBIOS when no Sun ROM is given.
BUNDLE=${HERE:h}
[[ -z $QEMU && -x $BUNDLE/bin/qemu-system-sparc ]] && QEMU=$BUNDLE/bin/qemu-system-sparc
[[ -z $ROM && -z $OPENBIOS && -f $BUNDLE/share/qemu/openbios-sparc32-nextstep.elf ]] &&
  OPENBIOS=$BUNDLE/share/qemu/openbios-sparc32-nextstep.elf
ISO=${ISO:?set ISO to the NEXTSTEP 3.3 RISC CD image}
if [[ -n $OPENBIOS ]]; then
  BIOSARGS=(-bios "$OPENBIOS" -prom-env 'auto-boot?=true'
            -prom-env "boot-command=boot ${OPENBIOS_BOOT:-/iommu/sbus/espdma/esp/sd@3,0}")
else
  ROM=${ROM:?set ROM to the OBP PROM image (SS-20: 2.25), or OPENBIOS to an OpenBIOS image}
  BIOSARGS=(-bios "$ROM")
fi
export QEMU_ESP_IRQ_DELAY_US=${QEMU_ESP_IRQ_DELAY_US:-200}   # see sun4m/esp patches
QEMU=${QEMU:-qemu-system-sparc}
# AUDIO=QEMU audio backend (default coreaudio on macOS, pa on Linux; none = silent).
[[ $OSTYPE == darwin* ]] && AUDIO=${AUDIO:-coreaudio} || AUDIO=${AUDIO:-pa}
DISK=${DISK:-ns33-sparc.img}
# The CD is at SCSI target 6, where Sun's ROM (cdrom alias) and a real Sun put it, so the disk
# at target 3 is NEXTSTEP's sd0 (fstab root /dev/sd0a). It is a -device so QEMU adds no empty
# default CD-ROM at target 2 (monitor: change cd FILE).
CDUNIT=${CDUNIT:-6}
# DISK may carry drive options ("disk.img,snapshot=on"): test and create only the file part
if [[ ! -f ${DISK%%,*} ]]; then
  IMG=${QEMU:h}/qemu-img; [[ -x $IMG ]] || IMG=qemu-img      # next to the QEMU in use, else on PATH
  "$IMG" create -f raw "${DISK%%,*}" 2G || { echo "can't create the disk ${DISK%%,*}" >&2; exit 1; }
fi
# Sun's ROM keeps its settings in a persistent NVRAM file (grown by QEMU). OpenBIOS gets
# none: its settings come from -prom-env on each start, which a saved NVRAM would override.
NVARGS=()
if [[ -z $OPENBIOS ]]; then
  [[ -f ${NVRAM:-ss20-nvram.bin} ]] || : > "${NVRAM:-ss20-nvram.bin}"
  NVARGS=(-drive file="${NVRAM:-ss20-nvram.bin}",format=raw,if=mtd)
fi
for f in con.in con.out mon.in mon.out; do [[ -p $f ]] || mkfifo $f; done
: > console.log; : > cmd.txt; : > monitor.log; : > mon.txt
python3 -I conbridge.py & BR=$!
trap "kill $BR 2>/dev/null" EXIT
"$QEMU" -M ${MACH:-SS-20} -m ${MEM:-512} "${BIOSARGS[@]}" -vga ${VGA:-none} -display ${DISP:-none} ${GFX:+-g} ${GFX} \
  -drive file="$DISK",format=${DISKFMT:-raw},if=scsi,bus=0,unit=${DISKUNIT:-3} \
  -drive file="$ISO",format=raw,if=none,id=cd,media=cdrom,readonly=on \
  -device scsi-cd,drive=cd,bus=scsi.0,scsi-id=$CDUNIT \
  -audiodev $AUDIO,id=snd0 \
  "${NVARGS[@]}" \
  -serial pipe:con -monitor pipe:mon "$@"
