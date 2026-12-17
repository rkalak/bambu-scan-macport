#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_NAME="Bambu Scan (macport).app"
APP_DIR="$ROOT/dist/$APP_NAME"
DMG_PATH="$ROOT/dist/BambuScan-0.1.2-arm64.dmg"
REPO_ONLY=0
ALLOW_PARTIAL="${ALLOW_PARTIAL:-0}"

if [[ "${1:-}" == "--repo-only" ]]; then
  REPO_ONLY=1
elif [[ "${1:-}" == "--s1-usb" ]]; then
  APP_NAME="Bambu Scan (S1 USB).app"
  APP_DIR="${BAMBUSCAN_USB_STAGE:?missing USB release staging directory}/$APP_NAME"
  DMG_PATH="${BAMBUSCAN_USB_DMG:-$ROOT/dist/BambuScan-S1-USB-0.1.2-usb.2-arm64.dmg}"
  ALLOW_PARTIAL=0
fi

fail() {
  echo "AUDIT FAIL: $*" >&2
  exit 1
}

echo "==> [1/3] Auditing git repository tracked & pending files"
TRACKED_FILES="$(git -C "$ROOT" ls-files)"
STATUS_FILES="$(git -C "$ROOT" status --porcelain | cut -c4- | sed 's/^"//;s/"$//')"

check_git_paths() {
  local label="$1"
  local list="$2"
  while IFS= read -r path; do
    [[ -z "$path" ]] && continue
    case "$path" in
      crates/ptx2msl/tests/fixtures/*.ptx)
        continue
        ;;
      *.exe|*.msi|*.dll|*.so|*.dylib|*.model|*.fatbin|*.cubin|*.ptx|*.bspreset|*.qm|*.dmg|*.app|*.app/*|ExtractedApp/*|ExtractedPTX/*|WinePrefix/*|Bambu_Scan_*|*/gs_emul.c)
        fail "$label contains prohibited binary/proprietary file: $path"
        ;;
    esac
  done <<< "$list"
}

check_git_paths "git ls-files" "$TRACKED_FILES"
check_git_paths "git status" "$STATUS_FILES"
echo "    OK: git tree contains zero proprietary or distribution binaries"

if [[ "$REPO_ONLY" == "1" ]]; then
  echo "AUDIT PASSED (--repo-only)"
  exit 0
fi

