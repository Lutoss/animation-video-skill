"""Tonspur eines Films: Vorschau-Zeitleiste, Takes (bezahlt), Zusammenbau mit Mischung, Zeitleiste und Untertiteln.

  python -X utf8 ton.py <projekt> vorschau      kostenlos, nur Standardbibliothek: out\\_bau\\timeline_vorschau.json
  python -X utf8 ton.py <projekt> takes         bezahlt (budget_usd): takes\\<id>.flac + .json, kosten.jsonl
  python -X utf8 ton.py <projekt> zusammenbau   kostenlos, lokal: timeline.json, out\\film.vtt, out\\_bau\\stimme.wav,
                                                out\\_bau\\ton.wav (-16 LUFS, 48 kHz, Stereo), out\\_bau\\ton.json;
                                                ganz ohne Ton: keine ton.wav, timeline.json mit "stumm": true;
                                                "ohne_stimme": true: Lesetext, keine Takes, quelle "lesetext"
  python -X utf8 ton.py <projekt> stand         kostenlos, nur Standardbibliothek: "aktuell" (Exit 0),
                                                "keine timeline.json" (Exit 0) oder "veraltet: <Grund>" (stderr, Exit 1)

Exit 0 = in Ordnung; sonst eine Zeile Grund auf stderr. Warnungen gehen auf stderr und ins jeweilige JSON.
Dateiformate und Felder: LIESMICH-TON.md. Oben nur Standardbibliothek, alles andere wird erst bei Bedarf geladen.
"""
import difflib, hashlib, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SR_TAKE = 24000
SR_MIX = 48000
WPM_VORSCHAU = 140
MARKE = re.compile(r"\{([A-Za-z0-9_]+)\}")
SPRACHNAME = {"de": "German", "en": "English", "fr": "French", "es": "Spanish", "it": "Italian", "nl": "Dutch"}
TON_STANDARD = {
    "tts_modell": "google/gemini-3.8-flash-tts",
    "stt_modell": "openai/whisper-large-v3",
    "zieltempo_wpm": 145,          # geht ins Regieprofil ({tempo}) und ist Maßstab der Tempoprüfung
    "tempo_toleranz": 0.12,        # Warnung, wenn ein Take mehr als 12 % vom Zieltempo abweicht
    "min_woerter": 12,             # Warnung darunter: kurze Texte verleiten das Modell, über das Skript hinaus zu sprechen
    "versuche": 3,                 # Takes je Segment, bevor abgebrochen wird
    "ausrichtung_modell": None,    # None = Standard der Sprache (align.STANDARD_MODELLE)
    "ausrichtung_schreibweise": {},  # {wort: Schreibweise für die Ausrichtung}
}
STANDARD_STIMME = "Vindemiatrix"


class Abbruch(SystemExit):
    pass


