#!/usr/bin/env python3
"""Package a release download (macOS, Linux or Windows) from a built, patched QEMU 11.1.4 tree.

Usage: package.py --tree QEMU_TREE [--out DIR] [--name NAME]

QEMU_TREE is qemu-11.1.4 with every patch in patches/ applied, built in QEMU_TREE/build
(qemu-system-sparc, qemu-system-hppa, qemu-img), with the patched firmware built too:
  QEMU_TREE/build/hppa-firmware-nextstep.img          (roms/seabios-hppa, stripped)
  QEMU_TREE/roms/openbios/obj-sparc32/openbios-builtin.elf
See docs/release.md. The download gets bin/, lib/ (the non-system libraries, rewritten to
load from the download; on macOS also ad-hoc signed), share/qemu/ (firmware), scripts/, licenses/,
README.md and BUILD-INFO.txt, and is written as NAME.tar.gz with a .sha256 file.
On Windows (MSYS2 UCRT64) the DLLs go in bin/, next to the programs, where Windows looks for
them, and the firmware and keymaps in bin/share/, where QEMU looks for them there; the
download is NAME.zip, with PowerShell launch scripts.
"""
import argparse, hashlib, json, os, platform, re, shutil, subprocess, sys, tarfile, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LINUX = sys.platform.startswith('linux')
WINDOWS = sys.platform == 'win32'
EXE = '.exe' if WINDOWS else ''
SYSTEM = ('/System/', '/usr/lib/')
# Linux: libraries every desktop has, tied to its graphics, sound and C library; these stay
# the system's (glib, too: GTK on the system loads its own). Everything else is bundled.
LINUX_SYSTEM = re.compile(r'lib(c|m|dl|rt|pthread|resolv|util|gcc_s|stdc\+\+|z|ffi|selinux|'
    r'pcre2?(-8)?|mount|blkid|uuid|glib|gio|gobject|gmodule|gthread|gtk|gdk|pango|cairo|atk|'
    r'atspi|harfbuzz|fontconfig|freetype|fribidi|png16|jpeg|tiff|epoxy|EGL|GL|GLX|GLdispatch|'
    r'gbm|drm|X|xcb|wayland|xkbcommon|pulse|asound|systemd|dbus|expat|bsd|md|brotli|graphite2|'
    r'pixman|thai|datrie|cap|gcrypt|gpg-error|lzma|zstd|lz4|bz2|sndfile|FLAC|ogg|vorbis|opus|'
    r'mp3lame|mpg123|apparmor|wrap|asyncns|nsl|Xau|Xdmcp|udev|pulsecommon-[\d.]+)[-.\d_]*\.so|ld-linux')
# whole families, whatever follows the name (libpangocairo, libgdk_pixbuf, libX11-xcb, ...)
LINUX_SYSTEM_FAMILY = re.compile(r'lib(glib|gio|gobject|gmodule|gtk|gdk|pango|cairo|atk|atspi|'
    r'harfbuzz|X|xcb|wayland|xkbcommon|pulse|EGL|GL|epoxy|drm|gbm|systemd)[\w.+-]*\.so')


def linux_system(name):
    return bool(LINUX_SYSTEM.match(name) or LINUX_SYSTEM_FAMILY.match(name))
PROGRAMS = ('qemu-system-sparc', 'qemu-system-hppa', 'qemu-img')
SCRIPTS = (('boot-ss20.ps1', 'boot-715.ps1') if WINDOWS else
           ('boot-ss20.sh', 'boot-715.sh', 'conbridge.py', 'kbd.py', 'kbd715.py'))
FIRMWARE = ('QEMU,tcx.bin', 'QEMU,cgthree.bin',
            'hppa-firmware.img', 'hppa-firmware64.img')


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=300).stdout


def deps(binary):
    """Libraries a Mach-O file loads (otool -L), without its own install name."""
    own = run('otool', '-D', str(binary)).splitlines()[1:]
    out = []
    for line in run('otool', '-L', str(binary)).splitlines()[1:]:
        name = line.strip().split(' (')[0]
        if name and name not in own:
            out.append(name)
    return out


