"""Music bed for the one-off: generate variants (paid), check them for voices (paid), cut on the beat (local).

  python -X utf8 music.py <project> generate <prompt.txt> [--variants 3] [--model M]
        -> assets\\music\\<prompt>_v<k>.wav (seed k) + .json (hash over prompt, model, seed); the prompt needs a
           time structure ("[0:00–0:04] ..."). Reused only with the same hash; otherwise generated anew, the old
           file stays as <prompt>_v<k>.<old hash>.wav
  python -X utf8 music.py <project> check <file> [<file> ...]
        -> each file with two transcription models, each in English and German; recognised words = suspected voice,
           words from two different models = confirmed_voice;
           result in assets\\music\\check.json
  python -X utf8 music.py <project> analyze <file> <from_s> <to_s> <min_s> <max_s>    (librosa)
        -> cut pairs on beats in the window, sorted by similarity
  python -X utf8 music.py <project> cut <file> <t1> <t2> <target.wav> [xfade_ms]   (numpy)
        -> cut out t1..t2, equal-power crossfade, 48 kHz

Paid calls go through orc.Client with the script's budget_usd and land in costs.jsonl.
Default models below; the check deliberately uses two different models (one likes to hallucinate text on music).
"""
import hashlib, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orc  # noqa: E402

MUSIC_MODEL = "google/lyria-3-pro-preview"
CHECK_MODELS = ["openai/whisper-large-v3", "deepgram/nova-3"]
SR = 48000
TIME_STRUCTURE = re.compile(r"\[\s*\d+:\d{2}")


def _script(project):
    with open(os.path.join(project, "script.json"), encoding="utf-8") as f:
        return json.load(f)


def client(project):
    return orc.Client(project, _script(project).get("budget_usd"))


def generation_hash(prompt, model, seed):
    return hashlib.sha256(json.dumps({"prompt": prompt, "model": model, "seed": seed}, ensure_ascii=False,
                                     sort_keys=True).encode("utf-8")).hexdigest()[:16]


def _read(p):
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def set_aside(path, tag):
    """<stem>.<tag><ext> next to it (never overwrite, never delete); with a counter if the name is taken."""
    stem, ext = os.path.splitext(path)
    target, n = f"{stem}.{tag}{ext}", 1
    while os.path.exists(target):
        target, n = f"{stem}.{tag}-{n}{ext}", n + 1
    os.replace(path, target)
    return target


MIN_DURATION_S = 1.0     # shorter, a generated music or sample file counts as implausible


