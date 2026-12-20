#!/usr/bin/env python3
"""Boot regression tests: boot your own guest disks hidden and check what they show.

Usage: regress.py CONFIG.json [--only NAME ...] [--jobs N] [--results DIR] [--qemu DIR]

Each test runs scripts/boot-ss20.sh or scripts/boot-715.sh (copied into its own folder
under the results folder, so tests can run side by side) with -snapshot always added, so
no disk is changed. A test is a list of steps:

  {"wait": "REGEX", "on": "screen" | "serial", "timeout": SECONDS}
      wait until a line of the screen (read with macOS's text recognition, scripts/ocr.swift)
      or of the serial console matches REGEX (case-insensitive); several REGEXes in a list
      mean any of them
  {"type": "TEXT"}
      type TEXT on the machine's keyboard (kbd.py / kbd715.py), e.g. "-v\\r" at boot:
  {"sleep": SECONDS}

The last step is normally the wait that decides the test. A test fails when a wait times
out, when QEMU exits, or when the serial console matches one of its "fail" REGEXes.

The config gives "qemu" (folder with qemu-system-sparc/-hppa: a build folder or a release
download's bin/), "env" (variables for every test, e.g. ISO and ROM), and "tests", each with
"name", "script", "args", "env", optional "files" ({"name in the test folder": "source"},
e.g. an NVRAM copy) and "steps". See docs/regress.md and docs/regress-example.json.
Results: RESULTS/NAME/ keeps the logs and final.png; a summary is printed at the end.
"""
import argparse, concurrent.futures, json, os, re, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = {   # boot script: (QEMU program, serial log, monitor command file, keyboard helper)
    'boot-ss20.sh': ('qemu-system-sparc', 'console.log', 'mon.txt', 'kbd.py'),
    'boot-715.sh': ('qemu-system-hppa', 'serial.log', 'monitor.cmd', 'kbd715.py'),
}
HELPERS = ('boot-ss20.sh', 'boot-715.sh', 'conbridge.py', 'kbd.py', 'kbd715.py')
print_lock = threading.Lock()


def say(*a):
    with print_lock:
        print(*a, flush=True)


def ocr_tool():
    cache = Path.home() / 'Library/Caches/nextstep-risc-qemu'
    tool, src = cache / 'ocr', HERE / 'ocr.swift'
    if not tool.exists() or tool.stat().st_mtime < src.stat().st_mtime:
        cache.mkdir(parents=True, exist_ok=True)
        subprocess.run(['swiftc', '-O', str(src), '-o', str(tool)], check=True,
                       capture_output=True)
    return tool


