"""What differs between Windows, macOS and Linux: folders, opening files, and playing the voice preview."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

APP_DIR = Path(__file__).resolve().parent.parent      # the folder with app/, assets/, fonts/


def data_dir() -> Path:
    """Settings, log and the resume cache."""
    if IS_WIN:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif IS_MAC:
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    d = base / "PageTone"
    if not d.exists():
        d.mkdir(parents=True, exist_ok=True)
        if IS_WIN:                                       # carry settings over from the old name
            old = base / "Book2Audio" / "settings.json"
            if old.exists():
                try:
                    (d / "settings.json").write_text(old.read_text())
                except OSError:
                    pass
    return d


def runtime_dir() -> Path:
    """Where Python (.venv), the voice model and pronunciations.txt live.

    The program folder itself on Windows, on Linux and when run from source. The macOS app sets
    PAGETONE_RUNTIME, because an app bundle must not change after it is signed.
    """
    env = os.environ.get("PAGETONE_RUNTIME")
    return Path(env) if env else APP_DIR


def setup_hint() -> str:
    if IS_WIN:
        return 'Run "Repair PageTone" from the Start menu, or Setup.bat in the program folder.'
    if IS_MAC:
        return "Quit PageTone and open it again: it repeats the setup that did not finish."
    return "Run ./install.sh in the PageTone folder again."


def _quiet():
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if IS_WIN else {}


def open_path(path) -> None:
    """Open a file or folder with the system's default program."""
    path = str(path)
    if IS_WIN:
        os.startfile(path)  # noqa: S606
    elif IS_MAC:
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def reveal(path) -> None:
    """Show a file in the file manager, selected where the system allows."""
    path = os.path.normpath(str(path))
    if IS_WIN:
        subprocess.Popen(["explorer", "/select,", path])
    elif IS_MAC:
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


class Player:
    """Plays one WAV file at a time without blocking the window."""

    def __init__(self):
        self.proc = None

    def play(self, wav: str) -> None:
        self.stop()
        if IS_WIN:
            import winsound
            winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
            return
        if IS_MAC:
            cmd = ["afplay", wav]
        else:
            cmd = None
            for exe, args in (("paplay", []), ("pw-play", []), ("aplay", ["-q"]),
                              ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"])):
                if shutil.which(exe):
                    cmd = [exe, *args, wav]
                    break
            if cmd is None:
                raise RuntimeError("No audio player found (install pulseaudio-utils, pipewire or alsa-utils).")
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **_quiet())

    def stop(self) -> None:
        if IS_WIN:
            import winsound
            winsound.PlaySound(None, 0)
        elif self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.proc = None
