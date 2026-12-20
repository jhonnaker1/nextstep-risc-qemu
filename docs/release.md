# Making a macOS release download

Done on a Mac with Homebrew (glib, pixman, libslirp, libpng, jpeg-turbo,
zstd, ninja, meson's Python), plus `hppa-linux-gnu-` and `sparc-linux-gnu-`
cross compilers and `toke` from fcode-utils on the `PATH`.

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
5. Package and test, from this repository:

   ```sh
   python3 scripts/package-macos.py --tree /path/to/qemu-11.1.4 --out dist
   python3 scripts/smoke-bundle.py dist/nextstep-risc-qemu-*-macos-arm64.tar.gz
   ```

   The packager strips debug symbols, copies the libraries into `lib/`,
   rewrites their load paths, signs everything ad hoc and refuses to package
   if a local path or the user name is inside. The smoke test unpacks the
   archive and starts the HP 715, SS-20 and SS-5 firmware from it.
6. Boot real guests from the download: `python3 scripts/regress.py
   my-tests.json --qemu dist/nextstep-risc-qemu-*-macos-arm64/bin` (see
   [regress.md](regress.md)).
7. Pack the patched source tree (without `build/` and firmware build output)
   as `nextstep-risc-qemu-11.1.4-COMMIT-source.tar.xz`, and publish both
   archives and the `.sha256` file as a GitHub release.
