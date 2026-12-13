"""Voice profile: measures speaking tempo, pitch, loudness and timbre per take and reports takes that deviate from the
film's median or from their predecessor by more than the thresholds (warning, no abort). Needs numpy and ffmpeg.

An agent does not listen; what it can say about an even voice is this measurement (2026-12-13).

  measure(path, words) -> {duration_s, speech_time_s, wpm, f0_hz, lufs, centroid_hz, treble_db}
  voice_profile(takes, thresholds) -> {median, spread, takes, warnings}; takes = [{id, file, words, start_s, ...}]
"""
import math, os, re, subprocess, sys

SR = 16000
FRAME = 0.02              # s, energy grid for the speech time
WINDOW, STEP = 0.04, 0.01   # s, pitch and timbre
F0_MIN, F0_MAX = 65.0, 400.0
ACTIVE_DB = 35.0          # a frame counts as spoken if it is at most this far below the loudest
VOICED = 0.6              # normalised autocorrelation from which a frame counts as voiced
SILENCE_DB = -80.0        # loudest 20 ms frame below this (dBFS): take without signal, not compared

# Thresholds (script: sound.voice_profile_*; null = only measure, do not report). Derived on 2026-12-13 from the 26
# takes of three finished films (figures in README.md, "Voice profile"):
DEFAULTS = {
    "voice_profile_pitch_st": 2.0,       # semitones from the median: 24 of 26 takes were below, the halves
                                         # of a single take already 1.2 apart in the median; above only the two extremes
    "voice_profile_tempo": 0.15,         # from the median tempo: 24 of 26 takes were within ±12 %, the other two at −25 %
    "voice_profile_loudness_db": None,   # after the voice chain all takes were within 2.4 LU, no outliers: no threshold
    "voice_profile_timbre": None,        # the centroid varied between the halves of one take as much (90 %: 24 %) as
                                         # between takes: the measure does not separate, only measure
    "voice_profile_jump_st": 3.0,        # between neighbours: above what separates the halves of one take in 90 % of cases (2.95)
    "voice_profile_jump_tempo": 0.15,    # between neighbours, like voice_profile_tempo
}
MIN_TAKES = 3             # below this there is no reliable median


def numpy_available():
    try:
        import numpy  # noqa: F401
        return True
    except ImportError:
        return False


def _load(path):
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).astype(np.float64)


def _lufs(path):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", e)
    return float(i[-1]) if i else None


