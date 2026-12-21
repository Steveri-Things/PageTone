# PageTone

PageTone turns an ebook into an audiobook: one `.m4b` file with chapter markers, cover art, title and author, read by natural-sounding Kokoro voices. It runs on Windows 10 and 11, macOS 14 or newer on Apple Silicon, and Linux, offline once it is installed. It uses an NVIDIA graphics card when there is one, on Windows and Linux.

![The PageTone window with a book loaded: the chapter list in the middle, voice and speed below it, and the progress readout at the bottom.](screenshot.png)

## Install

### Windows

1. Download `PageTone-Setup-X.Y.Z.exe` from the Releases page of the GitHub repository.
2. Run it. It installs for your Windows user only, so it does not ask for administrator rights. The program goes in `%LOCALAPPDATA%\Programs\PageTone`.
3. After the files are copied, a console window installs Python, the voice engine and the voice model. This needs an internet connection and takes a few minutes the first time: about 1 GB, plus about 1.5 GB more when an NVIDIA card is found. It ends with a speed test.
4. PageTone is added to the Start menu, the Desktop and right-click **Send to**.

Close PageTone before you install a newer version. It replaces the old one and keeps what is already downloaded, so updates are quick. Your settings and pronunciation fixes are kept.

If the console step stops with an error, fix the cause (usually the internet connection) and run **Repair PageTone (run setup again)** from the Start menu. Finished steps are skipped.

### macOS (Apple Silicon)

1. Download `PageTone-X.Y.Z-macOS-arm64.dmg` from the Releases page, open it and drag **PageTone** to **Applications**.
2. The app is not signed with an Apple Developer ID, so macOS blocks it the first time. Right-click PageTone in Applications > **Open** > **Open**. On macOS 15 or newer: try to open it once, then System Settings > Privacy & Security > **Open Anyway**.
3. The first start opens a Terminal window that installs Python, the voice engine and the voice model (about 1 GB) into `~/Library/Application Support/PageTone/runtime`. When it says PageTone is ready, the app opens; close the Terminal window.

After an update, the first start runs the same setup again, which is quick because the downloads are kept. If the setup stops with an error, fix the cause and open PageTone again.

Open a book by dropping it on the window or on the PageTone icon in the Dock, or with **Open With > PageTone** in Finder.

### Linux

1. Download `PageTone-X.Y.Z-linux-x86_64.tar.gz` from the Releases page and extract it to a folder you will keep, for example `~/Applications/PageTone`.
2. In that folder run `./install.sh`. It installs Python, the voice engine and the voice model in the folder (about 1 GB, plus about 1.5 GB more when an NVIDIA card is found) and adds PageTone to the applications menu and to **Open With** for ebooks.
3. If you move the folder, run `./install.sh` again.

The voice preview needs a command-line audio player: `paplay`, `pw-play` or `aplay`. Most desktops have one; otherwise install `pulseaudio-utils`.

### From source

Clone the repository to a permanent folder. On Windows double-click `Setup.bat`, which also adds the Desktop and Send to shortcuts, and start the program with `PageTone.bat`. On macOS and Linux run `./setup.sh`, and start the program with `./pagetone.sh`.

## Starting a conversion

1. Open a book: drop it on the window, click the box at the top of the window to browse, or open it from the file manager: **Send to > PageTone** on Windows, **Open With > PageTone** on macOS and Linux.
2. Check the chapter list. Untick anything you don't want read.
3. Pick a voice and press **Preview** to hear it read the opening of the book. Set the speed.
4. Press **Convert to audiobook**.

The file is saved as `Author - Title.m4b` next to the book, or in the folder set under **Save to**. If a file with that name exists, a number is added, for example `Author - Title (2).m4b`.

## The window

- **Header:** the PageTone name and, on the right, the speech engine in use. **NVIDIA GPU (CUDA)** in green is the fast graphics-card engine. **Apple Silicon (CPU)** in green is the normal engine on a Mac. **CPU** in amber means a Windows or Linux computer is using its processor, which is slower. **Failed to load** in red means the engine could not start (see Troubleshooting).
- **Book box:** the title of the open book and its file name. Click it to open another book, or drop one on it.
- **Book:** the title and author written into the audiobook. Change them here before converting if the book's own details are wrong.
- **Chapters:** every chapter found, with its word count and estimated length at the current speed. Click a tick box, or select a row and press Space, to include or leave out a chapter. **All** and **None** change every row. While a book is being read or converted, controls that cannot be used are greyed out. Rows that are off show why in **Off because**. The line next to the heading shows how many chapters are selected and the total length.
- **Narration:** the voice, **Preview**, and the speed (0.70x to 1.50x, in steps of 0.05; the mouse wheel works on the slider). **Pronunciations…** opens your list of fixes (see Pronunciation).
- **Output:** the folder to save in. Leave it empty to save next to the book.
- **Progress readout:** the percentage, the chapter being read, the length of audio made so far and, on the right, the time left.
- **Convert to audiobook**, **Cancel**, and **Show file**, which opens the folder of the finished audiobook (with the file selected on Windows and macOS).
- **Status bar:** the latest message.

