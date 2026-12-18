#!/bin/bash
# Builds installer/PageTone-<version>-macOS-<arch>.dmg. Run on a Mac from any folder:
#   bash packaging/build_mac.sh [version]
# Needs Python 3 (only to run release.py) and the Xcode command line tools (sips, iconutil, codesign, hdiutil).
# The app is not signed with an Apple Developer ID; see docs/MANUAL.md for how to open it the first time.
set -e
cd "$(dirname "$0")/.."
VERSION="${1:-$(tr -d ' \r\n' < version.txt)}"
SHORT="${VERSION%%-*}"
ARCH="$(uname -m)"
PY="${PYTHON:-$(command -v python3.12 || command -v python3)}"
echo "Building PageTone $VERSION for macOS ($ARCH)"

echo "[1/4] Copying the program files ..."
"$PY" release.py package "$VERSION"

echo "[2/4] Making the app ..."
APPB=dist/PageTone.app
rm -rf "$APPB"
mkdir -p "$APPB/Contents/MacOS" "$APPB/Contents/Resources"
cp -R dist/PageTone "$APPB/Contents/Resources/PageTone"
cp packaging/macos/launcher.sh "$APPB/Contents/MacOS/PageTone"
chmod +x "$APPB/Contents/MacOS/PageTone"
sed "s/PAGETONE_VERSION/$SHORT/g" packaging/macos/Info.plist > "$APPB/Contents/Info.plist"
plutil -lint "$APPB/Contents/Info.plist"
ICONSET=build/pagetone.iconset
rm -rf "$ICONSET" && mkdir -p "$ICONSET"
SRC=assets/brand/pagetone_v5_icon_1024.png
for s in 16 32 128 256 512; do
    sips -z $s $s "$SRC" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
    sips -z $((s * 2)) $((s * 2)) "$SRC" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APPB/Contents/Resources/pagetone.icns"

echo "[3/4] Signing ad hoc (Apple Silicon refuses apps without at least this) ..."
codesign --force --deep --sign - "$APPB"

echo "[4/4] Making the disk image ..."
mkdir -p installer
DMG="installer/PageTone-$VERSION-macOS-$ARCH.dmg"
STAGE=build/dmg
rm -rf "$STAGE" "$DMG"
mkdir -p "$STAGE"
cp -R "$APPB" "$STAGE/PageTone.app"
cp LICENSE "$STAGE/LICENSE.txt"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "PageTone $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
echo
echo "Done: $DMG"
