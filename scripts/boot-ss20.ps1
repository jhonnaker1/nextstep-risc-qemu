# NeXTSTEP 3.3 RISC (SPARC) on QEMU's SPARCstation 20, Windows version of boot-ss20.sh.
# Usage: powershell -ExecutionPolicy Bypass -File boot-ss20.ps1 [extra qemu args...]
# Settings come from environment variables, as in boot-ss20.sh ($env:ISO = 'C:\...\ns.iso'):
#   ISO   NEXTSTEP 3.3 RISC CD image (required)
#   ROM   Sun OpenBoot PROM image (SS-20: 2.25); without it the bundled patched OpenBIOS
#         is used, booting OPENBIOS_BOOT (default the disk; CD: /iommu/sbus/espdma/esp/sd@6,0)
#   DISK  hard disk image (default ns33-sparc.img; created, 2 GB, if missing)
#   DISKFMT  its format (default raw)  DISKUNIT  its SCSI target (default 3)  CDUNIT  the CD's (6)
#   NVRAM  Sun PROM settings file (default ss20-nvram.bin)
#   MACH  SS-20, SS-10, SS-5 or SS-4    MEM  RAM in MB (default 512)
#   VGA   tcx or cg3 for a screen (default none: serial console only)   GFX  e.g. 1024x768x24
#   DISP  QEMU display (default sdl with VGA set, else none)   AUDIO  sound (default dsound)
#   QEMU  qemu-system-sparc.exe to use (default: the one in this download)
# The serial console (ttya) and the QEMU monitor share this window: Ctrl-A C switches
# between them, Ctrl-A X quits.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Env($name, $default) { $v = [Environment]::GetEnvironmentVariable($name); if ($v) { $v } else { $default } }
$iso = Env 'ISO' $null
if (-not $iso) { throw 'set ISO to the NEXTSTEP 3.3 RISC CD image' }
$bin = Join-Path (Split-Path $PSScriptRoot -Parent) 'bin'
$qemu = Env 'QEMU' (Join-Path $bin 'qemu-system-sparc.exe')
$rom = Env 'ROM' $null
if ($rom) {
    $bios = @('-bios', $rom)
} else {
    $ob = Env 'OPENBIOS' (Join-Path $bin 'share\openbios-sparc32-nextstep.elf')
    $bios = @('-bios', $ob, '-prom-env', 'auto-boot?=true',
              '-prom-env', "boot-command=boot $(Env 'OPENBIOS_BOOT' '/iommu/sbus/espdma/esp/sd@3,0')")
}
if (-not $env:QEMU_ESP_IRQ_DELAY_US) { $env:QEMU_ESP_IRQ_DELAY_US = '200' }   # see sun4m/esp patches
$disk = Env 'DISK' 'ns33-sparc.img'
$diskfile = ($disk -split ',')[0]
if (-not (Test-Path $diskfile)) {
    $img = Join-Path (Split-Path $qemu) 'qemu-img.exe'      # next to the QEMU in use
    if (-not (Test-Path $img)) { $img = Join-Path (Split-Path $qemu) 'qemu-img' }
    & $img create -f raw $diskfile 2G
}
$vga = Env 'VGA' 'none'
$disp = Env 'DISP' $(if ($vga -eq 'none') { 'none' } else { 'sdl' })
$qargs = @('-M', (Env 'MACH' 'SS-20'), '-m', (Env 'MEM' 512)) + $bios + @('-vga', $vga, '-display', $disp)
if ($env:GFX) { $qargs += @('-g', $env:GFX) }
$qargs += @('-drive', "file=$disk,format=$(Env 'DISKFMT' 'raw'),if=scsi,bus=0,unit=$(Env 'DISKUNIT' 3)",
    '-drive', "file=$iso,format=raw,if=none,id=cd,media=cdrom,readonly=on",
    '-device', "scsi-cd,drive=cd,bus=scsi.0,scsi-id=$(Env 'CDUNIT' 6)",
    '-audiodev', "$(Env 'AUDIO' 'dsound'),id=snd0")
if ($rom) {
    $nv = Env 'NVRAM' 'ss20-nvram.bin'
    if (-not (Test-Path $nv)) { New-Item -ItemType File $nv | Out-Null }
    $qargs += @('-drive', "file=$nv,format=raw,if=mtd")
}
$qargs += @('-serial', 'mon:stdio')
& $qemu @qargs @args
