# Changelog

## Unreleased

- macOS on Apple Silicon: a .dmg with the PageTone app. The first start opens a Terminal window that installs the voice engine into your Library folder, then opens PageTone. Books can be dropped on the app icon or opened with Open With. The app is not signed with an Apple Developer ID, so macOS asks you to allow it the first time (see the manual).
- Linux: a .tar.gz with install.sh, which installs the voice engine in that folder and adds PageTone to the applications menu and to Open With for ebooks. NVIDIA graphics cards are used on Linux too.
- On a Mac the engine shows as Apple Silicon (CPU) in green, because there the processor is the normal engine.
- The voice preview plays on macOS and Linux, and Pronunciations… and Show file open in the system's own programs.
- Calibre is also found in its usual place on a Mac.
- The macOS and Linux versions are new and tested by the build only; reports are welcome in the GitHub Issues.

## 1.0.0 - 2026-12-18

- First release of PageTone: turns an ebook into one .m4b audiobook with chapter markers, cover art, title and author.
- Books: EPUB, MOBI, AZW, AZW3, PDF with a text layer, TXT, Markdown, HTML and DOCX. KFX, FB2, RTF and ODT work when Calibre is installed. DRM-protected books are refused with a message.
- Chapters come from the book's table of contents. Cover, copyright, contents, index, notes and bibliography pages are unticked automatically, with the reason shown.
- Reading: numbers, money, dates, times, titles and ranks, roman numerals, ranges and web addresses are read out properly. Footnote markers, running headers and page numbers are left out.
- Pronunciations: a list of your own fixes for names, as a respelling or as exact phonemes.
- 27 English voices (US and UK) with a preview of the book's opening, and a speed setting from 0.70x to 1.50x.
- Audio: AAC 64 kbps mono, levelled to about -18 LUFS with a -2.5 dBFS limiter.
- Cancel any time; converting the same book again with the same voice and speed carries on from the last finished chapter.
- Uses an NVIDIA graphics card when there is one (shown in green next to Engine), and the processor otherwise (shown in amber).
- Look: the shared dark house style, with the Finlandica font bundled.
- Installer: installs for the current user without administrator rights, sets up the voice engine, and adds PageTone to the Start menu, the Desktop and right-click Send to.