def rpaths(binary):
    lines = run('otool', '-l', str(binary)).splitlines()
    return [lines[i + 2].split()[1] for i, l in enumerate(lines)
            if l.strip() == 'cmd LC_RPATH']


def resolve(name, origin):
    """Real file for a load command found in file `origin`."""
    if name.startswith('@loader_path/'):
        return (origin.parent / name[len('@loader_path/'):]).resolve()
    if name.startswith('@rpath/'):
        for rp in rpaths(origin):
            rp = rp.replace('@loader_path', str(origin.parent))
            cand = Path(rp) / name[len('@rpath/'):]
            if cand.exists():
                return cand.resolve()
        sys.exit(f'cannot resolve {name} from {origin}')
    return Path(name).resolve()


def ldd(binary):
    """{soname: path} of the libraries an ELF file loads (ldd)."""
    out = {}
    for line in run('ldd', str(binary)).splitlines():
        m = re.match(r'\s*(\S+) => (/\S+)', line)
        if m:
            out[m.group(1)] = Path(m.group(2))
    return out


def needed(binary):
    """Libraries an ELF file links to directly (DT_NEEDED)."""
    return re.findall(r'\(NEEDED\)\s+Shared library: \[(.+?)\]', run('readelf', '-d', str(binary)))


def bundle_libraries_linux(stage):
    """Copy the libraries a desktop may lack into lib/; RUNPATH $ORIGIN finds them. Only
    what the programs (and the copied libraries) link to directly: what a system library
    such as GTK needs stays the system's, so no library is loaded in two copies."""
    lib = stage / 'lib'
    lib.mkdir()
    seen = {}
    todo = [stage / 'bin' / p for p in PROGRAMS]
    while todo:
        f = todo.pop()
        where = ldd(f)
        for name in needed(f):
            if linux_system(name) or name in seen:
                continue
            if name not in where:
                sys.exit(f'{f.name}: {name} not found')
            seen[name] = where[name].resolve()
            shutil.copy2(where[name], lib / name)
            (lib / name).chmod(0o755)
            run('strip', '--strip-debug', str(lib / name))
            todo.append(lib / name)
    for p in PROGRAMS:
        run('patchelf', '--set-rpath', '$ORIGIN/../lib', str(stage / 'bin' / p))
    for f in lib.iterdir():
        run('patchelf', '--set-rpath', '$ORIGIN', str(f))
    print('bundled:', ' '.join(sorted(seen)) or '(none)')
    return seen


# DLLs that a DLL loads by name while running, so its import table does not list them.
# MSYS2's SDL2.dll is sdl2-compat, a wrapper that loads SDL3.dll; without it every program
# linked to SDL2 stops at start with a "Failed loading SDL3 library." dialog.
LOADED_AT_RUN_TIME = {'sdl2.dll': ['SDL3.dll']}


def bundle_libraries_windows(stage):
    """Copy the DLLs the programs need from the MSYS2 environment into bin/, where Windows
    finds them first; Windows' own DLLs (not in the environment) stay the system's."""
    envbin = Path(sys.prefix) / 'bin'          # e.g. C:/msys64/ucrt64/bin
    seen = {}
    todo = [stage / 'bin' / (p + EXE) for p in PROGRAMS]
    while todo:
        f = todo.pop()
        for name in (re.findall(r'DLL Name: (\S+)', run('objdump', '-p', str(f)))
                     + LOADED_AT_RUN_TIME.get(f.name.lower(), [])):
            src = envbin / name
            if name.lower() in seen or not src.exists():
                continue
            seen[name.lower()] = src
            shutil.copy2(src, stage / 'bin' / name)
            run('strip', '--strip-debug', str(stage / 'bin' / name))
            todo.append(stage / 'bin' / name)
    print('bundled:', ' '.join(sorted(p.name for p in seen.values())) or '(none)')
    return {p.name: p for p in seen.values()}


