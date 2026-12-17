# Bambu Scan (S1 USB) for Apple Silicon

[**Download the S1 USB disk image**](https://github.com/rkalak/bambu-scan-macport/releases/download/v0.1.2-usb.2/BambuScan-S1-USB-0.1.2-usb.2-arm64.dmg) · [Release notes and SHA-256](https://github.com/rkalak/bambu-scan-macport/releases/tag/v0.1.2-usb.2) · [Original project](https://github.com/Zhujingxi/bambu-scan-macport/tree/v0.1.2)

This fork of MacPort v0.1.2 addresses a wired S1 freeze. A contended Wine 11 mutex could stop the USB worker while macOS still showed the scanner as connected. The replacement uses an exclusive SRW lock. The wrapper leaves scanner firmware alone.

**MacBook zoom.** Use two fingers to scroll over the point cloud. The [Wine 11.0 driver patch](native/s1-zoom/README.md) groups small continuous scroll events, ignores inertia and caps a single stroke at four steps per direction. Lift and scroll again for more range. If the view is empty with a nonzero point count, click **Best view**, the cube inside four corners just above the lower-left orientation cube. Check visibility in the object list. An empty capture with zero points needs a new scan.

The filter uses the window title and canvas layout of Bambu Scan 01.00.00.50. It leaves discrete mouse wheels alone. For the original gesture behavior, quit and launch with `open --env BAMBUSCAN_DISABLE_TRACKPAD_ZOOM=1 "/Applications/Bambu Scan (S1 USB).app"`.

On one test Mac, the old lock timed out and the replacement completed 20 consecutive runs of 8,000 operations each. Two runs of 2,000 cached hub queries passed. USB traffic continued for ten minutes through preview, recording attempts and pauses. These tests establish connection progress. They do not establish reconstruction quality, long-session stability or compatibility with every scanner and Mac. See [USB checks](docs/HARDWARE_TEST_CHECKLIST.md#usb-lock-and-live-session-checks) for the tests.


Run Bambu Lab's Windows **Bambu Scan** 3D scanner software on Apple Silicon Macs. The wrapper uses Wine to run the user-installed Windows app and bridges CUDA compute, USB, and Wi-Fi to macOS.

> [!WARNING]
> **This is an unofficial community project. It is not affiliated with, endorsed by or supported by Bambu Lab.**
> The disk image is ad-hoc signed and has not been notarized by Apple. The original build and this fork share the same local projects, settings and Wine environment. Save your work and quit one before opening the other. Launching either copy reinstalls its own driver.

The wrapper's source and distribution contain the macOS launcher and compatibility code. On first launch, download the official Windows installer from Bambu Lab and select it in the setup window. The wrapper imports it into your local Wine prefix under `~/Library/Application Support/BambuScan/`.

## Upstream compatibility

The original MacPort project reports the following results for Bambu Scan `01.00.00.50` on Apple Silicon running macOS 26.6.2. The USB tests above cover this fork.

| Feature | Status |
| --- | --- |
| App UI and 3D viewport (OpenGL 4.6 via Mesa zink on the GPU on macOS 26+, llvmpipe on the CPU before that) | ✅ |
| CUDA compute on Metal 3 (live scan and marker preview, fusion, meshing, calibration) | ✅ |
| Texture restoration and super-resolution on Metal | ✅ |
| Direct USB 3.0/3.1 connection (Bambu Lab S1 `39ED:0004`, SuperSpeed 5 Gb/s) | ✅ |
| Connecting over the scanner's Wi-Fi hotspot | ✅ |
| Account sign-in (`bambu-scan://` OAuth callback) | ✅ |
| Saving, exporting projects, and **Export to Bambu Studio** | ✅ |
| Intel Macs | ❌ not supported |

## Requirements

- Apple Silicon Mac (`arm64`). Prebuilt release packages target **macOS 26.0** in their native helpers (`bambuscan-engine` and `bambuscan-ptx-compile`); compatibility with macOS 14 and 15 is unverified.
- **Rosetta 2** (the setup window can install it for you)
- **Location Services** and **Local Network** access for Wi-Fi scanning
- **At least 8 GB of free disk space** (for the app, Windows installer, Wine prefix, shader cache, and build outputs if building from source), plus space for scan projects. In testing, build outputs, the installed app, Windows installer, fresh Wine prefix, and shader cache totaled **6.3 GB**, excluding build prerequisites.

## Install

1. Download the arm64 disk image and its matching `.sha256` file from [this fork's release](https://github.com/rkalak/bambu-scan-macport/releases/tag/v0.1.2-usb.2). From the download directory, run `shasum -a 256 -c BambuScan-S1-USB-0.1.2-usb.2-arm64.dmg.sha256` and check for `OK`.
2. Open the image and drag **Bambu Scan (S1 USB).app** to Applications. Some menu labels still display the upstream MacPort name. Review [Apple's guidance on opening downloaded apps](https://support.apple.com/en-us/102445) if macOS displays a warning.
3. Open **Bambu Scan (S1 USB)**. For a fresh setup, download the [official Windows installer](https://bambulab.com/en/download/scan) and use **Choose Local Installer (.exe)...**. The tested version is `01.00.00.50`. The [command-line importer](#import-an-installer-from-the-command-line) verifies its pinned checksum.
4. Wait for initial CUDA shader precompilation. With an empty cache, the first launch takes several minutes (about **6 minutes** on an Apple M5 Max, including just over **5 minutes** for 46 shader modules); `~/Library/Application Support/BambuScan/Logs/prewarm.log` can go several minutes between updates. Later launches reuse the cache.
5. Allow **Location** and **Local Network** access when macOS asks (for Wi-Fi), then connect to the scanner over USB or Wi-Fi.

Exports saved to `D:\` appear in `~/Library/Application Support/BambuScan/SharedExports/`. Files explicitly saved to `E:\` appear in `~/Library/Application Support/BambuScan/UserFiles/Documents/`. To find projects created from **My project**, also check `~/Library/Application Support/BambuScan/WinePrefix/drive_c/users/<username>/Documents/BambuScan/Projects/`. Each project has a `project.bspr` and companion scan data. Back up its entire directory.

**Export to Bambu Studio** opens the exported OBJ files in the installed macOS Bambu Studio. Restart Bambu Scan after installing Studio so the launcher can detect it.

## Usage

Normally you just open **Bambu Scan (S1 USB)** from `/Applications`. Once `Bambu Scan.exe` launches, the wrapper runs as a menu bar accessory so there is no duplicate Dock icon. The menu bar icon opens the exports folder, logs folder, Wi-Fi Location status, shader cache reset, and app data reset.

### Check that everything works

```bash
"/Applications/Bambu Scan (S1 USB).app/Contents/MacOS/BambuScanLauncher" --headless-smoke
```

### Import an installer from the command line

Verifies the tested `01.00.00.50` SHA-256 by default (add `--no-verify` to import a different version):

```bash
"/Applications/Bambu Scan (S1 USB).app/Contents/MacOS/BambuScanLauncher" \
  --import-installer ~/Downloads/Bambu_Scan_01.00.00.50_public_win64.exe
```

### Switching builds or uninstalling

Save and back up all project folders and exports first. Close the running app, then open the other build to switch USB drivers. To uninstall just this fork, move **Bambu Scan (S1 USB).app** to the Trash. Leave `~/Library/Application Support/BambuScan/` in place to retain projects and settings. The reset command erases the shared data for both builds.

## Common problems

Run `--headless-smoke` first. Logs are in `~/Library/Application Support/BambuScan/Logs/`.

| Problem | Fix |
| --- | --- |
| macOS cannot open the app | Verify the download checksum and review [Apple’s guidance](https://support.apple.com/en-us/102445). |
| Rosetta 2 is missing | Click **Install Rosetta 2...** in the setup window, or run `softwareupdate --install-rosetta --agree-to-license`. |
| Menu bar shows **Preparing CUDA shaders…** | The wrapper precompiles shaders in parallel (bounded by available memory) before opening the scan UI. An empty cache can take several minutes to build. Later launches reuse cached `.msl` source, `.ptxmeta-v1` metadata, and Metal `.binarchive` files. Follow `Logs/prewarm.log` for progress. |
| Scanner is not detected over USB | Only one process can claim the S1 USB device at a time: quit other USB tools first, then check with `tests/usb_harness` (see [docs/HARDWARE_TEST_CHECKLIST.md](docs/HARDWARE_TEST_CHECKLIST.md)). |
| Wi-Fi scan shows no networks or blank SSIDs | Enable **Location Services** for **Bambu Scan (S1 USB)** in **System Settings → Privacy & Security → Location Services**. |
| Internet drops while connected to the scanner | Expected: Wi-Fi is joined to the scanner's hotspot. Use wired Ethernet if you need both. |
| Shader errors after a macOS update | Click **Clear Metal Shader Cache** in the menu bar and relaunch. |
| 3D view draws wrongly or crashes on the GPU | Start with CPU rendering: `open --env BAMBUSCAN_GL=llvmpipe "/Applications/Bambu Scan (S1 USB).app"`. |

## Recover a color point cloud

If the app cannot reopen a saved project, work from a backup of the complete project folder. The optional [Python tool](tools/extract_s1.py) reads a completed color infrared `.epj` from Bambu Scan 01.00.00.50 and writes one binary PLY with coordinates, normals and RGB. It supports the uncompressed layout tested here. It leaves the source unchanged, refuses to overwrite output and keeps each scan in its own coordinate system. Use the app to align and merge. Run from the repository checkout with Python 3.

```bash
python3 tools/extract_s1.py path/to/scan.epj output.ply
```

## Package the S1 USB release

On macOS with Command Line Tools, Python 3 and MinGW-w64 installed, run the following from the repository root.

```bash
./scripts/package_s1_usb.sh
```

The script verifies the original v0.1.2 disk image against a pinned SHA-256, verifies Wine 11.0 against a pinned SHA-512, builds the USB and window drivers, stages a fresh copy of the runtime, signs it locally, and audits the mounted image. The resulting DMG and checksum are in `dist/`. You can pass the path to an existing original v0.1.2 DMG as the first argument. The package does not read your installed app, vendor installer, Wine environment, personal settings or scans.

The [Package S1 USB workflow](.github/workflows/package-s1-usb.yml) can run the same build on a hosted Mac. Leave the draft ID empty for a test build. To stage a release, use a matching GitHub draft that targets the exact main-branch commit being built. The workflow replaces the draft’s matching assets and leaves publication to a maintainer.

To check the live connection while the app runs, use `python3 tools/s1_health.py --duration 60 --interval 2`. The monitor reads USB counters and status messages locally. Incoming commands can pause during preview. Check the frame rate and the number of recorded points separately.

## Build from source

The full upstream build below retains the original bundle name and compiles the USB driver from this checkout. Use the S1 package script above for the MacBook zoom fix.

A full DMG build requires an Apple Silicon Mac with Xcode Command Line Tools and a **macOS 26 or newer SDK** for the Metal 4 APIs used by [`wine-dlls/mesa-kk`](wine-dlls/mesa-kk/Makefile). The build includes KosmicKrisp even if you plan to use the Mesa `llvmpipe` CPU fallback at runtime. You also need [Rust](https://rustup.rs/), `mingw-w64` (`brew install mingw-w64`), `python3`, and Wine Stable at `/Applications/Wine Stable.app`. To use Wine from another location, set `BAMBUSCAN_WINE_SRC` to the Wine runtime directory. The GPU OpenGL build also needs [`uv`](https://docs.astral.sh/uv/), `bison` 3, and Mesa's build-time dependencies (`brew install bison llvm spirv-llvm-translator libclc spirv-tools pkgconf`).

Check your active SDK with `xcrun --sdk macosx --show-sdk-version`. A clean build using the standalone Command Line Tools with SDK `26.4.1` passed the DMG audit and headless smoke test. For that DMG, `vtool -show-build` reported a minimum of macOS `14.0` for `BambuScanLauncher` and `26.0` for `bambuscan-engine` and `bambuscan-ptx-compile`.

```bash
# Build all components and package dist/BambuScan-0.1.2-arm64.dmg
# (runs scripts/build_all.sh internally)
./scripts/build_dmg.sh

# Check the source paths, app bundle, and disk image before distribution
./scripts/verify_clean_dist.sh

# Run compiler tests, headless smoke check, and launcher regression tests
cargo test
"./dist/Bambu Scan (macport).app/Contents/MacOS/BambuScanLauncher" --headless-smoke
python3 tests/launcher_test.py "./dist/Bambu Scan (macport).app/Contents/MacOS/BambuScanLauncher"
```

The DMG audit (`verify_clean_dist.sh`), `--headless-smoke`, launcher regression suite (`tests/launcher_test.py`), and USB probe have been verified on an Apple M5 Max running macOS 26.6.2 with Wine 11.0. Tags other than the `v*-usb.*` series trigger the upstream workflow to build, audit and publish the arm64 `.dmg` to GitHub Releases via [`.github/workflows/build-installer.yml`](.github/workflows/build-installer.yml).

## What this repo does

Bambu Scan doesn't work on macOS under plain Wine. This repo fixes each problem:

| Problem under Wine on macOS | What this repo does | Code |
| --- | --- | --- |
| Setting up Wine, Rosetta 2, OAuth login, and Studio handoff by hand | First-run wizard imports the official installer into an isolated Wine prefix, runs as an `LSUIElement` menu bar accessory to avoid a duplicate Dock icon, forwards `bambu-scan://` OAuth callbacks, and hands off **Export to Bambu Studio** to native macOS Bambu Studio (with a fresh macOS `TMPDIR`) | [`macos-app/`](macos-app/), [`packaging/bambu-scan-open-studio`](packaging/bambu-scan-open-studio) |
| No NVIDIA GPU or CUDA 12 on Apple Silicon | Translates CUDA PTX kernels to Metal 3 (`ptx2msl`, with on-disk translation cache plus serialized 64-bit/vector volatile and CAS atomics), precompiles modules in parallel bounded by memory, and bridges `cudart64_12.dll` (including syncing dirty mapped CUDA–OpenGL textures on CUDA sync points for live laser/marker preview) to a native arm64 Metal engine | [`crates/ptx2msl/`](crates/ptx2msl/), [`native/metal-runtime/`](native/metal-runtime/), [`native/engine/`](native/engine/), [`wine-dlls/cudart64_12/`](wine-dlls/cudart64_12/) |
| Texture restoration and super-resolution require TensorRT | Native Metal/MPS replacement behind `rc_super_resolution.dll` and a `nvinfer_10.dll` stub | [`native/sr-runtime/`](native/sr-runtime/), [`wine-dlls/rc_super_resolution/`](wine-dlls/rc_super_resolution/), [`wine-dlls/nvinfer_10/`](wine-dlls/nvinfer_10/) |
| macOS OpenGL stops at 4.1, but the 3D viewport needs 4.6 | On macOS 26+, bundles Mesa zink (GL on Vulkan) and Mesa's KosmicKrisp Vulkan driver (Vulkan on Metal 4, with geometry shaders) from a pinned Mesa commit with three patches (`kk-residency.patch` for >32 GL windows, `shaderimage-unsized.patch` for unsized FBO compute image textures used by the live scanner preview, and `win32-swapchain-extent.patch` to clamp Win32 swapchains to at least 1×1); selected via a `libMoltenVK.dylib` shim with `mesa_glthread=false` to avoid wineserver stalls on per-point `glGet*` calls. Stock Mesa llvmpipe stays as the CPU fallback on older macOS and with `BAMBUSCAN_GL=llvmpipe` | [`wine-dlls/mesa-kk/`](wine-dlls/mesa-kk/Makefile), [`scripts/build_dmg.sh`](scripts/build_dmg.sh), [`packaging/MESA_NOTICE.txt`](packaging/MESA_NOTICE.txt) |
| Wired USB 3.0/3.1 scanner access fails under Wine on macOS | IOKit-backed `wineusb.sys`/`wineusb.so` bus driver exposing Bambu Lab S1 (`39ED:0004` and `807C:706D`), `winusb.dll` WinUSB API implementation, and `setupapi.dll` forwarding proxy (`setupapw.dll`) adding `SPDRP_ENUMERATOR_NAME` and `CM_Get_Parent` for libusb | [`wine-dlls/wineusb/`](wine-dlls/wineusb/), [`wine-dlls/winusb/`](wine-dlls/winusb/), [`wine-dlls/setupapi/`](wine-dlls/setupapi/) |
| The app can't control Wi-Fi to join the scanner's hotspot | Replacement `wlanapi.dll` bridged to macOS CoreWLAN (hosted in-process inside the launcher so Location Services TCC applies to the app bundle) | [`wine-dlls/wlanapi/`](wine-dlls/wlanapi/), [`native/wlan-runtime/`](native/wlan-runtime/) |
| GPU driver and VRAM checks fail on Apple Silicon Unified Memory | Replacement `gpu_info.dll` reporting Unified Memory capacity, `nvml.dll` stub reporting driver 572.60 / CUDA 12.8 and host memory, and `WINE_D3D_CONFIG=VideoMemorySize` derived from Metal's working set size | [`wine-dlls/gpu_info/`](wine-dlls/gpu_info/), [`wine-dlls/nvml/`](wine-dlls/nvml/), [`macos-app/WineManager.swift`](macos-app/WineManager.swift) |
| OpenMP meshing crashes, missing 64-bit dynamic loops, and Rosetta CPU oversubscription | Forwarding `vcomp140.dll` proxy to Wine's `vcomp.dll` that strips MSVC's `0x20` chunked flag, implements `_vcomp_for_dynamic_init_i8`/`_next_i8`, and serializes nested OpenMP regions (`omp_set_nested`) | [`wine-dlls/vcomp140/`](wine-dlls/vcomp140/) |
| Superdog soft-license activation fails under Wine 11 | Forwarding `advapi32.dll` proxy (`advapi3w.dll`) normalizing `RRF_RT_REG_SZ \| RRF_RT_REG_EXPAND_SZ` without `RRF_NOEXPAND` in `RegGetValueA/W` to match Windows 8.1+ behavior | [`wine-dlls/advapi32/`](wine-dlls/advapi32/) |
| Missing C11 threading symbols under Wine | Minimal `vcruntime140_threads.dll` backed by Win32 primitives | [`wine-dlls/vcruntime140_threads/`](wine-dlls/vcruntime140_threads/) |

The packaged Wine runtime applies [`tools/fix_wine_directory_sharing.py`](tools/fix_wine_directory_sharing.py) to `kernelbase.dll` to fix an issue that could leave an imported `.bssub` subproject empty. If you encountered this with an earlier build, reopen your original `.bssub` in the updated build and check the point or triangle count. Custom Wine builds can check directory rename support with [`tests/gui_harness/dirrename.c`](tests/gui_harness/dirrename.c).

See the [offline functional test results](docs/OFFLINE_TEST_RESULTS.md) and the [hardware test checklist](docs/HARDWARE_TEST_CHECKLIST.md).

## License

This wrapper's own code is under the [MIT License](LICENSE). It contains no Bambu Lab code or assets: the Windows app, its DLLs, and models are imported from the user's own copy of the official installer and stay under Bambu Lab's terms. "Bambu Lab" and "Bambu Scan" are trademarks of their owner and are used here only to name the software this wrapper runs.

Bundled third-party components keep their own licenses: Wine (LGPL-2.1, see [`packaging/WINE_NOTICE.txt`](packaging/WINE_NOTICE.txt)) and Mesa with LLVM (see [`packaging/MESA_NOTICE.txt`](packaging/MESA_NOTICE.txt)).
