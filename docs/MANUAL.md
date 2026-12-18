# PageTone

PageTone turns an ebook into an audiobook: one `.m4b` file with chapter markers, cover art, title and author, read by natural-sounding Kokoro voices. It runs on Windows 10 and 11, offline once it is installed, and uses an NVIDIA graphics card when there is one.

![The PageTone window with a book loaded: the chapter list in the middle, voice and speed below it, and the progress readout at the bottom.](screenshot.png)

## Install

1. Download `PageTone-Setup-X.Y.Z.exe` from the Releases page of the GitHub repository.
2. Run it. It installs for your Windows user only, so it does not ask for administrator rights. The program goes in `%LOCALAPPDATA%\Programs\PageTone`.
3. After the files are copied, a console window installs Python, the voice engine and the voice model. This needs an internet connection and takes a few minutes the first time: about 1 GB, plus about 1.5 GB more when an NVIDIA card is found. It ends with a speed test.
4. PageTone is added to the Start menu, the Desktop and right-click **Send to**.

Installing a newer version replaces the old one and keeps what is already downloaded, so updates are quick. Your settings and pronunciation fixes are kept.

If the console step stops with an error, fix the cause (usually the internet connection) and run **Repair PageTone (run setup again)** from the Start menu. Finished steps are skipped.

### From source

Clone the repository to a permanent folder and double-click `Setup.bat`. It installs everything into that folder and adds the Desktop and Send to shortcuts. `PageTone.bat` starts the program.

## Starting a conversion

1. Open a book: drop it on the window or on the PageTone shortcut, right-click a book and choose **Send to > PageTone**, or click the box at the top of the window to browse.
2. Check the chapter list. Untick anything you don't want read.
3. Pick a voice and press **Preview** to hear it read the opening of the book. Set the speed.
4. Press **Convert to audiobook**.

The file is saved as `Author - Title.m4b` next to the book, or in the folder set under **Save to**. If a file with that name exists, a number is added, for example `Author - Title (2).m4b`.

## The window

- **Header:** the PageTone name and, on the right, the speech engine in use. **NVIDIA GPU (CUDA)** in green is the fast graphics-card engine. **CPU** in amber means the processor is used, which is slower. **Failed to load** in red means the engine could not start (see Troubleshooting).
- **Book box:** the title of the open book and its file name. Click it to open another book, or drop one on it.
- **Book:** the title and author written into the audiobook. Change them here before converting if the book's own details are wrong.
- **Chapters:** every chapter found, with its word count and estimated length at the current speed. Click a tick box, or select a row and press Space, to include or leave out a chapter. **All** and **None** change every row. Rows that are off show why in **Off because**. The line next to the heading shows how many chapters are selected and the total length.
- **Narration:** the voice, **Preview**, and the speed (0.70x to 1.50x, in steps of 0.05; the mouse wheel works on the slider). **Pronunciations…** opens your list of fixes (see Pronunciation).
- **Output:** the folder to save in. Leave it empty to save next to the book.
- **Progress readout:** the percentage, the chapter being read, the length of audio made so far and, on the right, the time left.
- **Convert to audiobook**, **Cancel**, and **Show file**, which opens the folder of the finished audiobook with the file selected.
- **Status bar:** the latest message.

Colours mean the same thing everywhere: green is active or the main action, amber is a caution, red is an error. Rows and text in grey are off or not available.

## Books

| Format | Notes |
|---|---|
| EPUB | Chapters from the table of contents. Font obfuscation is fine; DRM-protected books are refused. |
| MOBI, AZW, AZW3 | Read directly, no other program needed. DRM-protected Kindle books are refused. |
| PDF | Needs a text layer. Scanned PDFs have none: run OCR on them first. Chapters come from the PDF's bookmarks, or from large headings. Running headers, page numbers and footnotes are removed, and words split across lines are joined. |
| TXT | Project Gutenberg headers and licences are removed. Lines such as "Chapter 1" start chapters. |
| Markdown, HTML | Headings start chapters. |
| DOCX | Heading styles start chapters. Title and author come from the document properties. |
| KFX, FB2, RTF, ODT | Converted with Calibre first, if it is installed. |

Pages that are not meant to be read aloud are unticked automatically: cover, title page, copyright, contents, index, notes and endnotes, bibliography and references, "Also by" and newsletter pages. Tick them if you want them.

If a chapter does not start with its title, PageTone reads the title first.

## How text is read

Before speaking, PageTone rewrites what a voice would otherwise get wrong:

- Money, times, percentages, ordinals and large numbers ("$4.50", "7:30 p.m.", "21st", "1,250,000").
- Dates written with slashes, in US order for US voices and day-first for UK voices ("3/12/2024" becomes "March 12, 2024").
- Titles, ranks and abbreviations: Dr., Mr., Prof., Capt., Lt., Sgt., Jr., Mt., "St." as Saint or Street, "e.g.", "i.e.", "vs.", "p." and "pp.", "c. 1850".
- Roman numerals: "Chapter IV" is read as Chapter 4, "Henry VIII" as Henry the Eighth, "World War II" as World War Two.
- Number ranges ("1914–1918", "pages 10-20"), simple fractions, and heights such as 5'7".
- Web and email addresses, with "dot" and "at".
- Footnote markers and superscript numbers are left out. Line breaks in poems become short pauses.

