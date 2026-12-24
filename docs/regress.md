# Boot regression tests

`scripts/regress.py` boots your own guest disks hidden, types what a person
would type (`-v` at `boot:`, `boot disk0` at `ok`), and checks what the
machine shows. Run it before and after changing a patch, and on a release
download before publishing it. It needs your own media, disks and Sun PROMs,
and macOS for reading the screen, so it runs on your Mac, not on GitHub's
servers.

```sh
python3 scripts/regress.py my-tests.json                 # every test ("jobs" or --jobs at a time)
python3 scripts/regress.py my-tests.json --only ss20-nextstep hp715-nextstep
python3 scripts/regress.py my-tests.json --qemu /path/to/download/bin   # test a release
```

It prints PASS or FAIL for each test as it finishes, then a summary, and
exits non-zero if anything failed. Each test's folder under the results
folder keeps its serial log, QEMU output and `final.png`, the last screen.

## How it works

- Each test runs `scripts/boot-ss20.sh` or `scripts/boot-715.sh`, copied into
  its own results folder, so tests run side by side. `-snapshot` is always
  added: no disk is changed. A test whose `DISK=` doesn't exist fails at once
  (the boot script would otherwise create an empty disk there).
- The screen is read through QEMU's `screendump` and macOS's built-in text
  recognition (`scripts/ocr.swift`, compiled on first use into
  `~/Library/Caches/nextstep-risc-qemu/`). The serial console is read from the
  boot script's log.
- Keys are typed through the QEMU monitor (`kbd.py` / `kbd715.py`).

## The test list

A JSON file. [regress-example.json](regress-example.json) has the tests used
for this project, with `/path/to/` where your files go:

- `qemu`: folder with `qemu-system-sparc` and `qemu-system-hppa` (your build
  folder, or a release download's `bin/`); `--qemu` overrides it.
- `jobs`: how many tests run at once (default 3); `--jobs` overrides it.
- `results`: the results folder; `--results` overrides it.
- `env`: variables for every test (here the NEXTSTEP CD as `ISO`).
- `tests`: each with
  - `name`, `script` (`boot-ss20.sh`, the default, or `boot-715.sh`),
    `args` (after the script's own; for the HP 715 `["disk", "-display", "none"]`),
  - `env`: the boot script's variables (`DISK`, `ROM`, `MACH`, `VGA`, `FW`, ...),
  - `files`: files copied into the test folder first, e.g. an NVRAM copy
    (`{"nv.bin": "/path/to/ss20-nvram.bin"}` with `"NVRAM": "nv.bin"`),
    so the original is never written,
  - `steps`, in order:
    - `{"wait": "REGEX", "on": "screen", "timeout": 300}`: wait until a line
      of the screen (or `"on": "serial"`) matches, case-insensitive; a list
      of REGEXes means any of them,
    - `{"type": "-v\r"}`: type on the machine's keyboard,
      with `"retype_if": "REGEX"` it types again (up to 3 times) when the
      screen then shows REGEX once more than before, within `"within"`
      seconds (default 8): under load a key can repeat (`boot diisk0`),
    - `{"sleep": 5}`,
  - `fail`: REGEXes that fail the test at once if the serial console shows
    them (e.g. `"panic\\b"`).
  - `note`: free text, ignored.

The last wait decides the test: the NEXTSTEP and OPENSTEP tests wait for the
login panel's "Password", Solaris for "console login" or CDE's "user name".
The HP 715 needs the patched SeaBIOS-hppa as `FW=`, and the OpenBIOS tests the
patched OpenBIOS as `OPENBIOS=`. `--qemu` changes only the programs, not these
two: the scripts run from the results folder, where they can't find a
download's own firmware. To test a download completely, use a copy of the list
with `FW` and `OPENBIOS` set to its `share/qemu/hppa-firmware-nextstep.img` and
`share/qemu/openbios-sparc32-nextstep.elf`.
