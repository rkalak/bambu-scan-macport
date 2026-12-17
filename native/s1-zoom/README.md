# Bambu Scan trackpad zoom for Wine 11.0

This build changes the macOS side of Wine’s window driver, `winemac.so`.
In Bambu Scan 01.00.00.50 a small trackpad movement can generate many zoom
commands. [The patch](wine-11.0.patch) passes continuous scroll events in the
estimated 3D viewport through [the gesture filter](s1_zoom.h). The filter
accumulates movement, ignores momentum and limits a stroke to four steps per
direction. The viewport uses the window title and layout of this Bambu Scan
version. A different app version or window layout may need adjusted bounds.
To use Wine's original scroll handling, quit the app and pass
`BAMBUSCAN_DISABLE_TRACKPAD_ZOOM=1` at launch.

## Rebuild the driver

Use a Mac with Xcode Command Line Tools, the macOS 26 SDK and MinGW-w64
(`brew install mingw-w64`). The build uses Apple Clang and
`x86_64-w64-mingw32-widl`. It needs the matching MacPort Wine 11.0 runtime
with `ntdll.so`, `win32u.so` and a reference `winemac.so`. It reads only
these three files in the app. No scanner, Windows installer or Wine prefix is
needed.

Run from the root of a repository checkout. For an offline build from the S1
disk image, first copy the complete `Wine-source` folder to a writable location
and run the same commands from inside that copy. Keep its `native/` and
`build/` directories together.

```bash
app="$HOME/Applications/Bambu Scan (S1 USB).app"
WINE_UNIX_DIR="$app/Contents/Resources/wine/lib/wine/x86_64-unix" \
  native/s1-zoom/build.sh
```

The example app path is also the default. Change `app` to the actual location
of a matching installed, mounted or staged MacPort bundle. The output
`build/s1-zoom/winemac.so` is unsigned. The script leaves the input app intact.
For a complete S1 disk image, run `./scripts/package_s1_usb.sh` from a full
checkout of the matching MacPort release. That script uses a fresh copy of the
published MacPort v0.1.2 runtime. See the repository README for packaging
prerequisites.

## Source and verification

[build.sh](build.sh) checks the SHA-512 of
`build/s1-zoom/wine-11.0.tar.xz` before every extraction. If absent, it downloads
the [WineHQ release archive](https://dl.winehq.org/wine/source/11.0/wine-11.0.tar.xz).
The digest pinned in the script was cross-checked against the
[Gentoo Wine manifest](https://raw.githubusercontent.com/gentoo/gentoo/master/app-emulation/wine-vanilla/Manifest).
A mismatched archive stops the build.

Each invocation starts with fresh source files, applies `wine-11.0.patch`
without fuzz, generates the Wine IDL headers and compiles the x86_64 Unix
sources from Wine’s driver Makefile. To customize the driver, edit the patch or
`s1_zoom.h` and rerun the script. The Windows PE driver stays intact.
Before publishing the output, the script compares architecture, exported
symbols, Wine imports, dependency names and loader search paths with the
input runtime, then prints the SHA-256. These checks do not evaluate live
gesture behavior. Different compiler and SDK versions can produce different
hashes.

A full repository checkout includes a standalone gesture test.

```bash
mkdir -p build/s1-zoom
clang -std=c11 -Wall -Wextra -Werror tests/s1_zoom_test.c -o build/s1-zoom/s1_zoom_test
build/s1-zoom/s1_zoom_test
```

## License

Wine and this modified driver are distributed under the GNU Lesser General
Public License, version 2.1 or later. Wine’s copyright notices remain in the
upstream source. The upstream license is in `wine-11.0/COPYING.LIB` in the
archive and is copied to `build/s1-zoom/wine-11.0/COPYING.LIB` during the
build. The upstream archive, patch, gesture header, Makefile and build script
provide the source and build instructions for this driver. The standalone
gesture header and build scripts are MIT licensed.