def lies_text(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def lies_json(p):
    return json.loads(lies_text(p))


def warn(text, liste=None):
    print(f"WARNUNG: {text}", file=sys.stderr, flush=True)
    if liste is not None:
        liste.append(text)


# ------------------------------------------------------------------ Drehbuch und Text
def lade(projekt):
    p = os.path.join(projekt, "drehbuch.json")
    if not os.path.isfile(p):
        raise Abbruch(f"drehbuch.json fehlt in {projekt}")
    try:
        d = lies_json(p)
    except ValueError as e:
        raise Abbruch(f"drehbuch.json ist kein gültiges JSON: {e}") from None
    segs = d.get("segmente") or []
    if not segs:
        raise Abbruch("drehbuch.json hat keine segmente")
    ids = [s.get("id") for s in segs]
    if None in ids or len(set(ids)) != len(ids):
        raise Abbruch("Segment-IDs fehlen oder sind nicht eindeutig")
    for s in segs:
        if not spricht(s) and "dauer" not in s:
            raise Abbruch(f"Stummes Segment {s['id']} braucht 'dauer'")
    fps = d.get("fps", 30)
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise Abbruch(f"fps muss eine ganze Zahl > 0 sein (steht: {fps!r}); 29,97 o. ä. wird nicht unterstützt")
    if not isinstance(d.get("ohne_stimme", False), bool):
        raise Abbruch(f"ohne_stimme muss true oder false sein (steht: {d['ohne_stimme']!r})")
    return d


# Fingerabdruck für 'stand': zeit- und tonrelevante Drehbuchdaten (Schnittstelle zum Bild-Teil, nicht erweitern
# ohne Absprache). Nicht drin: szene, Bildfelder, budget_usd, pruefung.
HASH_SEGMENT = ("id", "text", "tts", "dauer", "pause_davor", "stimmung")
HASH_KOPF = ("vorlauf", "pause", "nachlauf", "fps", "stimme", "regie", "aussprache", "sprache", "musik", "sfx", "ton",
             "ohne_stimme")


def drehbuch_hash(projekt, d):
    """sha256 (16 Hex) über die Felder oben, Rohwerte aus drehbuch.json. 'regie' geht als aufgelöster Text ein
    (Pfad -> Dateiinhalt, leer -> regie_standard.txt), damit eine geänderte Regiedatei die Zeitleiste veraltet."""
    kopf = {k: d.get(k) for k in HASH_KOPF}
    try:
        kopf["regie"] = regie_vorlage(projekt, d)
    except Abbruch:
        pass
    segmente = []
    for s in d["segmente"]:
        e = {k: s.get(k) for k in HASH_SEGMENT}
        if spricht(s) and not ohne_stimme(d):     # gesprochener Auftrag (Prompt mit {titel} usw.) = Take-Hash
            try:
                e["take"] = take_hash(projekt, d, s)
            except Abbruch:
                e["take"] = None
        segmente.append(e)
    daten = {"kopf": kopf, "segmente": segmente, "dateien": eingabedateien(projekt, d)}
    return hashlib.sha256(json.dumps(daten, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def eingabedateien(projekt, d):
    """{pfad: sha256-16 des Inhalts | None (fehlt)} der in musik und sfx genannten Dateien: ein unter gleichem Namen
    ersetztes Bett macht die Zeitleiste veraltet."""
    namen = [(d.get("musik") or {}).get("datei")] + [x.get("datei") for x in (d.get("sfx") or []) if isinstance(x, dict)]
    out = {}
    for n in filter(None, namen):
        p = n if os.path.isabs(n) else os.path.join(projekt, n)
        if not os.path.isfile(p):
            out[n] = None
            continue
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        out[n] = h.hexdigest()[:16]
    return out


def stand(projekt):
    """Exit 0 'aktuell' bzw. 'keine timeline.json'; Exit 1 mit 'veraltet: <Grund>' auf stderr."""
    d = lade(projekt)
    p = os.path.join(projekt, "timeline.json")
    if not os.path.isfile(p):
        print("keine timeline.json")
        return 0
    try:
        alt = lies_json(p).get("drehbuch_hash")
    except ValueError:
        alt = None
        grund = "timeline.json ist kein gültiges JSON"
    else:
        grund = "timeline.json hat keinen drehbuch_hash"
    fehlt = [n for n, h in eingabedateien(projekt, d).items() if h is None]
    if fehlt:
        print(f"veraltet: Datei aus musik/sfx fehlt: {', '.join(fehlt)}", file=sys.stderr)
        return 1
    neu = drehbuch_hash(projekt, d)
    if alt == neu:
        print("aktuell")
        return 0
    if alt:
        grund = f"Drehbuch geändert (timeline {alt}, drehbuch {neu}); 'ton.py <projekt> zusammenbau' neu laufen lassen"
    print(f"veraltet: {grund}", file=sys.stderr)
    return 1


def ton_cfg(d):
    cfg = dict(TON_STANDARD)
    cfg.update(d.get("ton") or {})
    return cfg


def sprache(d):
    return d.get("sprache", "de")


def normalise(text, spr="de"):
    """Wörter für Ausrichtung und Wortzählung: klein, Bindestrich als Grenze, nur Buchstaben.
    Achtung: Wörter ganz ohne Buchstaben (reine Ziffern) fallen weg."""
    t = text.lower().replace("-", " ")
    t = re.sub(r"[^a-zäöüß\s]", " ", t) if spr == "de" else re.sub(r"[^\w\s]|[\d_]", " ", t)
    return t.split()


def sprechtext(seg):
    """Anzeigetext ohne Marken (Untertitel, Prüfung)."""
    return re.sub(r"\s+", " ", MARKE.sub("", seg.get("text", ""))).strip()


def tts_text(seg):
    return seg.get("tts") or sprechtext(seg)


def spricht(seg):
    """Segment hat Text. Ob er gesprochen wird, entscheidet zusätzlich ohne_stimme(d)."""
    return bool(sprechtext(seg))


def ohne_stimme(d):
    """Kopffeld "ohne_stimme": true: text ist Lesetext im Bild und wird nie gesprochen (keine Takes, keine Untertitel)."""
    return d.get("ohne_stimme") is True


def tokens(seg, spr):
    """Anzeige-Tokens: [{'w': 'Wort,', 'n': ['wort'], 'marken': [...]}], dazu Marken am Segmentende."""
    out, pending = [], []
    for raw in seg.get("text", "").split():
        names = MARKE.findall(raw)
        word = MARKE.sub("", raw)
        pending += names
        if not word:
            continue
        out.append({"w": word, "n": normalise(word, spr), "marken": pending})
        pending = []
    return out, pending


def regie_vorlage(projekt, d):
    r = d.get("regie")
    if not r:
        return lies_text(os.path.join(HERE, "regie_standard.txt"))
    p = r if os.path.isabs(r) else os.path.join(projekt, r)
    if "\n" not in r and len(r) < 260 and os.path.isfile(p):
        return lies_text(p)
    if r.lower().endswith(".txt") and "\n" not in r:
        raise Abbruch(f"Regiedatei {r} nicht gefunden")
    return r


def prompt(projekt, d, seg):
    vorlage = regie_vorlage(projekt, d)
    if "{text}" not in vorlage:
        raise Abbruch("Regieprofil enthält keinen Platzhalter {text}")
    a = d.get("aussprache") or []
    a = " ".join(a) if isinstance(a, list) else str(a)
    werte = {"{titel}": d.get("titel", ""), "{sprache}": SPRACHNAME.get(sprache(d), sprache(d)),
             "{tempo}": str(ton_cfg(d)["zieltempo_wpm"]), "{aussprache}": (" " + a) if a else "",
             "{stimmung}": seg.get("stimmung", "calm, matter-of-fact")}
    for k, v in werte.items():
        vorlage = vorlage.replace(k, v)
    return vorlage.rstrip().replace("{text}", tts_text(seg))   # Text zuletzt: Klammern im Text bleiben unberührt


def take_hash(projekt, d, seg):
    key = {"v": 1, "modell": ton_cfg(d)["tts_modell"], "stimme": d.get("stimme") or STANDARD_STIMME,
           "prompt": prompt(projekt, d, seg)}
    return hashlib.sha256(json.dumps(key, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def pfade(projekt, sid):
    t = os.path.join(projekt, "takes")
    return os.path.join(t, sid + ".flac"), os.path.join(t, sid + ".json")


def take_aktuell(projekt, d, seg):
    fl, js = pfade(projekt, seg["id"])
    if not (os.path.exists(fl) and os.path.exists(js)):
        return False
    info = lies_json(js)
    return info.get("hash") == take_hash(projekt, d, seg) and bool(info.get("ok"))


def wortzahl(seg, spr):
    return len(normalise(tts_text(seg), spr))


def pruefe_drehbuch(d, warnungen):
    """Kostenlose Prüfungen vor Takes und Vorschau: kurze Segmente (Warnung)."""
    cfg = ton_cfg(d)
    for seg in d["segmente"]:
        if spricht(seg):
            n = wortzahl(seg, sprache(d))
            if n < cfg["min_woerter"]:
                warn(f"Segment {seg['id']} hat {n} Wörter (< {cfg['min_woerter']}): bei kurzen Texten spricht das "
                     "Modell oft über das Skript hinaus; mit Nachbarsegment zusammenlegen", warnungen)


def pruefe_dauer(d, warnungen):
    """'dauer' an einem Segment mit Text bleibt wirkungslos: warnen statt still ignorieren."""
    for seg in d["segmente"]:
        if spricht(seg) and "dauer" in seg:
            warn(f"Segment {seg['id']}: 'dauer' wirkt nur bei leerem Text und wird hier ignoriert; die Länge über "
                 "'pause_davor' (des Folgesegments) oder ein stummes Segment strecken", warnungen)


def pruefe_tempo(sid, woerter, dauer, cfg, warnungen=None):
    """Tempo eines Takes in Wörtern je Minute; Warnung bei Abweichung über tempo_toleranz vom Zieltempo."""
    wpm = round(woerter / dauer * 60, 1) if dauer > 0 else 0.0
    ziel = float(cfg["zieltempo_wpm"])
    abw = (wpm - ziel) / ziel
    w = None
    if abs(abw) > float(cfg["tempo_toleranz"]):
        w = (f"Take {sid}: {wpm} WpM, Ziel {ziel:g} WpM ({abw:+.0%}, Schwelle ±{float(cfg['tempo_toleranz']):.0%}): "
             f"{'zu schnell' if abw > 0 else 'zu langsam'}")
        warn(w, warnungen)
    return {"wpm": wpm, "ziel_wpm": ziel, "abweichung": round(abw, 3), "warnung": w}


# ------------------------------------------------------------------ Vergleich mit der Transkription
def vergleichsform(text, spr):
    import zahlen
    return zahlen.vergleichsform(MARKE.sub(" ", text), spr)


def vergleiche(soll_texte, ist, spr="de"):
    """Wortweiser Vergleich -> (status, diff, soll_tokens); status: gleich | ueberlauf | abweichung.
    Zahlen gelten gleich als Wort oder Ziffer (nur Deutsch); 'gleich' auch, wenn nur Wortgrenzen zwischen Wörtern\n    abweichen (nie durch Aneinanderreihen von Ziffern, siehe zahlen.wortgruppen)."""
    import zahlen
    b = vergleichsform(ist, spr)
    best = None
    for soll in soll_texte:
        a = vergleichsform(soll, spr)
        if a == b or zahlen.wortgruppen(a) == zahlen.wortgruppen(b):
            return "gleich", [], a
        if len(b) > len(a) and b[:len(a)] == a:
            return "ueberlauf", [("insert", "", " ".join(b[len(a):]))], a
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        ops = []
        for t, i1, i2, j1, j2 in sm.get_opcodes():
            if t == "equal":
                continue
            if t == "replace" and i2 - i1 == j2 - j1 and all(zahlen.gleichwertig(x, y, spr) for x, y in zip(a[i1:i2], b[j1:j2])):
                continue
            ops.append((t, " ".join(a[i1:i2]), " ".join(b[j1:j2])))
        if not ops:
            return "gleich", [], a
        if best is None or len(ops) < len(best[1]):
            best = ("abweichung", ops, a)
    return best


# ------------------------------------------------------------------ ffmpeg-Helfer
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Abbruch(f"ffmpeg-Fehler: {(r.stderr or '').strip().splitlines()[-1:] or r.returncode}")


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                          path]).decode().strip())


def kuerze_ueberlauf(wav, tr, soll, spr):
    """Spricht das Modell über das Skript hinaus: nach dem letzten Skriptwort schneiden (Wortende der Transkription,
    dann bis zur Mitte vor dem nächsten Wort, höchstens 0,35 s weiter), 50 ms Ausblende."""
    end, nxt = None, None
    ws = tr.get("words") or []
    for i, w in enumerate(ws):
        n = len(vergleichsform(" ".join(x.get("word", "") for x in ws[:i + 1]), spr))
        if n >= len(soll):
            end = float(w["end"])
            nxt = float(ws[i + 1]["start"]) if i + 1 < len(ws) else None
            break
    if end is None:
        return None
    cut = end + 0.12
    if nxt is not None:
        cut = min(max(cut, (end + nxt) / 2), nxt - 0.02, end + 0.35)
    tmp = wav[:-4] + "_cut.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af", f"atrim=0:{cut:.3f},afade=t=out:st={max(0, cut - 0.05):.3f}:d=0.05",
         "-c:a", "pcm_s16le", tmp])
    os.replace(tmp, wav)
    return round(cut, 3)