def bundle_libraries(stage):
    """Copy every non-system library into lib/ and point all load commands at the copies."""
    lib = stage / 'lib'
    lib.mkdir()
    todo = [stage / 'bin' / p for p in PROGRAMS]
    files = list(todo)
    seen = {}                                   # library basename -> source file
    while todo:
        f = todo.pop()
        for name in deps(f):
            if name.startswith(SYSTEM):
                continue
            src = resolve(name, Path(f.resolve()) if f.parent != lib else seen[f.name])
            base = Path(name).name
            if base in seen:
                continue
            seen[base] = src
            dst = lib / base
            shutil.copy2(src, dst)
            dst.chmod(0o755)
            files.append(dst)
            todo.append(dst)
    for f in files:
        prefix = '@executable_path/../lib/' if f.parent.name == 'bin' else '@loader_path/'
        for name in deps(f):
            if not name.startswith(SYSTEM):
                run('install_name_tool', '-change', name, prefix + Path(name).name, str(f))
        for rp in rpaths(f):
            run('install_name_tool', '-delete_rpath', rp, str(f))
        if f.parent == lib:
            run('install_name_tool', '-id', '@loader_path/' + f.name, str(f))
    for f in files:
        run('codesign', '--force', '--sign', '-', str(f))
    left = [(f.name, n) for f in files for n in deps(f)
            if not n.startswith(SYSTEM + ('@executable_path/', '@loader_path/'))]
    if left:
        sys.exit(f'unbundled libraries left: {left}')
    return seen


def formula_info(src):
    """Homebrew formula, version and license for a library under /opt/homebrew."""
    m = re.match(r'/opt/homebrew/Cellar/([^/]+)/([^/]+)/', str(src))
    if not m:
        return None
    name, version = m.groups()
    try:
        info = json.loads(run('brew', 'info', '--json=v2', name))['formulae'][0]
        lic = info.get('license') or 'see formula'
    except Exception:
        lic = 'unknown'
    return name, version, lic


def msys2_info(src):
    """MSYS2 package, version and license for a DLL from the environment."""
    try:
        pkg = run('pacman', '-Qqo', str(src)).strip()
        info = run('pacman', '-Qi', pkg)
    except Exception:
        return None
    field = lambda k: (re.search(rf'^{k}\s*:\s*(.*)$', info, re.M) or [None, '?'])[1].strip()
    return pkg, field('Version'), field('Licenses')


def deb_info(src):
    """Debian package, version and copyright file for a library on Linux."""
    try:
        pkg = run('dpkg', '-S', str(src)).split(':')[0]
        ver = run('dpkg-query', '-W', '-f=${Version}', pkg)
    except Exception:
        return None
    return pkg, ver, Path('/usr/share/doc') / pkg / 'copyright'


