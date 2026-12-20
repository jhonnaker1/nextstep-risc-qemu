#!/usr/bin/env python3
"""Smoke-test a release download: smoke-bundle.py ARCHIVE.tar.gz (or, for Windows, ARCHIVE.zip)

Unpacks the archive into a temporary folder and, using only what is inside it:
- checks that no binary or library loads anything outside the download or the system,
- runs qemu-img and both emulators with --version,
- starts each machine headless with its bundled firmware and waits for the firmware's
  banner on the serial port: the HP 715 with the patched SeaBIOS-hppa, the SS-20 with the
  patched OpenBIOS, and the SS-5 with QEMU's own OpenBIOS found without -L (so QEMU
  finds share/qemu by itself).
No guest media or Sun PROMs are needed.
"""
import os, re, subprocess, sys, tarfile, tempfile, time, zipfile
from pathlib import Path

LINUX = sys.platform.startswith('linux')
WINDOWS = sys.platform == 'win32'
EXE = '.exe' if WINDOWS else ''
# Windows: run with only Windows' own folders on PATH, so a DLL missing from the download
# fails to load instead of being found in the build environment.
ENV = dict(os.environ, PATH=os.pathsep.join([os.environ.get('SystemRoot', r'C:\Windows') + r'\System32',
                                             os.environ.get('SystemRoot', r'C:\Windows')])) \
    if WINDOWS else None
if WINDOWS:
    # No "DLL not found" or crash dialogs: on a machine with no one to click them they
    # wait forever. Children inherit this, and a missing DLL then fails at once.
    import ctypes
    ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)

SYSTEM = ('/System/', '/usr/lib/', '@executable_path/../lib/', '@loader_path/')


def check_libraries_linux(root):
    """Every library resolves; the bundled ones (not system ones) from the download's lib/."""
    bundled = {f.name for f in (root / 'lib').iterdir()}
    for f in sorted((root / 'bin').iterdir()) + sorted((root / 'lib').iterdir()):
        out = subprocess.run(['ldd', str(f)], capture_output=True, text=True).stdout
        if 'not found' in out:
            sys.exit(f'FAIL {f.name}: {out}')
        for name, path in re.findall(r'(\S+) => (\S+)', out):
            if name in bundled and Path(path).resolve().parent != (root / 'lib').resolve():
                sys.exit(f'FAIL {f.name} loads {name} from {path}, not from lib/')
    print(f'ok   libraries: all found, {len(bundled)} from the download')


def check_libraries(root):
    if WINDOWS:
        n = len(list((root / 'bin').glob('*.dll')))
        print(f'ok   libraries: {n} DLLs in bin/; the programs run below with only Windows on PATH')
        return
    if LINUX:
        return check_libraries_linux(root)
    for f in sorted((root / 'bin').iterdir()) + sorted((root / 'lib').iterdir()):
        out = subprocess.run(['otool', '-L', str(f)], check=True, capture_output=True, text=True).stdout
        for line in out.splitlines()[1:]:
            name = line.strip().split(' (')[0]
            if name and not name.startswith(SYSTEM) and name != '@loader_path/' + f.name:
                sys.exit(f'FAIL {f.name} loads {name}')
    print('ok   libraries: only the download and the system')


def boot(root, name, program, args, banner, seconds=60):
    print(f'...  {name}: starting', flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        log = Path(t) / 'serial.log'
        cmd = [str(root / 'bin' / (program + EXE)), *args, '-display', 'none', '-monitor', 'none',
               '-nic', 'none', '-serial', f'file:{log}', '-nodefaults']
        out = open(Path(t) / 'qemu.out', 'wb')       # a file: a pipe nobody reads can fill
        p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=ENV)
        try:
            end = time.time() + seconds
            while time.time() < end:
                done = p.poll() is not None     # SeaBIOS-hppa powers off with nothing to boot
                if log.exists() and banner.encode() in log.read_bytes():
                    print(f'ok   {name}: "{banner}"')
                    return
                if done:
                    out.close()
                    sys.exit(f'FAIL {name}: QEMU exited: {(Path(t) / "qemu.out").read_text(errors="replace")}')
                time.sleep(0.5)
            sys.exit(f'FAIL {name}: no "{banner}" in {seconds} s; serial: {log.read_bytes()[-300:]!r}')
        finally:
            p.kill()
            p.wait(timeout=30)
            out.close()


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with tempfile.TemporaryDirectory() as t:
        if sys.argv[1].endswith('.zip'):
            with zipfile.ZipFile(sys.argv[1]) as z:
                z.extractall(t)
        else:
            with tarfile.open(sys.argv[1]) as tf:
                tf.extractall(t, filter='data')
        root = next(Path(t).iterdir())
        check_libraries(root)
        for p in ('qemu-img', 'qemu-system-sparc', 'qemu-system-hppa'):
            print(f'...  {p} --version', flush=True)
            r = subprocess.run([str(root / 'bin' / (p + EXE)), '--version'],
                               capture_output=True, text=True, env=ENV, stdin=subprocess.DEVNULL,
                               timeout=60)
            if r.returncode:
                sys.exit(f'FAIL {p} --version: exit status {r.returncode:#x} '
                         f'({r.returncode & 0xffffffff:#x}); output: {r.stdout}{r.stderr}')
            v = r.stdout.splitlines()[0]
            print(f'ok   {p}: {v}')
        fw = root / ('bin/share' if WINDOWS else 'share/qemu')
        if b'-nextstep-risc-qemu' not in (fw / 'hppa-firmware-nextstep.img').read_bytes():
            sys.exit('FAIL hppa-firmware-nextstep.img is not the patched build')
        boot(root, 'HP 715, patched SeaBIOS-hppa', 'qemu-system-hppa',
             ['-M', '715', '-m', '256', '-bios', str(fw / 'hppa-firmware-nextstep.img')],
             'SeaBIOS PA-RISC 32-bit Firmware')
        boot(root, 'SS-20, patched OpenBIOS', 'qemu-system-sparc',
             ['-M', 'SS-20', '-m', '256', '-bios', str(fw / 'openbios-sparc32-nextstep.elf')],
             'Welcome to OpenBIOS')
        boot(root, 'SS-5, default OpenBIOS found without -L', 'qemu-system-sparc',
             ['-M', 'SS-5', '-m', '64'], 'Welcome to OpenBIOS')
    print('all passed')


if __name__ == '__main__':
    main()