Colours mean the same thing everywhere: green is active or the main action, amber is a caution, red is an error. Rows and text in grey are off or not available.

## Books

| Format | Notes |
|---|---|
| EPUB | Chapters from the table of contents. Font obfuscation is fine; DRM-protected books are refused. |
| MOBI, AZW, AZW3 | Read directly, no other program needed. DRM-protected Kindle books are refused. |
| PDF | Needs a text layer. Scanned PDFs have none: run OCR on them first. Chapters come from the PDF's bookmarks, or from large headings. Running headers, page numbers and footnotes are removed, and words split across lines are joined. |
| TXT | Project Gutenberg headers and licences are removed. Lines such as "Chapter 1", "Part Two: The Sea" or "Prologue" start chapters. Files without blank lines between paragraphs work too. |
| Markdown, HTML | Headings start chapters. |
| DOCX | Heading styles start chapters. Tables are read row by row. Title and author come from the document properties. |
| KFX, FB2, RTF, ODT | Converted with Calibre first, if it is installed. |

Pages that are not meant to be read aloud are unticked automatically: cover, title page, copyright, contents, index, notes and endnotes, bibliography and references, "Also by" and newsletter pages. Tick them if you want them.

If a chapter does not start with its title, PageTone reads the title first.

## How text is read

Before speaking, PageTone rewrites what a voice would otherwise get wrong:

- Money, times, percentages, ordinals and large numbers ("$4.50", "7:30 p.m.", "21st", "1,250,000").
- Dates written with slashes, in US order for US voices and day-first for UK voices ("3/12/2024" becomes "March 12, 2024").
- Titles, ranks and abbreviations: Dr., Mr., Prof., Capt., Lt., Sgt., Jr., Mt., "St." as Saint or Street, "e.g.", "i.e.", "vs.", "p." and "pp.", "c. 1850".
- Roman numerals: "Chapter IV" is read as Chapter 4, "Henry VIII" as Henry the Eighth, "World War II" as World War Two, "Apollo XI" as Apollo 11. A single C, D, L or M stays a letter ("Appendix C").
- Number ranges ("1914–1918", "2-3 years"), negative numbers, simple fractions, m² and km², and heights such as 5'7".
- Text in capitals is read as normal words; well-known initials such as FBI are spelled out.
- Web and email addresses, with "dot" and "at".
- Footnote markers and superscript numbers are left out. Line breaks in poems become short pauses.

The voice gets a slightly longer pause after headings, between paragraphs and between chapters.

## Pronunciation

For a name or word that is read wrongly, click **Pronunciations…**. The list opens in your text editor. Add one line per word:

```
Hermione = Her-my-oh-nee
Galadriel = /ɡəlˈædɹiəl/
```

- After `=`, write how the word should sound, as you would spell it out, or the exact phonemes between slashes.
- Matching is whole-word and case-sensitive, so `Reading` (the town) and `reading` can be told apart.
- Lines starting with `#` are comments.
- Save the file. The change applies the next time you press **Preview** or **Convert to audiobook**.

The list is `pronunciations.txt` in the program folder (on macOS, in `~/Library/Application Support/PageTone/runtime`). Updates never overwrite it.

## Voices and speed

The starred voices are the most natural. Voices marked US use American pronunciation, and voices marked UK use British pronunciation ("colour", "schedule"). Speed changes the narration speed without changing the pitch. A different voice or speed is a new conversion, so it does not carry on from an earlier one.

## The audiobook file

- AAC, 64 kbps, mono, 44.1 kHz, in an `.m4b` file.
- Levelled to about -18 LUFS, the usual audiobook loudness, with a -2.5 dBFS limiter for the odd peak.
- One chapter marker per chapter, with its title. The book's cover, title and author are written in; the genre is Audiobook.

`.m4b` files open in Apple Books, BookPlayer, Smart AudioBook Player, VLC, foobar2000 and most audiobook players, which remember where you stopped.

## Cancel and carry on