def licenses(stage, tree, libs):
    d = stage / 'licenses'
    d.mkdir()
    for src, dst in [(tree / 'COPYING', 'qemu-COPYING'), (tree / 'COPYING.LIB', 'qemu-COPYING.LIB'),
                     (tree / 'LICENSE', 'qemu-LICENSE'),
                     (tree / 'roms/openbios/COPYING', 'openbios-COPYING'),
                     (tree / 'roms/seabios-hppa/COPYING', 'seabios-hppa-COPYING'),
                     (tree / 'roms/seabios-hppa/COPYING.LESSER', 'seabios-hppa-COPYING.LESSER'),
                     (REPO / 'COPYING', 'nextstep-risc-qemu-COPYING')]:
        shutil.copy2(src, d / dst)
    if WINDOWS:
        lines = ['DLLs in bin/, copied from MSYS2 UCRT64 packages (debug symbols stripped):', '']
        sharelic = Path(sys.prefix) / 'share/licenses'
        done = set()
        for base, src in sorted(libs.items()):
            mi = msys2_info(src)
            if not mi:
                lines.append(f'{base}: not from an MSYS2 package')
                continue
            pkg, ver, lic = mi
            lines.append(f'{base}: MSYS2 {pkg} {ver}, license {lic}')
            short = pkg.replace('mingw-w64-ucrt-x86_64-', '')
            if short in done:
                continue
            done.add(short)
            if (sharelic / short).is_dir():
                for f in sorted((sharelic / short).iterdir()):
                    if f.is_file():
                        shutil.copy2(f, d / f'{short}-{f.name}')
        lines += ['', 'Source for these is available from each project, or from MSYS2',
                  '(https://github.com/msys2/MINGW-packages), at the versions listed.']
        (d / 'THIRD-PARTY.txt').write_text('\n'.join(lines) + '\n')
        return
    if LINUX:
        lines = ['Libraries in lib/, copied from the build system\'s packages '
                 '(debug symbols stripped, RUNPATH set):', '']
        for base, src in sorted(libs.items()):
            di = deb_info(src)
            if not di:
                lines.append(f'{base}: {src.name}')
                continue
            pkg, ver, cr = di
            lines.append(f'{base}: package {pkg} {ver} (licenses/{pkg}-copyright)')
            if cr.exists() and not (d / f'{pkg}-copyright').exists():
                shutil.copy2(cr, d / f'{pkg}-copyright')
        lines += ['', 'Source for these is available from each project, or with apt-get source,',
                  'at the versions listed.']
        (d / 'THIRD-PARTY.txt').write_text('\n'.join(lines) + '\n')
        return
    lines = ['Libraries in lib/, copied unchanged from Homebrew (load paths rewritten):', '']
    done = set()
    for base, src in sorted(libs.items()):
        fi = formula_info(src)
        if not fi:
            lines.append(f'{base}: not from Homebrew ({src.name})')
            continue
        name, version, lic = fi
        lines.append(f'{base}: Homebrew {name} {version}, license {lic}')
        if name in done:
            continue
        done.add(name)
        keg = Path('/opt/homebrew/Cellar') / name / version
        for f in sorted(keg.iterdir()):
            if re.match(r'(COPYING|LICEN[CS]E|NOTICE|AUTHORS)', f.name, re.I) and f.is_file():
                shutil.copy2(f, d / f'{name}-{f.name}')
    lines += ['', 'Source for these is available from each project, or from Homebrew',
              '(https://github.com/Homebrew/homebrew-core), at the versions listed.']
    (d / 'THIRD-PARTY.txt').write_text('\n'.join(lines) + '\n')


def host():
    if WINDOWS:
        return f'Windows {platform.release()} {platform.version()} {platform.machine()}, MSYS2 UCRT64'
    if LINUX:
        osr = platform.freedesktop_os_release()
        return f'{osr.get("PRETTY_NAME", "Linux")} {platform.machine()}, glibc {platform.libc_ver()[1]}'
    return f'macOS {platform.mac_ver()[0]} {platform.machine()}'


def build_info(stage, tree, name):
    commit = run('git', '-C', str(REPO), 'rev-parse', 'HEAD').strip()
    dirty = run('git', '-C', str(REPO), 'status', '--porcelain', '--', 'patches').strip()
    cfg = (tree / 'build/config.log').read_text(errors='replace')
    m = re.search(r"# Configured with: (.*)", cfg)
    args = m.group(1).replace(str(tree), 'qemu-11.1.4').replace(tree.as_posix(), 'qemu-11.1.4') \
        if m else 'unknown'
    fw = run('strings', '-n', '8', str(tree / 'build/hppa-firmware-nextstep.img'))
    fwver = next((l for l in fw.splitlines() if l.startswith('seabios-hppa-')), 'unknown')
    (stage / 'BUILD-INFO.txt').write_text(f'''{name}
nextstep-risc-qemu commit: {commit}{' (patches modified!)' if dirty else ''}
QEMU: 11.1.4 (https://download.qemu.org/qemu-11.1.4.tar.xz) with every patch in patches/
Configured with: {args}
Host: {host()}
Firmware: share/qemu/hppa-firmware-nextstep.img = {fwver}
          share/qemu/openbios-sparc32-nextstep.elf = QEMU's roms/openbios with patches/openbios
''')


