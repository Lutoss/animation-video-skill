"""film.py: der eine Befehl des Baukastens animation-video (nur Standardbibliothek, Python 3.12 und 3.14).

  python -X utf8 film.py neu <zielordner> [--serie] [--ohne-npm] [--ueberschreiben]   Projekt aus vorlage\\ (Serie: vorlage\\serie\\)
                                                        anlegen, Werkzeug kopieren, npm install
  python -X utf8 werkzeug\\film.py vorschau             kostenlos: Drehbuch, geschätzte Zeitleiste (ton.py vorschau), Seitenprüfung, Bögen
  python -X utf8 werkzeug\\film.py pruefen [--nur-seite] Seitenprüfung und Bögen mit der besten Zeitleiste; am vorhandenen MP4 die Endprüfung
  python -X utf8 werkzeug\\film.py bild [--teile N]      Prüfung, paralleles Rendern, MP4 (+ ton.wav), Web-Fassung, Poster, Endprüfung, bau.json
  python -X utf8 werkzeug\\film.py ton                   ton.py takes (bezahlt, Budget im Drehbuch) und ton.py zusammenbau
  python -X utf8 werkzeug\\film.py alles                 ton, dann bild
  python -X utf8 werkzeug\\film.py streifen <t> [dauer]  jedes Bild um t (Standard 0,5 s) als Streifen
  python -X utf8 werkzeug\\film.py ausschnitt <t> <x> <y> [breite hoehe]   Ausschnitt in voller Auflösung

Projektordner: --projekt <ordner>; sonst der Ordner über werkzeug\\ (wenn dort drehbuch.json liegt), sonst das aktuelle Verzeichnis.
Ausgaben: out\\film.mp4, film_web.mp4, poster.jpg, bau.json; out\\pruefung\\ (Bögen, Streifen, bericht.md); out\\_bau\\ (Zwischenstände).
Exit: 0 gut, 1 Prüfung rot oder Abbruch mit Grund.
"""
import argparse
import json
import math
import operator
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
RENDER = HERE / "render"
TON = HERE / "ton" / "ton.py"
VORLAGE = HERE / "vorlage"
UEBERGAENGE = {"schnitt", "blende", "schub", "wisch", "iris", "zoom"}
RICHTUNGEN = {"links", "rechts", "oben", "unten"}
PRUEF_NAMEN = {"rand", "ueberlappung", "schrift", "ersatzschrift", "lesezeit", "leer_erstes_bild", "leer", "stand", "woerter", "rest", "schriftdatei", "messbar", "nur_canvas"}
PRUEF_SCHWELLEN = {"rand", "min_schrift", "lesezeit_basis", "lesezeit_je_wort", "sichtbar_ab", "leer_max", "stand_max", "max_woerter", "raster", "ueberlappung", "aus"}
# erlaubte Bereiche der Schwellen (raster: unten ein Bild, wird mit fps gesetzt)
PRUEF_BEREICH = {"rand": (0, 0.3, "Anteil der kurzen Bildseite"), "min_schrift": (0.005, 0.2, "Anteil der kurzen Bildseite"),
                 "lesezeit_basis": (0, 10, "Sekunden"), "lesezeit_je_wort": (0, 3, "Sekunden je Wort"),
                 "sichtbar_ab": (0.05, 1, "Deckkraft"), "leer_max": (0.1, 60, "Sekunden"), "stand_max": (0.5, 600, "Sekunden"),
                 "max_woerter": (1, 1000, "Wörter"), "raster": (0, 1, "Sekunden"), "ueberlappung": (0.01, 1, "Anteil der Zeilenhöhe")}
BILDENDUNGEN ={".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif"}
MARKE = re.compile(r"\{([^{}]*)\}")


class Abbruch(Exception):
    pass