**Cancel** stops after the paragraph being read. Each finished chapter is kept, so pressing **Convert to audiobook** again for the same book, voice and speed carries on from the last finished chapter. Closing the window during a conversion asks first, and keeps the finished chapters too. You can tick or untick other chapters in between. The kept chapters are deleted when the audiobook is finished, or after 30 days.

## Speed of conversion

On an NVIDIA graphics card (Windows and Linux) a 10-hour book takes roughly 10 to 15 minutes. On the processor alone it takes roughly 1 to 2 hours on a modern Windows or Linux laptop. On Apple Silicon Macs the processor is the engine; expect somewhere around 1 to 3 hours, depending on the chip. The time left is shown while it runs.

The graphics card is used only with NVIDIA driver 580 or newer. If the header says CPU on a computer with an NVIDIA card, update the driver and run the setup again (**Repair PageTone** on Windows, `./install.sh` on Linux).

## Command line

On Windows, `Convert in console.bat` converts the books dropped on it, one after another, with the voice, speed and folder last used in the window. For more control, run (without an option, the voice, speed and folder last used in the window are used):

```
Windows:  .venv\Scripts\python app\pagetone.py BOOK [options]
Linux:    .venv/bin/python app/pagetone.py BOOK [options]
macOS:    PAGETONE_RUNTIME=~/Library/Application\ Support/PageTone/runtime ~/Library/Application\ Support/PageTone/runtime/.venv/bin/python /Applications/PageTone.app/Contents/Resources/PageTone/app/pagetone.py BOOK [options]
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

| What | Windows | macOS | Linux |
|---|---|---|---|
| Program | `%LOCALAPPDATA%\Programs\PageTone` | `/Applications/PageTone.app` | the folder you extracted |
| Python environment, voice model, pronunciation fixes | the program folder | `~/Library/Application Support/PageTone/runtime` | the program folder |
| Settings (`settings.json`), log (`pagetone.log`), chapters kept for carrying on (`work`) | `%LOCALAPPDATA%\PageTone` | `~/Library/Application Support/PageTone` | `~/.local/share/PageTone` |

When running from source, the Python environment and the voice model are in the cloned folder.

The settings file keeps the last voice (`voice`), speed (`speed`), save folder (`out_dir`) and the folder of the last book opened (`last_dir`).

## Uninstall

- **Windows:** **Uninstall PageTone** in the Start menu, or Windows Settings > Apps. It removes the program, the Python environment, the voice model and the kept chapters. Your settings, the log and your pronunciation fixes stay; delete `%LOCALAPPDATA%\PageTone` and the program folder to remove them too.
- **macOS:** drag PageTone from Applications to the Bin, and delete `~/Library/Application Support/PageTone`.
- **Linux:** run `./uninstall.sh` in the PageTone folder, which removes the menu entry, the Python environment and the voice model, then delete the folder and `~/.local/share/PageTone`.

## Troubleshooting

- **Engine: Failed to load.** Run the setup again and read its window for the error: **Repair PageTone (run setup again)** from the Start menu on Windows, open the app again on macOS, `./install.sh` on Linux. The details are also in the log.
- **Engine: CPU on an NVIDIA computer.** Update the NVIDIA driver to 580 or newer, then run the setup again.
- **macOS says PageTone "cannot be opened" or "is damaged".** The app is not signed with an Apple Developer ID. Right-click it in Applications > **Open** > **Open**, or on macOS 15 or newer use System Settings > Privacy & Security > **Open Anyway** after trying to open it once.
- **No sound from Preview on Linux.** Install a command-line audio player such as `pulseaudio-utils`.
- **"This EPUB is DRM-protected" or "This Kindle book is DRM-protected".** PageTone does not remove DRM. Use a DRM-free copy of the book.
- **"This PDF has no text layer".** The PDF is scanned pictures of pages. Run OCR on it first, or use another edition.
- **A chapter list that looks wrong.** Untick what you don't want, or use **None** and tick only the chapters to read.
- **"Can't save in …" when you press Convert.** The save folder is missing or read-only. Choose another one under **Save to**.
- **A message that paragraphs were left out.** The voice could not read them; the log lists them. The rest of the audiobook is complete.
- **A word read wrongly.** Add it to the pronunciation list.
- **The install step takes a long time.** The first install downloads up to about 2.5 GB. Updates reuse what is already there.
- **Something else.** Report it in the Issues of the GitHub repository, with your system, the engine shown in the header and the end of the log. The macOS and Linux versions are newer than the Windows one, so reports from them are especially useful.

## Licence

PageTone is free software under the GNU AGPL v3. It uses the Kokoro voice model (Apache 2.0), the Finlandica font (SIL Open Font License) and other open-source libraries; see the README for the full list.
