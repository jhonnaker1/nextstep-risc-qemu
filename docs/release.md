# Making a release download

The downloads are built by GitHub Actions
([.github/workflows/build.yml](../.github/workflows/build.yml)) on every
change to `patches/`, `scripts/` or the workflow itself, with the steps below: Linux x86-64 on
Ubuntu 22.04, macOS arm64 on macOS 15 and Windows x86-64 on Windows Server
2022 with MSYS2 UCRT64 (SDL window, DirectSound; the download is a `.zip`
with PowerShell scripts). The firmware is built once, in the Linux job
(macOS and Windows runners have no HP PA-RISC or SPARC cross compilers),
and the other jobs use those same two files. Each archive is one of the run's
artifacts; download them from the run's page and attach them to the release.

To build the macOS download on a Mac instead, you need Homebrew (pkg-config,
glib, pixman, libslirp, libpng, jpeg-turbo, zstd, ninja), plus `hppa-linux-gnu-` and
`sparc-linux-gnu-` cross compilers and `toke` from fcode-utils on the `PATH`
for the firmware.

1. Extract a fresh `qemu-11.1.4.tar.xz` and apply every patch, in the
   README's order (common, hppa, sparc, openbios). There must be no fuzz.
2. Configure only what the scripts use, and rewrite source paths:

   ```sh
   T=$PWD; mkdir build && cd build
   ../configure --target-list=hppa-softmmu,sparc-softmmu --enable-cocoa \
     --audio-drv-list=coreaudio --enable-slirp --disable-docs --disable-werror \
     --disable-gnutls --disable-nettle --disable-gcrypt --disable-curl --disable-libssh \
     --disable-capstone --disable-sdl --disable-sdl-image --disable-gtk --disable-vte \
     --disable-fuse --disable-libiscsi --disable-libnfs --disable-opengl \
     --disable-virglrenderer --disable-spice --disable-libusb --disable-usb-redir \
     --disable-smartcard --disable-lzo --disable-snappy --disable-bzip2 --disable-curses \
     --disable-xkbcommon --disable-libudev --disable-rbd --disable-hvf --disable-dbus-display \
     --extra-cflags="-ffile-prefix-map=$T=qemu-11.1.4"
   ninja qemu-system-sparc qemu-system-hppa qemu-img
   ```

3. SeaBIOS-hppa (32-bit), versioned so the build machine's name and time stay
   out of it, stripped into `build/`:

   ```sh
   cd roms/seabios-hppa
   echo seabios-hppa-v25-0-g6d6a72c2 > .version
   make parisc CROSS_PREFIX=hppa-linux-gnu- PYTHON=python3 CPP=hppa-linux-gnu-cpp \
     EXTRAVERSION=-nextstep-risc-qemu     # the 64-bit half may fail; it isn't used
   hppa-linux-gnu-strip -o ../../build/hppa-firmware-nextstep.img out/hppa-firmware.img
   ```

4. OpenBIOS: `cd roms/openbios && ./config/scripts/switch-arch sparc32 && make`.
5. Tests, in `build/`: put the patched OpenBIOS where QEMU's own SPARC tests
   look for the default one (stock OpenBIOS no longer starts on the patched
   SS-4 and Voyager; see patches/openbios/02), then run our register-level
   tests (`patches/common/03`), QEMU's SPARC and HPPA tests and the ptimer
   unit test:

   ```sh
   F=qemu-bundle/usr/local/share/qemu/openbios-sparc32   # a link to ../pc-bios/
   rm "$F" && cp ../roms/openbios/obj-sparc32/openbios-builtin.elf "$F"
   ./pyvenv/bin/meson test --suite qtest-sparc --suite qtest-hppa
   ./pyvenv/bin/meson test ptimer-test
   ```

6. Package and test, from this repository:

   ```sh
   python3 scripts/package.py --tree /path/to/qemu-11.1.4 --out dist
   python3 scripts/smoke-bundle.py dist/nextstep-risc-qemu-*-macos-arm64.tar.gz
   ```

   The packager strips debug symbols, copies the libraries into `lib/`,
   rewrites their load paths, signs everything ad hoc and refuses to package
   if a local path or the user name is inside. The smoke test unpacks the
   archive and starts the HP 715, SS-20 and SS-5 firmware from it.
7. Unpack the macOS download and boot real guests from it: `python3
   scripts/regress.py my-tests.json --qemu /path/to/unpacked/bin`, with a test
   list that also names the download's firmware (see
   [regress.md](regress.md)).
8. Make the source archive from a fresh copy, not the build tree: extract
   `qemu-11.1.4.tar.xz` again, apply every patch, add
   `roms/seabios-hppa/.version` as in step 3, and pack that as
   `nextstep-risc-qemu-11.1.4-COMMIT-source.tar.xz` (owner 0, no macOS
   metadata). A built tree holds files that name the build machine: the
   `subprojects/dtc` git clone (with the user's git identity in its log),
   `roms/openbios/config-host.mak` and firmware build logs. Check the archive
   for your email address, home folder and user name before publishing.
9. Publish the downloads (all three from the same CI run's artifacts), the
   source archive and their `.sha256` files as a GitHub release, tagged at the
   commit they were built from.
