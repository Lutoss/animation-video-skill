"""Voice samples: the same sentence with several voices, with direction profile and models from the script; measures the tempo.

  python -X utf8 voice_samples.py <project> <Voice> [<Voice> ...] [--text "sentence"]
        -> <project>\\voice_samples\\<Voice>.wav and measurement.json (duration, words per minute, deviation from the
           target tempo, transcript, comparison, pitch if praat-parselmouth is there)
Existing samples are reused only if text, models, prompt and voice are the same (hash in measurement.json);\notherwise generated anew, the old file stays as <Voice>.<old hash>.wav (entry under "old").\nTwo paid calls per voice.
"""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orc, sound  # noqa: E402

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


def sample_hash(text, cfg, prompt, voice):
    """What determines the sample: text, both models, finished prompt (direction, pronunciation, tempo) and voice."""
    return hashlib.sha256(json.dumps({"text": text, "tts": cfg["tts_model"], "stt": cfg["stt_model"], "prompt": prompt,
                                      "voice": voice}, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def header(meas):
    """The text per voice is what counts; "text" in the header only if all entries have the same text."""
    texts = {e.get("text") for e in meas["voices"].values()}
    if len(texts) == 1 and None not in texts:
        meas["text"] = texts.pop()
    else:
        meas.pop("text", None)
    return meas


def samples(project, voices, text=None):
    d = sound.load(project)
    cfg, lang = sound.sound_cfg(d), sound.language(d)
    text = text or TEXT.get(lang) or TEXT["en"]
    seg = {"id": "sample", "text": text, "mood": "calm, explaining"}
    out = os.path.join(project, "voice_samples")
    os.makedirs(out, exist_ok=True)
    mp = os.path.join(out, "measurement.json")
    meas = sound.read_json(mp) if os.path.exists(mp) else {"text": text, "voices": {}}
    c = orc.Client(project, d.get("budget_usd"))
    nw = sound.word_count(seg, lang)
    for v in voices:
        wav = os.path.join(out, f"{v}.wav")
        pr = sound.prompt(project, dict(d, voice=v), seg)
        h = sample_hash(text, cfg, pr, v)
        old = meas["voices"].get(v) or {}
        if os.path.exists(wav) and old.get("hash") == h:
            print(f"{v}: present"); continue
        if os.path.exists(wav):              # generated differently: leave it, with the old hash in the name
            import music
            moved = music.set_aside(wav, (old.get("hash") or "old")[:8])
            if old:
                meas.setdefault("old", []).append(dict(old, file=os.path.basename(moved)))
            print(f"{v}: text/model/direction changed, old sample -> {moved}")
        pcm, _, _ = c.tts(cfg["tts_model"], pr, v, note=f"voice sample {v}")
        raw = os.path.join(out, f"_{v}.pcm")
        with open(raw, "wb") as f:
            f.write(pcm)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(sound.SR_TAKE), "-ac", "1", "-i", raw, "-af",
                        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.06,areverse",
                        "-c:a", "pcm_s16le", wav[:-4] + ".new.wav"], check=True)
        os.replace(raw, raw + ".old")               # do not delete raw data; the next sample overwrites it
        import music
        new = wav[:-4] + ".new.wav"

        def check_new():                          # only after the check under the final name
            duration = music.audio_duration(new)
            if duration is None or duration < music.MIN_DURATION_S:
                raise SystemExit(f"{v}: sample not decodable or too short ({duration} s); kept as "
                                 f"{music.set_aside(new, 'broken')}, no entry in measurement.json")
        check_new()                               # before the paid transcription
        tr = c.stt(cfg["stt_model"], new, language=lang, note=f"voice sample {v} check")
        r = sound.compare_detail([text], tr.get("text") or "", lang)
        state, diff = r["status"], r["diff"]
        cut = sound.trim_overrun(new, tr, r["ops"][0]["heard_at"], lang) if state == "overrun" else None
        if cut is not None:
            check_new()                           # the trimmed, finished file
        elif state == "overrun":                  # no separable word boundary to cut at (sound.trim_overrun)
            state = "mismatch (overrun without a separable word boundary)"
        os.replace(new, wav)
        D = sound.dur(wav)
        tempo = sound.check_tempo(v, nw, D, cfg)
        meas["voices"][v] = {"file": f"{v}.wav", "hash": h, "text": text, "duration_s": round(D, 2), "words": nw, "wpm": tempo["wpm"],
                             "target_wpm": tempo["target_wpm"], "deviation": tempo["deviation"], "f0_median_hz": f0_median(wav),
                             "transcript": (tr.get("text") or "").strip(), "comparison": state, "differences": diff,
                             "trimmed_at_s": cut}
        print(v, json.dumps(meas["voices"][v], ensure_ascii=False))
        sound.write_json(mp, header(meas))
    print("Ledger: " + orc.costs_text(c.costs()))
    return meas


def main(a):
    sys.stdout.reconfigure(encoding="utf-8")
    text = None
    if "--text" in a:
        i = a.index("--text")
        text = a[i + 1]
        a = a[:i] + a[i + 2:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    samples(a[0], a[1:], text)


if __name__ == "__main__":
    main(sys.argv[1:])
