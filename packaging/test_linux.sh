#!/bin/bash
# Checks a Linux archive the way a user would: extract it, set it up, convert a short book.
#   bash packaging/test_linux.sh installer/PageTone-1.1.0-linux-x86_64.tar.gz
# Python and the voice model stay in ~/.cache/pagetone-release-test, so only the first run downloads them.
# Nothing is added to the applications menu.
set -e
TAR="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
WORK="$HOME/.cache/pagetone-release-test"
mkdir -p "$WORK"
rm -rf "$WORK/PageTone" "$WORK/out"
tar -xzf "$TAR" -C "$WORK"
export PAGETONE_RUNTIME="$WORK/runtime" XDG_DATA_HOME="$WORK/data"
"$WORK/PageTone/setup.sh" --installer
printf 'Chapter 1\n\nIt was 7:30 p.m. when Capt. Hook paid $4.50 for the map.\n\nChapter 2\n\nThe end came in 1914, or so the story goes.\n' > "$WORK/book.txt"
"$PAGETONE_RUNTIME/.venv/bin/python" -W ignore "$WORK/PageTone/app/pagetone.py" "$WORK/book.txt" --voice af_heart --speed 1 --out "$WORK/out"
ls "$WORK/out"/*.m4b >/dev/null
rm -rf "$WORK/PageTone" "$WORK/out"
echo "The Linux installer works."