def _frei(pfad_ohne_endung, endung):
    k = 1
    while os.path.exists(f"{pfad_ohne_endung}-{k}{endung}"):
        k += 1
    return f"{pfad_ohne_endung}-{k}{endung}"


# ------------------------------------------------------------------ bezahlt: Takes
def erzeuge_takes(projekt):
    d = lade(projekt)
    if ohne_stimme(d):              # vor Client, Schlüssel und jeder Datei: nichts geht ins Netz
        raise Abbruch("ohne_stimme: true – der Text ist Lesetext und wird nicht gesprochen; 'takes' entfällt, "
                      "weiter mit 'ton.py <projekt> zusammenbau'")
    cfg, spr = ton_cfg(d), sprache(d)
    stimme = d.get("stimme") or STANDARD_STIMME      # leerer Eintrag (Vorlage) = Standardstimme
    warnungen = []
    pruefe_drehbuch(d, warnungen)
    marken_pruefen(d)
    offen = [s for s in d["segmente"] if spricht(s) and not take_aktuell(projekt, d, s)]
    if not offen:
        print("Alle Takes aktuell, kein Aufruf nötig.")
        return []
    import orc
    client = orc.Client(projekt, d.get("budget_usd"))
    client.guard("tts")                    # ohne Budget scheitert es hier, vor jeder Datei und jedem Aufruf
    tdir = os.path.join(projekt, "takes")
    bau = os.path.join(projekt, "out", "_bau")
    os.makedirs(tdir, exist_ok=True)
    os.makedirs(bau, exist_ok=True)
    print(f"{len(offen)} Take(s) zu erzeugen; Protokoll bisher {client.kosten()['gesamt']:.4f} USD, "
          f"budget_usd {client.budget:.2f}")
    bericht, fehler = [], []
    for seg in offen:
        sid = seg["id"]
        fl, js = pfade(projekt, sid)
        h = take_hash(projekt, d, seg)
        versuche, ok = [], False
        for k in range(int(cfg["versuche"])):
            pcm, _, _ = client.tts(cfg["tts_modell"], prompt(projekt, d, seg), stimme, note=f"take {sid} v{k + 1}")
            roh = os.path.join(bau, f"take_{sid}_{k}.pcm")
            wav = os.path.join(bau, f"take_{sid}_{k}.wav")
            with open(roh, "wb") as f:
                f.write(pcm)
            run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR_TAKE), "-ac", "1", "-i", roh, "-af",
                 "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03,areverse,"
                 "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.06,areverse",
                 "-c:a", "pcm_s16le", wav])
            tr = client.stt(cfg["stt_modell"], wav, language=spr, note=f"prüfung {sid} v{k + 1}")
            text = (tr.get("text") or "").strip()
            status, diff, soll = vergleiche([sprechtext(seg), tts_text(seg)], text, spr)
            a = {"versuch": k + 1, "transkript": text, "status": status, "diff": diff}
            if status == "ueberlauf":
                cut = kuerze_ueberlauf(wav, tr, soll, spr)
                if cut:
                    a["gekuerzt_bei"], a["status"], status = cut, "gleich (überhang gekürzt)", "gleich"
            print(f"  {sid} Versuch {k + 1}: {a['status']} | {text}")
            if status == "gleich":
                run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-ar", str(SR_TAKE), "-ac", "1", "-c:a", "flac",
                     "-compression_level", "8", fl])
                versuche.append(a)
                ok = True
                break
            keep = _frei(os.path.join(tdir, f"{sid}.abgelehnt-{h[:8]}"), ".flac")
            run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-c:a", "flac", keep])
            a["datei"] = os.path.basename(keep)
            versuche.append(a)
        if not ok:
            fehler.append((sid, versuche))
            schreibe_json(js, {"hash": h, "ok": False, "versuche": versuche})
            continue
        D = dur(fl)
        tempo = pruefe_tempo(sid, wortzahl(seg, spr), D, cfg, warnungen)
        info = {"hash": h, "ok": True, "stimme": stimme, "modell": cfg["tts_modell"], "text": sprechtext(seg),
                "tts": tts_text(seg), "dauer": round(D, 3), "woerter": wortzahl(seg, spr), "wpm": tempo["wpm"],
                "tempo_warnung": tempo["warnung"], "versuche": versuche}
        schreibe_json(js, info)
        bericht.append((sid, f"neu ({len(versuche)} Versuch(e), {D:.2f} s, {tempo['wpm']} WpM)"))
    print("Protokoll: " + orc.kostentext(client.kosten()))
    if fehler:
        for sid, att in fehler:
            print(f"FEHLER {sid}: nach {len(att)} Versuchen keine wortgleiche Aufnahme", file=sys.stderr)
            for a in att:
                print(f"   v{a['versuch']}: {a['diff']} | {a['transkript']}", file=sys.stderr)
        raise Abbruch(f"{len(fehler)} Segment(e) ohne passenden Take ({', '.join(s for s, _ in fehler)}); "
                      "abgelehnte Versuche liegen als takes\\<id>.abgelehnt-*.flac")
    return bericht