def say(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- Projekt und Drehbuch
def projekt_von(a):
    if getattr(a, "projekt", None):
        return Path(a.projekt).resolve()
    if (HERE.parent / "drehbuch.json").exists():
        return HERE.parent
    return Path.cwd().resolve()


def lade_drehbuch(p):
    f = p / "drehbuch.json"
    if not f.exists():
        raise Abbruch(f"{f} fehlt (Projektordner richtig? --projekt <ordner>)")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise Abbruch(f"drehbuch.json ist kein gültiges JSON: {e}")
    d.setdefault("titel", "Film")
    d.setdefault("sprache", "de")
    d.setdefault("breite", 1920)
    d.setdefault("hoehe", 1080)
    d.setdefault("fps", 30)
    d.setdefault("ki_hinweis", "")
    d.setdefault("segmente", [])
    return d


def spricht(s):
    return bool((s.get("text") or "").strip())


def pruefe_drehbuch(p, d):
    f = []
    for k in ("breite", "hoehe"):
        v = d[k]
        if not isinstance(v, int) or v < 64 or v % 2:
            f.append(f"{k} = {v!r}: ganze gerade Zahl ab 64 nötig (yuv420p)")
    if isinstance(d["fps"], bool) or not isinstance(d["fps"], int) or not 1 <= d["fps"] <= 120:
        f.append(f"fps = {d['fps']!r}: ganze Zahl zwischen 1 und 120 (29,97 und andere gebrochene Raten werden nicht unterstützt)")
    segs = d["segmente"]
    if not segs:
        f.append("segmente ist leer")
    elif not segs[0].get("szene"):
        f.append("das erste Segment braucht eine Szene")
    ids, marken = set(), set()
    for i, s in enumerate(segs):
        sid = s.get("id")
        if not sid or not re.fullmatch(r"[A-Za-z0-9_]+", str(sid)):
            f.append(f"Segment {i + 1}: id {sid!r} fehlt oder enthält andere Zeichen als Buchstaben, Ziffern, _")
            continue
        if sid in ids:
            f.append(f"{sid}: id doppelt")
        ids.add(sid)
        if not spricht(s):
            if not isinstance(s.get("dauer"), (int, float)) or s.get("dauer") <= 0:
                f.append(f"{sid}: stummes Segment ohne positive 'dauer'")
        for m in MARKE.findall(s.get("text") or ""):
            if not re.fullmatch(r"[A-Za-z0-9_]+", m):
                f.append(f"{sid}: Marke {{{m}}} darf nur Buchstaben, Ziffern, _ enthalten")
            elif m in marken:
                f.append(f"{sid}: Marke {{{m}}} doppelt")
            marken.add(m)
        sz = s.get("szene")
        if sz is not None:
            if not isinstance(sz, dict) or not isinstance(sz.get("art"), str):
                f.append(f"{sid}: szene braucht ein Feld 'art'")
                continue
            ue = sz.get("uebergang")
            if ue is not None:
                art, richtung = (ue.split("-") + [None])[:2] if isinstance(ue, str) else (ue.get("art"), ue.get("richtung"))
                if art not in UEBERGAENGE:
                    f.append(f"{sid}: Übergang {art!r} gibt es nicht ({', '.join(sorted(UEBERGAENGE))})")
                if richtung is not None and richtung not in RICHTUNGEN:
                    f.append(f"{sid}: Richtung {richtung!r} gibt es nicht ({', '.join(sorted(RICHTUNGEN))})")
    pr = d.get("pruefung") or {}
    fps_ok = isinstance(d["fps"], int) and not isinstance(d["fps"], bool) and d["fps"] > 0
    for k in pr:
        if k not in PRUEF_SCHWELLEN:
            f.append(f"pruefung.{k} gibt es nicht ({', '.join(sorted(PRUEF_SCHWELLEN))})")
        elif k != "aus":
            v, (lo, hi, was) = pr[k], PRUEF_BEREICH[k]
            if k == "raster" and fps_ok:
                lo = 1 / d["fps"]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo - 1e-9 <= v <= hi:
                f.append(f"pruefung.{k} = {v!r}: endliche Zahl von {lo:g} bis {hi:g} ({was})")
    for k, grund in (pr.get("aus") or {}).items():
        if k not in PRUEF_NAMEN:
            f.append(f"pruefung.aus.{k} gibt es nicht ({', '.join(sorted(PRUEF_NAMEN))})")
        elif not str(grund).strip():
            f.append(f"pruefung.aus.{k}: Begründung fehlt")
    if not d.get("serie") and not (p / "szenen.js").exists():
        f.append("szenen.js fehlt (oder im Kopf \"serie\": true für die Szenenarten der Serie)")
    if not (p / "stil.css").exists():
        f.append("stil.css fehlt")
    if f:
        raise Abbruch("Drehbuch fehlerhaft:\n  " + "\n  ".join(f))
    return d


def ton_aufruf(p, schritt):
    if not TON.exists():
        raise Abbruch(f"{TON} fehlt: der Ton-Teil des Baukastens ist nicht installiert")
    r = subprocess.run([sys.executable, "-X", "utf8", str(TON), str(p), schritt])
    if r.returncode != 0:
        raise Abbruch(f"ton.py {schritt} meldet Exit {r.returncode} (Grund steht oben)")


def zeitleiste(p, d, ton_bevorzugt):
    """Fertige timeline.json (quelle ton oder lesetext) nur nach 'ton.py stand' = aktuell; sonst die Vorschau-Schätzung."""
    tl_ton = p / "timeline.json"
    if ton_bevorzugt and tl_ton.exists():
        hinweis = f"ton.py zusammenbau neu ausführen: python -X utf8 \"{TON}\" \"{p}\" zusammenbau"
        if not TON.exists():
            raise Abbruch(f"{TON} fehlt: kann nicht prüfen, ob timeline.json zum Drehbuch passt")
        r = subprocess.run([sys.executable, "-X", "utf8", str(TON), str(p), "stand"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            zeile = (r.stderr.strip().splitlines() or [f"ton.py stand Exit {r.returncode}"])[-1]
            raise Abbruch(f"timeline.json {zeile if zeile.startswith('veraltet') else 'nicht prüfbar: ' + zeile}; {hinweis}")
        tl = json.loads(tl_ton.read_text(encoding="utf-8"))
        if not isinstance(tl.get("stumm"), bool):
            raise Abbruch(f"veraltet: timeline.json ohne Feld \"stumm\"; {hinweis}")
        tl.setdefault("quelle", "ton")
        return tl
    vor = p / "out" / "_bau" / "timeline_vorschau.json"
    if TON.exists():
        ton_aufruf(p, "vorschau")
    elif vor.exists():
        say(f"WARNUNG {TON} fehlt; nehme vorhandene {vor}")
    else:
        raise Abbruch(f"{TON} fehlt und es gibt keine {vor}")
    tl = json.loads(vor.read_text(encoding="utf-8"))
    tl.setdefault("quelle", "vorschau")
    return tl


def ton_erwartet(tl):
    """Ton nur bei fertiger Zeitleiste (quelle ton oder lesetext) mit "stumm": false; die Vorschau ist immer stumm."""
    return tl.get("quelle") != "vorschau" and tl.get("stumm") is False


def schreibe_daten(p, d, tl):
    bau = p / "out" / "_bau"
    bau.mkdir(parents=True, exist_ok=True)
    bilder = {}
    bd = p / "assets" / "bilder"
    if bd.exists():
        for f in sorted(bd.rglob("*")):
            if f.suffix.lower() in BILDENDUNGEN:
                bilder[f.relative_to(bd).as_posix()] = f.resolve().as_uri()
    tl = {k: v for k, v in tl.items() if not k.startswith("_")}
    daten = {"drehbuch": d, "timeline": tl, "bilder": bilder, "hat_szenen": (p / "szenen.js").exists()}
    f = bau / "daten.js"
    f.write_text("window.FILM = " + json.dumps(daten, ensure_ascii=False) + ";\n", encoding="utf-8")
    return f


# ---------------------------------------------------------------- Node / Renderer
def node_pruefen():
    if not shutil.which("node"):
        raise Abbruch("node fehlt im PATH (Node 22 installieren)")
    if not (RENDER / "node_modules" / "playwright").exists():
        raise Abbruch(f"Playwright fehlt: cd \"{RENDER}\" && npm install")


def node(daten, p, *args, log=None):
    return subprocess.Popen(["node", str(RENDER / "render.mjs"), str(daten), str(p), *map(str, args)], cwd=str(RENDER),
                            stdout=log, stderr=subprocess.STDOUT if log else None)


def node_lauf(daten, p, *args, was="Renderer"):
    rc = node(daten, p, *args).wait()
    if rc == 5:
        raise Abbruch(f"{was}: Chromium fehlt. Einmal ausführen: cd \"{RENDER}\" && npx playwright install chromium")
    if rc != 0:
        raise Abbruch(f"{was}: render.mjs Exit {rc} ({ {2: 'Seitenfehler oder FFmpeg-Fehler', 3: 'Fehler in der Seite, Meldung mit Datei und Zeile steht oben', 4: 'Aufruf falsch'}.get(rc, 'unbekannt') })")


def seitenpruefung(p, daten, jedes_bild=False):
    """jedes_bild (bild, pruefen): Rand, Schrift, Überlappung usw. auf jedem tatsächlichen Bild; sonst Raster (vorschau)"""
    rp = p / "out" / "_bau" / "pruefung.json"
    node_lauf(daten, p, "pruefen", rp, *(["jedes-bild"] if jedes_bild else []), was="Seitenprüfung")
    r = json.loads(rp.read_text(encoding="utf-8"))
    say(f"Seitenprüfung: {r['proben']} Proben ({'jedes Bild' if jedes_bild else 'Raster ' + str(r['schwellen']['raster']) + ' s'}), "
        f"{r['fehler']} Fehler, {r['warnungen']} Warnungen, {r['abgeschaltet']} abgeschaltet")
    if r.get("stand_nicht_pruefbar"):
        say(f"  HINWEIS Stillstand nicht prüfbar in {', '.join(r['stand_nicht_pruefbar'])}: jeBild ohne Rückgabewert (Signatur zurückgeben)")
    if r.get("canvas"):
        say(f"  HINWEIS Canvas in {', '.join(r['canvas'])}: Inhalt prüft niemand (Text gehört in HTML oder SVG)")
    for m in r["meldungen"]:
        z = f"  {m['stufe'].upper():12s} {m['pruefung']:16s} t={m['t']:7.2f}  {m['szene']:8s} {m['element']}: {m['wert']} (Schwelle {m['schwelle']}). {m['text']}"
        if m.get("anzahl", 1) > 1:
            z += f" [{m['anzahl']}×]"
        if m.get("grund"):
            z += f" Abgeschaltet: {m['grund']}"
        say(z)
    return r


def fr(t, fps):
    return round(round(t * fps) / fps, 4)


AUTO_BOEGEN = ("bogen_", "streifen_wechsel", "handy_360px", "mp4_standbilder", "determinismus_t")


def alt_wegraeumen(pr):
    """Automatisch erzeugte Bögen des vorigen Laufs nach out\\pruefung\\_alt verschieben (nicht löschen; _alt hält genau
    eine Vorgängerfassung). Von Hand erzeugte Streifen (streifen_t…) und Ausschnitte bleiben liegen."""
    alt = pr / "_alt"
    for f in pr.glob("*.png"):
        if f.name.startswith(AUTO_BOEGEN):
            alt.mkdir(exist_ok=True)
            os.replace(f, alt / f.name)


def schluesselbilder(s, k, I, fps):
    """Bildindizes eines Szenenbogens: erstes Bild, je Marke der gesetzte Zustand danach (ohne Marken: Bewegung und
    gesetzt), Zwischenbilder bei Lücken über 3 s, letztes Bild. Ganzzahlige Bildindizes; Bild 0 und das letzte Bild des Films
    gehören dazu."""
    N = round(I["total"] * fps)
    n_a = 0 if k == 0 else min(N - 1, math.ceil(s["sichtbar"] * fps - 1e-6))
    n_e = N - 1 if k == len(I["szenen"]) - 1 else max(n_a, math.ceil(s["ende"] * fps - 1e-6) - 1)
    t_a, t_e = n_a / fps, n_e / fps
    wahl = {n_a: "erstes Bild"}
    wahl[n_e] = wahl[n_e] + " · letztes Bild" if n_e in wahl else "letztes Bild"
    def setze(t, name, gemeinsam=False):
        n = min(n_e, max(n_a, round(t * fps)))   # auf ein Bild der Szene begrenzt (Schlussmarke ohne Nachlauf: letztes Bild)
        if n not in wahl:
            wahl[n] = name
        elif gemeinsam:                           # mehrere Marken am selben Bild: gemeinsam beschriften
            wahl[n] += " · " + name
    marken = s.get("marken") or []
    for i, (name, tm) in enumerate(marken):
        bis = next((m[1] for m in marken[i + 1:] if m[1] > tm + 1e-6), t_e)   # nächste Marke an einem späteren Wort
        enden = [e for a, e in s.get("ein_enden", []) if tm - 0.05 <= a <= tm + 0.6]
        setze(min(max(enden) + 0.05 if enden else tm + 0.5, bis - 0.5 / fps), f"nach {{{name}}}", gemeinsam=True)
    if not marken:
        setze(s["bewegung"], "Bewegung")
        setze(s["gesetzt"], "gesetzt")
    while True:                                   # Lücken über 3 s füllen
        ns = sorted(wahl)
        luecke = next(((a, b) for a, b in zip(ns, ns[1:]) if (b - a) / fps > 3.0), None)
        if not luecke:
            return [(n, wahl[n]) for n in ns]
        wahl[(luecke[0] + luecke[1]) // 2] = "Zwischenbild"


def boegen(p, daten, rep, fps):
    I = rep["info"]
    pr = p / "out" / "pruefung"
    pr.mkdir(parents=True, exist_ok=True)
    alt_wegraeumen(pr)
    W, H = I["breite"], I["hoehe"]
    spec = []
    lab = lambda sid, t, name: f"<b>{sid}</b> · {t:.2f} s · Bild {round(t * fps)} · {name}"
    JE_BOGEN = 6                                  # 2 Spalten × 3 Reihen, Kacheln groß genug zum Lesen
    for k, s in enumerate(I["szenen"]):
        bilder = schluesselbilder(s, k, I, fps)
        teile = [bilder[i:i + JE_BOGEN] for i in range(0, len(bilder), JE_BOGEN)]
        for j, teil in enumerate(teile):
            zus = f"_{j + 1}" if len(teile) > 1 else ""
            spec.append({"datei": str(pr / f"bogen_{k + 1:02d}_{s['id']}{zus}_{teil[0][0] / fps:06.2f}-{teil[-1][0] / fps:06.2f}s.png"),
                         "titel": f"Szene {k + 1} {s['id']} ({s['art']}): Schlüsselbilder" + (f", Teil {j + 1}/{len(teile)}" if zus else ""),
                         "spalten": 2, "skala": 960 / W if W >= H else 480 / W,
                         "kacheln": [{"t": n / fps, "label": lab(s["id"], n / fps, name)} for n, name in teil]})
        if k:
            ue = s["ein"]
            a = min(ue["grenze"] - 0.2, ue["von"] - 0.07)
            b = max(ue["grenze"] + 0.2, ue["bis"] + 0.07)
            n0, n1 = max(0, round(a * fps)), min(round(I["total"] * fps) - 1, round(b * fps))
            prev = I["szenen"][k - 1]["id"]
            spec.append({"datei": str(pr / f"streifen_wechsel{k:02d}_{prev}-{s['id']}_{n0 / fps:06.2f}-{n1 / fps:06.2f}s.png"),
                         "titel": f"Wechsel {k}: {prev} → {s['id']} ({ue['art']}, {ue['bis'] - ue['von']:.2f} s, Grenze {ue['grenze']:.2f} s), jedes Bild",
                         "spalten": 6, "skala": 300 / W if W >= H else 200 / W,
                         "kacheln": [{"t": n / fps, "label": lab(s["id"] if n / fps >= ue["grenze"] else prev, n / fps, "")} for n in range(n0, n1 + 1)]})
    spec.append({"datei": str(pr / "handy_360px_schluesselbilder.png"), "titel": "Schlüsselbilder in Handybreite (360 px)",
                 "spalten": 4, "skala": 360 / W,
                 "kacheln": [{"t": fr(s["gesetzt"], fps), "label": lab(s["id"], fr(s["gesetzt"], fps), "gesetzt")} for s in I["szenen"]]})
    sf = p / "out" / "_bau" / "boegen.json"
    sf.write_text(json.dumps({"boegen": spec}, ensure_ascii=False), encoding="utf-8")
    node_lauf(daten, p, "boegen", sf, was="Bögen")
    return [Path(b["datei"]).name for b in spec]


# ---------------------------------------------------------------- FFmpeg-Hilfen
def ff(*args, ausgabe=False):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-y", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise Abbruch(f"ffmpeg Exit {r.returncode}: {r.stderr.strip()[-600:]}")
    return r.stderr if ausgabe else None


def ffprobe(mp4):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise Abbruch(f"ffprobe: {r.stderr.strip()}")
    return json.loads(r.stdout)


VW, VH, VBLOCK = 480, 270, 30      # Vergleichsauflösung und Blockgröße (16 × 9 Blöcke)
NAHT_ABWEICHUNG, NAHT_SPRUNG = 6.0, 3.0
LAUTHEIT_ZIEL, LAUTHEIT_TOLERANZ, TRUE_PEAK_MAX = -16.0, 1.0, -1.0   # wie die Mischung des Ton-Teils


def graubilder(quelle, nummern=None, w=VW, h=VH):
    """Bilder als RGB-Bytes w×h×3 (Farbraum wie beim Abspielen): aus einem MP4 (nummern) oder aus einer Liste von PNG-Dateien."""
    if nummern is not None:
        sel = "+".join(f"eq(n\\,{n})" for n in nummern)
        args = ["-i", str(quelle), "-vf", f"select='{sel}',scale={w}:{h}:flags=area,format=rgb24", "-fps_mode", "passthrough"]
    else:
        lst = Path(quelle[0]).parent / "_graue_liste.txt"
        lst.write_text("".join(f"file '{Path(x).name}'\nduration 1\n" for x in quelle), encoding="utf-8")
        args = ["-f", "concat", "-safe", "0", "-i", str(lst), "-vf", f"scale={w}:{h}:flags=area,format=rgb24", "-fps_mode", "passthrough"]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", *args, "-f", "rawvideo", "-"], capture_output=True)
    if r.returncode != 0:
        raise Abbruch("ffmpeg Graubilder: " + r.stderr.decode("utf-8", "replace")[-400:])
    n = w * h * 3
    return [r.stdout[i:i + n] for i in range(0, len(r.stdout) - n + 1, n)]


def diff(a, b, w=VW, h=VH, blk=VBLOCK):
    """größte mittlere Abweichung eines Blocks (blk × blk Pixel, RGB, 0–255): findet auch örtlich kleine Unterschiede"""
    best = 0.0
    for j in range(h // blk):
        for i in range(w // blk):
            s = 0
            for y in range(j * blk, (j + 1) * blk):
                o = (y * w + i * blk) * 3
                s += sum(map(abs, map(operator.sub, a[o:o + blk * 3], b[o:o + blk * 3])))
            best = max(best, s / (blk * blk * 3))
    return best


# ---------------------------------------------------------------- Endprüfung am MP4
def endpruefung(p, daten, mp4, rep, d, tl, grenzen, mit_ton):
    I, fps = rep["info"], d["fps"]
    erg = {"gemessen": {}, "fehler": [], "hinweise": []}
    N = round(tl["total"] * fps)
    pr = ffprobe(mp4)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    num, den = map(int, v["r_frame_rate"].split("/"))
    gem = {"codec": v["codec_name"], "breite": v["width"], "hoehe": v["height"], "fps": round(num / den, 3), "pix_fmt": v.get("pix_fmt"),
           "bilder": int(v.get("nb_read_frames") or 0), "dauer_s": round(float(pr["format"]["duration"]), 3), "ton": bool(a),
           "groesse_mb": round(int(pr["format"]["size"]) / 1e6, 2)}
    erg["gemessen"]["ffprobe"] = gem
    soll = {"codec": "h264", "breite": d["breite"], "hoehe": d["hoehe"], "pix_fmt": "yuv420p", "bilder": N}
    for k, w in soll.items():
        if gem[k] != w:
            erg["fehler"].append(f"MP4 {k} = {gem[k]}, erwartet {w}")
    if abs(gem["fps"] - fps) > 0.01:
        erg["fehler"].append(f"MP4 fps = {gem['fps']}, erwartet {fps}")
    if abs(gem["dauer_s"] - tl["total"]) > 1 / fps + 0.06:
        erg["fehler"].append(f"MP4 dauert {gem['dauer_s']} s, Zeitleiste {tl['total']:.3f} s")
    if gem["ton"] != mit_ton:
        erg["fehler"].append(f"Tonspur {'vorhanden' if gem['ton'] else 'fehlt'}, erwartet {'Ton' if mit_ton else 'stumm'}")
    # Lautheit im fertigen MP4: −16 LUFS ± 1,0 LU, True Peak höchstens −1,0 dBTP; fehlende Messwerte sind ein Fehler
    if gem["ton"]:
        s = ff("-nostats", "-i", mp4, "-filter_complex", "ebur128=peak=true", "-f", "null", "-", ausgabe=True)
        i = re.findall(r"I:\s+(-?[\d.]+) LUFS", s)
        tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s)
        L = {"integriert_lufs": float(i[-1]) if i else None, "true_peak_dbfs": float(tp[-1]) if tp and tp[-1] != "-inf" else None}
        erg["gemessen"]["lautheit"] = L
        if L["integriert_lufs"] is None or L["true_peak_dbfs"] is None:
            erg["fehler"].append(f"Lautheit im MP4 nicht messbar (ebur128: {L})")
        else:
            if abs(L["integriert_lufs"] - LAUTHEIT_ZIEL) > LAUTHEIT_TOLERANZ:
                erg["fehler"].append(f"Lautheit im MP4 {L['integriert_lufs']} LUFS, Ziel {LAUTHEIT_ZIEL} ± {LAUTHEIT_TOLERANZ} LU")
            if L["true_peak_dbfs"] > TRUE_PEAK_MAX:
                erg["fehler"].append(f"True Peak im MP4 {L['true_peak_dbfs']} dBTP, höchstens {TRUE_PEAK_MAX} dBTP")
    # Schwarz und Standbild (nur Bericht)
    s = ff("-i", mp4, "-an", "-vf", "blackdetect=d=0.1:pix_th=0.10,freezedetect=n=-60dB:d=2", "-f", "null", "-", ausgabe=True)
    schwarz = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", s)
    frz_s = re.findall(r"freeze_start: ([\d.]+)", s)
    frz_e = re.findall(r"freeze_end: ([\d.]+)", s)
    erg["gemessen"]["schwarz"] = [[float(x), float(y)] for x, y in schwarz]
    erg["gemessen"]["standbild_ab_2s"] = [[float(x), float(frz_e[i]) if i < len(frz_e) else gem["dauer_s"]] for i, x in enumerate(frz_s)]
    # Nähte zwischen den Abschnitten: MP4-Bilder gegen frisch gerenderte Referenzbilder
    nahte = []
    ref_dir = p / "out" / "_bau" / "naht"
    ref_dir.mkdir(parents=True, exist_ok=True)
    if grenzen is None:
        erg["hinweise"].append("Nähte nicht geprüft: Abschnittsgrenzen unbekannt (out\\bau.json fehlt)")
    for g in (grenzen or [])[1:-1]:
        nums = [n for n in (g - 2, g - 1, g, g + 1) if 0 <= n < N]
        spec = {"bilder": [{"t": n / fps, "datei": str(ref_dir / f"ref_{n:06d}.png")} for n in nums]}
        sf = ref_dir / "spec.json"
        sf.write_text(json.dumps(spec), encoding="utf-8")
        node_lauf(daten, p, "bilder", sf, was="Naht-Referenz")
        m = graubilder(mp4, nums)
        r = graubilder([b["datei"] for b in spec["bilder"]])
        if len(m) != len(nums) or len(r) != len(nums):
            erg["fehler"].append(f"Naht bei Bild {g}: konnte nicht alle Bilder lesen")
            continue
        abw = [round(diff(x, y), 2) for x, y in zip(m, r)]
        sprung_mp4 = [round(diff(m[i], m[i + 1]), 2) for i in range(len(m) - 1)]
        sprung_ref = [round(diff(r[i], r[i + 1]), 2) for i in range(len(r) - 1)]
        # Schwellen (Blockabweichung 0–255): Kodierfehler lag im Testlauf bei 3,3–3,8; geänderte Schriftgröße 9,3; verschobenes Bild deutlich darüber
        weicht = max(abw) > NAHT_ABWEICHUNG
        springt = any(abs(x - y) > max(NAHT_SPRUNG, 0.25 * y) for x, y in zip(sprung_mp4, sprung_ref))
        nahte.append({"bild": g, "t": round(g / fps, 3), "mp4_gegen_referenz": abw, "sprung_mp4": sprung_mp4, "sprung_referenz": sprung_ref, "ok": not (weicht or springt)})
        if weicht:
            erg["fehler"].append(f"Naht bei Bild {g} ({g / fps:.2f} s): MP4 weicht von der frisch gerenderten Referenz ab (Block-Abweichung {abw}, Schwelle {NAHT_ABWEICHUNG}): Abschnitt verschoben oder MP4 älter als der Quellstand")
        elif springt:
            erg["fehler"].append(f"Naht bei Bild {g} ({g / fps:.2f} s): Sprung, den die Nachbarbilder nicht erklären (MP4 {sprung_mp4}, Referenz {sprung_ref})")
    erg["gemessen"]["naehte"] = nahte if grenzen is not None else None
    # Standbilder aus dem MP4 selbst als Bogen
    zeiten = [fr(s["gesetzt"], fps) for s in I["szenen"]]
    nums = sorted({min(N - 1, round(t * fps)) for t in zeiten})
    md = p / "out" / "_bau" / "mp4bilder"
    md.mkdir(parents=True, exist_ok=True)
    sel = "+".join(f"eq(n\\,{n})" for n in nums)
    ff("-v", "error", "-i", mp4, "-vf", f"select='{sel}'", "-fps_mode", "passthrough", str(md / "mp4_%03d.png"))
    W = d["breite"]
    kach = [{"png": str(md / f"mp4_{i + 1:03d}.png"), "label": f"aus dem MP4 · {n / fps:.2f} s · Bild {n}", "anzeige_breite": 480 if W >= d["hoehe"] else 270}
            for i, n in enumerate(nums)]
    sf = p / "out" / "_bau" / "mp4bogen.json"
    sf.write_text(json.dumps({"boegen": [{"datei": str(p / "out" / "pruefung" / "mp4_standbilder.png"), "titel": f"Standbilder aus {mp4.name}", "spalten": 4, "kacheln": kach}]}, ensure_ascii=False), encoding="utf-8")
    node_lauf(daten, p, "boegen", sf, was="MP4-Bogen")
    erg["gemessen"]["mp4_bogen"] = "out/pruefung/mp4_standbilder.png"
    return erg


def determinismus(p, daten, rep, fps):
    """Bilder über die ganze Laufzeit: je Szene mindestens eins (gesetzt), dazu Bewegung, Übergangsmitte und ein
    gleichmäßiges Raster; höchstens max(16, Szenenzahl + 8). Bei Abweichung Differenzbild und Bereich nach out\\pruefung."""
    I = rep["info"]
    N = round(I["total"] * fps)
    pflicht = {fr(s["gesetzt"], fps) for s in I["szenen"]}
    rest = set()
    for s in I["szenen"]:
        rest.add(fr(s["bewegung"], fps))
        if s["ein"] and s["ein"]["bis"] > s["ein"]["von"]:
            rest.add(fr((s["ein"]["von"] + s["ein"]["bis"]) / 2, fps))
    rest.update(fr(i * (N - 1) / 7 / fps, fps) for i in range(8))
    rest = sorted(rest - pflicht)
    platz = max(16, len(pflicht) + 8) - len(pflicht)
    if len(rest) > platz:                         # gleichmäßig ausdünnen, Anfang und Ende bleiben
        rest = [rest[round(i * (len(rest) - 1) / max(1, platz - 1))] for i in range(platz)]
    ts = sorted(pflicht | set(rest))
    out = p / "out" / "_bau" / "determinismus.json"
    node_lauf(daten, p, "hash", out, ",".join(f"{t:.4f}" for t in ts), p / "out" / "pruefung", was="Determinismus")
    return json.loads(out.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- Rendern
def rendern(p, daten, d, tl, teile):
    fps = d["fps"]
    N = round(tl["total"] * fps)
    if teile <= 0:
        teile = max(1, min(4, (os.cpu_count() or 2) // 2, math.ceil(N / 90)))
    teile = min(teile, N)
    grenzen = [round(N * i / teile) for i in range(teile + 1)]
    bau = p / "out" / "_bau"
    procs, files, logs = [], [], []
    t0 = time.time()
    for i in range(teile):
        f = bau / f"teil{i}.mp4"
        lp = bau / f"teil{i}.log"
        log = open(lp, "w", encoding="utf-8")
        procs.append((node(daten, p, "video", f, grenzen[i], grenzen[i + 1], log=log), log))
        files.append(f)
        logs.append(lp)
    bad = 0
    for pr, log in procs:
        if pr.wait() != 0:
            bad += 1
        log.close()
    dt = time.time() - t0
    if bad:
        raise Abbruch(f"{bad} Renderabschnitt(e) fehlgeschlagen, Logs: {bau}\\teil*.log")
    wieder = 0
    for lp in logs:
        m = re.search(r"(\d+) wiederverwendet", lp.read_text(encoding="utf-8"))
        wieder += int(m.group(1)) if m else 0
    liste = bau / "teile.txt"
    liste.write_text("".join(f"file '{f.name}'\n" for f in files), encoding="utf-8")
    return liste, dt, grenzen, wieder, N


# ---------------------------------------------------------------- Bericht
def bericht(p, d, tl, rep, info, erg, det, boegen_liste):
    z = [f"# Prüfbericht: {d['titel']}", "", f"Stand {time.strftime('%d.%m.%Y %H:%M')}; Zeitleiste {tl['quelle']} ({tl['total']:.2f} s); "
         f"{d['breite']}×{d['hoehe']} bei {d['fps']} fps.", "", "## Gemessen (durch Code)", ""]
    art = "jedes Bild" if rep.get("jedes_bild") else (f"Raster {rep['schwellen']['raster']} s plus 3 Proben nach jedem Szenenwechsel; "
                                                     "Fehler von einem Bild Dauer zeigt nur der Streifen oder 'bild'/'pruefen' (jedes Bild)")
    z.append(f"- Seitenprüfung: {rep['proben']} Proben ({art}), "
             f"{rep['fehler']} Fehler, {rep['warnungen']} Warnungen, {rep['abgeschaltet']} abgeschaltet.")
    for m in rep["meldungen"]:
        z.append(f"  - {m['stufe']}: {m['pruefung']} bei {m['t']} s, {m['szene']}, {m['element']}: {m['wert']} (Schwelle {m['schwelle']})"
                 + (f"; Begründung: {m['grund']}" if m.get("grund") else ""))
    if erg:
        g = erg["gemessen"]["ffprobe"]
        z.append(f"- MP4 (ffprobe): {g['codec']}, {g['breite']}×{g['hoehe']}, {g['fps']} fps, {g['pix_fmt']}, {g['bilder']} Bilder, {g['dauer_s']} s, "
                 f"{'mit Ton' if g['ton'] else 'stumm'}, {g['groesse_mb']} MB.")
        if "lautheit" in erg["gemessen"]:
            l = erg["gemessen"]["lautheit"]
            z.append(f"- Lautheit (ebur128): {l['integriert_lufs']} LUFS integriert, True Peak {l['true_peak_dbfs']} dBFS. Gemessen, nicht gehört.")
        else:
            z.append("- Lautheit: keine Tonspur, nicht gemessen.")
        n = erg["gemessen"]["naehte"]
        if n is None:
            z.append("- Nähte nicht geprüft: Abschnittsgrenzen unbekannt (out/bau.json fehlt).")
        else:
            z.append(f"- Nähte der parallel gerenderten Abschnitte: {len(n)} geprüft, {sum(1 for x in n if not x['ok'])} auffällig "
                     f"(MP4-Bilder gegen frisch gerenderte Referenz, je 4 Bilder).")
        z.append(f"- Schwarzbild (blackdetect ≥ 0,1 s): {erg['gemessen']['schwarz'] or 'keins'}; Standbild (freezedetect ≥ 2 s): {erg['gemessen']['standbild_ab_2s'] or 'keins'} (nur Bericht).")
        for f in erg["fehler"]:
            z.append(f"  - FEHLER: {f}")
    if det:
        z.append(f"- Determinismus: {len(det['zeiten'])} Bilder von {min(det['zeiten']):.2f} bis {max(det['zeiten']):.2f} s zweimal gerendert "
                 f"(zweite Seite, umgekehrte Reihenfolge), {det_kurz(det)}.")
        for x in det.get("details", []):
            z.append(f"  - {x['t']} s: {x['pixel']} Pixel abweichend, bis {x['max_abweichung']} Stufen, Bereich x {x['bereich'][0]}–{x['bereich'][2]}, "
                     f"y {x['bereich'][1]}–{x['bereich'][3]}; out/pruefung/{x['diff']}, out/pruefung/{x['bereich_bild']}")
        if det.get("rauschen"):
            z.append(f"  - Rasterrauschen unter der Sichtbarkeitsschwelle (höchstens 2 Stufen auf höchstens max(0,01 % der Fläche, 64 Pixel), zählt nicht als Abweichung) bei "
                     + ", ".join(f"{x['t']} s ({x['pixel']} Pixel, {x['max_abweichung']} Stufen)" for x in det["rauschen"]) + ".")
    z += ["", "## Zum Ansehen erzeugt (gilt erst als angesehen, wenn jemand die Bilder geöffnet hat)", ""]
    z += [f"- out/pruefung/{b}" for b in boegen_liste]
    if erg:
        z.append(f"- {erg['gemessen']['mp4_bogen']}")
    z += ["", "## Von niemandem geprüft", "",
          "- Bewegung im laufenden Film: beurteilt höchstens an Streifen und Bögen, nicht beim Abspielen.",
          "- Ton: " + ("gemessen (Lautheit), nicht gehört; Aussprache, Betonung, Mischung hört nur ein Mensch." if erg and erg["gemessen"]["ffprobe"]["ton"] else "kein Ton im Film."),
          "- Farbkontrast, Inhalt, Fakten, Wirkung und Rechtliches (KI-Hinweis, Bildrechte) prüft kein Code."]
    if rep.get("canvas"):
        z.append(f"- Canvas-Inhalt in {', '.join(rep['canvas'])}: was im Canvas gezeichnet ist (auch Text), sieht die Seitenprüfung nicht.")
    if rep.get("stand_nicht_pruefbar"):
        z.append(f"- Stillstand nicht prüfbar in {', '.join(rep['stand_nicht_pruefbar'])}: jeBild ohne Rückgabewert (Signatur).")
    z.append("")
    f = p / "out" / "pruefung" / "bericht.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(z), encoding="utf-8")
    return f


# ---------------------------------------------------------------- Befehle
def vorbereiten(p, ton_bevorzugt):
    d = pruefe_drehbuch(p, lade_drehbuch(p))
    tl = zeitleiste(p, d, ton_bevorzugt)
    say(f"Zeitleiste: {tl['total']:.2f} s, {len(tl['segmente'])} Segmente ({tl['quelle']})")
    node_pruefen()
    return d, tl, schreibe_daten(p, d, tl)


def cmd_vorschau(p, a):
    d, tl, daten = vorbereiten(p, ton_bevorzugt=False)
    rep = seitenpruefung(p, daten)
    bl = boegen(p, daten, rep, d["fps"])
    bericht(p, d, tl, rep, None, None, None, bl)
    say("Bögen: " + ", ".join(bl))
    return 1 if rep["fehler"] else 0


def cmd_pruefen(p, a):
    d, tl, daten = vorbereiten(p, ton_bevorzugt=True)
    rep = seitenpruefung(p, daten, jedes_bild=True)
    if a.nur_seite:
        return 1 if rep["fehler"] else 0
    bl = boegen(p, daten, rep, d["fps"])
    erg = det = None
    bau_f = p / "out" / "bau.json"
    mp4 = p / "out" / "film.mp4"
    if mp4.exists():
        # ein vorhandenes MP4 wird immer gegen die Zeitleiste gemessen; ohne bau.json fehlen nur die Abschnittsgrenzen
        bau = json.loads(bau_f.read_text(encoding="utf-8")) if bau_f.exists() else {}
        erg = endpruefung(p, daten, mp4, rep, d, tl, bau.get("grenzen"), ton_erwartet(tl) or bau.get("ton") == "ton.wav")
        (p / "out" / "_bau" / "endpruefung.json").write_text(json.dumps(erg, ensure_ascii=False, indent=1), encoding="utf-8")
        for f in erg["fehler"]:
            say("  FEHLER " + f)
        for f in erg["hinweise"]:
            say("  HINWEIS " + f)
    det = determinismus(p, daten, rep, d["fps"])
    melde_determinismus(det)
    f = bericht(p, d, tl, rep, None, erg, det, bl)
    say(f"Bericht: {f}")
    return 1 if rep["fehler"] or (erg and erg["fehler"]) or not det["gleich"] else 0


def det_kurz(det):
    """exakte Gleichheit getrennt von toleriertem Rasterrauschen"""
    if not det["gleich"]:
        return "ABWEICHUNG bei " + ", ".join(map(str, det["abweichend"]))
    if det.get("hashes_gleich", not det.get("rauschen")):
        return "alle Hashes gleich"
    return f"gleich bis auf Rasterrauschen in {len(det['rauschen'])} Bildern (dort Hashes verschieden)"


def melde_determinismus(det):
    say(f"Determinismus: {len(det['zeiten'])} Bilder, {det_kurz(det)}")
    for x in det.get("details", []):
        say(f"  FEHLER Determinismus bei {x['t']} s: {x['pixel']} Pixel, bis {x['max_abweichung']} Stufen, Bereich {x['bereich']}; out\\pruefung\\{x['diff']}")


def cmd_bild(p, a):
    d, tl, daten = vorbereiten(p, ton_bevorzugt=True)
    fps = d["fps"]
    rep = seitenpruefung(p, daten, jedes_bild=True)
    if rep["fehler"] and not a.trotzdem:
        raise Abbruch(f"Seitenprüfung: {rep['fehler']} Fehler (oben); beheben oder begründet abschalten (pruefung.aus), --trotzdem nur zum Ansehen")
    if rep["fehler"]:
        say(f"WARNUNG --trotzdem: rendere zum Ansehen, Exit bleibt 1 wegen {rep['fehler']} Prüfungsfehlern")
    bl = boegen(p, daten, rep, fps)
    out = p / "out"
    wav = out / "_bau" / "ton.wav"
    mit_ton = ton_erwartet(tl)
    if mit_ton and not wav.exists():
        raise Abbruch(f"timeline.json erwartet Ton (\"stumm\": false), aber {wav} fehlt; ton.py zusammenbau neu ausführen")
    if wav.exists() and not mit_ton:
        say("WARNUNG out\\_bau\\ton.wav liegt da, aber die Zeitleiste ist nur geschätzt oder stumm; baue stumm")
    liste, dt, grenzen, wieder, N = rendern(p, daten, d, tl, a.teile)
    mp4 = out / "film.mp4"
    cmd = ["-v", "error", "-f", "concat", "-safe", "0", "-i", liste]
    if mit_ton:
        cmd += ["-i", wav, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
    cmd += ["-c:v", "copy", "-movflags", "+faststart", "-t", f"{tl['total']:.3f}", mp4]
    ff(*cmd)
    web = out / "film_web.mp4"
    ff("-v", "error", "-i", mp4, "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p",
       "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", *(["-c:a", "aac", "-b:a", "128k"] if mit_ton else ["-an"]),
       "-movflags", "+faststart", web)
    pt = d.get("poster")
    pt = float(pt) if isinstance(pt, (int, float)) else (tl["marken"].get(pt) if isinstance(pt, str) else rep["info"]["szenen"][0]["gesetzt"])
    pn = min(N - 1, round(pt * fps))
    poster = out / "poster.jpg"
    ff("-v", "error", "-i", mp4, "-vf", f"select='eq(n\\,{pn})'", "-frames:v", "1", "-q:v", "2", poster)
    say(f"MP4: {mp4} ({mp4.stat().st_size / 1e6:.2f} MB), Rendern {dt:.1f} s, {wieder} von {N} Bildern wiederverwendet")
    erg = endpruefung(p, daten, mp4, rep, d, tl, grenzen, mit_ton)
    det = determinismus(p, daten, rep, fps)
    info = {"titel": d["titel"], "projekt": str(p), "breite": d["breite"], "hoehe": d["hoehe"], "fps": fps, "dauer_s": tl["total"],
            "zeitleiste": tl["quelle"], "ton": "ton.wav" if mit_ton else f"stumm ({'Zeitleiste stumm' if tl.get('stumm') else 'nur geschätzte Zeitleiste'})",
            "mp4": str(mp4), "web": str(web), "web_mb": round(web.stat().st_size / 1e6, 2), "poster": str(poster), "poster_t": round(pn / fps, 3),
            "groesse_mb": round(mp4.stat().st_size / 1e6, 2), "renderzeit_s": round(dt, 1),
            "renderzeit_je_videominute_s": round(dt / max(1e-6, tl["total"] / 60), 1), "teile": len(grenzen) - 1, "grenzen": grenzen,
            "bilder": N, "wiederverwendet": wieder,
            "pruefung": {"fehler": rep["fehler"], "warnungen": rep["warnungen"], "abgeschaltet": rep["abgeschaltet"]},
            "endpruefung": erg, "determinismus": {"gleich": det["gleich"], "abweichend": det["abweichend"], "bilder": len(det["zeiten"])}}
    (out / "bau.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "_bau" / "endpruefung.json").write_text(json.dumps(erg, ensure_ascii=False, indent=1), encoding="utf-8")
    f = bericht(p, d, tl, rep, info, erg, det, bl)
    for x in erg["fehler"]:
        say("  FEHLER " + x)
    melde_determinismus(det)
    say(f"Bericht: {f}")
    return 1 if rep["fehler"] or erg["fehler"] or not det["gleich"] else 0


def cmd_streifen(p, a):
    d, tl, daten = vorbereiten(p, ton_bevorzugt=True)
    fps, W = d["fps"], d["breite"]
    n0 = max(0, round((a.t - a.dauer / 2) * fps))
    n1 = min(round(tl["total"] * fps) - 1, round((a.t + a.dauer / 2) * fps))
    datei = p / "out" / "pruefung" / f"streifen_t{a.t:06.2f}_{a.dauer:.2f}s.png"
    spec = {"boegen": [{"datei": str(datei), "titel": f"Streifen um {a.t:.2f} s, jedes Bild ({n1 - n0 + 1} Bilder)",
                        "spalten": max(1, min(6, 1800 // a.kachel)), "skala": a.kachel / W,
                        "kacheln": [{"t": n / fps, "label": f"{n / fps:.2f} s · Bild {n}"} for n in range(n0, n1 + 1)]}]}
    sf = p / "out" / "_bau" / "streifen.json"
    sf.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    node_lauf(daten, p, "boegen", sf, was="Streifen")
    say(f"Streifen: {datei}")
    return 0


def cmd_ausschnitt(p, a):
    d, tl, daten = vorbereiten(p, ton_bevorzugt=True)
    b, h = a.breite or 640, a.hoehe or 360
    x, y = max(0, min(d["breite"] - b, a.x - b // 2)), max(0, min(d["hoehe"] - h, a.y - h // 2))
    t = fr(a.t, d["fps"])
    datei = p / "out" / "pruefung" / f"ausschnitt_t{t:06.2f}_x{a.x}_y{a.y}.png"
    spec = {"boegen": [{"datei": str(datei), "titel": f"Ausschnitt um ({a.x}, {a.y}) bei {t:.2f} s, volle Auflösung", "spalten": 1, "skala": 1,
                        "kacheln": [{"t": t, "label": f"{t:.2f} s · Bild {round(t * d['fps'])} · x {x}–{x + b}, y {y}–{y + h}", "clip": {"x": x, "y": y, "width": b, "height": h}}]}]}
    sf = p / "out" / "_bau" / "ausschnitt.json"
    sf.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    node_lauf(daten, p, "boegen", sf, was="Ausschnitt")
    say(f"Ausschnitt: {datei}")
    return 0


def cmd_ton(p, a):
    pruefe_drehbuch(p, lade_drehbuch(p))
    ton_aufruf(p, "takes")
    ton_aufruf(p, "zusammenbau")
    return 0


def cmd_neu(a):
    ziel = Path(a.ziel).resolve()
    quelle = VORLAGE / "serie" if a.serie else VORLAGE
    dateien = [f for f in sorted(quelle.iterdir()) if f.is_file()]
    if not dateien:
        raise Abbruch(f"{quelle} fehlt oder ist leer")
    # Vor dem ersten Schreiben alle Zielpfade prüfen: Projektdateien und jede Datei, die nach werkzeug\ käme.
    # --ueberschreiben aktualisiert das Werkzeug: werkzeug\ wird ersetzt, vorhandene Projektdateien bleiben unangetastet.
    ign = shutil.ignore_patterns("node_modules", "__pycache__", "*.pyc", "out", ".test-tmp")
    werkzeug = [(HERE / n, Path(n)) for n in ("film.py", "LIESMICH.md") if (HERE / n).exists()]
    werkzeug += [(f, Path(f.name)) for f in HERE.glob("*.md") if f.name != "LIESMICH.md"]
    for sub in ("render", "ton"):
        for wurzel, ordner, namen in os.walk(HERE / sub):
            weg = ign(wurzel, ordner + namen)
            ordner[:] = [o for o in ordner if o not in weg]
            werkzeug += [(Path(wurzel) / n, (Path(wurzel) / n).relative_to(HERE)) for n in namen if n not in weg]
    projektdateien = {"drehbuch.json", "szenen.js", "stil.css", "timeline.json"} | {f.name for f in dateien}
    da = sorted(n for n in projektdateien if (ziel / n).exists())
    # irgendeine Datei unter werkzeug\ (auch Lockdateien des npm-Schritts, eigene Dateien): ohne --ueberschreiben nichts schreiben
    wz_ziel = ziel / "werkzeug"
    erste = next((f for f in wz_ziel.rglob("*") if f.is_file()), None) if wz_ziel.is_dir() else None
    da_wz = [str(erste.relative_to(ziel))] if erste else []
    if (da or da_wz) and not a.ueberschreiben:
        liste = da + da_wz
        raise Abbruch(f"{ziel} enthält schon {', '.join(liste)}; nichts kopiert "
                      "(--ueberschreiben ersetzt werkzeug\\ und lässt vorhandene Projektdateien stehen)")
    ziel.mkdir(parents=True, exist_ok=True)
    for f in dateien:
        if (ziel / f.name).exists():
            say(f"bleibt: {ziel / f.name} (vorhanden, nicht überschrieben)")
            continue
        shutil.copy2(f, ziel / f.name)
    if a.serie and (ziel / "szenen.js").exists():
        say(f"WARNUNG {ziel / 'szenen.js'} liegt noch da und wird mitgeladen; für die reine Serie beiseitelegen")
    for u in ("assets/bilder", "assets/fonts", "assets/musik", "assets/sfx", "takes", "out/pruefung", "out/_bau"):
        (ziel / u).mkdir(parents=True, exist_ok=True)
    # freie Schriften samt OFL.txt (kit\schriften\LIESMICH.md); was in assets\fonts schon liegt, bleibt unangetastet
    bleiben = 0
    for fam in sorted(d for d in (HERE / "schriften").glob("*") if d.is_dir()):
        for f in sorted(x for x in fam.iterdir() if x.is_file()):
            z = ziel / "assets" / "fonts" / fam.name / f.name
            if z.exists():
                bleiben += 1
                continue
            z.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, z)
    if bleiben:
        say(f"bleibt: {bleiben} vorhandene Datei(en) in {ziel / 'assets' / 'fonts'} (nicht überschrieben)")
    wz = ziel / "werkzeug"
    for quelle_f, rel in werkzeug:
        (wz / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(quelle_f, wz / rel)
    say(f"Werkzeug aktualisiert: {wz}" if da_wz else f"Projekt angelegt: {ziel}")
    npm_cmd = f'cd "{wz / "render"}" && npm install'
    if a.ohne_npm:
        say(f"Noch nötig (einmal, lädt Playwright 1.61.0): {npm_cmd}")
        return 0
    npm = shutil.which("npm")
    if not npm:
        raise Abbruch(f"npm fehlt im PATH; danach: {npm_cmd}")
    say(f"npm install in {wz / 'render'} ...")
    r = subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=str(wz / "render"))
    if r.returncode != 0:
        raise Abbruch(f"npm install Exit {r.returncode}; von Hand: {npm_cmd}")
    say(f"Fertig. Weiter: python -X utf8 \"{wz / 'film.py'}\" vorschau")
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--projekt", help="Projektordner (Standard: Ordner über werkzeug\\ oder aktuelles Verzeichnis)")
    sp = ap.add_subparsers(dest="befehl", required=True)
    x = sp.add_parser("neu"); x.add_argument("ziel"); x.add_argument("--ohne-npm", action="store_true"); x.add_argument("--ueberschreiben", action="store_true")
    x.add_argument("--serie", action="store_true", help="Serienprojekt: Beispieldrehbuch mit den acht Szenenarten, ohne szenen.js")
    sp.add_parser("vorschau")
    x = sp.add_parser("pruefen"); x.add_argument("--nur-seite", action="store_true")
    x = sp.add_parser("bild"); x.add_argument("--teile", type=int, default=0); x.add_argument("--trotzdem", action="store_true")
    sp.add_parser("ton")
    x = sp.add_parser("alles"); x.add_argument("--teile", type=int, default=0); x.add_argument("--trotzdem", action="store_true")
    x = sp.add_parser("streifen"); x.add_argument("t", type=float); x.add_argument("dauer", type=float, nargs="?", default=0.5)
    x.add_argument("--kachel", type=int, default=300, help="Breite einer Kachel in px (Standard 300; größer = lesbarer, weniger Spalten)")
    x = sp.add_parser("ausschnitt"); x.add_argument("t", type=float); x.add_argument("x", type=int); x.add_argument("y", type=int)
    x.add_argument("breite", type=int, nargs="?"); x.add_argument("hoehe", type=int, nargs="?")
    a = ap.parse_args()
    try:
        if a.befehl == "neu":
            return cmd_neu(a)
        p = projekt_von(a)
        if a.befehl == "alles":
            cmd_ton(p, a)
            return cmd_bild(p, a)
        return {"vorschau": cmd_vorschau, "pruefen": cmd_pruefen, "bild": cmd_bild, "ton": cmd_ton,
                "streifen": cmd_streifen, "ausschnitt": cmd_ausschnitt}[a.befehl](p, a)
    except Abbruch as e:
        print(f"Abbruch: {e}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