def measure(path, words):
    """Values of one take. Speech time = first to last frame within ACTIVE_DB below the loudest (edge silence off);
    pitch = median of the fundamental over voiced frames (normalised autocorrelation, window correction after Boersma);
    timbre = median of the spectral centroid and energy above/below 2 kHz (dB) over the spoken frames."""
    import numpy as np
    x = _load(path)
    duration = len(x) / SR
    n = int(FRAME * SR)
    m = len(x) // n
    empty = {"duration_s": round(duration, 3), "speech_time_s": 0.0, "wpm": None, "f0_hz": None, "lufs": None,
             "centroid_hz": None, "treble_db": None}
    if m == 0:                 # shorter than one frame (20 ms): nothing measurable, treated like silence (Codex review 14b)
        return {**empty, "silent": True}
    db = 10 * np.log10(np.mean(x[:m * n].reshape(m, n) ** 2, axis=1) + 1e-12)
    if db.max() < SILENCE_DB:  # no signal: the relative threshold would otherwise find "speech" in the noise of zero (Codex review 14)
        return {**empty, "silent": True}
    active = np.flatnonzero(db > db.max() - ACTIVE_DB)
    speech = (active[-1] - active[0] + 1) * FRAME
    # frames for pitch and timbre
    w, h = int(WINDOW * SR), int(STEP * SR)
    k = 1 + max(0, (len(x) - w) // h)
    idx = np.arange(w)[None, :] + h * np.arange(k)[:, None]
    fr = x[np.minimum(idx, len(x) - 1)]
    level = 10 * np.log10(np.mean(fr ** 2, axis=1) + 1e-12)
    loud = level > level.max() - ACTIVE_DB + 10       # only the stronger part of the speech
    win = np.hanning(w)
    nfft = 1 << (2 * w - 1).bit_length()
    F = np.fft.rfft(fr[loud] * win, nfft)
    ac = np.fft.irfft(np.abs(F) ** 2, nfft)[:, :w]
    acw = np.fft.irfft(np.abs(np.fft.rfft(win, nfft)) ** 2, nfft)[:w]
    r = (ac / np.maximum(ac[:, :1], 1e-12)) / (acw / acw[0])
    lo, hi = int(SR / F0_MAX), int(SR / F0_MIN)
    seg = r[:, lo:hi]
    best = seg.max(axis=1)
    f0 = []
    for row, b in zip(seg, best):
        if b < VOICED:
            continue
        j = int(np.argmax(row >= 0.9 * b))             # smallest lag near the maximum: no octave too low
        while j + 1 < len(row) and row[j + 1] > row[j]:
            j += 1
        if 0 < j < len(row) - 1:                       # parabolic refinement
            a, c, e = row[j - 1], row[j], row[j + 1]
            d = 0.5 * (a - e) / (a - 2 * c + e) if (a - 2 * c + e) != 0 else 0.0
        else:
            d = 0.0
        f0.append(SR / (lo + j + d))
    P = np.abs(np.fft.rfft(fr[loud] * win, w)) ** 2
    fq = np.fft.rfftfreq(w, 1 / SR)
    centroid = np.sum(P * fq, axis=1) / np.maximum(np.sum(P, axis=1), 1e-12)
    upper = P[:, fq >= 2000].sum()
    lower = P[:, (fq >= 80) & (fq < 2000)].sum()
    return {"duration_s": round(duration, 3), "speech_time_s": round(float(speech), 3),
            "wpm": round(float(words / speech * 60), 1) if speech > 0 and words else None,
            "f0_hz": round(float(np.median(f0)), 1) if len(f0) >= 5 else None,
            "lufs": _lufs(path), "centroid_hz": round(float(np.median(centroid)), 0) if len(centroid) else None,
            "treble_db": round(float(10 * np.log10(upper / lower)), 2) if upper > 0 and lower > 0 else None}


def _median(values):
    v = sorted(x for x in values if x is not None)
    if not v:
        return None
    return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2


def _st(a, b):
    return 12 * math.log2(a / b)


def _ts(t):
    m, s = divmod(max(0.0, t or 0.0), 60)
    return f"{int(m)}:{s:04.1f}"


def voice_profile(takes, thresholds=None):
    """takes: [{id, file, words, start_s, mood?, late?}] in film order. Measures every take and compares.
    Returns {median, spread, thresholds, takes, warnings}; without numpy {skipped: reason}."""
    if not numpy_available():
        return {"skipped": f"Voice profile skipped: numpy missing in {sys.executable} "
                           "(start with C:\\Python314\\python.exe)"}
    S = dict(DEFAULTS)
    S.update({k: v for k, v in (thresholds or {}).items() if k in DEFAULTS})
    rows = []
    for t in takes:
        z = {"id": t["id"], "voice": t.get("voice") or "Voice", "start_s": t.get("start_s"), "words": t["words"],
             "mood": t.get("mood"), "late": t.get("late", False)}
        z.update(measure(t["file"], t["words"]))
        rows.append(z)
    # per voice (role) its own median, its own deviation, jump only against the previous take of the same voice (2026-12-13)
    names = list(dict.fromkeys(z["voice"] for z in rows))
    several = len(names) > 1
    voices, warn, notes = {}, [], []
    for z in rows:
        if z.get("silent"):
            z["f0_st"] = None
            notes.append(f"Take {z['id']} (at {_ts(z['start_s'])}): no signal (silence or under 20 ms), not compared")
    for name in names:
        part = _compare([z for z in rows if z["voice"] == name and not z.get("silent")], S, warn, several)
        voices[name] = part
        if not part["compared"]:
            notes.append(f"Voice {name}: {part['takes']} take(s), under {MIN_TAKES} no comparison with the median")
    warn.sort(key=lambda w: (w["metric"].startswith("jump"), w["t"] or 0))
    main = max(names, key=lambda n: voices[n]["takes"]) if names else None
    return {"note": "Voice measured, not listened to.", "thresholds": S,
            "median": voices[main]["median"] if main else {}, "spread": voices[main]["spread"] if main else {},
            "voices": voices, "notes": notes, "takes": rows, "warnings": warn}


def _compare(rows, S, warn, several):
    """Median, spread, deviations and jumps within one voice; warnings are appended to warn."""
    med = {k: _median(z[k] for z in rows) for k in ("wpm", "f0_hz", "lufs", "centroid_hz", "treble_db")}
    med = {k: None if v is None else round(v, 2) for k, v in med.items()}
    for z in rows:
        z["f0_st"] = round(_st(z["f0_hz"], med["f0_hz"]), 2) if z["f0_hz"] and med["f0_hz"] else None
    def span(k):
        v = [z[k] for z in rows if z[k] is not None]
        return [min(v), max(v)] if v else None
    spread = {k: span(k) for k in ("wpm", "f0_st", "lufs", "centroid_hz", "treble_db")}
    def report(z, metric, value, reference, text):
        who = f"voice {z['voice']}, " if several else ""
        warn.append({"take": z["id"], "voice": z["voice"], "metric": metric, "value": value, "reference": reference,
                     "t": z["start_s"], "text": f"Take {z['id']} ({who}at {_ts(z['start_s'])}): {text}"})
    if len(rows) >= MIN_TAKES:
        for z in rows:
            if S["voice_profile_pitch_st"] is not None and z["f0_st"] is not None and abs(z["f0_st"]) > S["voice_profile_pitch_st"]:
                report(z, "pitch", z["f0_hz"], med["f0_hz"], f"pitch {z['f0_hz']} Hz, {z['f0_st']:+.1f} semitones from the median "
                       f"{med['f0_hz']} Hz (threshold ±{S['voice_profile_pitch_st']})")
            if S["voice_profile_tempo"] is not None and z["wpm"] and med["wpm"] and abs(z["wpm"] / med["wpm"] - 1) > S["voice_profile_tempo"]:
                report(z, "tempo", z["wpm"], med["wpm"], f"tempo {z['wpm']} WPM, {z['wpm'] / med['wpm'] - 1:+.0%} from the median "
                       f"{med['wpm']} WPM (threshold ±{S['voice_profile_tempo']:.0%})")
            if S["voice_profile_loudness_db"] is not None and z["lufs"] is not None and med["lufs"] is not None \
                    and abs(z["lufs"] - med["lufs"]) > S["voice_profile_loudness_db"]:
                report(z, "loudness", z["lufs"], med["lufs"], f"loudness {z['lufs']} LUFS, {z['lufs'] - med['lufs']:+.1f} LU from the "
                       f"median {med['lufs']} (threshold ±{S['voice_profile_loudness_db']})")
            if S["voice_profile_timbre"] is not None and z["centroid_hz"] and med["centroid_hz"] \
                    and abs(z["centroid_hz"] / med["centroid_hz"] - 1) > S["voice_profile_timbre"]:
                report(z, "timbre", z["centroid_hz"], med["centroid_hz"], f"timbre (centroid) {z['centroid_hz']:.0f} Hz, "
                       f"{z['centroid_hz'] / med['centroid_hz'] - 1:+.0%} from the median (threshold ±{S['voice_profile_timbre']:.0%})")
    for a, b in zip(rows, rows[1:]):
        if S["voice_profile_jump_st"] is not None and a["f0_hz"] and b["f0_hz"] and abs(_st(b["f0_hz"], a["f0_hz"])) > S["voice_profile_jump_st"]:
            report(b, "jump_pitch", b["f0_hz"], a["f0_hz"], f"pitch jump against {a['id']}: {_st(b['f0_hz'], a['f0_hz']):+.1f} "
                   f"semitones ({a['f0_hz']} → {b['f0_hz']} Hz, threshold ±{S['voice_profile_jump_st']})")
        if S["voice_profile_jump_tempo"] is not None and a["wpm"] and b["wpm"] and abs(b["wpm"] / a["wpm"] - 1) > S["voice_profile_jump_tempo"]:
            report(b, "jump_tempo", b["wpm"], a["wpm"], f"tempo jump against {a['id']}: {b['wpm'] / a['wpm'] - 1:+.0%} "
                   f"({a['wpm']} → {b['wpm']} WPM, threshold ±{S['voice_profile_jump_tempo']:.0%})")
    return {"takes": len(rows), "compared": len(rows) >= MIN_TAKES, "median": med, "spread": spread}


def late_takes(paths, gap_s=1200):
    """Takes from a later round: file times after the first gap above gap_s (default 20 min)."""
    times = sorted((os.path.getmtime(p), p) for p in paths)
    late, before = set(), None
    for t, p in times:
        if before is not None and (late or t - before > gap_s):
            late.add(p)
        before = t
    return late