# ------------------------------------------------------------------ Zeitleiste
def marken_pruefen(d):
    """Doppelte Marken sind ein Fehler (eine Marke = ein Zeitpunkt)."""
    gesehen = set()
    for seg in d["segmente"]:
        for m in MARKE.findall(seg.get("text", "")):
            if m in gesehen:
                raise Abbruch(f"Marke {{{m}}} kommt doppelt vor (Segment {seg['id']})")
            gesehen.add(m)


def film_stumm(d):
    """Kein Sprechtext, keine Musik, keine Geräusche: der Film hat gar keinen Ton (dann keine ton.wav)."""
    gesprochen = not ohne_stimme(d) and any(spricht(s) for s in d["segmente"])
    return not gesprochen and not d.get("musik") and not d.get("sfx")


def zeitleiste(projekt, d, segs, total, quelle):
    marken = {}
    for s in segs:
        for w in s["woerter"]:
            for m in w["marken"]:
                if m in marken:
                    raise Abbruch(f"Marke {{{m}}} kommt doppelt vor")
                marken[m] = w["s"]
        for m in s["marken_ende"]:
            if m in marken:
                raise Abbruch(f"Marke {{{m}}} kommt doppelt vor")
            marken[m] = s["end"]
    return {"quelle": quelle, "drehbuch_hash": drehbuch_hash(projekt, d), "stumm": film_stumm(d), "total": total,
            "fps": d.get("fps", 30), "segmente": [{k: v for k, v in s.items() if k != "marken_ende"} for s in segs], "marken": marken}


