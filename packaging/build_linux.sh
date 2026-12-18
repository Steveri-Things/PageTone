#!/bin/bash
# Builds installer/PageTone-<version>-linux-<arch>.tar.gz. Run on Linux from any folder:
#   bash packaging/build_linux.sh [version]
# The archive holds the program files and install.sh, which sets up Python and the voice model on the
# user's computer, so the archive itself works on any recent Linux.
set -e
cd "$(dirname "$0")/.."
VERSION="${1:-$(tr -d ' \r\n' < version.txt)}"
ARCH="$(uname -m)"
PY="${PYTHON:-$(command -v python3.12 || command -v python3)}"
echo "Building PageTone $VERSION for Linux ($ARCH)"
"$PY" release.py package "$VERSION"
OUT=dist/PageTone
cp packaging/linux/install.sh packaging/linux/uninstall.sh packaging/linux/pagetone.desktop "$OUT/"
chmod +x "$OUT"/*.sh
mkdir -p installer
TAR="installer/PageTone-$VERSION-linux-$ARCH.tar.gz"
tar -czf "$TAR" -C dist PageTone
echo
echo "Done: $TAR"
