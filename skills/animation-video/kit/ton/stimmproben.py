"""Stimmproben: derselbe Satz mit mehreren Stimmen, mit Regieprofil und Modellen aus dem Drehbuch; misst das Tempo.

  python -X utf8 stimmproben.py <projekt> <Stimme> [<Stimme> ...] [--text "Satz"]
        -> <projekt>\\stimmproben\\<Stimme>.wav und messung.json (Dauer, Wörter je Minute, Abweichung vom Zieltempo,
           Transkript, Vergleich, Tonhöhe falls praat-parselmouth da ist)
Vorhandene Proben werden nur wiederverwendet, wenn Text, Modelle, Prompt und Stimme gleich sind (Hash in messung.json);\nsonst neu erzeugt, die alte Datei bleibt als <Stimme>.<alter Hash>.wav liegen (Eintrag unter "alt").\nZwei bezahlte Aufrufe je Stimme.
"""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orc, ton  # noqa: E402

TEXT = {"de": "In diesem Film geht es um einen Gedanken, der einfacher ist, als er zuerst klingt. Wir sehen uns an, "
              "was sich für dich ändert, und erst danach, wie es technisch funktioniert.",
        "en": "This film is about an idea that is simpler than it first sounds. We look at what changes for you "
              "first, and only then at how it works technically."}


def f0_median(wav):
    try:
        import numpy as np
        import parselmouth
    except ImportError:
        return None
    f = parselmouth.Sound(wav).to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=400).selected_array["frequency"]
    f = f[f > 0]
    return round(float(np.median(f)), 1) if len(f) else None


def proben_hash(text, cfg, prompt, stimme):
    """Was die Probe bestimmt: Text, beide Modelle, fertiger Prompt (Regie, Aussprache, Tempo) und Stimme."""
    return hashlib.sha256(json.dumps({"text": text, "tts": cfg["tts_modell"], "stt": cfg["stt_modell"], "prompt": prompt,
                                      "stimme": stimme}, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def kopf(mess):
    """Maßgeblich ist der Text je Stimme; "text" im Kopf nur, wenn alle Einträge denselben Text haben."""
    texte = {e.get("text") for e in mess["stimmen"].values()}
    if len(texte) == 1 and None not in texte:
        mess["text"] = texte.pop()
    else:
        mess.pop("text", None)
    return mess


def proben(projekt, stimmen, text=None):
    d = ton.lade(projekt)
    cfg, spr = ton.ton_cfg(d), ton.sprache(d)
    text = text or TEXT.get(spr) or TEXT["en"]
    seg = {"id": "probe", "text": text, "stimmung": "calm, explaining"}
    out = os.path.join(projekt, "stimmproben")
    os.makedirs(out, exist_ok=True)
    mp = os.path.join(out, "messung.json")
    mess = ton.lies_json(mp) if os.path.exists(mp) else {"text": text, "stimmen": {}}
    c = orc.Client(projekt, d.get("budget_usd"))
    nw = ton.wortzahl(seg, spr)
    for st in stimmen:
        wav = os.path.join(out, f"{st}.wav")
        pr = ton.prompt(projekt, dict(d, stimme=st), seg)
        h = proben_hash(text, cfg, pr, st)
        alt = mess["stimmen"].get(st) or {}
        if os.path.exists(wav) and alt.get("hash") == h:
            print(f"{st}: vorhanden"); continue
        if os.path.exists(wav):              # anders erzeugt: liegen lassen, mit altem Hash im Namen
            import musik
            neu = musik.beiseite(wav, (alt.get("hash") or "alt")[:8])
            if alt:
                mess.setdefault("alt", []).append(dict(alt, datei=os.path.basename(neu)))
            print(f"{st}: Text/Modell/Regie geändert, alte Probe -> {neu}")
        pcm, _, _ = c.tts(cfg["tts_modell"], pr, st, note=f"stimmprobe {st}")
        roh = os.path.join(out, f"_{st}.pcm")
        with open(roh, "wb") as f:
            f.write(pcm)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(ton.SR_TAKE), "-ac", "1", "-i", roh, "-af",
                        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.06,areverse",
                        "-c:a", "pcm_s16le", wav[:-4] + ".neu.wav"], check=True)
        os.replace(roh, roh + ".alt")               # Rohdaten nicht löschen; die nächste Probe überschreibt sie
        import musik
        neu = wav[:-4] + ".neu.wav"

        def pruefe_neu():                         # erst nach der Prüfung unter dem fertigen Namen
            dauer = musik.audio_dauer(neu)
            if dauer is None or dauer < musik.MIN_DAUER_S:
                raise SystemExit(f"{st}: Probe nicht dekodierbar oder zu kurz ({dauer} s); liegt als "
                                 f"{musik.beiseite(neu, 'defekt')}, kein Eintrag in messung.json")
        pruefe_neu()                              # vor der bezahlten Transkription
        tr = c.stt(cfg["stt_modell"], neu, language=spr, note=f"stimmprobe {st} prüfung")
        status, diff, soll = ton.vergleiche([text], tr.get("text") or "", spr)
        cut = ton.kuerze_ueberlauf(neu, tr, soll, spr) if status == "ueberlauf" else None
        if cut is not None:
            pruefe_neu()                          # die gekürzte, fertige Datei
        os.replace(neu, wav)
        D = ton.dur(wav)
        tempo = ton.pruefe_tempo(st, nw, D, cfg)
        mess["stimmen"][st] = {"datei": f"{st}.wav", "hash": h, "text": text, "dauer_s": round(D, 2), "woerter": nw, "wpm": tempo["wpm"],
                               "ziel_wpm": tempo["ziel_wpm"], "abweichung": tempo["abweichung"], "f0_median_hz": f0_median(wav),
                               "transkript": (tr.get("text") or "").strip(), "vergleich": status, "abweichungen": diff,
                               "gekuerzt_bei_s": cut}
        print(st, json.dumps(mess["stimmen"][st], ensure_ascii=False))
        ton.schreibe_json(mp, kopf(mess))
    print("Protokoll: " + orc.kostentext(c.kosten()))
    return mess


def main(a):
    sys.stdout.reconfigure(encoding="utf-8")
    text = None
    if "--text" in a:
        i = a.index("--text")
        text = a[i + 1]
        a = a[:i] + a[i + 2:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    proben(a[0], a[1:], text)


if __name__ == "__main__":
    main(sys.argv[1:])