def schreibe_json(pfad, daten):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(daten, f, ensure_ascii=False, indent=1)
    os.replace(tmp, pfad)


def vorschau(projekt):
    """Zeitleiste ohne Ton (140 WpM geschätzt). Schreibt NUR out\\_bau\\timeline_vorschau.json."""
    d = lade(projekt)
    warnungen = []
    if not ohne_stimme(d):          # Lesetext wird nie gesprochen: keine Sprechwarnungen
        pruefe_drehbuch(d, warnungen)
    pruefe_dauer(d, warnungen)
    marken_pruefen(d)
    segs, total = schaetzung(d)
    tl = zeitleiste(projekt, d, segs, total, "vorschau")
    p = os.path.join(projekt, "out", "_bau", "timeline_vorschau.json")
    schreibe_json(p, tl)
    print(f"Vorschau: {p} ({total:.2f} s, {len(tl['marken'])} Marken, geschätzt mit {WPM_VORSCHAU} WpM)")
    return tl


def schaetzung(d):
    """Wortzeiten geschätzt mit WPM_VORSCHAU (Vorschau, und Zusammenbau bei ohne_stimme). Bei ohne_stimme sind alle
    Segmente "stumm" (nichts wird gesprochen), tragen aber Wörter und Marken für den Bild-Teil."""
    spr = sprache(d)
    t = float(d.get("vorlauf", 0.6))
    pause = float(d.get("pause", 0.55))
    segs = []
    for i, seg in enumerate(d["segmente"]):
        start = t if i == 0 else t + float(seg.get("pause_davor", pause))
        toks, rest = tokens(seg, spr) if spricht(seg) else ([], MARKE.findall(seg.get("text", "")))
        words, x = [], start
        for tk in toks:
            w = max(1, len(tk["n"])) * 60.0 / WPM_VORSCHAU
            words.append({"w": tk["w"], "s": round(x, 3), "e": round(x + w * 0.85, 3), "marken": tk["marken"]})
            x += w + (0.25 if re.search(r"[.!?:]$", tk["w"]) else 0.0)
        D = (x - start) if toks else float(seg["dauer"])
        segs.append({"id": seg["id"], "start": round(start, 3), "end": round(start + D, 3),
                     "stumm": not toks or ohne_stimme(d), "woerter": words, "marken_ende": rest})
        t = start + D
    return segs, round(t + float(d.get("nachlauf", 1.2)), 3)