def audio_duration(path):
    """Duration of the decoded audio stream in seconds (not the container duration), None without a decodable audio stream.
    Checks new files and existing cache entries the same way."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                       capture_output=True)
    return len(r.stdout) / 16000 if r.returncode == 0 and r.stdout else None


def generate(project, prompt_file, variants=3, model=MUSIC_MODEL):
    with open(prompt_file, encoding="utf-8") as f:
        prompt = f.read().strip()
    if not TIME_STRUCTURE.search(prompt):
        raise SystemExit("The music prompt needs a time structure like '[0:00–0:04] ...' (without it, variants failed "
                         "because of a pulse in the intro, an abrupt ending or a too loud start)")
    c = client(project)
    target = os.path.join(project, "assets", "music")
    os.makedirs(target, exist_ok=True)
    name = os.path.splitext(os.path.basename(prompt_file))[0]
    files = []
    for k in range(1, int(variants) + 1):
        out = os.path.join(target, f"{name}_v{k}.wav")
        sidecar = out[:-4] + ".json"
        h = generation_hash(prompt, model, k)
        old = _read(sidecar)
        hit = os.path.exists(out) and old.get("hash") == h
        if hit and (audio_duration(out) or 0) >= MIN_DURATION_S:     # check the cache entry before reusing it
            print(f"{out}: present (same prompt, same model, same seed), skipped")
            files.append(out)
            continue
        if os.path.exists(out):              # generated differently or broken: leave it, tag in the name
            tag = "broken" if hit else (old.get("hash") or "old")[:8]
            print(f"{out}: {'not decodable or too short' if hit else 'prompt/model/seed changed'}, "
                  f"old file -> {set_aside(out, tag)}")
            if os.path.exists(sidecar):
                set_aside(sidecar, tag)
        audio, text, gid, cost = c.chat_audio_stream(model, prompt, kind="music", note=f"music {name} v{k}", seed=k)
        if not audio:
            raise SystemExit(f"Variant {k}: no audio data received (text: {text[:200]!r})")
        new = out[:-4] + ".new.wav"          # only after the check under the final name
        with open(new, "wb") as f:
            f.write(audio)
        duration = audio_duration(new)
        if duration is None or duration < MIN_DURATION_S:
            raise SystemExit(f"Variant {k}: audio not decodable or too short ({duration} s, {len(audio)} bytes); "
                             f"kept as {set_aside(new, 'broken')}, no cache entry")
        os.replace(new, out)
        with open(sidecar, "w", encoding="utf-8") as f:
            json.dump({"hash": h, "model": model, "seed": k, "prompt": prompt}, f, ensure_ascii=False, indent=1)
        print(f"{out}: {len(audio)} bytes, cost {cost}")
        files.append(out)
    print("Ledger: " + orc.costs_text(c.costs()))
    return files


def check(project, files, languages=("en", "de"), models=CHECK_MODELS):
    c = client(project)
    result = {}
    for file in files:
        tmp = os.path.join(project, "out", "_build", os.path.splitext(os.path.basename(file))[0] + "_check16k.wav")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", file, "-ac", "1", "-ar", "16000", tmp], check=True)
        r = {}
        for m in models:
            for lang in languages:
                d = c.stt(m, tmp, language=lang, verbose=False, note=f"voice check {os.path.basename(file)} {lang}")
                r[f"{m}|{lang}"] = (d.get("text") or "").strip()
        words = {k: v for k, v in r.items() if re.search(r"[^\W\d_]{2,}", v)}
        confirmed = len({k.split("|")[0] for k in words}) >= 2     # two different models heard words
        result[os.path.basename(file)] = {"transcripts": r, "suspected_voice": bool(words),
                                          "confirmed_voice": confirmed,
                                          "note": "words recognised: listen (false alarm possible)" if words else ""}
        print(os.path.basename(file), ("voice CONFIRMED (two models)" if confirmed else "SUSPECTED voice")
              if words else "no words recognised", words or "")
    path = os.path.join(project, "assets", "music", "check.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    return result


def _load(p):
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def analyze(file, start, end, cmin, cmax, top=12):
    """Cut pairs (t1 < t2) on beats in the window: sound after t1 similar to after t2, and similar before (chroma + MFCC)."""
    try:
        import librosa
        import numpy as np
    except ImportError:
        raise SystemExit(f"analyze needs librosa: \"{sys.executable}\" -m pip install librosa") from None
    y = _load(file).mean(1)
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

    bt = [float(b) for b in beats if start <= b <= end]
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
    print("Tempo", np.round(tempo, 1), "beats in the window:", [round(b, 2) for b in bt])
    for r in res[:top]:
        print("score %.4f  t1 %.3f  t2 %.3f  length %.3f" % r)
    return res


def cut(file, t1, t2, target, xfade_ms=120):
    """Cuts out t1..t2, equal-power crossfade over xfade_ms."""
    import numpy as np
    st = _load(file)
    n = int(xfade_ms / 1000 * SR)
    i1, i2 = int(t1 * SR), int(t2 * SR)
    a, b = st[:i1 + n // 2], st[i2 - n // 2:]
    w = np.linspace(0, 1, n)[:, None]
    mixed = a[-n:] * np.cos(w * np.pi / 2) + b[:n] * np.sin(w * np.pi / 2)
    y = np.concatenate([a[:-n], mixed, b[n:]])
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", target],
                   input=y.astype(np.float32).tobytes(), check=True)
    print(f"{target}: {len(y) / SR:.2f} s")
    return len(y) / SR


def main(a):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(a) < 2:
        raise SystemExit(__doc__)
    project, command, rest = a[0], a[1], a[2:]
    if command == "generate":
        opt = {"--variants": "3", "--model": MUSIC_MODEL}
        pos = []
        it = iter(rest)
        for x in it:
            if x in opt:
                opt[x] = next(it)
            else:
                pos.append(x)
        generate(project, pos[0], int(opt["--variants"]), opt["--model"])
    elif command == "check":
        check(project, rest)
    elif command == "analyze":
        analyze(rest[0], *map(float, rest[1:5]))
    elif command == "cut":
        cut(rest[0], float(rest[1]), float(rest[2]), rest[3], int(rest[4]) if len(rest) > 4 else 120)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
