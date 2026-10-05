#!/usr/bin/env python3
"""fontgrab - find and copy font files (.otf/.ttf) out of the system font
folders and Adobe Fonts (Creative Cloud) sync storage.

Works on macOS and Windows with a stock Python 3.8+ (no dependencies).

    fontgrab.py                      open the app (in your web browser)
    fontgrab.py cli                  text-only interactive mode
    fontgrab.py list [QUERY]         show fonts that are on disk
    fontgrab.py get QUERY [-o DIR]   copy matching fonts to DIR/<Family>/
"""

import argparse
import json
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
import threading
import webbrowser
from collections import namedtuple
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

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


def open_folder(path):
    try:
        if os.name == "nt":
            os.startfile(str(path))
        else:
            subprocess.call(["open", str(path)])
    except OSError:
        pass


def default_out_dir():
    desktop = Path.home() / "Desktop"
    return (desktop if desktop.is_dir() else Path.home()) / "Extracted Fonts"


def interactive():
    out_dir = default_out_dir()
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
            print("\nDone. Opening the folder...\n")
            open_folder(out_dir)


# --------------------------------------------------------------------------
# App (a local web page served to the user's own browser)
# --------------------------------------------------------------------------

PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Font Grab</title>
<style>
:root {
  --bg: #f5f5f2; --surface: #ffffff; --raised: #fafaf8; --text: #1c1c1a; --muted: #72716b;
  --border: #e3e2dc; --accent: #4f46e5; --accent-text: #ffffff; --accent-soft: #eeedfd;
  --adobe: #b4321f; --adobe-soft: #fbebe7; --system: #2c6a8f; --system-soft: #e6f1f7;
  --shadow: 0 1px 2px rgba(0,0,0,.05), 0 8px 24px rgba(0,0,0,.06);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #131312; --surface: #1d1d1b; --raised: #232321; --text: #ecebe6; --muted: #9a9992;
    --border: #30302d; --accent: #8b85ff; --accent-text: #11102a; --accent-soft: #27254a;
    --adobe: #ff9b88; --adobe-soft: #3a211c; --system: #8cc7ea; --system-soft: #1b2f3b;
    --shadow: 0 1px 2px rgba(0,0,0,.4), 0 8px 24px rgba(0,0,0,.35);
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; }
body {
  background: var(--bg); color: var(--text);
  font: 15px/1.45 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased; padding-bottom: 120px;
}
button, input { font: inherit; color: inherit; }
.wrap { max-width: 920px; margin: 0 auto; padding: 0 20px; }

header { display: flex; align-items: center; gap: 12px; padding: 22px 0 14px; flex-wrap: wrap; }
.logo { width: 34px; height: 34px; border-radius: 9px; background: var(--accent); color: var(--accent-text);
  display: grid; place-items: center; font: 700 17px Georgia, "Times New Roman", serif; }
h1 { font-size: 19px; margin: 0; letter-spacing: -.01em; }
.stats { color: var(--muted); font-size: 13px; margin-right: auto; }
.btn { border: 1px solid var(--border); background: var(--surface); border-radius: 9px; padding: 7px 13px;
  cursor: pointer; font-weight: 550; font-size: 14px; white-space: nowrap; }
