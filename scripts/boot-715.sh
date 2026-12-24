#!/bin/zsh
# NeXTSTEP 3.3 RISC (PA-RISC) on QEMU's HP 715/64 machine.
# Usage: ./boot-715.sh [cd|disk] [extra qemu args...]   (default: cd)
# Environment: QEMU=path to the patched qemu-system-hppa, ISO=NEXTSTEP 3.3 RISC CD image,
#              FW=patched hppa-firmware.img (optional), DISK=hard disk image (default ns33-hppa.img),
#              DISKFMT=its format (default raw; e.g. qcow2 for an overlay on the raw disk).
# QEMU monitor commands can be appended to monitor.cmd, e.g.:
#   echo "screendump $PWD/shot.ppm" >> monitor.cmd
# MEM=RAM in MB (default 256, the 715's maximum); WIDTH/HEIGHT=screen size (default 1024x768;
# NEXTSTEP adapts by itself; works up to 2048x1536). DISP=QEMU display (default cocoa on macOS,
# gtk on Linux), AUDIO=QEMU audio backend (default coreaudio on macOS, pa on Linux; none = silent).
HERE=${0:A:h}   # before cd: a relative $0 no longer resolves after it
cd "$HERE"
BOOT=${1:-cd}; shift 2>/dev/null
ISO=${ISO:?set ISO to the NEXTSTEP 3.3 RISC CD image}
# In a release download (this script in scripts/, QEMU in bin/), use the bundled QEMU and firmware.
BUNDLE=${HERE:h}
[[ -z $QEMU && -x $BUNDLE/bin/qemu-system-hppa ]] && QEMU=$BUNDLE/bin/qemu-system-hppa
[[ -z $FW && -f $BUNDLE/share/qemu/hppa-firmware-nextstep.img ]] && FW=$BUNDLE/share/qemu/hppa-firmware-nextstep.img
QEMU=${QEMU:-qemu-system-hppa}
if [[ $OSTYPE == darwin* ]]; then DISP=${DISP:-cocoa} AUDIO=${AUDIO:-coreaudio}
else DISP=${DISP:-gtk} AUDIO=${AUDIO:-pa}; fi
# Patched SeaBIOS-hppa firmware (512-byte-aligned boot reads), if built
BIOSARG=(); [[ -n $FW && -f $FW ]] && BIOSARG=(-bios "$FW")
[[ $BOOT == cd ]] && ORDER=d || ORDER=c
CDARG=(-drive file="$ISO",format=raw,if=scsi,index=2,media=cdrom,readonly=on)
: > monitor.cmd
tail -f monitor.cmd | "$QEMU" -M 715 -m ${MEM:-256} \
  -global artist.width=${WIDTH:-1024} -global artist.height=${HEIGHT:-768} \
  -drive file=${DISK:-ns33-hppa.img},format=${DISKFMT:-raw},if=scsi,index=0 \
  "${CDARG[@]}" \
  -boot order=$ORDER \
  -serial file:serial.log \
  -display $DISP \
  -audiodev $AUDIO,id=snd0 \
  -monitor stdio "${BIOSARG[@]}" "$@"
