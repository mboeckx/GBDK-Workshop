#!/usr/bin/env bash
# Cross-compile GBDK-2020's host tools (lcc, png2asset, makebin, ...) for
# Android (aarch64, static executables), using GBDK's own Makefiles.
#
# Usage: build-gbdk-tools.sh <ndk-dir> <gbdk-src-dir> <out-dir>
#
#   gbdk-src-dir  GBDK-2020 source tree (the one with gbdk-support/)
#   out-dir       receives bin/ in GBDK's layout
#
# The Game Boy libraries (lib/) and headers (include/) are target code and
# identical for every host, so they are taken from any official release.
set -euo pipefail

NDK=$(realpath "$1"); SRC=$(realpath "$2"); OUT=$3
API=${ANDROID_API:-29}
TC=$NDK/toolchains/llvm/prebuilt/linux-x86_64
BUILD=${BUILD_DIR:-$PWD/build-gbdk-android}
TOOLS="lcc ihxcheck bankpack png2asset gbcompress makecom makenes makebin png2hicolorgb romusage"

# GBDK's Makefiles call $(TOOLSPREFIX)gcc / g++ / ar / ranlib / strip.
# Provide those names as wrappers around the NDK's clang, always linking
# statically.
WRAP=$BUILD/wrap
mkdir -p "$WRAP"
cat > "$WRAP/android-gcc" <<EOF
#!/bin/sh
exec "$TC/bin/aarch64-linux-android$API-clang" -static "\$@"
EOF
cat > "$WRAP/android-g++" <<EOF
#!/bin/sh
exec "$TC/bin/aarch64-linux-android$API-clang++" -static -static-libstdc++ "\$@"
EOF
ln -sfn "$TC/bin/llvm-ar" "$WRAP/android-ar"
ln -sfn "$TC/bin/llvm-ranlib" "$WRAP/android-ranlib"
ln -sfn "$TC/bin/llvm-strip" "$WRAP/android-strip"
chmod +x "$WRAP/android-gcc" "$WRAP/android-g++"
PREFIX="$WRAP/android-"
# Some Makefiles (png2asset) call plain `strip`; make that the NDK's.
mkdir -p "$WRAP/path"
ln -sfn "$TC/bin/llvm-strip" "$WRAP/path/strip"
export PATH="$WRAP/path:$PATH"

# Build in a copy so the source tree stays clean.
rm -rf "$BUILD/src"
cp -a "$SRC" "$BUILD/src"
# Android/portability patches (see patches/gbdk/*.patch headers).
PATCH_DIR=$(dirname "$(realpath "$0")")/patches/gbdk
for p in $(ls -v "$PATCH_DIR"/*.patch 2>/dev/null); do
    echo "patch: $(basename "$p")"
    patch -p1 -f -s -d "$BUILD/src" < "$p"
done
mkdir -p "$OUT/bin"
for t in $TOOLS; do
    echo "== $t"
    make -C "$BUILD/src/gbdk-support/$t" TOOLSPREFIX="$PREFIX" TARGETDIR=/ \
        --no-print-directory -j"${JOBS:-$(nproc)}"
    # Each tool's Makefile names its output after the tool.
    bin=$(find "$BUILD/src/gbdk-support/$t" -maxdepth 2 -type f -name "$t" -perm -u+x | head -1)
    [ -n "$bin" ] || { echo "no binary for $t" >&2; exit 1; }
    cp -f "$bin" "$OUT/bin/$t"
done
"$TC/bin/llvm-strip" "$OUT"/bin/*
echo "GBDK tools for Android installed to $OUT"