.btn:hover { border-color: var(--muted); }
.btn.primary { background: var(--accent); border-color: var(--accent); color: var(--accent-text); }
.btn.primary:hover { filter: brightness(1.08); }
.btn.ghost { background: transparent; }
.btn:disabled { opacity: .5; cursor: default; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

.controls { position: sticky; top: 0; z-index: 5; background: var(--bg); padding: 8px 0 12px; }
.search { width: 100%; padding: 14px 16px; font-size: 18px; border-radius: 12px; border: 1px solid var(--border);
  background: var(--surface); box-shadow: var(--shadow); }
.search::placeholder { color: var(--muted); }
.row { display: flex; gap: 10px; margin-top: 10px; flex-wrap: wrap; align-items: center; }
.seg { display: inline-flex; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 3px; }
.seg button { border: 0; background: transparent; padding: 6px 13px; border-radius: 7px; cursor: pointer; font-size: 14px; color: var(--muted); }
.seg button[aria-pressed="true"] { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.sample-input { flex: 1; min-width: 180px; padding: 8px 12px; border-radius: 10px; border: 1px solid var(--border); background: var(--surface); font-size: 14px; }
.count { color: var(--muted); font-size: 13px; }

.fam { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; margin-bottom: 8px; overflow: hidden; }
.fam-head { display: flex; align-items: center; gap: 12px; padding: 12px 14px; cursor: pointer; }
.fam-head:hover { background: var(--raised); }
.chev { width: 22px; height: 22px; flex: none; border: 0; background: none; color: var(--muted); cursor: pointer;
  transition: transform .15s; font-size: 22px; line-height: 1; padding: 0; }
.fam.open .chev { transform: rotate(90deg); }
.fam-main { flex: 1; min-width: 0; }
.sample { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-weight: normal; font-style: normal; }
.fam-head .sample { font-size: 28px; line-height: 1.25; }
.sample.pending { color: var(--muted); }
.meta { color: var(--muted); font-size: 13px; margin-top: 2px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.badge { font-size: 11px; font-weight: 650; letter-spacing: .03em; text-transform: uppercase; padding: 1px 7px; border-radius: 20px; }
.badge.adobe { background: var(--adobe-soft); color: var(--adobe); }
.badge.system { background: var(--system-soft); color: var(--system); }
.styles { display: none; border-top: 1px solid var(--border); }
.fam.open .styles { display: block; }
.style { display: flex; align-items: center; gap: 12px; padding: 9px 14px 9px 18px; cursor: pointer; }
.style + .style { border-top: 1px solid var(--border); }
.style:hover { background: var(--raised); }
.style input { width: 17px; height: 17px; accent-color: var(--accent); flex: none; margin: 0; }
.style .sample { flex: 1; min-width: 0; font-size: 21px; }
.style .sname { color: var(--muted); font-size: 13px; flex: none; max-width: 40%; text-align: right; }

.empty { text-align: center; padding: 56px 20px; color: var(--muted); }
.empty h2 { color: var(--text); font-size: 18px; margin: 0 0 8px; }
.empty ol { display: inline-block; text-align: left; margin: 12px 0 18px; padding-left: 20px; }
.spinner { width: 26px; height: 26px; border: 3px solid var(--border); border-top-color: var(--accent);
  border-radius: 50%; margin: 0 auto 14px; animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.bar { position: fixed; left: 0; right: 0; bottom: 0; background: var(--surface); border-top: 1px solid var(--border);
  box-shadow: 0 -6px 24px rgba(0,0,0,.06); z-index: 6; }
.bar .wrap { display: flex; align-items: center; gap: 12px; padding-top: 12px; padding-bottom: 12px; flex-wrap: wrap; }
.bar label { color: var(--muted); font-size: 13px; flex: none; }
.out { flex: 1; min-width: 200px; padding: 8px 11px; border-radius: 9px; border: 1px solid var(--border); background: var(--raised); font-size: 13px; }
.toast { position: fixed; left: 50%; bottom: 84px; transform: translate(-50%, 20px); background: var(--text); color: var(--bg);
  padding: 11px 14px 11px 16px; border-radius: 12px; display: flex; gap: 14px; align-items: center; box-shadow: var(--shadow);
  opacity: 0; pointer-events: none; transition: .2s; max-width: calc(100vw - 32px); z-index: 7; font-size: 14px; }
.toast.show { opacity: 1; transform: translate(-50%, 0); pointer-events: auto; }
.toast.error { background: #b3261e; color: #fff; }
.toast button { border: 0; background: rgba(128,128,128,.28); color: inherit; border-radius: 8px; padding: 5px 11px; cursor: pointer; font-weight: 600; white-space: nowrap; }
@media (max-width: 560px) { .fam-head .sample { font-size: 22px; } .copy-fam span { display: none; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="logo">Aa</div>
    <h1>Font Grab</h1>
    <div class="stats" id="stats"></div>
    <button class="btn ghost" id="rescan" title="Look again, e.g. after activating a font in Creative Cloud">Rescan</button>
    <button class="btn ghost" id="quit">Quit</button>
  </header>
  <div class="controls">
    <input class="search" id="q" type="search" placeholder="Search a font, e.g. zuume bold italic" autocomplete="off" spellcheck="false" autofocus>
    <div class="row">
      <div class="seg" id="seg" role="group" aria-label="Where to look">
        <button data-src="all" aria-pressed="true">All</button>
        <button data-src="adobe" aria-pressed="false">Adobe Fonts</button>
        <button data-src="system" aria-pressed="false">System</button>
      </div>
      <input class="sample-input" id="sampleText" placeholder="Preview text (optional)" autocomplete="off" spellcheck="false">
      <span class="count" id="count"></span>
    </div>
  </div>
  <main id="list"><div class="empty"><div class="spinner"></div>Scanning your fonts&hellip;</div></main>
</div>

<div class="bar"><div class="wrap">
  <label for="out">Save to</label>
  <input class="out" id="out" spellcheck="false" autocomplete="off">
  <button class="btn ghost" id="clear" hidden>Clear</button>
  <button class="btn primary" id="copySel" disabled>Select fonts to copy</button>
</div></div>
<div class="toast" id="toast" role="status"><span id="toastMsg"></span><button id="toastBtn" hidden>Open folder</button></div>

<script>
const TOKEN = new URLSearchParams(location.search).get('t');
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let fonts = [], byId = new Map(), selected = new Set(), open = new Set();
let source = 'all', query = '', sampleText = '', lastFolder = '', stopped = false, started = false;
const faces = new Map();

async function api(path, body) {
  const res = await fetch(path + '?t=' + TOKEN, body === undefined ? {} :
    {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Something went wrong');
  return data;
}

function loadFace(id) {
  if (!faces.has(id)) {
    const face = new FontFace('fg' + id, 'url(/font/' + id + '?t=' + TOKEN + ')');
    faces.set(id, face.load().then(f => { document.fonts.add(f); return true; }).catch(() => false));
  }
  return faces.get(id);
}
const observer = new IntersectionObserver(entries => {
  for (const e of entries) {
    if (!e.isIntersecting) continue;
    observer.unobserve(e.target);
    const id = +e.target.dataset.fid;
    loadFace(id).then(ok => {
      if (ok) e.target.style.fontFamily = '"fg' + id + '", sans-serif';
      e.target.classList.remove('pending');
    });
  }
}, {rootMargin: '300px'});

function setData(data) {
  fonts = data.fonts; byId = new Map(fonts.map(f => [f.id, f]));
  selected.clear(); open.clear(); faces.clear();
  if (!$('out').value) $('out').value = data.out;
  const adobe = fonts.filter(f => f.source === 'adobe').length;
  if (!started) { started = true; if (adobe && !query) setSource('adobe'); }
  $('stats').textContent = fonts.length + ' fonts on this computer · ' + adobe + ' from Adobe Fonts';
  render();
}

function setSource(src) {
  source = src;
  $('seg').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x.dataset.src === src));
}

function groups() {
  const tokens = query.toLowerCase().split(/\s+/).filter(Boolean);
  const map = new Map();
  for (const f of fonts) {
    if (source !== 'all' && f.source !== source) continue;
    if (!tokens.every(t => f.hay.includes(t))) continue;
    const key = f.family.toLowerCase();
    if (!map.has(key)) map.set(key, {key, family: f.family, items: []});
    map.get(key).items.push(f);
  }
  const dot = g => g.key.startsWith('.') ? 1 : 0;
  return [...map.values()].sort((a, b) => dot(a) - dot(b) || (a.key < b.key ? -1 : 1));
}

const RANK = ['regular', 'roman', 'book', 'medium', 'normal'];
function poster(items) {
  const ok = items.filter(f => f.preview);
  for (const word of RANK) { const hit = ok.find(f => f.style.toLowerCase() === word); if (hit) return hit; }
  return ok[0];
}
function sampleHtml(font, text) {
  if (!font || !font.preview) return '<div class="sample pending">' + esc(text) + '</div>';
  return '<div class="sample pending" data-fid="' + font.id + '">' + esc(text) + '</div>';
}

function render() {
  const list = $('list'), gs = groups();
  const total = gs.reduce((n, g) => n + g.items.length, 0);
  $('count').textContent = fonts.length ? gs.length + (gs.length === 1 ? ' family' : ' families') + ', ' + total + (total === 1 ? ' font' : ' fonts') : '';
  if (!gs.length) { list.innerHTML = emptyHtml(); updateBar(); return; }
  const autoOpen = gs.length <= 3;
  list.innerHTML = gs.map(g => {
    const srcs = [...new Set(g.items.map(f => f.source))];
    const isOpen = autoOpen || open.has(g.key);
    const n = g.items.length;
    return '<section class="fam' + (isOpen ? ' open' : '') + '" data-key="' + esc(g.key) + '">' +
      '<div class="fam-head"><button class="chev" aria-label="Show styles">&rsaquo;</button><div class="fam-main">' +
      sampleHtml(poster(g.items), sampleText || g.family) +
      '<div class="meta"><span>' + esc(g.family) + '</span><span>' + n + (n === 1 ? ' style' : ' styles') + '</span>' +
      srcs.map(s => '<span class="badge ' + s + '">' + (s === 'adobe' ? 'Adobe' : 'System') + '</span>').join('') + '</div></div>' +
      '<button class="btn copy-fam">Copy<span> ' + (n === 1 ? 'font' : 'all ' + n) + '</span></button></div>' +
      '<div class="styles">' + g.items.map(f =>
        '<label class="style"><input type="checkbox" data-id="' + f.id + '"' + (selected.has(f.id) ? ' checked' : '') + '>' +
        sampleHtml(f, sampleText || f.full) +
        '<span class="sname">' + esc(f.style || f.full) + ' · ' + f.ext.slice(1) + '</span></label>').join('') +
      '</div></section>';
  }).join('');
  list.querySelectorAll('[data-fid]').forEach(el => observer.observe(el));
  updateBar();
}

function emptyHtml() {
  if (!fonts.length) return '<div class="empty"><h2>No fonts found</h2>Nothing readable in the font folders.</div>';
  const what = query ? 'Nothing matches &ldquo;' + esc(query) + '&rdquo;' : 'No fonts here';
  return '<div class="empty"><h2>' + what + '</h2>' +
    'If it is an Adobe font, it has probably not been saved to this computer yet.' +
    '<br><ol><li>Open the <b>Creative Cloud</b> app, or fonts.adobe.com</li>' +
    '<li>Find the font and switch on <b>Activate</b> / <b>Add font</b></li>' +
    '<li>Wait about 30 seconds, then press Rescan</li></ol><br>' +
    '<button class="btn primary" id="rescan2">Rescan</button></div>';
}

function updateBar() {
  const n = selected.size;
  $('copySel').disabled = !n;
  $('copySel').textContent = n ? 'Copy ' + n + (n === 1 ? ' font' : ' fonts') : 'Select fonts to copy';
  $('clear').hidden = !n;
}

let toastTimer;
function toast(msg, opts) {
  opts = opts || {};
  $('toastMsg').textContent = msg;
  $('toast').className = 'toast show' + (opts.error ? ' error' : '');
  $('toastBtn').hidden = !opts.folder;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').classList.remove('show'), opts.folder ? 9000 : 5000);
}

async function copy(ids) {
  if (!ids.length) return;
  try {
    const res = await api('/api/copy', {ids, out: $('out').value});
    lastFolder = res.folder;
    const n = res.files.length;
    toast('Copied ' + n + (n === 1 ? ' file' : ' files') + ' to ' + res.folder, {folder: true});
    return true;
  } catch (err) { toast(err.message, {error: true}); }
}

async function rescan() {
  $('list').innerHTML = '<div class="empty"><div class="spinner"></div>Scanning your fonts&hellip;</div>';
  try { setData(await api('/api/rescan', {})); toast('Rescan finished'); }
  catch (err) { toast(err.message, {error: true}); }
}

$('list').addEventListener('click', e => {
  if (e.target.id === 'rescan2') return rescan();
  const fam = e.target.closest('.fam');
  if (!fam) return;
  if (e.target.closest('.copy-fam')) {
    const ids = [...fam.querySelectorAll('input[data-id]')].map(i => +i.dataset.id);
    return copy(ids);
  }
  if (e.target.closest('.fam-head')) {
    const isOpen = fam.classList.toggle('open');
    if (isOpen) open.add(fam.dataset.key); else open.delete(fam.dataset.key);
  }
});
$('list').addEventListener('change', e => {
  if (!e.target.dataset.id) return;
  const id = +e.target.dataset.id;
  if (e.target.checked) selected.add(id); else selected.delete(id);
  updateBar();
});
$('q').addEventListener('input', e => { query = e.target.value; render(); });
$('sampleText').addEventListener('input', e => { sampleText = e.target.value; render(); });
$('seg').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  setSource(b.dataset.src);
  render();
});
$('copySel').addEventListener('click', async () => { if (await copy([...selected])) { selected.clear(); render(); } });
$('clear').addEventListener('click', () => { selected.clear(); render(); });
$('rescan').addEventListener('click', rescan);
$('toastBtn').addEventListener('click', () => api('/api/open', {path: lastFolder}).catch(() => {}));
$('quit').addEventListener('click', async () => {
  stopped = true;
  try { await api('/api/quit', {}); } catch (err) {}
  document.body.innerHTML = '<div class="empty" style="padding-top:120px"><h2>Font Grab has stopped</h2>You can close this tab.</div>';
});
document.addEventListener('keydown', e => {
  if (e.key === '/' && document.activeElement.tagName !== 'INPUT') { e.preventDefault(); $('q').focus(); }
});
// Closing the tab stops the app; a reload cancels this on the server side.
window.addEventListener('pagehide', () => { if (!stopped) navigator.sendBeacon('/api/bye?t=' + TOKEN); });

query = $('q').value = new URLSearchParams(location.search).get('q') || '';
api('/api/fonts').then(setData).catch(err => {
  $('list').innerHTML = '<div class="empty"><h2>Could not load fonts</h2>' + esc(err.message) + '</div>';
});
</script>
</body>
</html>
'''


class App:
    def __init__(self):
        self.token = secrets.token_urlsafe(16)
        self.lock = threading.Lock()
        self.fonts = None
        self.httpd = None
        self.bye = None

    def payload(self, rescan=False):
        with self.lock:
            if rescan or self.fonts is None:
                self.fonts = search(scan("all"), "")
            fonts = self.fonts
        return {
            "out": str(default_out_dir()),
            "fonts": [{"id": i, "family": f.family, "style": f.style, "full": f.full, "source": f.source,
                       "ext": f.ext, "hay": _haystack(f), "preview": f.ext != ".ttc"}
                      for i, f in enumerate(fonts)],
        }

    def font(self, index):
        with self.lock:
            fonts = self.fonts or []
            return fonts[index] if 0 <= index < len(fonts) else None

    def stop(self):
        threading.Thread(target=self.httpd.shutdown, daemon=True).start()

    def schedule_bye(self):
        self.cancel_bye()
        self.bye = threading.Timer(4.0, self.stop)
        self.bye.daemon = True
        self.bye.start()

    def cancel_bye(self):
        if self.bye:
            self.bye.cancel()
            self.bye = None


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def _send(self, status, body, content_type="application/json", cache=False):
            if isinstance(body, (dict, list)):
                body = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _authorised(self, url):
            # Only this machine's browser, holding the token from the launch
            # URL, may talk to the app.
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            token = parse_qs(url.query).get("t", [""])[0]
            return host in ("127.0.0.1", "localhost") and secrets.compare_digest(token, app.token)

        def _body(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            try:
                data = json.loads(raw.decode("utf-8")) if raw else {}
            except ValueError:
                data = {}
            return data if isinstance(data, dict) else {}

        def do_GET(self):
            url = urlsplit(self.path)
            if not self._authorised(url):
                return self._send(403, {"error": "Open Font Grab from its launcher."})
            app.cancel_bye()
            if url.path == "/":
                return self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            if url.path == "/api/fonts":
                return self._send(200, app.payload())
            if url.path.startswith("/font/"):
                tail = url.path[len("/font/"):]
                font = app.font(int(tail)) if tail.isdigit() else None
                if font:
                    try:
                        data = font.path.read_bytes()
                    except OSError:
                        data = None
                    if data:
                        kind = "font/otf" if font.ext == ".otf" else "font/ttf"
                        return self._send(200, data, kind, cache=True)
            self._send(404, {"error": "Not found"})

        def do_POST(self):
            url = urlsplit(self.path)
            if not self._authorised(url):
                return self._send(403, {"error": "Open Font Grab from its launcher."})
            data = self._body()
            if url.path == "/api/bye":
                app.schedule_bye()
                return self._send(200, {})
            app.cancel_bye()
            if url.path == "/api/rescan":
                return self._send(200, app.payload(rescan=True))
            if url.path == "/api/copy":
                ids = data.get("ids")
                ids = ids if isinstance(ids, list) else []
                chosen = [f for f in (app.font(i) for i in ids if isinstance(i, int)) if f]
                if not chosen:
                    return self._send(400, {"error": "No fonts selected."})
                out = str(data.get("out") or "").strip()
                out_dir = Path(out).expanduser() if out else default_out_dir()
                try:
                    files = copy_fonts(chosen, out_dir)
                except OSError as err:
                    return self._send(400, {"error": "Could not save to %s (%s)" % (out_dir, err.strerror or err)})
                folder = files[0].parent if len({p.parent for p in files}) == 1 else out_dir
                return self._send(200, {"files": [str(p) for p in files], "folder": str(folder)})
            if url.path == "/api/open":
                path = Path(str(data.get("path") or ""))
                if path.is_dir():
                    open_folder(path)
                return self._send(200, {})
            if url.path == "/api/quit":
                self._send(200, {})
                return app.stop()
            self._send(404, {"error": "Not found"})

    return Handler


def gui(open_browser=True):
    app = App()
    app.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    app.httpd.daemon_threads = True
    url = "http://127.0.0.1:%d/?t=%s" % (app.httpd.server_address[1], app.token)
    print("Font Grab is running. It should open in your web browser now.")
    print("If it does not, copy this address into your browser:\n\n  %s\n" % url)
    print("Keep this window open while you use Font Grab.")
    print("To quit: close the Font Grab tab, or close this window.")
    sys.stdout.flush()
    if open_browser:
        webbrowser.open(url)
    try:
        app.httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.httpd.server_close()
    return 0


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
    p = sub.add_parser("gui", help="open the app in your web browser (default)")
    p.add_argument("--no-browser", action="store_true", help="start the app without opening a browser")
    sub.add_parser("cli", help="text-only interactive mode")
    args = parser.parse_args(argv)
    if args.command == "cli":
        return interactive()
    if args.command in (None, "gui"):
        return gui(open_browser=not getattr(args, "no_browser", False))
    args.query = " ".join(args.query)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
