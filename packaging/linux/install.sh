#!/bin/bash
# Sets up PageTone in this folder and adds it to the applications menu.
# Keep the folder where it is; run this again if you move it.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
bash "$DIR/setup.sh" --installer
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS"
SAFE="$(printf '%s' "$DIR" | sed 's/[&|\\]/\\&/g')"
sed "s|PAGETONE_DIR|$SAFE|g" "$DIR/pagetone.desktop" > "$APPS/pagetone.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
echo "Added PageTone to the applications menu, and to Open With for ebooks."
# The voice preview plays through one of these; most desktops have one already.
if ! command -v paplay >/dev/null 2>&1 && ! command -v pw-play >/dev/null 2>&1 && ! command -v aplay >/dev/null 2>&1; then
    echo "No audio player was found for the voice preview. Install one, for example:"
    echo "  Ubuntu/Debian: sudo apt install pulseaudio-utils    Fedora: sudo dnf install pulseaudio-utils"
fi
