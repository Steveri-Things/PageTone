# Changelog

## Unreleased

## 1.1.0 - 2026-12-22

- Fixed: on computers with an NVIDIA card, running the setup again, Repair PageTone or an update broke the voice engine. Running the setup of this version also repairs a broken one.
- Fixed: a conversion could stop moving, and ignore Cancel, when a paragraph could not be prepared. Such a paragraph is now left out, and PageTone says how many were when it finishes.
- Fixed: a damaged cover picture no longer stops the audiobook; the cover is left out with a message.
- The save folder is checked before the conversion starts, not at the end.
- Carrying on after Cancel: ticking or unticking chapters keeps the ones already done, and a changed pronunciation is always used. Chapters kept from cancelled conversions are deleted after 30 days.
- Reading: raised "th" and "st" (19th), negative numbers, [t]he, Appendix C, Apollo XI, Type II, "She ate a fig.", Mount St. Helens, number ranges (2-3 years), 1½, m² and km², and text in capitals (IT WAS) are read properly, and an abbreviation at the end of a sentence keeps its pause.
- EPUB: a book with a missing file opens, short links keep their words, chapters that start at a page marker are no longer merged, and a chapter that mentions "printed in" is no longer taken for a copyright page.
- TXT: sentences such as "Part of me wanted to leave." no longer start a chapter, files without blank lines are split into paragraphs and chapters, and short wrapped lines are read without a pause at each line end.
- DOCX tables are read, row by row. PDF: words such as well-known keep their hyphen when split across lines.
- Window: it fits smaller screens and the buttons always stay visible, controls that cannot be used during a conversion are greyed out, and buttons and boxes have the house style's border and rounded corners.
- Fixed: opening another book while pressing Convert could show the wrong book, a book that failed to open hid the one still open, and a damaged settings file stopped PageTone from starting.
- Preview uses your latest pronunciation fixes, so you can try them before converting.
- Linux: updates no longer replace your pronunciation list, and the menu entry works when the folder path has a space.
- macOS 14 or newer is needed, because the voice engine needs it.
- Setup installs exact, tested package versions. The command line shows a short message instead of a Python error.
- macOS on Apple Silicon: a .dmg with the PageTone app. The first start opens a Terminal window that installs the voice engine into your Library folder, then opens PageTone. Books can be dropped on the app icon or opened with Open With. The app is not signed with an Apple Developer ID, so macOS asks you to allow it the first time (see the manual).
- Linux: a .tar.gz with install.sh, which installs the voice engine in that folder and adds PageTone to the applications menu and to Open With for ebooks. NVIDIA graphics cards are used on Linux too.
- On a Mac the engine shows as Apple Silicon (CPU) in green, because there the processor is the normal engine.
- The voice preview plays on macOS and Linux, and Pronunciations… and Show file open in the system's own programs.
- Calibre is also found in its usual place on a Mac.
- The macOS and Linux versions are new and tested only by an automatic conversion; reports are welcome in the GitHub Issues.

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