# ------------------------------------------------------------------ kostenlos: Zusammenbau
def ausrichten(projekt, d, seg, fl):
    """Wortzeiten im Take per lokaler Ausrichtung, im Take-JSON zwischengespeichert (Schlüssel: Take-Hash + Modell)."""
    _, js = pfade(projekt, seg["id"])
    info = lies_json(js)
    cfg, spr = ton_cfg(d), sprache(d)
    import align
    modell = align.modell_fuer(spr, cfg["ausrichtung_modell"])
    spell = cfg.get("ausrichtung_schreibweise") or {}
    schluessel = (f"{info['hash']}|{modell}|"     # Schreibweise im Schlüssel: nach einer Korrektur neu ausrichten
                  + hashlib.sha256(json.dumps(spell, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:8])
    if info.get("ausrichtung") and info.get("ausrichtung_hash") == schluessel:
        return info["ausrichtung"]
    tmp = os.path.join(projekt, "out", "_bau", f"al_{seg['id']}.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", fl, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", tmp])
    spans = align.align_words(os.path.abspath(tmp), normalise(tts_text(seg), spr), modell,
                              spell=spell or None)
    info["ausrichtung"] = [[w, round(a, 3), round(b, 3)] for w, a, b in spans]
    info["ausrichtung_hash"] = schluessel
    schreibe_json(js, info)
    return info["ausrichtung"]


def wortzeiten(seg, spans, t0, spr, dauer=None):
    """Ordnet die ausgerichteten TTS-Wörter den Anzeige-Tokens zu (difflib). Jede zusammenhängende Lücke aus nicht
    ausgerichteten Wörtern wird nach Zeichenzahl zwischen ihren Nachbarn aufgeteilt (am Ende bis zur Take-Dauer);
    solche Wörter tragen "interpoliert": true."""
    toks, rest = tokens(seg, spr)
    a = [(i, n) for i, t in enumerate(toks) for n in t["n"]]
    b = [s[0] for s in spans]
    sm = difflib.SequenceMatcher(None, [n for _, n in a], b, autojunk=False)
    times = [[None, None] for _ in toks]
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            ti = a[blk.a + k][0]
            s, e = spans[blk.b + k][1], spans[blk.b + k][2]
            times[ti][0] = s if times[ti][0] is None else min(times[ti][0], s)
            times[ti][1] = e if times[ti][1] is None else max(times[ti][1], e)
    seg_end = max(spans[-1][2] if spans else 0.0, dauer or 0.0)
    interp = [tt[0] is None for tt in times]
    i = 0
    while i < len(times):
        if not interp[i]:
            i += 1
            continue
        j = i
        while j < len(times) and interp[j]:
            j += 1
        prev = times[i - 1][1] if i > 0 else 0.0
        nxt = max(prev, times[j][0] if j < len(times) else seg_end)
        gew = [max(1, len("".join(toks[k]["n"]) or toks[k]["w"])) for k in range(i, j)]
        x = prev
        for k, g in zip(range(i, j), gew):
            w = (nxt - prev) * g / sum(gew)
            times[k] = [x, x + w]
            x += w
        i = j
    out = []
    for t, tt, ip in zip(toks, times, interp):
        w = {"w": t["w"], "s": round(t0 + tt[0], 3), "e": round(t0 + tt[1], 3), "marken": t["marken"]}
        if ip:
            w["interpoliert"] = True
        out.append(w)
    return out, rest


def verarbeite_take(fl, out):
    """Stimmenkette wie erprobt: kein Hall, keine Zeitstreckung, kein De-Esser."""
    af = ("aresample=48000:resampler=soxr:precision=28,highpass=f=80:poles=2,"
          "acompressor=threshold=-22dB:ratio=2:attack=15:release=160:makeup=1.5,"
          "afade=t=in:d=0.008,areverse,afade=t=in:d=0.03,areverse")
    run(["ffmpeg", "-y", "-v", "error", "-i", fl, "-af", af, "-ar", str(SR_MIX), "-ac", "1", "-c:a", "pcm_s16le", out])
    return dur(out)


def lautheit(path, vor=""):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"{vor}ebur128=peak=true:framelog=quiet",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return {"I_LUFS": float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]),
            "LRA_LU": float(re.findall(r"LRA:\s+(-?[\d.]+) LU", e)[-1]),
            "TP_dBTP": float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1])}


def _loudnorm_mess(src, extra=""):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-af",
                        f"{extra}loudnorm=I=-16:TP=-2.0:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return json.loads(e[e.rindex("{"):e.rindex("}") + 1])


def normalisiere(src, dst, total):
    """Zwei Durchgänge loudnorm mit linear=true auf -16 LUFS, Ziel -2,0 dBTP (AAC hebt die Spitze um etwa 0,1 dB).
    Würde die lineare Verstärkung die Spitze über das Ziel heben, fiele loudnorm in den dynamischen Modus;
    dann zuerst Verstärkung + Limiter (bewährt in Werbevideo A) und neu messen. 48 kHz Stereo, 24 bit.
    measured_I kommt aus ebur128 statt aus der loudnorm-Messung: die lag bei Stimme + Bett 0,25 LU daneben, und die
    fertige Datei landete bei -15,7 statt -16,0 LUFS (gemessen 06.12.2026)."""
    m = _loudnorm_mess(src)
    m["input_i"] = lautheit(src)["I_LUFS"]
    vor = ""
    if float(m["input_tp"]) + (-16.0 - float(m["input_i"])) > -2.0:
        g = -16.0 - float(m["input_i"])
        vor = f"volume={g:.2f}dB,alimiter=limit=0.708:attack=5:release=80:level=false,"   # 0.708 = -3 dBFS
        m = _loudnorm_mess(src, vor)
        m["input_i"] = lautheit(src, vor)["I_LUFS"]
    af = (f"{vor}loudnorm=I=-16:TP=-2.0:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
          f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
          f":linear=true:print_format=json,aresample={SR_MIX},atrim=0:{total}")
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", src, "-af", af, "-ar", str(SR_MIX), "-ac", "2",
                        "-c:a", "pcm_s24le", dst], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Abbruch(f"loudnorm fehlgeschlagen: {r.stderr.strip().splitlines()[-1:]}")
    m2 = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    return {"vorbegrenzer": bool(vor), "normalization_type": m2.get("normalization_type"),
            "eingang_I": float(m["input_i"]), "eingang_TP": float(m["input_tp"])}


