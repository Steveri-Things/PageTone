#!/bin/bash
# Starts PageTone on Linux, or on macOS from a git clone. Books given as arguments are opened.
DIR="$(cd "$(dirname "$0")" && pwd)"
RUNTIME="${PAGETONE_RUNTIME:-$DIR}"
if [ ! -x "$RUNTIME/.venv/bin/python" ]; then
    echo "Run ./setup.sh first (or ./install.sh on Linux)." >&2
    exit 1
fi
exec "$RUNTIME/.venv/bin/python" "$DIR/app/gui.py" "$@"
