"""Gemeinsame Hilfen der Bild-Tests (keine Tests hier).

Testprojekte liegen unter %TEMP%\\animation-video-test-bild (oder ANIMATION_TESTORDNER) und werden bei jedem Lauf
überschrieben, nicht gelöscht. Das Basisprojekt hat ein Leerzeichen im Pfad. Braucht node, npm (einmal) und ffmpeg;
keine bezahlten Dienste.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ANIMATION_KIT: anderer Stand des Kits (z. B. ein alter Schnappschuss, um zu zeigen, dass ein Test ohne Korrektur rot ist)
KIT = Path(os.environ.get("ANIMATION_KIT") or Path(__file__).resolve().parent.parent)
TESTORDNER = Path(os.environ.get("ANIMATION_TESTORDNER") or Path(tempfile.gettempdir()) / "animation-video-test-bild")
BASIS = TESTORDNER / "Basis Projekt"
FILM = BASIS / "werkzeug" / "film.py"
_basis_bereit = False


def py(*args, timeout=900, env=None):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)


def basis():
    """Frisches Projekt aus der Vorlage (film.py neu); npm install nur beim ersten Mal."""
    global _basis_bereit
    if not _basis_bereit:
        TESTORDNER.mkdir(parents=True, exist_ok=True)
        ohne_npm = (BASIS / "werkzeug" / "render" / "node_modules" / "playwright").exists()
        r = py(KIT / "film.py", "neu", BASIS, "--ueberschreiben", *(["--ohne-npm"] if ohne_npm else []))
        assert r.returncode == 0, r.stdout + r.stderr
        for f in ("drehbuch.json", "stil.css", "szenen.js"):    # --ueberschreiben lässt Projektdateien stehen: Vorlage frisch holen
            shutil.copy2(KIT / "vorlage" / f, BASIS / f)
        _basis_bereit = True
    return BASIS


def zur_seite(f):
    """alte Ausgabe beiseitelegen (nicht löschen), damit ein Test nie ein Ergebnis eines früheren Laufs liest"""
    if f.exists():
        os.replace(f, f.with_name(f.name + ".alt"))


def schriften(v):
    """Schriften des Kits nach v\\assets\\fonts (die Vorlage bindet Instrument Sans von dort ein), wie neu es tut"""
    shutil.copytree(KIT / "schriften", v / "assets" / "fonts", dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.md"))


def variante(name, ersetze=None, anhang=None, drehbuch=None):
    """Kopie der Vorlage mit eingebautem Schaden. ersetze = {datei: [(alt, neu), ...]} (alt muss genau einmal vorkommen)."""
    basis()
    v = TESTORDNER / f"schaden {name}"
    (v / "out" / "_bau").mkdir(parents=True, exist_ok=True)
    schriften(v)
    for f in ("drehbuch.json", "stil.css", "szenen.js"):
        shutil.copy2(KIT / "vorlage" / f, v / f)
    for f, paare in (ersetze or {}).items():
        t = (v / f).read_text(encoding="utf-8")
        for alt, neu in paare:
            assert t.count(alt) == 1, f"{f}: Anker kommt {t.count(alt)}× vor: {alt}"
            t = t.replace(alt, neu)
        (v / f).write_text(t, encoding="utf-8")
    for f, text in (anhang or {}).items():
        with open(v / f, "a", encoding="utf-8") as h:
            h.write("\n" + text + "\n")
    if drehbuch:
        d = json.loads((v / "drehbuch.json").read_text(encoding="utf-8"))
        drehbuch(d)
        (v / "drehbuch.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return v


KLEIN_CSS = ':root { --grund: #ffffff; }\n#buehne { font: 20px "Segoe UI", Arial; color: #111111; }\n'


def szene(js, art="a"):
    """szenen.js mit einer Szenenart, deren Körper js ist (root, inh, api stehen bereit)"""
    return f"Motor.art('{art}', (root, inh, api) => {{ {js} }});\n"


def klein(name, js, segmente=None, css="", kopf=None):
    """kleines Projekt 640×360, 30 fps, ohne Stimme: eine Szene 'a' von 2 s, sofern segmente nichts anderes sagt"""
    basis()
    p = TESTORDNER / f"klein {name}"
    (p / "out" / "_bau").mkdir(parents=True, exist_ok=True)
    d = {"titel": name, "breite": 640, "hoehe": 360, "fps": 30, "vorlauf": 0, "pause": 0, "nachlauf": 0,
         "segmente": segmente or [{"id": "a", "text": "", "dauer": 2, "szene": {"art": "a"}}]}
    d.update(kopf or {})
    (p / "drehbuch.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    (p / "stil.css").write_text(KLEIN_CSS + css, encoding="utf-8")
    (p / "szenen.js").write_text(js, encoding="utf-8")
    zur_seite(p / "timeline.json")
    return p


def pruefen(projekt, *extra):
    """film.py pruefen am Projekt; gibt (Exit, Bericht der Seitenprüfung oder None, Ausgabe) zurück"""
    rp = projekt / "out" / "_bau" / "pruefung.json"
    zur_seite(rp)
    r = py(FILM, "--projekt", projekt, "pruefen", *extra)
    rep = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None
    return r.returncode, rep, r.stdout + r.stderr


def meldungen(rep, pruefung, stufe="fehler"):
    return [m for m in (rep or {}).get("meldungen", []) if m["pruefung"] == pruefung and m["stufe"] == stufe]
