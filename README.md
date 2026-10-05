# adobe-font-extractor

Find a font by name and copy its `.otf` / `.ttf` file out of:

- **Adobe Fonts (Creative Cloud)** sync storage, where files are hidden and have numeric names
- the normal **system font folders**

Works on **macOS** and **Windows**. One Python file, no dependencies.

## Requirements

Python 3.8 or newer.

- macOS: already installed (`python3`). If prompted, let macOS install the Command Line Tools.
- Windows: install from [python.org](https://www.python.org/downloads/) and tick "Add python.exe to PATH".

## Use it

### Double-click

- macOS: `Font Grab (Mac).command`
- Windows: `Font Grab (Windows).bat`

Type a font name, review the matches, press Enter to copy. Files land in
`Desktop/Extracted Fonts/<Family>/`.

### Command line

```bash
# What Adobe fonts are synced to this machine?
python3 fontgrab.py list --source adobe

# Search (all words must match, in any order)
python3 fontgrab.py list obviously narrow bold

# Copy a whole family into ./Zuume/
python3 fontgrab.py get zuume

# Copy one weight somewhere specific
python3 fontgrab.py get zuume edge bold italic -o ~/Desktop/fonts
```

On Windows use `py fontgrab.py ...` instead of `python3 fontgrab.py ...`.

| Option | Meaning |
|--------|---------|
| `-s`, `--source` | `all` (default), `adobe` or `system` |
| `-o`, `--output` | Folder to copy into. A `<Family>` subfolder is created. Default: current folder |

Adobe fonts are renamed from their numeric filename to the font's full name
(`Zuume_Edge_Bold.otf`). System fonts keep their original filename. Originals
are only read, never changed.

## "No font matching ..."

Adobe apps can stream a font without ever saving it to disk. To get the file,
activate the font first:

1. Open the Creative Cloud desktop app, or [fonts.adobe.com](https://fonts.adobe.com)
2. Search for the font and switch on **Activate** / **Add font**
3. Wait 15-30 seconds and run the tool again

## Good to know

- Adobe shortens style words inside font names (`Narw`, `Comp`, `Cond`, `Extd`,
  `Medi`, `Lght`, `Blck`, `Semi`, `Supr`). Searching with the full word
  (`narrow`, `condensed`, ...) works.
- Where it looks:

  | | Adobe Fonts | System |
  |---|---|---|
  | macOS | `~/Library/Application Support/Adobe/CoreSync/plugins/livetype/` | `~/Library/Fonts`, `/Library/Fonts`, `/System/Library/Fonts` |
  | Windows | `%APPDATA%\Adobe\CoreSync\plugins\livetype\` | `%WINDIR%\Fonts`, `%LOCALAPPDATA%\Microsoft\Windows\Fonts` |

- Fonts stay under their original licence. Adobe Fonts are licensed for use
  through Creative Cloud; check the terms before using an extracted file
  elsewhere or sharing it.
