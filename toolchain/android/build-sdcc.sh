#!/usr/bin/env bash
# Cross-compile GBDK-2020's SDCC for Android (aarch64, static executables).
#
# Usage: build-sdcc.sh <ndk-dir> <sdcc-src-dir> <gbdk-sdcc-patches-dir> <out-dir>
#
#   ndk-dir      Android NDK (tested with r28c)
#   sdcc-src-dir SDCC trunk "sdcc/" checkout at the revision GBDK uses
#                (4.6.0: svn checkout -r 16705 https://svn.code.sf.net/p/sdcc/code/trunk/sdcc)
#   patches-dir  Patches/ from github.com/gbdk-2020/gbdk-2020-sdcc
#   out-dir      receives bin/ and libexec/sdcc/ in GBDK's layout
#
# Mirrors the Linux job of gbdk-2020-sdcc's sdcc_build.yml (same ports and
# configure flags), plus the changes Android needs. Each one is commented.
set -euo pipefail

NDK=$(realpath "$1"); SRC=$(realpath "$2"); PATCHES=$(realpath "$3"); OUT=$4
API=${ANDROID_API:-29}
JOBS=${JOBS:-$(nproc)}
TC=$NDK/toolchains/llvm/prebuilt/linux-x86_64
BUILD=${BUILD_DIR:-$PWD/build-sdcc-android}

# --- patches (idempotent: skip if already applied) ---------------------------
for p in $(ls -v "$PATCHES"/*.patch); do
    # GBDK's patches are relative to SDCC trunk root ("sdcc/src/..."); the
    # checkout here is trunk/sdcc, hence -p1.
    if patch -p1 -f -s --dry-run -d "$SRC" < "$p" >/dev/null 2>&1; then
        echo "patch: $(basename "$p")"
        patch -p1 -f -s -d "$SRC" < "$p"
    else
        echo "patch: $(basename "$p") (already applied)"
    fi
done

# --- boost: SDCC only needs headers. Expose just boost/, not all of /usr/include,
# so no glibc headers leak into the bionic build.
BOOST_INC=${BOOST_INC:-/usr/include}
mkdir -p "$BUILD/boostinc"
ln -sfn "$BOOST_INC/boost" "$BUILD/boostinc/boost"

export CC="$TC/bin/aarch64-linux-android$API-clang"
export CXX="$TC/bin/aarch64-linux-android$API-clang++"
export AR="$TC/bin/llvm-ar" RANLIB="$TC/bin/llvm-ranlib" STRIP="$TC/bin/llvm-strip"
export CPPFLAGS="-I$BUILD/boostinc"
# Static executables: no libc++_shared.so / bionic version coupling on device.
export LDFLAGS="-static"

# Android: bionic only declares qsort_r from API 36, but libc.a defines it, so
# configure's link test wrongly reports it. Use libctf's own fallback.
export ac_cv_func_qsort_r=no

mkdir -p "$BUILD"
cd "$BUILD"
"$SRC/configure" --host=aarch64-linux-android --build=x86_64-linux-gnu \
    --disable-shared \
    --enable-sm83-port --enable-z80-port --enable-mos6502-port --enable-mos65c02-port \
    --disable-f8-port --disable-f8l-port --disable-ez80-port --disable-r800-port \
    --disable-mcs51-port --disable-z180-port --disable-r2k-port --disable-r2ka-port \
    --disable-r3ka-port --disable-r4k-port --disable-r5k-port --disable-r6k-port \
    --disable-tlcs90-port --disable-ez80_z80-port --disable-z80n-port \
    --disable-ds390-port --disable-ds400-port --disable-pic14-port --disable-pic16-port \
    --disable-hc08-port --disable-s08-port --disable-stm8-port --disable-pdk13-port \
    --disable-pdk14-port --disable-pdk15-port \
    --disable-ucsim --disable-doc --disable-device-lib
make -j"$JOBS"

# --- install in GBDK's layout ------------------------------------------------
mkdir -p "$OUT/bin" "$OUT/libexec/sdcc"
cp -f src/sdcc "$OUT/bin/"
for t in sdar sdranlib sdobjcopy sdnm; do
    cp -f "support/sdbinutils/binutils/$t" "$OUT/bin/"
done
cp -f support/cpp/gcc/cpp "$OUT/bin/sdcpp"
cp -f support/cpp/gcc/cc1 "$OUT/libexec/sdcc/cc1"
for t in sdasgb sdasz80 sdas6500 sdldgb sdldz80 sdld6808 sdld packihx; do
    [ -f "bin/$t" ] && cp -f "bin/$t" "$OUT/bin/"
done
"$STRIP" "$OUT"/bin/* "$OUT"/libexec/sdcc/cc1
echo "SDCC for Android installed to $OUT"
