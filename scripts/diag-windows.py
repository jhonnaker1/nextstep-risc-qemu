#!/usr/bin/env python3
"""CI diagnostic (Windows): why does qemu-system-sparc --version hang from the download?
diag-windows.py BUILD_DIR DOWNLOAD_BIN_DIR"""
import ctypes, os, subprocess, sys
ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)   # no error dialogs
build, dl = sys.argv[1], sys.argv[2]
win = os.environ.get('SystemRoot', r'C:\Windows')
only_windows = dict(os.environ, PATH=os.pathsep.join([win + r'\System32', win]))
print('== DLLs the download\'s qemu-system-sparc needs, and where they resolve (full PATH, cwd = bin)', flush=True)
r = subprocess.run(['ntldd', '-R', 'qemu-system-sparc.exe'], cwd=dl, capture_output=True, text=True, timeout=60)
print(r.stdout, r.stderr, flush=True)
for exe in (os.path.join(build, 'qemu-system-sparc.exe'), os.path.join(dl, 'qemu-system-sparc.exe'),
            os.path.join(dl, 'qemu-system-hppa.exe'), os.path.join(dl, 'qemu-img.exe')):
    for label, env in (('full PATH', None), ('only Windows on PATH', only_windows)):
        try:
            r = subprocess.run([exe, '--version'], capture_output=True, text=True, env=env,
                               stdin=subprocess.DEVNULL, timeout=20)
            print(f'== {exe}, {label}: exit {r.returncode & 0xffffffff:#x}; {r.stdout.strip()[:60]!r} {r.stderr.strip()[:200]!r}', flush=True)
        except subprocess.TimeoutExpired:
            print(f'== {exe}, {label}: HUNG (20 s)', flush=True)
