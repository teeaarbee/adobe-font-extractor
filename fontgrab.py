#!/usr/bin/env python3
"""fontgrab - find and copy font files (.otf/.ttf) out of the system font
folders and Adobe Fonts (Creative Cloud) sync storage.

Works on macOS and Windows with a stock Python 3.8+ (no dependencies).

    fontgrab.py                      interactive mode
    fontgrab.py list [QUERY]         show fonts that are on disk
    fontgrab.py get QUERY [-o DIR]   copy matching fonts to DIR/<Family>/
"""

import argparse
import os
import re
import shutil
import struct
import sys
from collections import namedtuple
from pathlib import Path

Font = namedtuple("Font", "path source family style full ps ext")

SFNT_MAGIC = {b"OTTO": ".otf", b"\x00\x01\x00\x00": ".ttf", b"true": ".ttf"}

# Adobe shortens style words inside font names ("Obviously Narw Bold").
ABBREVIATIONS = {
    "narw": "narrow",
    "comp": "compressed",
    "cond": "condensed",
    "extd": "extended",
    "medi": "medium",
    "lght": "light",
    "blck": "black",
    "semi": "semibold",
    "supr": "super",
}


# --------------------------------------------------------------------------
# Where fonts live
# --------------------------------------------------------------------------

def adobe_dirs():
    """Adobe Fonts sync folders. Files inside have numeric names and no
    readable metadata, so they are identified by parsing each file."""
    if sys.platform == "darwin":
        base = Path.home() / "Library/Application Support/Adobe/CoreSync/plugins/livetype"
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming")) / "Adobe/CoreSync/plugins/livetype"
    else:
        return []
    return [base]


def system_dirs():
    if sys.platform == "darwin":
        return [Path.home() / "Library/Fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts")]
    if os.name == "nt":
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts", local / "Microsoft/Windows/Fonts"]
    return []


# --------------------------------------------------------------------------
# Reading font names out of the OpenType `name` table
# --------------------------------------------------------------------------

def _decode(platform, raw):
    try:
        if platform in (0, 3):
            return raw.decode("utf-16-be")
        if platform == 1:
            return raw.decode("mac_roman")
    except UnicodeDecodeError:
        pass
    return None


def _parse_name_table(nd):
    """Return {nameID: string}, preferring Windows/English records."""
    if len(nd) < 6:
        return {}
    count, string_offset = struct.unpack(">HH", nd[2:6])
    best = {}
    for i in range(count):
        rec = nd[6 + i * 12: 18 + i * 12]
        if len(rec) < 12:
            break
        platform, _enc, lang, name_id, length, offset = struct.unpack(">6H", rec)
        if name_id not in (1, 2, 4, 6, 16, 17):
            continue
        if platform == 3:
            rank = 0 if lang == 0x409 else 2
        elif platform == 1:
            rank = 1 if lang == 0 else 3
        else:
            rank = 4
        if name_id in best and best[name_id][0] <= rank:
            continue
        start = string_offset + offset
        text = _decode(platform, nd[start:start + length])
        if text:
            best[name_id] = (rank, text.strip("\x00 "))
    return {k: v[1] for k, v in best.items()}


def _read_face(f, offset):
    f.seek(offset)
    header = f.read(12)
    if len(header) < 12 or header[:4] not in SFNT_MAGIC:
        return None
    num_tables = struct.unpack(">H", header[4:6])[0]
    directory = f.read(num_tables * 16)
    for i in range(num_tables):
        entry = directory[i * 16: i * 16 + 16]
        if len(entry) < 16:
            break
        tag, _checksum, table_offset, length = struct.unpack(">4sIII", entry)
        if tag == b"name":
            f.seek(table_offset)
            return _parse_name_table(f.read(length))
    return {}


def read_fonts(path, source):
    """Return a Font for every face in the file ([] if it is not a font)."""
    try:
        with open(path, "rb") as f:
            magic = f.read(4)
            if magic == b"ttcf":
                head = f.read(8)
                if len(head) < 8:
                    return []
                count = struct.unpack(">I", head[4:8])[0]
                offsets = struct.unpack(">%dI" % count, f.read(4 * count))
                ext = ".ttc"
            elif magic in SFNT_MAGIC:
                offsets = (0,)
                ext = SFNT_MAGIC[magic]
            else:
                return []
            fonts = []
            for offset in offsets:
                names = _read_face(f, offset)
                if names is None:
                    continue
                family = names.get(16) or names.get(1) or Path(path).stem
                style = names.get(17) or names.get(2) or ""
                full = names.get(4) or ("%s %s" % (family, style)).strip()
                fonts.append(Font(Path(path), source, family, style, full, names.get(6, ""), ext))
            return fonts
    except (OSError, struct.error):
        return []


def scan(source="all"):
    fonts = []
    targets = []
    if source in ("all", "adobe"):
        targets += [(d, "adobe") for d in adobe_dirs()]
    if source in ("all", "system"):
        targets += [(d, "system") for d in system_dirs()]
    for base, label in targets:
        for root, _dirs, files in os.walk(str(base)):
            for name in files:
                fonts.extend(read_fonts(os.path.join(root, name), label))
    return fonts


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------

