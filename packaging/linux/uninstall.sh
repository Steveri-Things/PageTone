#!/bin/bash
# Removes PageTone's menu entry, Python environment and voice model. Delete this folder afterwards.
# Settings, the log and the resume cache are in ~/.local/share/PageTone; delete that too to remove everything.
DIR="$(cd "$(dirname "$0")" && pwd)"
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/applications/pagetone.desktop"
rm -rf "$DIR/.venv" "$DIR/models" "$DIR/app/__pycache__"
echo "Removed the menu entry, the Python environment and the voice model. You can now delete $DIR"
