"""End-to-end smoke test for fontgrab on the current OS (Windows or macOS).

Run:  python tests/smoke_test.py

Uses only real system fonts plus a simulated Adobe Fonts sync folder, so it
needs no Creative Cloud install.
"""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import fontgrab  # noqa: E402

WINDOWS = os.name == "nt"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def run(args, env=None, **kwargs):
    return subprocess.run([sys.executable, str(ROOT / "fontgrab.py")] + args, env=env or ENV,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding="utf-8", errors="replace", timeout=180, **kwargs)


def is_font(path):
    with open(path, "rb") as f:
        return f.read(4) in (b"OTTO", b"\x00\x01\x00\x00", b"true", b"ttcf")


def test_system_fonts(tmp):
    fonts = fontgrab.scan("system")
    assert len(fonts) > 20, "only %d system fonts found" % len(fonts)
    query = "arial"
    assert fontgrab.search(fonts, query), "Arial not found among system fonts"

    result = run(["list", query, "-s", "system"])
    assert result.returncode == 0 and "arial" in result.stdout.lower(), result.stdout

    out = tmp / "system out"
    result = run(["get", query, "-s", "system", "-o", str(out)])
    assert result.returncode == 0, result.stdout
    copied = [p for p in out.rglob("*") if p.is_file()]
    assert copied and all(is_font(p) for p in copied), copied

    assert run(["list", "zz-no-such-font-zz"]).returncode == 1
    return next(f for f in fonts if f.ext != ".ttc")


def test_simulated_adobe(tmp, sample):
    """Adobe stores fonts under hidden, numeric names. Recreate that layout
    and check the font is identified, renamed and copied un-hidden."""
    home = tmp / "home"
    env = dict(ENV)
    if WINDOWS:
        env["APPDATA"] = str(home / "AppData" / "Roaming")
        sync = Path(env["APPDATA"]) / "Adobe/CoreSync/plugins/livetype/r"
        fake = sync / "12345"
    else:
        env["HOME"] = str(home)
        sync = home / "Library/Application Support/Adobe/CoreSync/plugins/livetype/.r"
        fake = sync / (".12345" + sample.ext)
    sync.mkdir(parents=True)
    shutil.copyfile(str(sample.path), str(fake))
    (sync.parent / "manifest.xml").write_text("<not-a-font/>")
    if WINDOWS:
        subprocess.check_call(["attrib", "+h", str(fake)])

    result = run(["list", "-s", "adobe"], env=env)
    assert result.returncode == 0 and sample.full in result.stdout, result.stdout
    assert "1 font(s)" in result.stdout, result.stdout

    out = tmp / "adobe out"
    result = run(["get", sample.full, "-s", "adobe", "-o", str(out)], env=env)
    assert result.returncode == 0, result.stdout
    copied = [p for p in out.rglob("*") if p.is_file()]
    assert len(copied) == 1, copied
    dest = copied[0]
    assert dest.suffix == sample.ext and not dest.name.startswith("."), dest
    assert dest.stem == fontgrab._safe(sample.full).replace(" ", "_"), dest
    assert dest.read_bytes() == sample.path.read_bytes()
    if WINDOWS:
        assert not os.stat(str(dest)).st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN, "copy is hidden"


def test_gui(tmp):
    proc = subprocess.Popen([sys.executable, "-u", str(ROOT / "fontgrab.py"), "gui", "--no-browser"],
                            env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace")
    try:
        url = None
        for line in proc.stdout:
            if "http://127.0.0.1" in line:
                url = line.strip()
                break
        assert url, "app did not print its address"
        base, token = url.split("/?t=")

        def call(path, body=None):
            data = None if body is None else json.dumps(body).encode()
            with urllib.request.urlopen(urllib.request.Request(base + path + "?t=" + token, data=data), timeout=120) as r:
                return r.read()

        assert b"<title>Font Grab</title>" in call("/")
        try:
            urllib.request.urlopen(base + "/", timeout=30)
            raise AssertionError("page served without the launch code")
        except urllib.error.HTTPError as err:
            assert err.code == 403

        fonts = json.loads(call("/api/fonts"))["fonts"]
        assert len(fonts) > 20
        font = next(f for f in fonts if f["preview"])
        assert call("/font/%d" % font["id"])[:4] in (b"OTTO", b"\x00\x01\x00\x00", b"true")

        out = tmp / "gui out"
        result = json.loads(call("/api/copy", {"ids": [font["id"]], "out": str(out)}))
        assert len(result["files"]) == 1 and is_font(result["files"][0]), result

        call("/api/quit", {})
        proc.wait(timeout=20)
    finally:
        if proc.poll() is None:
            proc.kill()
            raise AssertionError("app did not stop after Quit")


def test_launcher():
    """The double-click launcher must find Python and hand over to fontgrab."""
    if WINDOWS:
        cmd = ["cmd", "/c", str(ROOT / "Font Grab (Windows).bat"), "list", "arial"]
    else:
        cmd = ["bash", str(ROOT / "Font Grab (Mac).command"), "list", "arial"]
    result = subprocess.run(cmd, env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", timeout=180)
    assert "font(s)" in result.stdout and "arial" in result.stdout.lower(), result.stdout
    if WINDOWS:
        assert "Python found" in result.stdout, result.stdout


def main():
    tmp = Path(tempfile.mkdtemp(prefix="fontgrab-test-"))
    try:
        sample = test_system_fonts(tmp)
        print("ok  system fonts (list, get, not-found)")
        test_simulated_adobe(tmp, sample)
        print("ok  simulated Adobe Fonts folder (identify, rename, copy)")
        test_gui(tmp)
        print("ok  app (page, launch code, preview, copy, quit)")
        test_launcher()
        print("ok  double-click launcher")
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("\nAll checks passed on %s, Python %s" % (sys.platform, sys.version.split()[0]))


if __name__ == "__main__":
    main()