def _haystack(font):
    parts = [font.full, font.family, font.style, font.ps]
    if font.source == "system":
        parts.append(font.path.stem)
    text = " ".join(parts).lower()
    words = re.split(r"[\s\-_]+", text)
    expanded = " ".join(ABBREVIATIONS.get(w, w) for w in words)
    return " ".join([text, expanded, expanded.replace(" ", "")])


def search(fonts, query):
    tokens = query.lower().split()
    found = [f for f in fonts if all(t in _haystack(f) for t in tokens)]
    return sorted(found, key=lambda f: (f.family.lower(), f.full.lower(), f.source))


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def _safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip(" .") or "font"


def print_fonts(fonts):
    family = None
    for font in fonts:
        if font.family != family:
            family = font.family
            print("\n" + family)
        print("  [%-6s] %s  (%s)" % (font.source, font.full, font.ext))
    print()


def copy_fonts(fonts, out_dir):
    """Copy each matched file once into out_dir/<Family>/. Returns paths."""
    written, used, seen = [], set(), set()
    for font in fonts:
        if font.path in seen:
            continue
        seen.add(font.path)
        folder = Path(out_dir) / _safe(font.family)
        folder.mkdir(parents=True, exist_ok=True)
        if font.source == "adobe":
            stem, ext = _safe(font.full).replace(" ", "_"), font.ext
        else:
            stem, ext = font.path.stem, font.path.suffix or font.ext
        dest, n = folder / (stem + ext), 2
        while dest in used:
            dest = folder / ("%s_%d%s" % (stem, n, ext))
            n += 1
        used.add(dest)
        # copyfile, not copy2: the Adobe originals carry a hidden attribute
        # that would otherwise follow the copy.
        shutil.copyfile(str(font.path), str(dest))
        written.append(dest)
    return written


NOT_FOUND = """No font matching "{query}" is on this computer.

If it is an Adobe font, it is probably being streamed inside Adobe apps and
has not been synced to disk yet. To sync it:
  1. Open the Creative Cloud desktop app (or fonts.adobe.com)
  2. Search for the font and switch on "Activate" / "Add font"
  3. Wait 15-30 seconds, then run this again
"""


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------

def cmd_list(args):
    fonts = search(scan(args.source), args.query or "")
    if not fonts:
        print(NOT_FOUND.format(query=args.query) if args.query else "No fonts found.")
        return 1
    print_fonts(fonts)
    print("%d font(s)" % len(fonts))
    return 0


def cmd_get(args):
    fonts = search(scan(args.source), args.query)
    if not fonts:
        print(NOT_FOUND.format(query=args.query))
        return 1
    print_fonts(fonts)
    written = copy_fonts(fonts, args.output)
    print("Copied %d file(s):" % len(written))
    for path in written:
        print("  " + str(path))
    return 0


def interactive():
    desktop = Path.home() / "Desktop"
    out_dir = (desktop if desktop.is_dir() else Path.home()) / "Extracted Fonts"
    print("Font Grab - copy fonts out of Adobe Fonts / system folders")
    print("Scanning fonts...")
    fonts = scan("all")
    adobe = sum(1 for f in fonts if f.source == "adobe")
    print("Found %d fonts (%d from Adobe Fonts).\n" % (len(fonts), adobe))
    while True:
        try:
            query = input("Font name (Enter = list Adobe fonts, r = rescan, q = quit): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if query.lower() == "q":
            return 0
        if query.lower() == "r":
            fonts = scan("all")
            print("Found %d fonts.\n" % len(fonts))
            continue
        if not query:
            listing = search([f for f in fonts if f.source == "adobe"], "")
            if listing:
                print_fonts(listing)
            else:
                print("No Adobe fonts are synced to this computer.\n")
            continue
        found = search(fonts, query)
        if not found:
            print(NOT_FOUND.format(query=query))
            continue
        print_fonts(found)
        files = len({f.path for f in found})
        answer = input('Copy %d file(s) to "%s"? [Y/n] ' % (files, out_dir)).strip().lower()
        if answer in ("", "y", "yes"):
            for path in copy_fonts(found, out_dir):
                print("  " + str(path))
            print()


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    if not adobe_dirs() and not system_dirs():
        print("fontgrab supports macOS and Windows only.")
        return 2

    parser = argparse.ArgumentParser(prog="fontgrab", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command")
    for name, func, help_text in (("list", cmd_list, "show fonts that are on disk"),
                                  ("get", cmd_get, "copy matching fonts")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("query", nargs="*" if name == "list" else "+",
                       help='font name or part of it, e.g. "obviously narrow bold"')
        p.add_argument("-s", "--source", choices=("all", "adobe", "system"), default="all",
                       help="where to look (default: all)")
        if name == "get":
            p.add_argument("-o", "--output", default=".",
                           help="folder to copy into; a <Family> subfolder is created (default: current folder)")
        p.set_defaults(func=func)
    args = parser.parse_args(argv)
    if not args.command:
        return interactive()
    args.query = " ".join(args.query)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
