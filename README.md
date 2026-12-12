# Font Grab (adobe-font-extractor)

Type a font's name, get its `.otf` / `.ttf` file.

Font Grab finds fonts that are already on your computer and copies them into a
normal folder with a readable name. It looks in two places:

- **Adobe Fonts (Creative Cloud).** Adobe hides these files and gives them
  numeric names like `.44070.otf`, so you cannot find them by hand.
- **The system font folders** of Windows and macOS.

It works on **Windows** and **macOS**. No programming knowledge is needed:
you double-click one file, the app opens, and you search for a font.

![Font Grab showing a list of Adobe fonts, each previewed in its own typeface](docs/screenshot.png)

---

## Contents

1. [Before you start](#1-before-you-start)
2. [Download](#2-download)
3. [Windows: first run](#3-windows-first-run)
4. [Mac: first run](#4-mac-first-run)
5. [Using Font Grab](#5-using-font-grab)
6. [Search tips](#6-search-tips)
7. [Troubleshooting](#7-troubleshooting)
8. [Command line (advanced)](#8-command-line-advanced)
9. [How it works](#9-how-it-works)
10. [For developers](#10-for-developers)
11. [Licence note](#11-licence-note)

---

## 1. Before you start

**The font has to be on your computer.** Font Grab copies files; it does not
download fonts from the internet.

For an Adobe font this means it must be **activated** in Creative Cloud:

1. Open the **Creative Cloud** desktop app and sign in.
2. Go to **Fonts** (the *f* icon), or open [fonts.adobe.com](https://fonts.adobe.com).
3. Search for the font and switch on **Activate** / **Add font**.
4. Wait about 30 seconds for it to sync.

A font that merely shows up in the font menu of Photoshop or After Effects may
be streamed by Adobe and not saved to disk. Activating it is what puts the
file on your computer.

---

## 2. Download

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Find the ZIP in your Downloads folder.
3. **Extract it:**
   - Windows: right-click the ZIP → **Extract All...** → **Extract**.
   - Mac: double-click the ZIP.
4. Open the extracted folder. You should see these files together:

   | File | What it is |
   |------|-----------|
   | `Font Grab (Windows).bat` | Double-click this on Windows |
   | `Font Grab (Mac).command` | Double-click this on a Mac |
   | `fontgrab.py` | The tool itself. Keep it in the same folder |
   | `README.md` | This guide |

Keep the files together in one folder. The launchers will not work if you
move them away from `fontgrab.py`.

---

## 3. Windows: first run

### Step 1 - Double-click `Font Grab (Windows).bat`

A black window opens. That is normal: it is the engine behind Font Grab, and
it has to stay open while you use the app.

> **"Windows protected your PC"?** Windows shows this for files downloaded from
> the internet. Click **More info**, then **Run anyway**.

### Step 2 - Install Python (one time only)

Font Grab is written in Python, a free program from
[python.org](https://www.python.org). Most PCs do not have it. If yours does
not, the window tells you and offers three choices:

```
  1 = Install Python for me now  [recommended, takes 1-2 minutes]
  2 = Open the Python website, I will install it myself
  3 = Quit
```

**Option 1 (easiest).** Type `1` and press Enter. Python is downloaded and
installed for you. If Windows asks *"Do you want to allow this app to make
changes?"*, click **Yes**. When it finishes, Font Grab opens by itself.

**Option 2 (manual).** Type `2` and press Enter. Your browser opens the Python
download page. Then:

1. Click the yellow **Download Python** button.
2. Open the downloaded file.
3. **Tick the box "Add python.exe to PATH"** at the bottom of the installer.
   This is the step people miss.
4. Click **Install Now** and wait for *"Setup was successful"*.
5. Close the installer and the black window.
6. Double-click `Font Grab (Windows).bat` again.

On some PCs option 1 is not offered (older Windows 10 without the *winget*
installer). In that case the window goes straight to the manual steps.

### Step 3 - Use it

Font Grab opens as a page in your web browser (Chrome, Edge, Firefox...).
From now on, double-clicking `Font Grab (Windows).bat` opens it directly.
Continue with [Using Font Grab](#5-using-font-grab).

---

## 4. Mac: first run

### Step 1 - Double-click `Font Grab (Mac).command`

A Terminal window opens. That is normal: it is the engine behind Font Grab,
and it has to stay open while you use the app.

> **"cannot be opened because it is from an unidentified developer" / "Apple
> could not verify..."?** macOS shows this for files downloaded from the
> internet.
>
> - Right-click (or Control-click) the file → **Open** → **Open**.
> - On newer macOS: open **System Settings → Privacy & Security**, scroll down
>   and click **Open Anyway** next to Font Grab.
>
> You only need to do this once.

### Step 2 - Install Apple's developer tools (one time only, if asked)

Macs get Python from Apple's free *Command Line Developer Tools*. If they are
not installed, macOS shows a window asking to install them:

1. Click **Install** and agree to the licence.
2. Wait for it to finish (5-10 minutes).
3. Double-click `Font Grab (Mac).command` again.

### Step 3 - Use it

Font Grab opens as a page in your web browser (Safari, Chrome...). Continue
with [Using Font Grab](#5-using-font-grab).

---

## 5. Using Font Grab

Font Grab opens in your web browser. It is not a website: the page comes from
your own computer, nothing is uploaded, and it works without internet.

**1. Search.** Type a font name in the big search box. The list updates as you
type. Every font is shown in its own typeface, so you can see what you are
getting.

**2. Copy.**

- **A whole family:** click **Copy all** on the right of the family.
- **Only some styles:** click the family to open it, tick the styles you want
  (you can tick styles from several families), then click **Copy fonts** at
  the bottom right.

**3. Done.** A message appears at the bottom. Click **Open folder** to see
your files:

```
Desktop
└── Extracted Fonts
    └── Zuume Edge
        ├── Zuume_Edge_Bold.otf
        └── Zuume_Edge_Bold_Italic.otf
```

What the other controls do:

| Control | What it does |
|---------|--------------|
| **All / Adobe Fonts / System** | Choose where to look. It starts on *Adobe Fonts* when you have any |
| **Preview text** | Type your own words to see them in every font |
| **Save to** | The folder fonts are copied into. Change it by typing another folder path |
| **Rescan** | Looks again. Use it after activating a new font in Creative Cloud |
| **Quit** | Stops Font Grab |

The red **ADOBE** label means the font comes from Adobe Fonts; the blue
**SYSTEM** label means it comes from the Windows / macOS font folders.

**To close Font Grab,** click **Quit**, or simply close the browser tab. The
black window (Windows) or Terminal window (Mac) can then be closed too.

The original fonts are never changed, moved or deleted. Font Grab only reads
them and makes copies.

---

## 6. Search tips

- **Capital letters do not matter.** `ZUUME`, `Zuume` and `zuume` are the same.
- **You can type part of a name.** `zuu` finds Zuume.
- **Every word you type must match.** `zuume` gives the whole family;
  `zuume bold italic` gives only the bold italics.
- **Want the whole family?** Type just the family name.
- **Use full style words.** Adobe shortens some of them inside the font
  (`Narw`, `Comp`, `Cond`, `Extd`, `Medi`, `Lght`, `Blck`, `Semi`, `Supr`).
  Font Grab knows these, so `obviously narrow bold` finds
  *Obviously Narw Bold*.

---

## 7. Troubleshooting

**"Nothing matches ..."**
The font is not on disk. For an Adobe font, activate it (see
[Before you start](#1-before-you-start)), wait 30 seconds, click **Rescan**
and search again. Also try a shorter search, such as one word of the name.

**The top of the page says "0 from Adobe Fonts"**
No Adobe fonts are synced. Check that Creative Cloud is installed, that you
are signed in, and that at least one font is activated. If you just activated
one, wait a little and click **Rescan**.

**The browser did not open**
Look at the black / Terminal window. It shows an address starting with
`http://127.0.0.1`. Copy it and paste it into your browser's address bar.

**The page says it cannot connect, or buttons stopped working**
The window behind Font Grab was closed. Double-click the launcher again.

**A font shows in plain grey text instead of its own typeface**
The browser could not preview that file (this is normal for `.ttc` files).
Copying it still works.

**Windows: "the file fontgrab.py is not next to this file"**
You ran the `.bat` from inside the ZIP. Extract the ZIP first
(right-click → **Extract All...**), then run it from the extracted folder.

**Windows: Python was installed but Font Grab still says it is missing**
Close the black window and double-click the `.bat` again. If that does not
help, restart the PC. If it still fails, uninstall Python (Settings → Apps),
then install it again from [python.org](https://www.python.org/downloads/)
and make sure **"Add python.exe to PATH"** is ticked.

**Windows: the Microsoft Store opens when Python is needed**
Windows has a placeholder that opens the Store instead of running Python. You
can install Python from the Store page that opens, or close it and use
option 1 / option 2 in Font Grab.

**Windows: the black window flashes and closes immediately**
Right-click the `.bat` → **Properties** → at the bottom tick **Unblock** →
**OK**, then try again.

**Mac: "permission denied" or the file opens in a text editor**
The file lost its "can be run" flag. Open **Terminal**, type `chmod +x ` (with
a space at the end), drag `Font Grab (Mac).command` into the Terminal window,
and press Enter. Then double-click it again.

**The copied font will not install**
Files ending in `.ttc` hold several fonts in one file and come from the system
folders. They install normally on Windows and macOS, but some apps and
websites only accept `.otf` / `.ttf`.

---

## 8. Command line (advanced)

Everything the app does can also be done from a terminal. On Windows
replace `python3` with `py`.

```bash
# List every Adobe font synced to this machine
python3 fontgrab.py list --source adobe

# Search all fonts
python3 fontgrab.py list obviously narrow bold

# Copy a whole family into ./Zuume/
python3 fontgrab.py get zuume

# Copy specific styles into a chosen folder
python3 fontgrab.py get zuume edge bold italic -o ~/Desktop/fonts
```

| Command | What it does |
|---------|--------------|
| *(nothing)* or `gui` | Open the app in your browser. Add `--no-browser` to start the local server without opening a tab |
| `cli` | Text-only version of the app, inside the terminal |
| `list [words]` | Show matching fonts. No words = show all |
| `get words` | Copy matching fonts into `<output>/<Family>/` |

| Option | Meaning |
|--------|---------|
| `-s`, `--source` | `all` (default), `adobe` or `system` |
| `-o`, `--output` | Folder to copy into (`get` only). Default: current folder |

For `list` and `get`, the exit code is `0` when fonts were found and `1` when
none matched.

---

## 9. How it works

Adobe stores synced fonts under numeric filenames, so the filename says
nothing about the font. Font Grab opens each file, reads the font's own
`name` table (the family, style and full name stored inside every
OpenType/TrueType font) and matches your search against that. Adobe fonts are
then copied under their full name; system fonts keep their original filename.

Folders that are scanned:

| | Adobe Fonts | System |
|---|---|---|
| **Windows** | `%APPDATA%\Adobe\CoreSync\plugins\livetype\` | `C:\Windows\Fonts`, `%LOCALAPPDATA%\Microsoft\Windows\Fonts` |
| **macOS** | `~/Library/Application Support/Adobe/CoreSync/plugins/livetype/` | `~/Library/Fonts`, `/Library/Fonts`, `/System/Library/Fonts` |

The app window is a web page served by `fontgrab.py` to your own browser at
`127.0.0.1`, an address that only your computer can reach. It accepts requests
only with a one-time code created at each launch, so other programs and
websites cannot use it.

Font Grab needs Python 3.8 or newer and nothing else. It does not use the
internet, does not need your Adobe password and does not change any Adobe or
system file.

---

## 10. For developers

The whole tool is one standard-library Python file, so there is nothing to
install. Clone the repo and run `python3 fontgrab.py` (or `py fontgrab.py` on
Windows).

```
adobe-font-extractor/
├── fontgrab.py                 # scanner, name-table parser, CLI and the local web app
├── Font Grab (Windows).bat     # double-click launcher; finds or installs Python
├── Font Grab (Mac).command     # double-click launcher for macOS
├── tests/smoke_test.py         # end-to-end test against real system fonts
├── docs/screenshot.png         # image used in this README
└── .github/workflows/test.yml  # CI on Windows and macOS
```

**Tests.** `python tests/smoke_test.py` runs an end-to-end check on the current
OS. It uses the real system fonts plus a simulated Adobe Fonts sync folder, so
it does not need Creative Cloud. GitHub Actions runs it on every push and pull
request on Windows (Python 3.8 and 3.13) and macOS (Python 3.9 and 3.13).

Linux is not supported: `fontgrab.py` exits with a message if it cannot find
the Windows or macOS font folders.

---

## 11. Licence note

Copying a font file does not change its licence. Adobe Fonts are licensed for
use through an active Creative Cloud subscription, and Adobe's terms restrict
copying or sharing the font files themselves. Check the licence of a font
before using an extracted file outside Creative Cloud or giving it to someone
else.
