#!/usr/bin/env python3
"""Package a macOS release download from a built, patched QEMU 11.1.4 tree.

Usage: package-macos.py --tree QEMU_TREE [--out DIR] [--name NAME]

QEMU_TREE is qemu-11.1.4 with every patch in patches/ applied, built in QEMU_TREE/build
(qemu-system-sparc, qemu-system-hppa, qemu-img), with the patched firmware built too:
  QEMU_TREE/build/hppa-firmware-nextstep.img          (roms/seabios-hppa, stripped)
  QEMU_TREE/roms/openbios/obj-sparc32/openbios-builtin.elf
See docs/release.md. The download gets bin/, lib/ (the non-system libraries, rewritten to
load from the download and ad-hoc signed), share/qemu/ (firmware), scripts/, licenses/,
README.md and BUILD-INFO.txt, and is written as NAME.tar.gz with a .sha256 file.
"""
import argparse, hashlib, json, os, platform, re, shutil, subprocess, sys, tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SYSTEM = ('/System/', '/usr/lib/')
PROGRAMS = ('qemu-system-sparc', 'qemu-system-hppa', 'qemu-img')
SCRIPTS = ('boot-ss20.sh', 'boot-715.sh', 'conbridge.py', 'kbd.py', 'kbd715.py')
FIRMWARE = ('QEMU,tcx.bin', 'QEMU,cgthree.bin',
            'hppa-firmware.img', 'hppa-firmware64.img')


def run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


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


def build_info(stage, tree, name):
    commit = run('git', '-C', str(REPO), 'rev-parse', 'HEAD').strip()
    dirty = run('git', '-C', str(REPO), 'status', '--porcelain', '--', 'patches').strip()
    cfg = (tree / 'build/config.log').read_text(errors='replace')
    m = re.search(r"# Configured with: (.*)", cfg)
    args = m.group(1).replace(str(tree), 'qemu-11.1.4') if m else 'unknown'
    fw = run('strings', '-n', '8', str(tree / 'build/hppa-firmware-nextstep.img'))
    fwver = next((l for l in fw.splitlines() if l.startswith('seabios-hppa-')), 'unknown')
    (stage / 'BUILD-INFO.txt').write_text(f'''{name}
nextstep-risc-qemu commit: {commit}{' (patches modified!)' if dirty else ''}
QEMU: 11.1.4 (https://download.qemu.org/qemu-11.1.4.tar.xz) with every patch in patches/
Configured with: {args}
Host: macOS {platform.mac_ver()[0]} {platform.machine()}
Firmware: share/qemu/hppa-firmware-nextstep.img = {fwver}
          share/qemu/openbios-sparc32-nextstep.elf = QEMU's roms/openbios with patches/openbios
''')


def scrub_check(stage):
    """Refuse to package if a local path or the build machine's user name is inside."""
    bad = [str(Path.home()), '/Volumes/', os.environ.get('USER', '@@none@@')]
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
    name = a.name or f'nextstep-risc-qemu-11.1.4-{short}-macos-{platform.machine()}'
    a.out.mkdir(parents=True, exist_ok=True)
    stage = a.out.resolve() / name
    if stage.exists():
        shutil.rmtree(stage)
    for sub in ('bin', 'share/qemu', 'scripts'):
        (stage / sub).mkdir(parents=True)
    for p in PROGRAMS:
        shutil.copy2(tree / 'build' / p, stage / 'bin' / p)
        # debug symbols, including the debug map's paths to the build's object files
        run('strip', '-S', str(stage / 'bin' / p))
    libs = bundle_libraries(stage)
    for f in FIRMWARE:
        shutil.copy2(tree / 'pc-bios' / f, stage / 'share/qemu' / f)
    shutil.copytree(tree / 'pc-bios/keymaps', stage / 'share/qemu/keymaps')
    shutil.copy2(tree / 'build/hppa-firmware-nextstep.img', stage / 'share/qemu/hppa-firmware-nextstep.img')
    # The patched OpenBIOS is also QEMU's default here: stock OpenBIOS can't read the
    # configuration device on the patched SS-5 (patch sparc/13); see patches/openbios/02.
    for n in ('openbios-sparc32-nextstep.elf', 'openbios-sparc32'):
        shutil.copy2(tree / 'roms/openbios/obj-sparc32/openbios-builtin.elf', stage / 'share/qemu' / n)
    for s in SCRIPTS:
        shutil.copy2(REPO / 'scripts' / s, stage / 'scripts' / s)
    shutil.copy2(REPO / 'docs/bundle.md', stage / 'README.md')
    licenses(stage, tree, libs)
    build_info(stage, tree, name)
    scrub_check(stage)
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