def zusammenbau(projekt):
    d = lade(projekt)
    cfg, spr = ton_cfg(d), sprache(d)
    marken_pruefen(d)
    warnungen = []
    pruefe_dauer(d, warnungen)
    bau = os.path.join(projekt, "out", "_bau")
    os.makedirs(bau, exist_ok=True)
    lesetext = ohne_stimme(d)       # keine Takes; Zeiten aus derselben Schätzung wie die Vorschau
    fehlt = [s["id"] for s in d["segmente"] if spricht(s) and not lesetext and not take_aktuell(projekt, d, s)]
    if fehlt:
        raise Abbruch(f"Takes fehlen oder sind veraltet: {', '.join(fehlt)}; zuerst 'ton.py <projekt> takes'")
    t = float(d.get("vorlauf", 0.6))
    pause = float(d.get("pause", 0.55))
    segs, inputs, filt, tempo, n, interpoliert = [], [], [], {}, 0, {}
    for i, seg in enumerate([] if lesetext else d["segmente"]):
        start = t if i == 0 else t + float(seg.get("pause_davor", pause))
        if spricht(seg) and not lesetext:
            fl, js = pfade(projekt, seg["id"])
            wav = os.path.join(bau, f"seg_{seg['id']}.wav")
            D = verarbeite_take(fl, wav)
            tempo[seg["id"]] = pruefe_tempo(seg["id"], wortzahl(seg, spr), dur(fl), cfg, warnungen)
            spans = ausrichten(projekt, d, seg, fl)
            words, rest = wortzeiten(seg, spans, start, spr, D)
            interpoliert[seg["id"]] = sum(1 for w in words if w.get("interpoliert"))
            inputs += ["-i", wav]
            filt.append(f"[{n}:a]adelay={int(round(start * 1000))}:all=1[a{n}]")
            n += 1
        else:
            D = float(seg["dauer"])
            words, rest = [], MARKE.findall(seg.get("text", ""))
        segs.append({"id": seg["id"], "start": round(start, 3), "end": round(start + D, 3), "stumm": not spricht(seg),
                     "woerter": words, "marken_ende": rest})
        t = start + D
    total = round(t + float(d.get("nachlauf", 1.2)), 3)
    if lesetext:
        segs, total = schaetzung(d)
    tl = zeitleiste(projekt, d, segs, total, "lesetext" if lesetext else "ton")
    ton = os.path.join(bau, "ton.wav")
    if tl["stumm"]:
        return _stummer_film(projekt, tl, ton, total, warnungen)
    stimme = os.path.join(bau, "stimme.wav")
    if n:
        filt.append("".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,apad=whole_dur={total},atrim=0:{total}[out]")
        run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[out]", "-ar", str(SR_MIX),
             "-ac", "1", "-c:a", "pcm_s16le", stimme])
    else:      # nur Musik/SFX: stille Stimmspur als Bezug für die Mischung
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR_MIX}:cl=mono", "-t", str(total), stimme])
    mix_info = None
    if d.get("musik") or d.get("sfx"):
        import mischung
        vormisch = os.path.join(bau, "vormischung.wav")
        mix_info = mischung.mische(projekt, d, tl, stimme, vormisch, os.path.join(bau, "bett.wav"), warnungen)
    else:      # Stereo vor loudnorm, ohne die -3 dB, mit denen ffmpeg Mono sonst auf zwei Kanäle verteilt
        vormisch = os.path.join(bau, "vormischung.wav")
        run(["ffmpeg", "-y", "-v", "error", "-i", stimme, "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_f32le", vormisch])
    norm = None
    beginn = time.time()
    norm = normalisiere(vormisch, ton, total)
    if norm["normalization_type"] != "linear":
        warn(f"loudnorm lief nicht linear ({norm['normalization_type']})", warnungen)
    if not os.path.isfile(ton) or os.path.getmtime(ton) < beginn - 2:   # fehlt oder ist eine alte Datei
        raise Abbruch("ton.wav wurde nicht geschrieben (Film hat Ton): Zusammenbau abgebrochen, timeline.json unverändert")
    laut = lautheit(ton)
    if abs(laut["I_LUFS"] + 16) > 0.5 or laut["TP_dBTP"] > -1.5:
        warn(f"Lautheit außerhalb der Vorgabe: {laut['I_LUFS']} LUFS, {laut['TP_dBTP']} dBTP", warnungen)
    if sum(interpoliert.values()):
        warn(f"{sum(interpoliert.values())} Wort/Wörter ohne Ausrichtung, Zeiten interpoliert "
             f"({', '.join(f'{k}: {v}' for k, v in interpoliert.items() if v)})", warnungen)
    messung = _ergebnis(projekt, tl, total, warnungen, lautheit=laut, normalisierung=norm, tempo_je_take=tempo,
                        mischung=mix_info, interpolierte_woerter={"gesamt": sum(interpoliert.values()), **interpoliert})
    print(f"ton.wav: {laut['I_LUFS']} LUFS, True Peak {laut['TP_dBTP']} dBTP, {total:.2f} s (gemessen, nicht gehört)")
    if mix_info:
        print(f"Bett: Stimme über Bett {mix_info['abstand_sprache_db']} dB während Sprache, "
              f"{mix_info['abstand_pause_db']} dB in Pausen")
    print(f"timeline.json: {len(tl['marken'])} Marken; {len(warnungen)} Warnung(en)")
    return messung


