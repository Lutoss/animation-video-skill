"""Mischung für das Einzelstück: Musikbett mit Absenkung unter Sprache und Geräusche an Marken. Braucht numpy.

Absenkung ohne Pumpen (aus den Werbevideos): kein pegelabhängiges Ducking, sondern eine Sprachmaske.
- Sprechblöcke = gesprochene Segmente; Pausen kürzer als BRUECKE werden überbrückt (bleiben abgesenkt).
- Je Sprechblock eine feste Verstärkung, sodass das Bett abstand_db unter der Stimme liegt (RMS über die
  gesprochenen Segmente des Blocks); je Pause eine feste Verstärkung auf pause_abstand_db unter der Stimme.
- Absenken beginnt VORLAUF s vor dem Sprechbeginn und ist ABSENKEN s später fertig (50 ms vor dem ersten Wort),
  Halten HALTEN s nach dem Sprechende, dann weiches Erholen über ERHOLEN s (Kosinusrampen in dB).
- Lange weiche Kosinus-Ausblende am Ende (musik.ausblende, Standard 3,5 s).
Geräusche (sfx) liegen pegel_db unter der Stimme (Standard -12, höchstens -3), unter Sprache weitere 6 dB tiefer.
"""
import os, subprocess, sys

try:
    import numpy as np
except ImportError:
    raise SystemExit(f"Für Musik und SFX fehlt numpy. Installieren mit: \"{sys.executable}\" -m pip install numpy "
                     "(oder ton.py mit C:\\Python314\\python.exe starten)") from None

SR = 48000
VORLAUF, ABSENKEN, HALTEN, ERHOLEN = 0.35, 0.30, 0.20, 0.80
BRUECKE = 1.4            # >= HALTEN + ERHOLEN + VORLAUF, damit sich Rampen nie überlappen
STANDARD = {"einsatz": 0.0, "abstand_db": 12.0, "pause_abstand_db": 5.0, "ausblende": 3.5}


class Abbruch(SystemExit):
    pass


def lade(pfad, ch):
    if not os.path.isfile(pfad):
        raise Abbruch(f"Audiodatei fehlt: {pfad}")
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", pfad, "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, ch).astype(np.float64)


def schreibe(pfad, x):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", str(x.shape[1]), "-i", "-",
                    "-c:a", "pcm_f32le", pfad], input=x.astype(np.float32).tobytes(), check=True)


def rms_db(x):
    x = np.asarray(x)
    if x.size == 0:
        return float("-inf")
    return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-20))


def maske(N, spans):
    m = np.zeros(N, bool)
    for a, b in spans:
        m[max(0, int(a * SR)):max(0, int(b * SR))] = True
    return m


def zeitpunkt(wert, marken, wofuer):
    if isinstance(wert, str):
        if wert not in marken:
            raise Abbruch(f"{wofuer}: Marke '{wert}' gibt es in der Zeitleiste nicht")
        return float(marken[wert])
    return float(wert)


def rampe(g, t, x, laenge, g0, g1):
    i = (t >= x) & (t < x + laenge)
    u = (t[i] - x) / laenge
    g[i] = g0 + (g1 - g0) * (0.5 - 0.5 * np.cos(np.pi * u))