audit_app_bundle() {
  local bundle="$1"
  local label="$2"
  echo " -> Auditing $label ($bundle)"

  [[ -d "$bundle/Contents/MacOS" ]] || fail "$label missing Contents/MacOS"
  [[ -f "$bundle/Contents/Info.plist" ]] || fail "$label missing Contents/Info.plist"
  local wine_dir="$bundle/Contents/Resources/wine"
  local legacy_mesa="$wine_dir/mesa-zink"
  [[ ! -e "$legacy_mesa" && ! -L "$legacy_mesa" ]] || fail "$label contains the legacy Mesa shader replacements"
  if [[ -d "$wine_dir" || "$ALLOW_PARTIAL" != "1" ]]; then
    (
      cd "$wine_dir/mesa" &&
        shasum -a 256 -c --status <<'CHECKSUMS'
82899c9768c70fa060be588eb1fa831abbb83c6bed4071a4c7df86abb89bb12a  opengl32.dll
ee6a83b17f59075a0d35cc782c522131d7c536b21d58070bd8faa5ae5689735b  libgallium_wgl.dll
CHECKSUMS
    ) || fail "$label is missing the stock Mesa 26.3.1 OpenGL DLLs or their checksums differ"
    # GPU OpenGL built by wine-dlls/mesa-kk from pinned Mesa: zink DLLs plus the x86_64 KosmicKrisp Vulkan driver
    local kk="$wine_dir/mesa-kk"
    for f in opengl32.dll libgallium_wgl.dll MESA_NOTICE.txt vulkan/libMoltenVK.dylib vulkan/libvulkan_kosmickrisp.dylib; do
      [[ -f "$kk/$f" ]] || fail "$label missing mesa-kk/$f"
    done
    for f in "$kk"/vulkan/*.dylib; do
      [[ "$(file -b "$f")" == *x86_64* ]] || fail "$label ${f#$bundle/} is not x86_64 (Wine runs under Rosetta)"
    done
  fi
  plutil -lint "$bundle/Contents/Info.plist" >/dev/null || fail "$label Info.plist failed plutil -lint"

  local launcher="$bundle/Contents/MacOS/BambuScanLauncher"
  [[ -x "$launcher" ]] || fail "$label missing BambuScanLauncher"
  local launcher_arch
  launcher_arch="$(file -b "$launcher")"
  [[ "$launcher_arch" == *"arm64"* ]] || fail "$label BambuScanLauncher is not arm64: $launcher_arch"

  if [[ -f "$bundle/Contents/MacOS/bambuscan-engine" ]]; then
    local engine_arch
    engine_arch="$(file -b "$bundle/Contents/MacOS/bambuscan-engine")"
    [[ "$engine_arch" == *"arm64"* ]] || fail "$label bambuscan-engine is not arm64: $engine_arch"
  elif [[ "$ALLOW_PARTIAL" != "1" ]]; then
    fail "$label missing Contents/MacOS/bambuscan-engine"
  fi

  codesign --verify --strict --verbose=2 "$bundle" || fail "$label codesign verification failed"

  # Ensure ZERO proprietary Bambu Scan assets or vendor binaries exist inside bundle
  while IFS= read -r -d '' f; do
    local rel="${f#$bundle/}"
    local base
    base="$(basename "$f")"
    case "$base" in
      Bambu_Scan_*.exe|"Bambu Scan.exe"|"Bambu Scan Launcher.exe"|"Bambu Scan Preheat.exe"|crashpad_handler.exe|DeepFusion.dll|Superdog.dll|SceneRenderer.dll|Meas.dll|Mesh.dll|MeshDiscret.dll|recon_forte.dll|core_grail.dll|stitch_glide.dll|Qt6*.dll|opencv_*.dll|pcl_*.dll|mkl_*.dll|TK*.dll|OpenCL.dll|nvinfer_plugin*.dll|nvonnxparser*.dll|cudnn*.dll|cublas*.dll|BambuScanConfig.db|BambuScanSmartConfig.db|*.model|*.ptx|*.fatbin|*.cubin|*.bspreset|*.qm)
        fail "$label contains prohibited proprietary file: $rel"
        ;;
    esac

    # Outside Contents/Resources/wine/, reject ANY .exe/.dll
    if [[ "$rel" != Contents/Resources/wine/* ]]; then
      case "$base" in
        *.exe|*.dll)
          fail "$label contains unexpected Windows binary outside Wine runtime: $rel"
          ;;
      esac
    else
      # Even inside Wine runtime, reject oversized (>2 MiB) cudart/nvinfer vendor redistributables
      case "$base" in
        cudart64_*.dll|nvinfer_*.dll)
          local sz
          sz="$(stat -f%z "$f")"
          if (( sz > 2097152 )); then
            fail "$label contains oversized vendor CUDA/TensorRT DLL ($sz bytes): $rel"
          fi
          ;;
      esac
    fi
  done < <(find "$bundle" -type f -print0)

  echo "    OK: $label passed clean-bundle, arm64 arch, and codesign checks"
}

audit_s1_payload() {
  local payload="$1"
  local wine="$payload/$APP_NAME/Contents/Resources/wine/lib/wine"
  local mac_driver="$wine/x86_64-unix/winemac.so"
  local source_dir="$payload/Wine-source/native/s1-zoom"
  local f
  [[ -L "$payload/Applications" && "$(readlink "$payload/Applications")" == /Applications ]] ||
    fail "Incorrect Applications shortcut in $payload"
  cmp "$ROOT/LICENSE" "$payload/LICENSE.txt"
  cmp "$ROOT/packaging/S1-USB.txt" "$payload/Read Me.txt"
  grep -Fq 'v0.1.2-usb.2' "$payload/Read Me.txt" || fail "Stale S1 release instructions"
  cmp "$ROOT/wine-dlls/wineusb/build/x86_64-windows/wineusb.sys" "$wine/x86_64-windows/wineusb.sys"
  [[ -f "$mac_driver" && ! -L "$mac_driver" && "$(lipo -archs "$mac_driver")" == x86_64 ]] ||
    fail "Missing or incorrect architecture for $mac_driver"
  codesign --verify --strict "$mac_driver" || fail "Invalid winemac.so signature"
  [[ "$(codesign -dvv "$mac_driver" 2>&1)" == *"(adhoc,runtime)"* ]] ||
    fail "Expected ad-hoc signature with hardened runtime on winemac.so"
  LC_ALL=C grep -aq 'BAMBUSCAN_DISABLE_TRACKPAD_ZOOM' "$mac_driver" ||
    fail "Missing S1 zoom override in winemac.so"

  cmp "$ROOT/build/s1-zoom/wine-11.0/COPYING.LIB" "$payload/WINE-LICENSE.txt"
  [[ -x "$source_dir/build.sh" ]] || fail "Missing executable Wine rebuild script"
  for f in build.sh Makefile README.md s1_zoom.h wine-11.0.patch; do
    cmp "$ROOT/native/s1-zoom/$f" "$source_dir/$f"
  done
  (
    cd "$payload" &&
      shasum -a 512 -c - <<'CHECKSUMS'
a2c3db14f8cf0d19927466805c8f17c68ee7e93d1196d1162dd2279af497c21ec611a63f7a9de59953bbdfdb44c87d7bf55373c6533224a5d54e434c29428d1b  Wine-source/build/s1-zoom/wine-11.0.tar.xz
24acb0c867ba75d5b79d3e083884d5bdc8cf888feabf61492cae618ff6aaa8b786b8f1fff461031ec1184254bc8867bd85b50f8c2ef42b605192c47bfd170507  WINE-LICENSE.txt
CHECKSUMS
  ) || fail "Wine 11.0 source or license checksum mismatch in $payload"
}

echo "==> [2/3] Auditing $APP_NAME"
if [[ -d "$APP_DIR" ]]; then
  audit_app_bundle "$APP_DIR" "$APP_NAME"
else
  fail "Missing bundle at $APP_DIR"
fi
if [[ "${1:-}" == "--s1-usb" ]]; then
  audit_s1_payload "$BAMBUSCAN_USB_STAGE"
fi

echo "==> [3/3] Auditing mounted DMG ($DMG_PATH)"
[[ -f "$DMG_PATH" ]] || fail "DMG not found at $DMG_PATH"

MNT_DIR="$(mktemp -d /private/tmp/bambuscan-dmg-audit.XXXXXX)"
cleanup() {
  if mount | grep -q "on $MNT_DIR "; then
    hdiutil detach "$MNT_DIR" -quiet || hdiutil detach "$MNT_DIR" -force -quiet || true
  fi
  rmdir "$MNT_DIR" 2>/dev/null || true
}
trap cleanup EXIT

hdiutil attach "$DMG_PATH" -nobrowse -readonly -mountpoint "$MNT_DIR" -quiet
[[ -d "$MNT_DIR/$APP_NAME" ]] || fail "Mounted DMG missing $APP_NAME"
[[ -L "$MNT_DIR/Applications" ]] || fail "Mounted DMG missing /Applications symlink"
audit_app_bundle "$MNT_DIR/$APP_NAME" "mounted DMG $APP_NAME"
if [[ "${1:-}" == "--s1-usb" ]]; then
  audit_s1_payload "$MNT_DIR"
  diff -qr "$APP_DIR" "$MNT_DIR/$APP_NAME" || fail "Mounted app differs from signed staging bundle"
  diff -qr "$BAMBUSCAN_USB_STAGE/Wine-source" "$MNT_DIR/Wine-source" ||
    fail "Mounted Wine sources differ from staging"
fi

echo "AUDIT PASSED: checked repository paths, app bundle, and disk image."
