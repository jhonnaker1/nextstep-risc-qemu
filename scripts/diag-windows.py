#!/usr/bin/env python3
"""CI diagnostic (Windows), run when the smoke test fails: compares qemu-system-sparc
--version from the build tree and the download, lists the DLLs it loads and, if it hangs,
prints the text of the dialog it is waiting on.
diag-windows.py BUILD_DIR DOWNLOAD_BIN_DIR"""
import ctypes, ctypes.wintypes as wt, os, subprocess, sys, time
k32 = ctypes.windll.kernel32
k32.SetErrorMode(0x0001 | 0x0002 | 0x8000)   # no error dialogs
build, dl = sys.argv[1], sys.argv[2]
win = os.environ.get('SystemRoot', r'C:\Windows')
only_windows = dict(os.environ, PATH=os.pathsep.join([win + r'\System32', win]))


def modules(pid):
    """Paths of the DLLs loaded in process pid."""
    psapi = ctypes.windll.psapi
    h = k32.OpenProcess(0x0400 | 0x0010, False, pid)   # QUERY_INFORMATION | VM_READ
    if not h:
        return [f'OpenProcess failed: {ctypes.GetLastError()}']
    try:
        arr = (wt.HMODULE * 1024)()
        need = wt.DWORD()
        if not psapi.EnumProcessModulesEx(h, arr, ctypes.sizeof(arr), ctypes.byref(need), 3):
            return [f'EnumProcessModulesEx failed: {ctypes.GetLastError()}']
        out = []
        for m in arr[:need.value // ctypes.sizeof(wt.HMODULE)]:
            buf = ctypes.create_unicode_buffer(1024)
            psapi.GetModuleFileNameExW(h, wt.HMODULE(m), buf, 1024)
            out.append(buf.value)
        return out
    finally:
        k32.CloseHandle(h)


for exe in (os.path.join(build, 'qemu-system-sparc.exe'), os.path.join(dl, 'qemu-system-sparc.exe'),
            os.path.join(dl, 'qemu-img.exe')):
    for label, env in (('full PATH', None), ('only Windows on PATH', only_windows)):
        try:
            r = subprocess.run([exe, '--version'], capture_output=True, text=True, env=env,
                               stdin=subprocess.DEVNULL, timeout=20)
            print(f'== {exe}, {label}: exit {r.returncode & 0xffffffff:#x}; {r.stdout.strip()[:40]!r} {r.stderr.strip()[:200]!r}', flush=True)
        except subprocess.TimeoutExpired:
            print(f'== {exe}, {label}: HUNG (20 s)', flush=True)

for label, env in (('full PATH', None), ('only Windows on PATH', only_windows)):
    print(f'\n== modules of the download\'s qemu-system-sparc --version, {label}', flush=True)
    p = subprocess.Popen([os.path.join(dl, 'qemu-system-sparc.exe'), '--version'], env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    # Sample the module list while it runs (a quick exit leaves nothing to sample).
    seen = []
    for _ in range(40):
        if p.poll() is not None:
            break
        for m in modules(p.pid):
            if m not in seen:
                seen.append(m)
        time.sleep(0.2)
    print('\n'.join(seen) or '(exited before it could be sampled)', flush=True)
    if p.poll() is None:
        print('\n== still running after 8 s; its windows and their text', flush=True)
        u32 = ctypes.windll.user32
        found = []
        CB = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def text(h):
            b = ctypes.create_unicode_buffer(4096)
            u32.GetWindowTextW(h, b, 4096)
            c = ctypes.create_unicode_buffer(256)
            u32.GetClassNameW(h, c, 256)
            return f'[{c.value}] {b.value!r}'

        def child(h, _):
            found.append('    ' + text(h))
            return True

        def top(h, _):
            pid = wt.DWORD()
            u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value == p.pid:
                found.append(text(h))
                u32.EnumChildWindows(h, CB(child), 0)
            return True

        u32.EnumWindows(CB(top), 0)
        print('\n'.join(found) or '(no windows)', flush=True)
        p.kill()
    out = p.communicate()[0]
    print('output:', out.decode(errors='replace')[-2000:], flush=True)
    p.wait()
    print(f'exit {p.returncode & 0xffffffff:#x}', flush=True)