The voice gets a slightly longer pause after headings, between paragraphs and between chapters.

## Pronunciation

For a name or word that is read wrongly, click **Pronunciations…**. The list opens in Notepad. Add one line per word:

```
Hermione = Her-my-oh-nee
Galadriel = /ɡəlˈædɹiəl/
```

- After `=`, write how the word should sound, as you would spell it out, or the exact phonemes between slashes.
- Matching is whole-word and case-sensitive, so `Reading` (the town) and `reading` can be told apart.
- Lines starting with `#` are comments.
- Save the file. The change applies the next time you press **Convert to audiobook**.

The list is `pronunciations.txt` in the program folder. Updates never overwrite it.

## Voices and speed

The starred voices are the most natural. Voices marked US use American pronunciation, and voices marked UK use British pronunciation ("colour", "schedule"). Speed changes the narration speed without changing the pitch. A different voice or speed is a new conversion, so it does not carry on from an earlier one.

## The audiobook file

- AAC, 64 kbps, mono, 44.1 kHz, in an `.m4b` file.
- Levelled to about -18 LUFS, the usual audiobook loudness, with a -2.5 dBFS limiter for the odd peak.
- One chapter marker per chapter, with its title. The book's cover, title and author are written in; the genre is Audiobook.

`.m4b` files open in Apple Books, BookPlayer, Smart AudioBook Player, VLC, foobar2000 and most audiobook players, which remember where you stopped.

## Cancel and carry on

**Cancel** stops after the paragraph being read. Each finished chapter is kept, so pressing **Convert to audiobook** again for the same book, voice and speed carries on from the last finished chapter. Closing the window during a conversion asks first, and keeps the finished chapters too. The kept chapters are deleted when the audiobook is finished.

## Speed of conversion

On an NVIDIA graphics card a 10-hour book takes roughly 10 to 15 minutes. On the processor alone it takes roughly 1 to 2 hours on a modern laptop. The time left is shown while it runs.

The graphics card is used only with NVIDIA driver 580 or newer. If the header says CPU on a computer with an NVIDIA card, update the driver and run **Repair PageTone** once.

## Command line

`Convert in console.bat` converts the books dropped on it, one after another, with the voice, speed and folder last used in the window. For more control, run:

```
.venv\Scripts\python app\pagetone.py BOOK [options]
```

| Option | Meaning |
|---|---|
| `--voice ID` | Voice, for example `af_heart` or `bm_george` |
| `--speed N` | Speed, 0.5 to 2.0 |
| `--out DIR` | Folder to save in |
| `--list` | Show the chapters found and stop |
| `--chapters 2-10,12` | Convert only these chapter numbers (from `--list`) |
| `--all` | Include chapters that are off by default |
| `--cpu` | Do not use the graphics card |
| `--selftest` | Load the engine, report CPU or GPU and the speed |
| `--version` | Show the version |

## Files and folders

| What | Where |
|---|---|
| Program, Python environment and voice model | `%LOCALAPPDATA%\Programs\PageTone` (the installer) or the folder you cloned |
| Pronunciation fixes | `pronunciations.txt` in the program folder |
| Settings | `%LOCALAPPDATA%\PageTone\settings.json` |
| Log | `%LOCALAPPDATA%\PageTone\pagetone.log` |
| Chapters kept for carrying on | `%LOCALAPPDATA%\PageTone\work` |

The settings file keeps the last voice (`voice`), speed (`speed`), save folder (`out_dir`) and the folder of the last book opened (`last_dir`).

## Uninstall

Use **Uninstall PageTone** in the Start menu, or Windows Settings > Apps. It removes the program, the Python environment, the voice model and the kept chapters. Your settings, the log and your pronunciation fixes stay; delete `%LOCALAPPDATA%\PageTone` and the program folder to remove them too.

## Troubleshooting

- **Engine: Failed to load.** Run **Repair PageTone (run setup again)** from the Start menu and read the console for the error. The details are also in the log.
- **Engine: CPU on an NVIDIA laptop.** Update the NVIDIA driver to 580 or newer, then run **Repair PageTone**.
- **"This EPUB is DRM-protected" or "This Kindle book is DRM-protected".** PageTone does not remove DRM. Use a DRM-free copy of the book.
- **"This PDF has no text layer".** The PDF is scanned pictures of pages. Run OCR on it first, or use another edition.
- **A chapter list that looks wrong.** Untick what you don't want, or use **None** and tick only the chapters to read.
- **A word read wrongly.** Add it to the pronunciation list.
- **The install step takes a long time.** The first install downloads up to about 2.5 GB. Updates reuse what is already there.

## Licence

PageTone is free software under the GNU AGPL v3. It uses the Kokoro voice model (Apache 2.0), the Finlandica font (SIL Open Font License) and other open-source libraries; see the README for the full list.
