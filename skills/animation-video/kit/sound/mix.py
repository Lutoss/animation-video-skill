"""Mix for the one-off: music bed ducked under speech and sound effects at markers. Needs numpy.

Ducking without pumping (from the promo videos): no level-dependent ducking but a speech mask.
- Speech blocks = spoken segments; pauses shorter than BRIDGE are bridged (stay ducked).
- Per speech block one fixed gain so the bed sits gap_db below the voice (RMS over the
  block's spoken segments); per pause one fixed gain at pause_gap_db below the voice.
- Ducking starts LEAD s before the speech starts and is done DUCK s later (50 ms before the first word),
  holds HOLD s after the speech ends, then recovers softly over RECOVER s (cosine ramps in dB).
- Long soft cosine fade at the end (music.fade_out, default 3.5 s).
Sound effects (sfx) sit level_db below the voice (default -12, at most -3), a further 6 dB lower under speech.
"""
import os, subprocess, sys

try:
    import numpy as np
except ImportError:
    raise SystemExit(f"Music and SFX need numpy. Install with: \"{sys.executable}\" -m pip install numpy "
                     "(or start sound.py with C:\\Python314\\python.exe)") from None

SR = 48000
LEAD, DUCK, HOLD, RECOVER = 0.35, 0.30, 0.20, 0.80
BRIDGE = 1.4             # >= HOLD + RECOVER + LEAD, so ramps never overlap
DEFAULTS = {"start": 0.0, "gap_db": 12.0, "pause_gap_db": 5.0, "fade_out": 3.5}


class Aborted(SystemExit):
    pass


def load(path, ch):
    if not os.path.isfile(path):
        raise Aborted(f"Audio file missing: {path}")
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, ch).astype(np.float64)


def write(path, x):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", str(x.shape[1]), "-i", "-",
                    "-c:a", "pcm_f32le", path], input=x.astype(np.float32).tobytes(), check=True)


def rms_db(x):
    x = np.asarray(x)
    if x.size == 0:
        return float("-inf")
    return float(10 * np.log10(np.mean(x.astype(np.float64) ** 2) + 1e-20))


def mask(N, spans):
    m = np.zeros(N, bool)
    for a, b in spans:
        m[max(0, int(a * SR)):max(0, int(b * SR))] = True
    return m


def time_point(value, markers, what):
    if isinstance(value, str):
        if value not in markers:
            raise Aborted(f"{what}: marker '{value}' does not exist in the timeline")
        return float(markers[value])
    return float(value)


def ramp(g, t, x, length, g0, g1):
    i = (t >= x) & (t < x + length)
    u = (t[i] - x) / length
    g[i] = g0 + (g1 - g0) * (0.5 - 0.5 * np.cos(np.pi * u))