def _beiseite(pfad):
    """Verschiebt eine Datei nach <ordner>\\_alt\\ (nie löschen); bei Namensgleichheit mit Zähler."""
    ziel_dir = os.path.join(os.path.dirname(pfad), "_alt")
    os.makedirs(ziel_dir, exist_ok=True)
    stamm, endung = os.path.splitext(os.path.basename(pfad))
    ziel, k = os.path.join(ziel_dir, stamm + endung), 1
    while os.path.exists(ziel):
        ziel, k = os.path.join(ziel_dir, f"{stamm}.{k}{endung}"), k + 1
    os.replace(pfad, ziel)
    return ziel


def _stummer_film(projekt, tl, ton, total, warnungen):
    """Weder Sprache noch Musik noch Geräusche: keine ton.wav, timeline.json mit "stumm": true."""
    if os.path.exists(ton):
        print(f"alte ton.wav verschoben nach {_beiseite(ton)}")
    messung = _ergebnis(projekt, tl, total, warnungen, lautheit=None, normalisierung=None, tempo_je_take={},
                        mischung=None, interpolierte_woerter={"gesamt": 0})
    print(f"timeline.json: stummer Film ({total:.2f} s, keine ton.wav), {len(tl['marken'])} Marken")
    return messung


def _ergebnis(projekt, tl, total, warnungen, **felder):
    """timeline.json, out\\film.vtt und out\\_bau\\ton.json schreiben (erst, wenn der Ton steht).
    Bei Lesetext (ohne_stimme) keine Untertitel: der Text steht im Bild; eine alte film.vtt wandert nach out\\_alt\\."""
    schreibe_json(os.path.join(projekt, "timeline.json"), tl)
    vtt = os.path.join(projekt, "out", "film.vtt")
    if tl["quelle"] == "lesetext":
        if os.path.exists(vtt):
            print(f"alte film.vtt verschoben nach {_beiseite(vtt)} (Lesetext: keine Untertitel)")
    else:
        with open(vtt, "w", encoding="utf-8") as f:
            f.write(webvtt(tl))
    import orc
    k = orc.summe(os.path.join(projekt, "kosten.jsonl"))
    messung = {"hinweis": "Ton gemessen (ebur128, RMS), nicht gehört.", "total_s": total, "stumm": tl["stumm"], **felder,
               "kosten_usd": {"gesamt": k["gesamt"], "belegt": k["belegt"], "geschaetzt": k["geschaetzt"],
                              "aufrufe": k["aufrufe"]},
               "warnungen": warnungen}
    schreibe_json(os.path.join(projekt, "out", "_bau", "ton.json"), messung)
    return messung


# ------------------------------------------------------------------ Untertitel
def _ts(x):
    h, r = divmod(max(0.0, x), 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


def webvtt(tl, maxlen=84):
    """Ein Cue je Satz; über maxlen Zeichen am letzten passenden Komma geteilt, sonst in der Mitte."""
    cues = []
    for s in tl["segmente"]:
        sent = []
        for w in s["woerter"]:
            sent.append(w)
            if re.search(r"[.!?:]$", w["w"]):
                cues.append(sent); sent = []
        if sent:
            cues.append(sent)
    final = []
    while cues:
        c = cues.pop(0)
        if len(" ".join(w["w"] for w in c)) <= maxlen or len(c) < 4:
            final.append(c); continue
        cut = None
        for i in range(len(c) - 2, 1, -1):
            if c[i]["w"].endswith(",") and len(" ".join(w["w"] for w in c[:i + 1])) <= maxlen:
                cut = i + 1; break
        cut = cut or len(c) // 2
        cues[:0] = [c[:cut], c[cut:]]
    lines = ["WEBVTT", ""]
    for i, c in enumerate(final):
        a, b = c[0]["s"], c[-1]["e"] + 0.35
        if i + 1 < len(final):
            b = min(b, final[i + 1][0]["s"] - 0.02)
        lines += [str(i + 1), f"{_ts(a)} --> {_ts(b)}", " ".join(w["w"] for w in c), ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ Kommandozeile
def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if len(argv) != 2 or argv[1] not in ("vorschau", "takes", "zusammenbau", "stand"):
        print("Aufruf: ton.py <projekt> vorschau|takes|zusammenbau|stand", file=sys.stderr)
        return 2
    projekt, befehl = os.path.abspath(argv[0]), argv[1]
    if befehl == "stand":
        try:
            return stand(projekt)
        except SystemExit as e:
            print(str(e.code).splitlines()[0] if str(e.code) else "Abbruch", file=sys.stderr)
            return 1
    if befehl != "vorschau" and not shutil.which("ffmpeg"):
        print("ffmpeg nicht im PATH", file=sys.stderr)
        return 1
    try:
        {"vorschau": vorschau, "takes": erzeuge_takes, "zusammenbau": zusammenbau}[befehl](projekt)
    except SystemExit as e:
        if e.code in (None, 0):
            return 0
        print(str(e.code).splitlines()[0] if str(e.code) else "Abbruch", file=sys.stderr)
        return 1
    except Exception as e:      # eine Zeile Grund; TON_DEBUG=1 zeigt den Traceback
        if os.environ.get("TON_DEBUG"):
            raise
        print(f"Fehler ({type(e).__name__}): {str(e).splitlines()[0] if str(e) else ''}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
