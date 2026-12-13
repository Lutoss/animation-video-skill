"""Shared helpers of the picture tests (no tests here).

Test projects lie under %TEMP%\\animation-video-test-picture (or ANIMATION_TEST_DIR) and are overwritten on every run,
not deleted. The base project has a space in its path. Needs node, npm (once) and ffmpeg; no paid services.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ANIMATION_KIT: another state of the kit (e.g. an old snapshot, to show that a test is red without the fix)
KIT = Path(os.environ.get("ANIMATION_KIT") or Path(__file__).resolve().parent.parent)
TEST_DIR = Path(os.environ.get("ANIMATION_TEST_DIR") or Path(tempfile.gettempdir()) / "animation-video-test-picture")
BASE = TEST_DIR / "Base project"
FILM = BASE / "tools" / "film.py"
_base_ready = False


def py(*args, timeout=900, env=None):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)


def base():
    """Fresh project from the template (film.py new); npm install only the first time."""
    global _base_ready
    if not _base_ready:
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        no_npm = (BASE / "tools" / "render" / "node_modules" / "playwright").exists()
        r = py(KIT / "film.py", "new", BASE, "--overwrite", *(["--no-npm"] if no_npm else []))
        assert r.returncode == 0, r.stdout + r.stderr
        for f in ("script.json", "style.css", "scenes.js"):    # --overwrite leaves project files in place: fetch the template fresh
            shutil.copy2(KIT / "template" / f, BASE / f)
        _base_ready = True
    return BASE


def set_aside(f):
    """set old output aside (not delete), so that a test never reads a result of an earlier run"""
    if f.exists():
        os.replace(f, f.with_name(f.name + ".old"))


def copy_fonts(v):
    """fonts of the kit to v\\assets\\fonts (the template includes Instrument Sans from there), as new does"""
    shutil.copytree(KIT / "fonts", v / "assets" / "fonts", dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.md"))


def variant(name, replace=None, append=None, script=None):
    """Copy of the template with built-in damage. replace = {file: [(old, new), ...]} (old must occur exactly once)."""
    base()
    v = TEST_DIR / f"damage {name}"
    (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
    copy_fonts(v)
    for f in ("script.json", "style.css", "scenes.js"):
        shutil.copy2(KIT / "template" / f, v / f)
    for f, pairs in (replace or {}).items():
        t = (v / f).read_text(encoding="utf-8")
        for old, new in pairs:
            assert t.count(old) == 1, f"{f}: anchor occurs {t.count(old)}×: {old}"
            t = t.replace(old, new)
        (v / f).write_text(t, encoding="utf-8")
    for f, text in (append or {}).items():
        with open(v / f, "a", encoding="utf-8") as h:
            h.write("\n" + text + "\n")
    if script:
        d = json.loads((v / "script.json").read_text(encoding="utf-8"))
        script(d)
        (v / "script.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return v


SMALL_CSS = ':root { --ground: #ffffff; }\n#stage { font: 20px "Segoe UI", Arial; color: #111111; }\n'


def scene(js, kind="a"):
    """scenes.js with one scene kind whose body is js (root, content, api are available)"""
    return f"Engine.kind('{kind}', (root, content, api) => {{ {js} }});\n"


def small(name, js, segments=None, css="", header=None):
    """small project 640×360, 30 fps, without voice: one scene 'a' of 2 s, unless segments says otherwise"""
    base()
    p = TEST_DIR / f"small {name}"
    (p / "out" / "_build").mkdir(parents=True, exist_ok=True)
    d = {"title": name, "width": 640, "height": 360, "fps": 30, "lead_in": 0, "pause": 0, "lead_out": 0,
         "segments": segments or [{"id": "a", "text": "", "duration": 2, "scene": {"kind": "a"}}]}
    d.update(header or {})
    (p / "script.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    (p / "style.css").write_text(SMALL_CSS + css, encoding="utf-8")
    (p / "scenes.js").write_text(js, encoding="utf-8")
    set_aside(p / "timeline.json")
    return p


def check(project, *extra):
    """film.py check on the project; returns (exit, report of the page check or None, output)"""
    rp = project / "out" / "_build" / "checks.json"
    set_aside(rp)
    r = py(FILM, "--project", project, "check", *extra)
    rep = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None
    return r.returncode, rep, r.stdout + r.stderr


def findings(rep, check, level="error"):
    return [m for m in (rep or {}).get("findings", []) if m["check"] == check and m["level"] == level]