def scrub_check(stage):
    """Refuse to package if a local path or the build machine's user name is inside."""
    bad = [str(Path.home()), Path.home().as_posix(), '/Volumes/']
    if not os.environ.get('GITHUB_ACTIONS'):    # there the user is "runner": not personal
        bad.append(os.environ.get('USER', '@@none@@'))
    found = []
    for f in stage.rglob('*'):
        if f.is_file():
            data = f.read_bytes().replace(b'github.com/jhonnaker1/', b'')   # the public repo
            for b in bad:
                if b.encode() in data:
                    found.append((str(f.relative_to(stage)), b))
    if found:
        sys.exit(f'local strings found, not packaging: {found[:10]}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tree', type=Path, required=True)
    ap.add_argument('--out', type=Path, default=Path('dist'))
    ap.add_argument('--name')
    a = ap.parse_args()
    tree = a.tree.resolve()
    short = run('git', '-C', str(REPO), 'rev-parse', '--short=7', 'HEAD').strip()
    osname = 'windows' if WINDOWS else 'linux' if LINUX else 'macos'
    arch = {'AMD64': 'x86_64'}.get(platform.machine(), platform.machine())
    name = a.name or f'nextstep-risc-qemu-11.1.4-{short}-{osname}-{arch}'
    a.out.mkdir(parents=True, exist_ok=True)
    stage = a.out.resolve() / name
    if stage.exists():
        shutil.rmtree(stage)
    fwdir = stage / ('bin/share' if WINDOWS else 'share/qemu')
    for sub in ('bin', 'scripts'):
        (stage / sub).mkdir(parents=True)
    fwdir.mkdir(parents=True, exist_ok=True)
    for p in PROGRAMS:
        shutil.copy2(tree / 'build' / (p + EXE), stage / 'bin' / (p + EXE))
        # debug symbols, including the debug map's paths to the build's object files
        run('strip', '-S' if not (LINUX or WINDOWS) else '--strip-debug', str(stage / 'bin' / (p + EXE)))
    libs = (bundle_libraries_windows(stage) if WINDOWS else
            bundle_libraries_linux(stage) if LINUX else bundle_libraries(stage))
    for f in FIRMWARE:
        shutil.copy2(tree / 'pc-bios' / f, fwdir / f)
    shutil.copytree(tree / 'pc-bios/keymaps', fwdir / 'keymaps')
    shutil.copy2(tree / 'build/hppa-firmware-nextstep.img', fwdir / 'hppa-firmware-nextstep.img')
    # The patched OpenBIOS is also QEMU's default here: stock OpenBIOS can't read the
    # configuration device on the patched SS-5 (patch sparc/13); see patches/openbios/02.
    for n in ('openbios-sparc32-nextstep.elf', 'openbios-sparc32'):
        shutil.copy2(tree / 'roms/openbios/obj-sparc32/openbios-builtin.elf', fwdir / n)
    for s in SCRIPTS:
        shutil.copy2(REPO / 'scripts' / s, stage / 'scripts' / s)
    shutil.copy2(REPO / 'docs/bundle.md', stage / 'README.md')
    licenses(stage, tree, libs)
    build_info(stage, tree, name)
    scrub_check(stage)
    if WINDOWS:
        archive = a.out.resolve() / (name + '.zip')
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(stage.rglob('*')):
                z.write(f, Path(name) / f.relative_to(stage))
    else:
        archive = a.out.resolve() / (name + '.tar.gz')
        def clean(ti):
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ''
            return ti
        with tarfile.open(archive, 'w:gz') as t:
            t.add(stage, arcname=name, filter=clean)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (archive.parent / (archive.name + '.sha256')).write_text(f'{digest}  {archive.name}\n')
    print(archive, f'{archive.stat().st_size / 1e6:.1f} MB', digest)


if __name__ == '__main__':
    main()
