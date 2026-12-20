# NeXTSTEP 3.3 RISC (PA-RISC) on QEMU's HP 715/64 machine, Windows version of boot-715.sh.
# Usage: powershell -ExecutionPolicy Bypass -File boot-715.ps1 [cd|disk] [extra qemu args...]
# Settings come from environment variables, as in boot-715.sh ($env:ISO = 'C:\...\ns.iso'):
#   ISO   NEXTSTEP 3.3 RISC CD image (required)      DISK  hard disk image (default ns33-hppa.img)
#   DISKFMT  its format (default raw)                 FW    firmware (default: the patched one here)
#   MEM   RAM in MB (default 256)                     WIDTH/HEIGHT  screen (default 1024x768)
#   DISP  QEMU display (default sdl)                  AUDIO  sound (default dsound; none = silent)
#   QEMU  qemu-system-hppa.exe to use (default: the one in this download)
# The QEMU monitor is in this window; the serial port goes to serial.log.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Env($name, $default) { $v = [Environment]::GetEnvironmentVariable($name); if ($v) { $v } else { $default } }
$boot = 'cd'; $extra = @($args)
if ($extra.Count -gt 0 -and ($extra[0] -eq 'cd' -or $extra[0] -eq 'disk')) {
    $boot = $extra[0]; $extra = @($extra | Select-Object -Skip 1)
}
$iso = Env 'ISO' $null
if (-not $iso) { throw 'set ISO to the NEXTSTEP 3.3 RISC CD image' }
$bin = Join-Path (Split-Path $PSScriptRoot -Parent) 'bin'
$qemu = Env 'QEMU' (Join-Path $bin 'qemu-system-hppa.exe')
$fw = Env 'FW' (Join-Path $bin 'share\hppa-firmware-nextstep.img')
$order = if ($boot -eq 'cd') { 'd' } else { 'c' }
$qargs = @('-M', '715', '-m', (Env 'MEM' 256),
    '-global', "artist.width=$(Env 'WIDTH' 1024)", '-global', "artist.height=$(Env 'HEIGHT' 768)",
    '-drive', "file=$(Env 'DISK' 'ns33-hppa.img'),format=$(Env 'DISKFMT' 'raw'),if=scsi,index=0",
    '-drive', "file=$iso,format=raw,if=scsi,index=2,media=cdrom,readonly=on",
    '-boot', "order=$order", '-serial', 'file:serial.log',
    '-display', (Env 'DISP' 'sdl'), '-audiodev', "$(Env 'AUDIO' 'dsound'),id=snd0",
    '-monitor', 'stdio')
if (Test-Path $fw) { $qargs += @('-bios', $fw) }
& $qemu @qargs @extra
