<p align="center"><img src="assets/brand/pagetone_v5_logo.png" alt="PageTone" width="480"></p>

**PageTone** turns an ebook into an audiobook: one `.m4b` file with chapter markers, cover art, title and author, read by natural-sounding [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) voices. It runs offline on Windows, macOS (Apple Silicon) and Linux, on an NVIDIA GPU if you have one.

<p align="center"><img src="docs/screenshot.png" alt="PageTone window" width="640"></p>

## Features

- **Formats:** EPUB, MOBI, AZW, AZW3, PDF (with a text layer), TXT, Markdown, HTML and DOCX. KFX, FB2, RTF and ODT also work if [Calibre](https://calibre-ebook.com) is installed.
- **Chapters:** taken from the book's table of contents. Cover, copyright, contents, index, notes and bibliography pages are unticked automatically; tick them back if you want them read.
- **Accurate reading:** numbers, money, dates, times, titles and ranks (Dr., Capt., St.), roman numerals (Chapter IV, Henry VIII), ranges and web addresses are rewritten before speaking. Footnote markers, running headers and page numbers are removed.
- **Your own pronunciations** for names it gets wrong, as respellings or exact phonemes.
- **27 English voices** (US and UK) with a preview, and adjustable speed.
- **Audiobook-ready audio:** AAC 64 kbps mono, levelled to about -18 LUFS with a -2.5 dBFS limiter.
- **Resume:** cancel any time; converting again carries on from the last finished chapter.

DRM-protected books can't be read; PageTone tells you so and does not try to remove DRM.

## Install

Download the installer for your system from the [Releases](https://github.com/Steveri-Things/PageTone/releases) page. Each one installs Python, the voice engine and the voice model on first setup: about 1 GB, plus about 1.5 GB of CUDA libraries if an NVIDIA GPU is found.

- **Windows 10/11:** `PageTone-Setup-X.Y.Z.exe`. Installs for your user only (no administrator rights) and adds PageTone to the Start menu, the Desktop and right-click **Send to**.
- **macOS 14+ on Apple Silicon:** `PageTone-X.Y.Z-macOS-arm64.dmg`. Drag PageTone to Applications. The app is not signed with an Apple Developer ID, so the first time right-click it > **Open** (or Privacy & Security > **Open Anyway** on macOS 15+). The first start sets up the engine in a Terminal window.
- **Linux (x86_64):** `PageTone-X.Y.Z-linux-x86_64.tar.gz`. Extract it to a folder you keep and run `./install.sh`, which also adds a menu entry.

The macOS and Linux versions are new and tested only by an automatic conversion; if something doesn't work, please open an [issue](https://github.com/Steveri-Things/PageTone/issues).

**Speed:** on an NVIDIA GPU a 10-hour book takes roughly 10-15 minutes (needs NVIDIA driver 580 or newer). On a processor alone it takes roughly 1-2 hours on a modern PC; Apple Silicon Macs are expected around 1-3 hours.

### From source

Clone this repository to a permanent folder. On Windows double-click **Setup.bat**; on macOS and Linux run `./setup.sh`. It installs a private Python 3.12 (via [uv](https://github.com/astral-sh/uv)), the packages and the voice model into that folder. Nothing is installed system-wide. Start PageTone with `PageTone.bat` or `./pagetone.sh`.

## Use

Drop a book on the window or the shortcut (or right-click a book > Send to / Open With > PageTone), untick anything you don't want read, pick a voice, press **Convert to audiobook**. The file is saved as `Author - Title.m4b` next to the book, or in the folder set under **Save to**.

**Pronunciations:** click **Pronunciations…** and add lines like

```
Hermione = Her-my-oh-nee
Galadriel = /ɡəlˈædɹiəl/
```

**Command line:** drag books onto `Convert in console.bat`, or run

```
.venv\Scripts\python app\pagetone.py BOOK [--voice bm_george] [--speed 1.1] [--out DIR] [--list] [--chapters 2-10]
```

The full user manual is [docs/MANUAL.md](docs/MANUAL.md); changes are listed in [CHANGELOG.md](CHANGELOG.md).

## Project layout

```
app/        gui.py (window), pagetone.py (command line),
            pt_extract.py (book readers), pt_text.py (text clean-up),
            pt_engine.py (speech and M4B), pt_style.py (house style),
            pt_platform.py (what differs between Windows, macOS and Linux)
assets/     icon, symbol and the brand kit
fonts/      Finlandica (SIL Open Font License)
packaging/  version script, installer pictures, macOS app and Linux archive scripts
Setup.bat, setup.sh   environment setup   ·   PageTone.bat, pagetone.sh   launchers
Release.bat, release.py, installer.iss   builds and publishes the Windows and Linux installers
.github/workflows/build.yml   macOS installer
```

## Releases

`Release.bat` builds the Windows installer (Inno Setup) and the Linux archive (WSL with Ubuntu) into the `installer` folder, tests both with a short book, and then asks whether to publish. Publishing pushes the tag `vX.Y.Z` and puts both files on the pre-release "vX.Y.Z Beta"; the tag also starts the macOS build on GitHub Actions, which adds the `.dmg`. `Release.bat /build` only builds and tests.

Before a release, move the `## Unreleased` notes in CHANGELOG.md under `## X.Y.Z - date`, set `version.txt` and commit. It needs `Setup.bat` run once, Inno Setup, WSL with Ubuntu, and the GitHub CLI signed in.

## Credits and licences

PageTone is licensed under the **GNU AGPL v3** (see [LICENSE](LICENSE)), because it uses AGPL and GPL libraries.

| Component | Use | Licence |
|---|---|---|
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad | voice model | Apache 2.0 |
| [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | model runtime and model files | MIT |
| [misaki](https://github.com/hexgrad/misaki) | English pronunciation | Apache 2.0 |
| [phonemizer](https://github.com/bootphon/phonemizer), [eSpeak NG](https://github.com/espeak-ng/espeak-ng) | fallback for unknown words | GPL v3 |
| [spaCy](https://spacy.io), en_core_web_sm | grammar for pronunciation | MIT |
| [ONNX Runtime](https://onnxruntime.ai) | inference (CPU/CUDA) | MIT |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF reading | AGPL v3 |
| [EbookLib](https://github.com/aerkalov/ebooklib) | EPUB reading | AGPL v3 |
| [mobi](https://github.com/iscc/mobi) (KindleUnpack) | MOBI/AZW reading | GPL v3 |
| python-docx, Beautiful Soup, lxml, num2words, soundfile, NumPy, imageio-ffmpeg, tkinterdnd2 | various | MIT / BSD / LGPL |
| [Finlandica](https://github.com/HelsinkiTypeStudio/Finlandica) | interface font | SIL OFL 1.1 |

The NVIDIA CUDA libraries are downloaded by Setup.bat under NVIDIA's own licence and are not part of this repository.

This should not be used for making audiobooks from copyrighted material.
