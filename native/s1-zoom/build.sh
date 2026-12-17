#!/bin/bash
# SPDX-License-Identifier: MIT
# Rebuild the Unix half of Wine's Mac driver. Never write into the input app.
set -euo pipefail
export LC_ALL=C
here="$(cd "$(dirname "$0")" && pwd)"
out="$here/../../build/s1-zoom"
runtime="${WINE_UNIX_DIR:-$HOME/Applications/Bambu Scan (S1 USB).app/Contents/Resources/wine/lib/wine/x86_64-unix}"
for lib in ntdll.so win32u.so winemac.so; do
    [[ -r "$runtime/$lib" ]] || { echo "Missing $runtime/$lib. Set WINE_UNIX_DIR." >&2; exit 1; }
done
export WINE_UNIX_DIR="$(cd "$runtime" && pwd)"
command -v x86_64-w64-mingw32-widl >/dev/null || { echo 'Install mingw-w64 to provide WIDL.' >&2; exit 1; }

mkdir -p "$out/wine-11.0"
cd "$out"
work="$(mktemp -d "$PWD/compile.XXXXXXXX")"
trap 'rm -r "$work"' EXIT
export TMPDIR="$work"
archive=wine-11.0.tar.xz
# Checked independently against Gentoo's app-emulation/wine-vanilla/Manifest.
sha512=a2c3db14f8cf0d19927466805c8f17c68ee7e93d1196d1162dd2279af497c21ec611a63f7a9de59953bbdfdb44c87d7bf55373c6533224a5d54e434c29428d1b
if [[ ! -e "$archive" ]]; then
    curl -fsSL --proto '=https' --retry 3 --max-time 180 \
        "https://dl.winehq.org/wine/source/11.0/$archive" -o "$work/$archive"
    (cd "$work" && printf '%s  %s\n' "$sha512" "$archive" | shasum -a 512 -c -)
    mv "$work/$archive" "$archive"
fi
printf '%s  %s\n' "$sha512" "$archive" | shasum -a 512 -c -

# Always apply the current patch to a pristine source tree. Only the verified
# archive is cached, so patch/header changes cannot leave stale object files.
cd "$work"
tar -xJf "../$archive" wine-11.0/include wine-11.0/dlls/winemac.drv wine-11.0/COPYING.LIB
patch -f -F 0 -p1 -d wine-11.0 < "$here/wine-11.0.patch"
mkdir gen objects
# The only configure feature probe used by winemac.drv on this SDK.
cat > gen/config.h <<'CONFIG'
#ifndef __WINE_CONFIG_H
#define __WINE_CONFIG_H
#define HAVE_MTLDEVICE_REGISTRYID 1
#endif
CONFIG
for name in comcat docobj exdisp msxml oaidl objectarray objidl objidlbase ocidl oleidl \
            propidl propsys servprov shldisp shobjidl shobjidl_core shtypes \
            structuredquerycondition unknwn urlmon wtypes; do
    x86_64-w64-mingw32-widl --win64 --nostdinc -Iwine-11.0/include \
        -h -o "gen/$name.h" "wine-11.0/include/$name.idl"
done
make -f "$here/Makefile" -j"${JOBS:-6}" winemac.so

# Fail before publishing if the driver disagrees with the reference ABI.
describe_driver() {
    local file="$1"
    [[ "$(lipo -archs "$file")" == x86_64 ]] || { echo "Expected x86_64 only: $file" >&2; return 1; }
    nm -gjU "$file" | sort
    nm -m "$file" | grep '(from @rpath/' | sort
    otool -L "$file" | awk 'NR>1 {print $1}'
    otool -l "$file" | awk '/cmd LC_RPATH/{getline; getline; print $2}'
}
describe_driver "$WINE_UNIX_DIR/winemac.so" > original.abi
describe_driver winemac.so > rebuilt.abi
diff -u original.abi rebuilt.abi
file winemac.so
shasum -a 256 winemac.so
mv wine-11.0/COPYING.LIB "$out/wine-11.0/COPYING.LIB"
mv winemac.so "$out/winemac.so"
