# GBDK-2020 toolchain for Android

Scripts that cross-compile the full GBDK-2020 toolchain (SDCC + GBDK tools)
into **static aarch64 Android executables**, for the app to run on device.
Static linking means no dependency on `libc++_shared.so` or on the device's
bionic version.

## Inputs

| Input | Where from |
|---|---|
| Android NDK | `https://dl.google.com/android/repository/android-ndk-r28c-linux.zip` |
| SDCC source | `svn checkout -r 16705 https://svn.code.sf.net/p/sdcc/code/trunk/sdcc` (revision used by GBDK 4.6.0) |
| GBDK's SDCC patches | `Patches/` from github.com/gbdk-2020/gbdk-2020-sdcc |
| GBDK source | github.com/gbdk-2020/gbdk-2020 (`gbdk-support/`) |
| GBDK release | any official 4.6.0 release, for `include/` and `lib/` (target code, host-independent) |

Subversion behind an HTTP proxy needs `http-proxy-host`/`http-proxy-port` in
`~/.subversion/servers`; it ignores `HTTPS_PROXY`.

## Build

```sh
./build-sdcc.sh       <ndk> <sdcc-src> <gbdk-sdcc/Patches> out/
./build-gbdk-tools.sh <ndk> <gbdk-src> out/
```

Result: `out/bin/` (sdcc, sdcpp, sdasgb, sdldgb, …, lcc, png2asset, makebin,
romusage, …: 24 tools, same set as the official release) and
`out/libexec/sdcc/cc1`. Combine with the release's `include/` and `lib/` for
a complete GBDK tree.

Build host requirements (Ubuntu): `bison flex texinfo libboost-dev make patch`.

### Android-specific changes

- Boost headers are exposed on their own (`boostinc/boost`), so no glibc
  headers leak into the bionic build.
- `ac_cv_func_qsort_r=no`: bionic only declares `qsort_r` from API 36, but
  `libc.a` defines it, so configure's link test is wrong. libctf then uses
  its own fallback.
- GBDK's Makefiles are driven with a `TOOLSPREFIX` that points at wrappers
  around the NDK's clang with `-static`; `strip` on `PATH` is the NDK's.

Harmless log noise: SDCC's trimmed GCC (`support/cpp`) probes for aarch64
host `.def` files that it does not ship. The resulting `sdcpp`/`cc1` work.

## Verification

Checked on an x86-64 Linux host by running the Android binaries under
`qemu-aarch64` (user mode), next to the official GBDK 4.6.0 linux-arm64
release under the same emulator, and comparing outputs byte for byte. See
`verify-under-qemu.md` for the procedure and results.
