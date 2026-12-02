# Verifying the Android toolchain under qemu

The Android binaries are static aarch64 executables, so they run on an
x86-64 Linux host with `qemu-aarch64` (user mode) and no Android system.
The official GBDK linux-arm64 release runs under the same emulator with
`-L /usr/aarch64-linux-gnu` (Ubuntu: `qemu-user libc6-arm64-cross`).

## Test trees

Two GBDK trees share the release's `include/` and `lib/`:

- `t-ref`: official GBDK 4.6.0 linux-arm64 binaries
- `t-android`: binaries from `build-sdcc.sh` + `build-gbdk-tools.sh`

Without binfmt_misc, child processes (lcc → sdcc → sdcpp → cc1 …) cannot be
exec'd directly, so each tree's `bin/` and `libexec/sdcc/cc1` hold wrapper
scripts and the real binaries live in `.real/`:

```sh
#!/bin/sh
exec qemu-aarch64 [-L /usr/aarch64-linux-gnu] -0 "$0" /path/to/.real/bin/<tool> "$@"
```

`-0 "$0"` keeps `argv[0]` pointing at the wrapper, so tools still find their
siblings and `include/`/`lib/` relative to `bin/`.

## Results

| Test | Result |
|---|---|
| `sdcc --version` | `4.6.2 #16705`, same as the official release |
| Tool set | identical (24 tools in `bin/`, plus `libexec/sdcc/cc1`) |
| Hello world (`lcc -o hello.gb hello.c`) | byte-identical ROM (sha256 `fb02783e…`) |
| All `examples/gb` and `examples/cross-platform` (`TARGETS=gb`) | in progress |
