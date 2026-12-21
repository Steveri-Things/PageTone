"""Builds the Windows and Linux installers on this PC and publishes them on GitHub. Started by Release.bat.

  1. Windows installer: release.py package + docs, then Inno Setup
  2. Linux archive: packaging/build_linux.sh in WSL (Ubuntu)
  3. each one is tested by converting a short book with what was built
  4. both are in installer/; after a yes, the version is tagged and they go on the release "vX.Y.Z Beta"

The tag also starts the macOS build on GitHub Actions, which adds the .dmg to the same release.
The version comes from version.txt. Standard library only.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "installer"
REPO = "Steveri-Things/PageTone"
DISTRO = "Ubuntu-22.04"
BOOK = ("Chapter 1\n\nIt was 7:30 p.m. when Capt. Hook paid $4.50 for the map.\n\n"
        "Chapter 2\n\nThe end came in 1914, or so the story goes.\n")


class Stop(Exception):
    pass


def step(text: str) -> None:
    print(f"\n== {text} ==", flush=True)


def run(cmd: list, error: str, **kw) -> None:
    try:
        code = subprocess.run([str(c) for c in cmd], cwd=ROOT, **kw).returncode
    except OSError as e:
        raise Stop(f"{error} ({e})") from None
    if code != 0:
        raise Stop(f"{error} Scroll up to see the first error.")


def ask(cmd: list) -> tuple[int, str]:
    """Run quietly; returns (exit code, output)."""
    try:
        r = subprocess.run([str(c) for c in cmd], cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "WSL_UTF8": "1"})
    except OSError as e:
        return 1, str(e)
    return r.returncode, (r.stdout + ("" if r.returncode == 0 else r.stderr)).replace("\0", "").strip()


def yes(question: str) -> bool:
    try:
        return input(f"{question} [y/n] ").strip().lower() in ("y", "yes", "k", "kyll\u00e4")
    except EOFError:
        return False


# ------------------------------------------------------------- checks ---
def read_version() -> str:
    v = (ROOT / "version.txt").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", v):
        raise Stop(f"version.txt should hold a version such as 1.1.0, not {v!r}.")
    return v


def release_notes(version: str) -> str:
    """The changelog section of this version, for the release page. Empty if there is none."""
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(version)}\b[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip() if m else ""


def find_iscc() -> Path:
    bases = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles")]
    bases.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"))
    found = [p for b in bases if b for p in Path(b).glob("Inno Setup*/ISCC.exe")]
    if not found:
        raise Stop("Inno Setup is not installed. Install it with:  winget install -e --id JRSoftware.InnoSetup")
    return max(found, key=lambda p: p.parent.name)


def find_distro() -> str:
    code, out = ask(["wsl", "-l", "-q"])
    names = [n.strip() for n in out.splitlines() if n.strip()] if code == 0 else []
    if DISTRO in names:
        return DISTRO
    ubuntu = [n for n in names if n.lower().startswith("ubuntu")]
    if ubuntu:
        return ubuntu[0]
    raise Stop(f"Ubuntu was not found in WSL. Install it with:  wsl --install -d {DISTRO}")


def why_not_publish(version: str) -> str:
    """The reason this version cannot be published now, or nothing."""
    if not release_notes(version):
        return f'CHANGELOG.md has no notes under "## {version}".'
    code, out = ask(["gh", "auth", "status"])
    if code != 0:
        return "The GitHub CLI is missing or not signed in. Run:  gh auth login"
    code, branch = ask(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    if branch != "main":
        return f"This folder is on the branch {branch}, not main."
    code, out = ask(["git", "status", "--porcelain"])
    if code != 0 or out:
        return "Some files have changes that are not committed:\n" + out
    code, out = ask(["git", "fetch", "--quiet", "origin", "main"])
    if code != 0:
        return f"GitHub could not be reached: {out}"
    if ask(["git", "merge-base", "--is-ancestor", "origin/main", "HEAD"])[0] != 0:
        return "GitHub has newer commits. Pull them first."
    code, out = ask(["git", "ls-remote", "--tags", "origin", f"refs/tags/v{version}", f"refs/tags/v{version}^{{}}"])
    if code != 0:
        return f"GitHub could not be reached: {out}"
    head = ask(["git", "rev-parse", "HEAD"])[1]
    if out and head not in out:
        return f"v{version} is already released from another commit. Raise version.txt and the changelog first."
    code, local = ask(["git", "rev-parse", "--verify", "--quiet", f"refs/tags/v{version}^{{commit}}"])
    if code == 0 and local != head:
        return f"There is an old v{version} tag in this folder. Remove it with:  git tag -d v{version}"
    if code == 0 and ask(["git", "cat-file", "-t", f"v{version}"])[1] != "commit":
        return f"The v{version} tag holds an email address. Remove it with:  git tag -d v{version}"
    return ""


# ------------------------------------------------------------- builds ---
def build_windows(version: str, iscc: Path) -> Path:
    step("Windows installer")
    target = OUT / f"PageTone-Setup-{version}.exe"
    target.unlink(missing_ok=True)
    run([sys.executable, "release.py", "package", version], "The program files could not be copied.")
    if subprocess.run([sys.executable, "release.py", "docs", version], cwd=ROOT).returncode != 0:
        print("The manual and changelog PDFs could not be made. The installer is made without them.")
    run([iscc, "/Q", f"/DMyAppVersion={version}", "installer.iss"], "Inno Setup could not make the installer.")
    if not target.is_file():
        raise Stop(f"{target.name} was not made.")
    return target


def test_windows() -> None:
    step("Testing the Windows program files")
    with tempfile.TemporaryDirectory() as tmp:
        book = Path(tmp, "book.txt")
        book.write_text(BOOK, encoding="utf-8")
        # the packaged files, with the Python and voice model that Setup.bat installed in this folder
        run([sys.executable, "-W", "ignore", ROOT / "dist" / "PageTone" / "app" / "pagetone.py", book, "--out", tmp],
            "The packaged program could not convert a test book.", env={**os.environ, "PAGETONE_RUNTIME": str(ROOT)})
        if not list(Path(tmp).glob("*.m4b")):
            raise Stop("The test conversion made no audiobook.")


def wsl(distro: str, *cmd) -> list:
    return ["wsl", "-d", distro, "--cd", ROOT, "-e", *cmd]


def build_linux(version: str, distro: str) -> Path:
    step(f"Linux installer (WSL, {distro})")
    target = OUT / f"PageTone-{version}-linux-x86_64.tar.gz"
    target.unlink(missing_ok=True)
    run(wsl(distro, "bash", "packaging/build_linux.sh", version), "The Linux build failed.")
    if not target.is_file():
        raise Stop(f"{target.name} was not made.")
    return target


def test_linux(archive: Path, distro: str) -> None:
    step("Testing the Linux installer (the first time downloads about 1 to 2.5 GB into WSL)")
    run(wsl(distro, "bash", "packaging/test_linux.sh", f"installer/{archive.name}"), "The Linux installer did not pass its test.")


# ------------------------------------------------------------ publish ---
def publish(version: str, files: list[Path]) -> None:
    step(f"Publishing v{version} Beta")
    tag = f"v{version}"
    run(["git", "push", "origin", "main"], "The commits could not be pushed.")
    if ask(["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"])[0] != 0:
        run(["git", "tag", "--no-sign", tag], "The tag could not be made.")       # lightweight: it holds no email address
    run(["git", "push", "origin", f"refs/tags/{tag}"], "The tag could not be pushed.")
    with tempfile.TemporaryDirectory() as tmp:
        notes = Path(tmp, "notes.md")
        notes.write_text(release_notes(version) + "\n", encoding="utf-8")
        if ask(["gh", "release", "view", tag, "--repo", REPO])[0] != 0:
            run(["gh", "release", "create", tag, "--repo", REPO, "--verify-tag", "--prerelease",
                 "--title", f"{tag} Beta", "--notes-file", notes], "The release could not be made.")
    run(["gh", "release", "upload", tag, *files, "--repo", REPO, "--clobber"],
        "The upload failed. Run Release.bat again to retry.")
    print(f"\nPublished: https://github.com/{REPO}/releases/tag/{tag}")
    print("GitHub is now building the macOS installer and adds it to the same release when it is ready.")


def main(argv: list[str]) -> int:
    flags = {a.lower().lstrip("/-") for a in argv}
    if flags - {"build", "quick"}:
        raise Stop("Use Release.bat, Release.bat /build or Release.bat /quick.")
    version = read_version()
    print(f"PageTone {version}")
    iscc, distro = find_iscc(), find_distro()
    reason = "" if "build" in flags else why_not_publish(version)
    if reason:
        print(f"\nThis version can be built but not published:\n{reason}")
    OUT.mkdir(exist_ok=True)
    files = [build_windows(version, iscc)]
    if "quick" not in flags:
        test_windows()
    files.append(build_linux(version, distro))
    if "quick" not in flags:
        test_linux(files[1], distro)

    step("Finished")
    for f in files:
        print(f"  {f.name}  ({f.stat().st_size / 1048576:.1f} MB)")
    print(f"Folder: {OUT}")
    if os.name == "nt":
        subprocess.Popen(["explorer", str(OUT)])
    if "build" in flags:
        return 0
    if reason:
        print(f"\nNot published. {reason}")
        return 0
    print(f"\nPublishing pushes main and the tag v{version}, and puts both files on a public pre-release.")
    if not yes(f"Publish v{version} Beta on GitHub now?"):
        print("Not published. Run Release.bat again when you want to.")
        return 0
    reason = why_not_publish(version)                    # the build took a while; look again
    if reason:
        raise Stop(reason)
    publish(version, files)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as e:
        print(f"\nSTOPPED: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(1)
