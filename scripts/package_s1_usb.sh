#!/usr/bin/env bash
# Package the USB and trackpad fixes with the published v0.1.2 runtime.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
base="BambuScan-0.1.2-arm64.dmg"
expected=c4a70991dd701e9b1e9ee2ee33ba2ff759e4a4e41c6584487dbf258d6c006c98
name='Bambu Scan (S1 USB).app'
dmg='BambuScan-S1-USB-0.1.2-usb.2-arm64.dmg'
mkdir -p build dist
image="${1:-$root/build/$base}"
if [[ $# -eq 0 && ! -e "$image" ]]; then
    curl -fsSL --retry 3 -o "$image" "https://github.com/Zhujingxi/bambu-scan-macport/releases/download/v0.1.2/$base"
fi
printf '%s  %s\n' "$expected" "$image" | shasum -a 256 -c -
driver=build/x86_64-windows/wineusb.sys
make -C wine-dlls/wineusb "$driver"
scratch="$(mktemp -d "$root/build/s1-dist.XXXXXXXX")"
mnt="$scratch/base"
stage="$scratch/stage"
mounted=0
cleanup() {
    if [[ "$mounted" == 1 ]]; then
        hdiutil detach "$mnt" -quiet || return
    fi
    rm -rf "$scratch"
}
trap cleanup EXIT
mkdir "$mnt" "$stage"
hdiutil attach "$image" -nobrowse -readonly -mountpoint "$mnt" -quiet
mounted=1
bundle="$stage/$name"
ditto --noextattr --noacl "$mnt/Bambu Scan (macport).app" "$bundle"
hdiutil detach "$mnt" -quiet
mounted=0
pe=Contents/Resources/wine/lib/wine/x86_64-windows/wineusb.sys
install -m 755 "wine-dlls/wineusb/$driver" "$bundle/$pe"
unix_dir="$bundle/Contents/Resources/wine/lib/wine/x86_64-unix"
WINE_UNIX_DIR="$unix_dir" native/s1-zoom/build.sh
install -m 755 build/s1-zoom/winemac.so "$unix_dir/winemac.so"
cmp build/s1-zoom/winemac.so "$unix_dir/winemac.so"
codesign --force --sign - --options runtime --timestamp=none "$unix_dir/winemac.so"
codesign --verify --strict "$unix_dir/winemac.so"
codesign --force --sign - --preserve-metadata=identifier,entitlements,flags --timestamp=none "$bundle"
codesign --verify --strict "$bundle"
ln -s /Applications "$stage/Applications"
cp LICENSE "$stage/LICENSE.txt"
cp packaging/S1-USB.txt "$stage/Read Me.txt"
cp build/s1-zoom/wine-11.0/COPYING.LIB "$stage/WINE-LICENSE.txt"
# Preserve relative paths so a writable copy can be rebuilt offline.
source_dir="$stage/Wine-source"
mkdir -p "$source_dir/native/s1-zoom" "$source_dir/build/s1-zoom"
cp native/s1-zoom/{build.sh,Makefile,README.md,s1_zoom.h,wine-11.0.patch} "$source_dir/native/s1-zoom/"
cp build/s1-zoom/wine-11.0.tar.xz "$source_dir/build/s1-zoom/"
hdiutil create -quiet -volname 'Bambu Scan (S1 USB)' -srcfolder "$stage" -format UDZO \
    -imagekey zlib-level=9 "$scratch/$dmg"
hdiutil verify -quiet "$scratch/$dmg"
BAMBUSCAN_USB_STAGE="$stage" BAMBUSCAN_USB_DMG="$scratch/$dmg" ./scripts/verify_clean_dist.sh --s1-usb
(cd "$scratch" && shasum -a 256 "$dmg" | tee "$dmg.sha256")
mv "$scratch/$dmg" "$scratch/$dmg.sha256" dist/