class Test:
    def __init__(self, spec, config, results, qemu_dir, ocr):
        self.spec, self.name = spec, spec['name']
        self.script = spec.get('script', 'boot-ss20.sh')
        self.program, self.serial, self.monitor, self.kbd = SCRIPT[self.script]
        self.work = results / self.name
        self.env = dict(os.environ, **config.get('env', {}), **spec.get('env', {}))
        if 'QEMU' not in spec.get('env', {}) and qemu_dir:
            self.env['QEMU'] = str(Path(qemu_dir) / self.program)
        self.ocr, self.proc, self.shot, self.serial_pos = ocr, None, 0, 0
        self.fail = [re.compile(r, re.I) for r in spec.get('fail', [])]

    # --- what the machine shows -------------------------------------------------------
    def serial_lines(self):
        f = self.work / self.serial
        return f.read_text(errors='replace').replace('\r', '\n').splitlines() if f.exists() else []

    def screen(self, keep=None):
        """Screendump through the monitor and return the recognised lines."""
        # A new file name for every read: a dump the monitor runs late can't be taken
        # for the current screen.
        self.shot += 1
        shots = self.work / 'shots'
        shots.mkdir(exist_ok=True)
        ppm = shots / f'{self.shot}.ppm'
        with open(self.work / self.monitor, 'a') as m:
            m.write(f'screendump {ppm}\n')
        for _ in range(100):
            time.sleep(0.1)
            if ppm.exists() and ppm.stat().st_size > 0:
                size = ppm.stat().st_size
                time.sleep(0.1)
                if ppm.stat().st_size == size:
                    break
        else:
            return []
        for _ in range(3):                          # recognition can fail on a busy Mac
            r = subprocess.run([str(self.ocr), str(ppm)], capture_output=True, text=True)
            if r.returncode == 0:
                break
            time.sleep(0.5)
        out = r.stdout
        with open(self.work / 'screen-log.txt', 'a') as log:      # what each read saw
            log.write(f'--- {time.strftime("%H:%M:%S")}\n{out}')
        ppm.replace(self.work / 'screen.ppm')                     # keep only the latest
        if keep:
            subprocess.run(['sips', '-s', 'format', 'png', str(self.work / 'screen.ppm'),
                            '--out', str(keep)], capture_output=True)
        return out.splitlines()

    # --- steps -----------------------------------------------------------------------
    def check_alive(self):
        if self.proc.poll() is not None:
            raise Failure('QEMU (or the boot script) exited')
        for line in self.serial_lines():
            for r in self.fail:
                if r.search(line):
                    raise Failure(f'serial console: {line.strip()[:100]}')

    def wait(self, step):
        pats = step['wait'] if isinstance(step['wait'], list) else [step['wait']]
        pats = [re.compile(p, re.I) for p in pats]
        on, end = step.get('on', 'screen'), time.time() + step.get('timeout', 300)
        while time.time() < end:
            self.check_alive()
            if on == 'serial':
                # only lines after the last serial match, so a later wait can't match old text
                lines = self.serial_lines()
                for i in range(self.serial_pos, len(lines)):
                    if any(p.search(lines[i]) for p in pats):
                        self.serial_pos = i + 1
                        return lines[i].strip()
            else:
                for line in self.screen():
                    if any(p.search(line) for p in pats):
                        return line.strip()
            time.sleep(2 if on == 'serial' else 0.5)   # a screen read itself takes 1-3 s
        raise Failure(f'no {"/".join(p.pattern for p in pats)!r} on the {on} '
                      f'within {step.get("timeout", 300)} s')

    def type(self, text):
        subprocess.run([sys.executable, '-I', str(self.work / self.kbd), text], check=True)

    def type_checked(self, step):
        """Type, and type again (up to 3 times) if the screen then shows `retype_if` once
        more than before: under load a key can auto-repeat ("diisk0")."""
        pat = re.compile(step['retype_if'], re.I)
        count = lambda: sum(bool(pat.search(l)) for l in self.screen())
        for attempt in range(3):
            before = count()
            self.type(step['type'])
            end = time.time() + step.get('within', 8)
            while time.time() < end:
                if count() > before:
                    break
                time.sleep(0.5)
            else:
                return
            say(f'      {self.name}: "{step["retype_if"]}" after typing, typing again')
        raise Failure(f'"{step["retype_if"]}" after typing {step["type"]!r} 3 times')

    def run(self):
        t0 = time.time()
        if self.work.exists():
            shutil.rmtree(self.work)
        self.work.mkdir(parents=True)
        try:
            disk = self.env.get('DISK', '').split(',')[0]
            if not disk or not Path(disk).exists():
                raise Failure(f'disk not found: {disk or "(no DISK=)"}')   # the script would create it
            for h in HELPERS:
                shutil.copy2(HERE / h, self.work / h)
            for dst, src in self.spec.get('files', {}).items():
                shutil.copy2(src, self.work / dst)
            self.proc = subprocess.Popen(
                ['zsh', str(self.work / self.script), *self.spec.get('args', []), '-snapshot'],
                cwd=self.work, env=self.env, start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=open(self.work / 'qemu.out', 'w'),
                stderr=subprocess.STDOUT)
            last = ''
            for step in self.spec['steps']:
                if 'wait' in step:
                    last = self.wait(step)
                elif 'type' in step and 'retype_if' in step:
                    self.type_checked(step)
                elif 'type' in step:
                    self.type(step['type'])
                elif 'sleep' in step:
                    time.sleep(step['sleep'])
            result = ('PASS', last)
        except Failure as e:
            result = ('FAIL', str(e))
        finally:
            if self.proc and self.proc.poll() is None:
                try:
                    self.screen(keep=self.work / 'final.png')
                except Exception:
                    pass
            self.stop()
            shutil.rmtree(self.work / 'shots', ignore_errors=True)
        say(f'{result[0]}  {self.name}  ({time.time() - t0:.0f} s)  {result[1]}')
        return self.name, result[0], result[1], time.time() - t0

    def stop(self):
        if self.proc and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)


class Failure(Exception):
    pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('config', type=Path)
    ap.add_argument('--only', nargs='+', metavar='NAME')
    ap.add_argument('--jobs', type=int)
    ap.add_argument('--results', type=Path)
    ap.add_argument('--qemu', help='folder with qemu-system-sparc/-hppa (overrides the config)')
    a = ap.parse_args()
    config = json.loads(a.config.read_text())
    tests = [t for t in config['tests'] if not a.only or t['name'] in a.only]
    if a.only and len(tests) != len(a.only):
        sys.exit(f'unknown test in --only; tests are: {", ".join(t["name"] for t in config["tests"])}')
    results = (a.results or Path(config.get('results', 'regress-results'))).resolve()
    qemu = a.qemu or config.get('qemu')
    ocr = ocr_tool()
    jobs = a.jobs or config.get('jobs', 3)
    say(f'{len(tests)} tests, {jobs} at a time, results in {results}')
    runs = [Test(t, config, results, qemu, ocr) for t in tests]
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        out = list(ex.map(lambda t: t.run(), runs))
    passed = sum(r[1] == 'PASS' for r in out)
    say(f'\n{passed} of {len(out)} passed')
    for name, res, why, secs in out:
        say(f'  {res}  {name:28} {secs:5.0f} s  {why}')
    sys.exit(0 if passed == len(out) else 1)


if __name__ == '__main__':
    main()