def mix(project, d, tl, voice_wav, out_premix, out_bed, warnings):
    total = float(tl["total"])
    N = int(round(total * SR))
    t = np.arange(N) / SR
    voice = np.zeros(N)
    v = load(voice_wav, 1)[:, 0]
    voice[:min(N, len(v))] = v[:N]
    sp = [(s["start"], s["end"]) for s in tl["segments"] if not s["silent"]]
    speech = mask(N, sp)
    no_voice = not speech.any()              # film with music/SFX only: no ducking, the bed itself is the reference
    V = rms_db(voice[speech]) if not no_voice else None
    bed = np.zeros((N, 2))
    info = {"gap_set_db": None, "gap_speech_db": None, "gap_pause_db": None, "pause_measured_s": 0.0,
            "music": None, "sfx": []}

    blocks = []                                    # bridged speech blocks [(a, b, [spans])]
    for a, b in sp:
        if blocks and a - blocks[-1][1] < BRIDGE:
            blocks[-1][1] = b; blocks[-1][2].append((a, b))
        else:
            blocks.append([a, b, [(a, b)]])

    m = dict(DEFAULTS)
    m.update(d.get("music") or {})
    pause_mask = np.zeros(N, bool)
    fade = np.ones(N)
    if d.get("music"):
        if not m.get("file"):
            raise Aborted("music.file missing in the script")
        start = time_point(m["start"], tl["markers"], "music.start")
        raw = load(os.path.join(project, m["file"]), 2)
        mus = np.zeros((N, 2))
        i0 = max(0, int(start * SR))
        L = max(0, min(len(raw), N - i0))
        mus[i0:i0 + L] = raw[:L]
        k = min(L, int(0.02 * SR))
        mus[i0:i0 + k] *= np.linspace(0, 1, k)[:, None]            # click guard at the start
        has_music = np.zeros(N, bool); has_music[i0:i0 + L] = True
        gap, pgap = float(m["gap_db"]), float(m["pause_gap_db"])

        def gain(sel, target):
            M = rms_db(mus[sel & has_music])
            return 0.0 if no_voice or M < -90 else float(np.clip(V - target - M, -60, 20))
        # regions: pause, speech block (with lead and hold), pause, ...
        regions, x = [], 0.0
        for a, b, spans in blocks:
            s0, s1 = max(0.0, a - LEAD), min(total, b + HOLD)
            if s0 > x:
                regions.append(("pause", x, s0, None))
            regions.append(("speech", s0, s1, spans))
            x = s1
        if x < total:
            regions.append(("pause", x, total, None))
        g = np.zeros(N)
        values = []
        for kind, a, b, spans in regions:
            sel = mask(N, spans) if kind == "speech" else mask(N, [(a, b)])
            gv = gain(sel, gap if kind == "speech" else pgap)
            g[int(a * SR):int(b * SR)] = gv
            values.append((kind, a, b, gv))
        for (kind0, _, _, g0), (kind1, a1, b1, g1) in zip(values, values[1:]):
            ramp(g, t, a1, DUCK if kind1 == "speech" else RECOVER, g0, g1)
            if kind1 == "pause":          # measurable pause: after recovering, before the next lead
                pause_mask |= mask(N, [(a1 + RECOVER, b1)])
        if values and values[0][0] == "pause":
            pause_mask |= mask(N, [(values[0][1], values[0][2])])
        out = float(m["fade_out"])
        if out > 0:
            fade = 0.5 - 0.5 * np.cos(np.pi * np.clip((total - t) / out, 0, 1))
            pause_mask &= t < total - out
        pause_mask &= has_music & (t >= start + 0.1)
        bed += mus * (10 ** (g / 20) * fade)[:, None]
        if no_voice:
            V = rms_db(mus[has_music])         # reference for the effect levels
        info["gap_set_db"] = gap
        info["music"] = {"file": m["file"], "start_s": round(start, 3), "gap_db": gap,
                         "pause_gap_db": pgap, "fade_out_s": out,
                         "regions": [{"kind": w[0], "from": round(w[1], 3), "to": round(w[2], 3),
                                      "gain_db": round(w[3], 2)} for w in values]}

    if V is None:
        V = -20.0                              # neither voice nor music: effects relative to -20 dBFS
    for e in d.get("sfx") or []:
        if not e.get("file"):
            raise Aborted("sfx entry without file")
        if "marker" in e:
            t0 = time_point(e["marker"], tl["markers"], f"sfx {e['file']}")
        elif "time" in e:
            t0 = float(e["time"])
        else:
            raise Aborted(f"sfx {e['file']}: 'marker' or 'time' missing")
        t0 += float(e.get("offset", 0.0))
        x = load(os.path.join(project, e["file"]), 2)
        level = float(e.get("level_db", -12.0))
        if level > -3:
            w = f"sfx {e['file']}: level_db {level} above -3, limited to -3 (effects sit below the voice)"
            print("WARNING: " + w, file=sys.stderr); warnings.append(w); level = -3.0
        i0 = int(max(0.0, t0) * SR)
        n = max(0, min(len(x), N - i0))
        under = bool(speech[i0:i0 + n].any())
        target = V + level - (6.0 if under else 0.0)
        x = x[:n] * 10 ** ((target - rms_db(x[:n])) / 20) if n else x[:0]
        bed[i0:i0 + n] += x * fade[i0:i0 + n, None]
        info["sfx"].append({"file": e["file"], "start_s": round(i0 / SR, 3), "level_below_voice_db": round(V - target, 1),
                            "under_speech": under})

    pre = bed + voice[:, None]
    pk = float(np.abs(pre).max())
    if pk > 0.98:
        pre *= 0.98 / pk                       # scaled only together, gaps stay
    write(out_premix, pre)
    write(out_bed, bed)                        # unscaled like voice.wav, so gaps can be re-measured
    B_sp = rms_db(bed[speech])
    info["gap_speech_db"] = round(V - B_sp, 2) if np.isfinite(B_sp) else None
    if pause_mask.sum() >= 0.5 * SR and not no_voice:
        info["gap_pause_db"] = round(V - rms_db(bed[pause_mask]), 2)
        info["pause_measured_s"] = round(pause_mask.sum() / SR, 2)
    info["voice_rms_db"] = None if no_voice else round(V, 2)
    target_gap = info["gap_set_db"]
    if target_gap is not None and info["gap_speech_db"] is not None and abs(info["gap_speech_db"] - target_gap) > 1.5:
        w = f"Bed sits {info['gap_speech_db']} dB below the voice, set to {target_gap} dB"
        print("WARNING: " + w, file=sys.stderr); warnings.append(w)
    return info
