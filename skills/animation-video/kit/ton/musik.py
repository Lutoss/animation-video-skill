"""Musikbett für das Einzelstück: Varianten erzeugen (bezahlt), auf Stimmen prüfen (bezahlt), taktgenau kürzen (lokal).

  python -X utf8 musik.py <projekt> erzeuge <prompt.txt> [--varianten 3] [--modell M]
        -> assets\\musik\\<prompt>_v<k>.wav (Seed k) + .json (Hash über Prompt, Modell, Seed); der Prompt braucht eine
           Zeitstruktur ("[0:00–0:04] ..."). Wiederverwendet wird nur bei gleichem Hash; sonst neu erzeugt, die alte
           Datei bleibt als <prompt>_v<k>.<alter Hash>.wav liegen
  python -X utf8 musik.py <projekt> pruefe <datei> [<datei> ...]
        -> jede Datei mit zwei Transkriptionsmodellen, je Englisch und Deutsch; erkannte Wörter = Verdacht auf Stimme,
           Wörter bei zwei verschiedenen Modellen = bestaetigt_stimme;
           Ergebnis in assets\\musik\\pruefung.json
  python -X utf8 musik.py <projekt> analyse <datei> <von_s> <bis_s> <min_s> <max_s>    (librosa)
        -> Schnittpaare auf Schlägen im Fenster, nach Ähnlichkeit sortiert
  python -X utf8 musik.py <projekt> schnitt <datei> <t1> <t2> <ziel.wav> [xfade_ms]   (numpy)
        -> t1..t2 herausschneiden, Equal-Power-Überblendung, 48 kHz

Bezahlte Aufrufe laufen über orc.Client mit budget_usd des Drehbuchs und landen in kosten.jsonl.
Standardmodelle unten; die Prüfung nimmt bewusst zwei verschiedene Modelle (eines halluziniert auf Musik gern Text).
"""
import hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orc  # noqa: E402

MUSIK_MODELL = "google/lyria-3-pro-preview"
PRUEF_MODELLE = ["openai/whisper-large-v3", "deepgram/nova-3"]
SR = 48000
ZEITSTRUKTUR = re.compile(r"\[\s*\d+:\d{2}")


def _drehbuch(projekt):
    with open(os.path.join(projekt, "drehbuch.json"), encoding="utf-8") as f:
        return json.load(f)


def client(projekt):
    return orc.Client(projekt, _drehbuch(projekt).get("budget_usd"))


def erzeugungs_hash(prompt, modell, seed):
    return hashlib.sha256(json.dumps({"prompt": prompt, "modell": modell, "seed": seed}, ensure_ascii=False,
                                     sort_keys=True).encode("utf-8")).hexdigest()[:16]


def _lies(p):
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def beiseite(pfad, kennung):
    """<stamm>.<kennung><endung> daneben (nie überschreiben, nie löschen); bei Namensgleichheit mit Zähler."""
    stamm, endung = os.path.splitext(pfad)
    ziel, n = f"{stamm}.{kennung}{endung}", 1
    while os.path.exists(ziel):
        ziel, n = f"{stamm}.{kennung}-{n}{endung}", n + 1
    os.replace(pfad, ziel)
    return ziel


MIN_DAUER_S = 1.0     # kürzer gilt eine erzeugte Musik- oder Probedatei als nicht plausibel