def mische(projekt, d, tl, stimme_wav, out_vormischung, out_bett, warnungen):
    total = float(tl["total"])
    N = int(round(total * SR))
    t = np.arange(N) / SR
    voice = np.zeros(N)
    v = lade(stimme_wav, 1)[:, 0]
    voice[:min(N, len(v))] = v[:N]
    sp = [(s["start"], s["end"]) for s in tl["segmente"] if not s["stumm"]]
    sprache = maske(N, sp)
    ohne_stimme = not sprache.any()          # Film nur mit Musik/SFX: keine Absenkung, Bezug ist das Bett selbst
    V = rms_db(voice[sprache]) if not ohne_stimme else None
    bett = np.zeros((N, 2))
    info = {"abstand_eingestellt_db": None, "abstand_sprache_db": None, "abstand_pause_db": None, "pause_gemessen_s": 0.0,
            "musik": None, "sfx": []}

    bloecke = []                                   # überbrückte Sprechblöcke [(a, b, [spans])]
    for a, b in sp:
        if bloecke and a - bloecke[-1][1] < BRUECKE:
            bloecke[-1][1] = b; bloecke[-1][2].append((a, b))
        else:
            bloecke.append([a, b, [(a, b)]])

    m = dict(STANDARD)
    m.update(d.get("musik") or {})
    pause_maske = np.zeros(N, bool)
    blende = np.ones(N)
    if d.get("musik"):
        if not m.get("datei"):
            raise Abbruch("musik.datei fehlt im Drehbuch")
        einsatz = zeitpunkt(m["einsatz"], tl["marken"], "musik.einsatz")
        roh = lade(os.path.join(projekt, m["datei"]), 2)
        mus = np.zeros((N, 2))
        i0 = max(0, int(einsatz * SR))
        L = max(0, min(len(roh), N - i0))
        mus[i0:i0 + L] = roh[:L]
        k = min(L, int(0.02 * SR))
        mus[i0:i0 + k] *= np.linspace(0, 1, k)[:, None]            # Klickschutz am Einsatz
        hat_musik = np.zeros(N, bool); hat_musik[i0:i0 + L] = True
        abstand, pabstand = float(m["abstand_db"]), float(m["pause_abstand_db"])

        def verst(sel, ziel):
            M = rms_db(mus[sel & hat_musik])
            return 0.0 if ohne_stimme or M < -90 else float(np.clip(V - ziel - M, -60, 20))
        # Bereiche: Pause, Sprechblock (mit Vorlauf und Halten), Pause, ...
        bereiche, x = [], 0.0
        for a, b, spans in bloecke:
            s0, s1 = max(0.0, a - VORLAUF), min(total, b + HALTEN)
            if s0 > x:
                bereiche.append(("pause", x, s0, None))
            bereiche.append(("sprache", s0, s1, spans))
            x = s1
        if x < total:
            bereiche.append(("pause", x, total, None))
        g = np.zeros(N)
        werte = []
        for art, a, b, spans in bereiche:
            sel = maske(N, spans) if art == "sprache" else maske(N, [(a, b)])
            gv = verst(sel, abstand if art == "sprache" else pabstand)
            g[int(a * SR):int(b * SR)] = gv
            werte.append((art, a, b, gv))
        for (art0, _, _, g0), (art1, a1, b1, g1) in zip(werte, werte[1:]):
            rampe(g, t, a1, ABSENKEN if art1 == "sprache" else ERHOLEN, g0, g1)
            if art1 == "pause":           # messbare Pause: nach dem Erholen, vor dem nächsten Vorlauf
                pause_maske |= maske(N, [(a1 + ERHOLEN, b1)])
        if werte and werte[0][0] == "pause":
            pause_maske |= maske(N, [(werte[0][1], werte[0][2])])
        aus = float(m["ausblende"])
        if aus > 0:
            blende = 0.5 - 0.5 * np.cos(np.pi * np.clip((total - t) / aus, 0, 1))
            pause_maske &= t < total - aus
        pause_maske &= hat_musik & (t >= einsatz + 0.1)
        bett += mus * (10 ** (g / 20) * blende)[:, None]
        if ohne_stimme:
            V = rms_db(mus[hat_musik])         # Bezug für Geräuschpegel
        info["abstand_eingestellt_db"] = abstand
        info["musik"] = {"datei": m["datei"], "einsatz_s": round(einsatz, 3), "abstand_db": abstand,
                         "pause_abstand_db": pabstand, "ausblende_s": aus,
                         "bereiche": [{"art": w[0], "von": round(w[1], 3), "bis": round(w[2], 3),
                                       "verstaerkung_db": round(w[3], 2)} for w in werte]}

    if V is None:
        V = -20.0                              # weder Stimme noch Musik: Geräusche relativ zu -20 dBFS
    for e in d.get("sfx") or []:
        if not e.get("datei"):
            raise Abbruch("sfx-Eintrag ohne datei")
        if "marke" in e:
            t0 = zeitpunkt(e["marke"], tl["marken"], f"sfx {e['datei']}")
        elif "zeit" in e:
            t0 = float(e["zeit"])
        else:
            raise Abbruch(f"sfx {e['datei']}: 'marke' oder 'zeit' fehlt")
        t0 += float(e.get("versatz", 0.0))
        x = lade(os.path.join(projekt, e["datei"]), 2)
        pegel = float(e.get("pegel_db", -12.0))
        if pegel > -3:
            warn = f"sfx {e['datei']}: pegel_db {pegel} über -3, auf -3 begrenzt (Geräusche liegen unter der Stimme)"
            print("WARNUNG: " + warn, file=sys.stderr); warnungen.append(warn); pegel = -3.0
        i0 = int(max(0.0, t0) * SR)
        n = max(0, min(len(x), N - i0))
        unter = bool(sprache[i0:i0 + n].any())
        ziel = V + pegel - (6.0 if unter else 0.0)
        x = x[:n] * 10 ** ((ziel - rms_db(x[:n])) / 20) if n else x[:0]
        bett[i0:i0 + n] += x * blende[i0:i0 + n, None]
        info["sfx"].append({"datei": e["datei"], "start_s": round(i0 / SR, 3), "pegel_unter_stimme_db": round(V - ziel, 1),
                            "unter_sprache": unter})

    vor = bett + voice[:, None]
    pk = float(np.abs(vor).max())
    if pk > 0.98:
        vor *= 0.98 / pk                       # nur gemeinsam skaliert, Abstände bleiben
    schreibe(out_vormischung, vor)
    schreibe(out_bett, bett)                   # unskaliert wie stimme.wav, damit Abstände nachmessbar sind
    B_sp = rms_db(bett[sprache])
    info["abstand_sprache_db"] = round(V - B_sp, 2) if np.isfinite(B_sp) else None
    if pause_maske.sum() >= 0.5 * SR and not ohne_stimme:
        info["abstand_pause_db"] = round(V - rms_db(bett[pause_maske]), 2)
        info["pause_gemessen_s"] = round(pause_maske.sum() / SR, 2)
    info["stimme_rms_db"] = None if ohne_stimme else round(V, 2)
    soll = info["abstand_eingestellt_db"]
    if soll is not None and info["abstand_sprache_db"] is not None and abs(info["abstand_sprache_db"] - soll) > 1.5:
        w = f"Bett liegt {info['abstand_sprache_db']} dB unter der Stimme, eingestellt {soll} dB"
        print("WARNUNG: " + w, file=sys.stderr); warnungen.append(w)
    return info
