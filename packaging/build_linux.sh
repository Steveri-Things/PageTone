#!/bin/bash
# Builds installer/PageTone-<version>-linux-<arch>.tar.gz. Run on Linux or in WSL, from any folder:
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
# Put the archive together on a Linux disk: a Windows folder has no Linux permissions, and may have
# Windows line endings, which would break the scripts.
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
OUT="$STAGE/PageTone"
cp -r dist/PageTone "$OUT"
cp packaging/linux/install.sh packaging/linux/uninstall.sh packaging/linux/pagetone.desktop "$OUT/"
find "$OUT" -type f \( -name '*.sh' -o -name '*.py' -o -name '*.desktop' -o -name '*.txt' -o -name '*.in' -o -name '*.md' -o -name LICENSE \) \
    -exec sed -i 's/\r$//' {} +
find "$OUT" -type d -exec chmod 755 {} +
find "$OUT" -type f -exec chmod 644 {} +
chmod 755 "$OUT"/*.sh
mkdir -p installer
TAR="installer/PageTone-$VERSION-linux-$ARCH.tar.gz"
tar --owner=0 --group=0 --numeric-owner -czf "$TAR" -C "$STAGE" PageTone
echo
echo "Done: $TAR"