def audio_dauer(pfad):
    """Dauer der dekodierten Audiospur in Sekunden (nicht die Containerdauer), None ohne dekodierbare Audiospur.
    Prüft neue Dateien und vorhandene Cacheeinträge gleich."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", pfad, "-map", "0:a:0", "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                       capture_output=True)
    return len(r.stdout) / 16000 if r.returncode == 0 and r.stdout else None


def erzeuge(projekt, prompt_datei, varianten=3, modell=MUSIK_MODELL):
    with open(prompt_datei, encoding="utf-8") as f:
        prompt = f.read().strip()
    if not ZEITSTRUKTUR.search(prompt):
        raise SystemExit("Der Musik-Prompt braucht eine Zeitstruktur wie '[0:00–0:04] ...' (ohne sie fielen Varianten "
                         "wegen Puls im Intro, abruptem Ende oder zu lautem Einstieg durch)")
    c = client(projekt)
    ziel = os.path.join(projekt, "assets", "musik")
    os.makedirs(ziel, exist_ok=True)
    name = os.path.splitext(os.path.basename(prompt_datei))[0]
    dateien = []
    for k in range(1, int(varianten) + 1):
        out = os.path.join(ziel, f"{name}_v{k}.wav")
        begleit = out[:-4] + ".json"
        h = erzeugungs_hash(prompt, modell, k)
        alt = _lies(begleit)
        treffer = os.path.exists(out) and alt.get("hash") == h
        if treffer and (audio_dauer(out) or 0) >= MIN_DAUER_S:     # Cacheeintrag vor der Wiederverwendung prüfen
            print(f"{out}: vorhanden (gleicher Prompt, gleiches Modell, gleicher Seed), übersprungen")
            dateien.append(out)
            continue
        if os.path.exists(out):              # anders erzeugt oder defekt: liegen lassen, Kennung im Namen
            kennung = "defekt" if treffer else (alt.get("hash") or "alt")[:8]
            print(f"{out}: {'nicht dekodierbar oder zu kurz' if treffer else 'Prompt/Modell/Seed geändert'}, "
                  f"alte Datei -> {beiseite(out, kennung)}")
            if os.path.exists(begleit):
                beiseite(begleit, kennung)
        audio, text, gid, cost = c.chat_audio_stream(modell, prompt, kind="music", note=f"musik {name} v{k}", seed=k)
        if not audio:
            raise SystemExit(f"Variante {k}: keine Audiodaten erhalten (Text: {text[:200]!r})")
        neu = out[:-4] + ".neu.wav"          # erst nach der Prüfung unter dem fertigen Namen
        with open(neu, "wb") as f:
            f.write(audio)
        dauer = audio_dauer(neu)
        if dauer is None or dauer < MIN_DAUER_S:
            raise SystemExit(f"Variante {k}: Audio nicht dekodierbar oder zu kurz ({dauer} s, {len(audio)} Bytes); "
                             f"liegt als {beiseite(neu, 'defekt')}, kein Cache-Eintrag")
        os.replace(neu, out)
        with open(begleit, "w", encoding="utf-8") as f:
            json.dump({"hash": h, "modell": modell, "seed": k, "prompt": prompt}, f, ensure_ascii=False, indent=1)
        print(f"{out}: {len(audio)} Bytes, Kosten {cost}")
        dateien.append(out)
    print("Protokoll: " + orc.kostentext(c.kosten()))
    return dateien


def pruefe(projekt, dateien, sprachen=("en", "de"), modelle=PRUEF_MODELLE):
    c = client(projekt)
    ergebnis = {}
    for datei in dateien:
        tmp = os.path.join(projekt, "out", "_bau", os.path.splitext(os.path.basename(datei))[0] + "_pruef16k.wav")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", datei, "-ac", "1", "-ar", "16000", tmp], check=True)
        r = {}
        for m in modelle:
            for spr in sprachen:
                d = c.stt(m, tmp, language=spr, verbose=False, note=f"stimmprüfung {os.path.basename(datei)} {spr}")
                r[f"{m}|{spr}"] = (d.get("text") or "").strip()
        woerter = {k: v for k, v in r.items() if re.search(r"[^\W\d_]{2,}", v)}
        bestaetigt = len({k.split("|")[0] for k in woerter}) >= 2     # zwei verschiedene Modelle hörten Wörter
        ergebnis[os.path.basename(datei)] = {"transkripte": r, "verdacht_stimme": bool(woerter),
                                             "bestaetigt_stimme": bestaetigt,
                                             "hinweis": "erkannte Wörter: anhören (Fehlalarm möglich)" if woerter else ""}
        print(os.path.basename(datei), ("Stimme BESTÄTIGT (zwei Modelle)" if bestaetigt else "VERDACHT auf Stimme")
              if woerter else "keine Wörter erkannt", woerter or "")
    pfad = os.path.join(projekt, "assets", "musik", "pruefung.json")
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(ergebnis, f, ensure_ascii=False, indent=1)
    return ergebnis


def _lade(p):
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def analyse(datei, von, bis, cmin, cmax, top=12):
    """Schnittpaare (t1 < t2) auf Schlägen im Fenster: Klang nach t1 ähnlich wie nach t2 und davor ähnlich (Chroma + MFCC)."""
    try:
        import librosa
        import numpy as np
    except ImportError:
        raise SystemExit(f"analyse braucht librosa: \"{sys.executable}\" -m pip install librosa") from None
    y = _lade(datei).mean(1)
    tempo, beats = librosa.beat.beat_track(y=y, sr=SR, units="time", tightness=100)
    hop = 512
    chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=hop)
    mfcc = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=13, hop_length=hop)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    fps = SR / hop

    def feat(t, dur=1.5, before=False):
        a, b = (int((t - dur) * fps), int(t * fps)) if before else (int(t * fps), int((t + dur) * fps))
        a, b = max(0, a), min(chroma.shape[1], b)
        c = chroma[:, a:b].mean(1)
        return c / (np.linalg.norm(c) + 1e-9), mfcc[:, a:b].mean(1), rms[a:b].mean()

    bt = [float(b) for b in beats if von <= b <= bis]
    res = []
    for i, t1 in enumerate(bt):
        for t2 in bt[i + 1:]:
            if not cmin <= t2 - t1 <= cmax:
                continue
            ca1, ma1, ra1 = feat(t1); ca2, ma2, ra2 = feat(t2)
            cb1, mb1, _ = feat(t1, before=True); cb2, mb2, _ = feat(t2, before=True)
            s = (float(ca1 @ ca2) - 0.02 * float(np.linalg.norm(ma1 - ma2)) + float(cb1 @ cb2)
                 - 0.02 * float(np.linalg.norm(mb1 - mb2)) - abs(20 * np.log10((ra2 + 1e-9) / (ra1 + 1e-9))) * 0.05)
            res.append((round(s, 4), round(t1, 3), round(t2, 3), round(t2 - t1, 3)))
    res.sort(reverse=True)
    print("Tempo", np.round(tempo, 1), "Schläge im Fenster:", [round(b, 2) for b in bt])
    for r in res[:top]:
        print("Wert %.4f  t1 %.3f  t2 %.3f  Länge %.3f" % r)
    return res


def schnitt(datei, t1, t2, ziel, xfade_ms=120):
    """Schneidet t1..t2 heraus, Equal-Power-Überblendung über xfade_ms."""
    import numpy as np
    st = _lade(datei)
    n = int(xfade_ms / 1000 * SR)
    i1, i2 = int(t1 * SR), int(t2 * SR)
    a, b = st[:i1 + n // 2], st[i2 - n // 2:]
    w = np.linspace(0, 1, n)[:, None]
    mix = a[-n:] * np.cos(w * np.pi / 2) + b[:n] * np.sin(w * np.pi / 2)
    y = np.concatenate([a[:-n], mix, b[n:]])
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", ziel],
                   input=y.astype(np.float32).tobytes(), check=True)
    print(f"{ziel}: {len(y) / SR:.2f} s")
    return len(y) / SR


def main(a):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(a) < 2:
        raise SystemExit(__doc__)
    projekt, befehl, rest = a[0], a[1], a[2:]
    if befehl == "erzeuge":
        opt = {"--varianten": "3", "--modell": MUSIK_MODELL}
        pos = []
        it = iter(rest)
        for x in it:
            if x in opt:
                opt[x] = next(it)
            else:
                pos.append(x)
        erzeuge(projekt, pos[0], int(opt["--varianten"]), opt["--modell"])
    elif befehl == "pruefe":
        pruefe(projekt, rest)
    elif befehl == "analyse":
        analyse(rest[0], *map(float, rest[1:5]))
    elif befehl == "schnitt":
        schnitt(rest[0], float(rest[1]), float(rest[2]), rest[3], int(rest[4]) if len(rest) > 4 else 120)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
