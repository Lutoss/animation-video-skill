"""film.py: the one command of the animation-video kit (standard library only, Python 3.12 and 3.14).

  python -X utf8 film.py new <target> [--series] [--no-npm] [--overwrite]   create a project from template\\ (series:
                                                        template\\series\\), copy the tools, npm install
  python -X utf8 tools\\film.py look [--seed N] [--count 3] [--redraw] [--given ground,music]   free: look draw from
                                                        look\\axes.json into look-draw.json; --given: axes the brief fixes
  python -X utf8 tools\\film.py look --choose 1,3                     free: draws the choice among the candidates that carry
  python -X utf8 tools\\film.py preview          free: script, timeline (the finished timeline.json if sound.py status reports
                                                it current, otherwise the estimate of sound.py preview), page check, sheets
  python -X utf8 tools\\film.py check [--page-only]   page check and sheets with the best timeline; final check on an existing MP4 (not with --page-only)
  python -X utf8 tools\\film.py render [--parts N]   checks, parallel rendering, MP4 (+ sound.wav), web version, poster, final check, build.json
  python -X utf8 tools\\film.py sound            sound.py takes (paid, budget in the script) and sound.py assemble
  python -X utf8 tools\\film.py transcript       sound.py transcript (paid): the finished mix against the narration
  python -X utf8 tools\\film.py all              sound, then render
  python -X utf8 tools\\film.py strip <t> [duration]   every frame around t (default 0.5 s) as a strip
  python -X utf8 tools\\film.py crop <t> <x> <y> [width height]   crop at full resolution
  python -X utf8 tools\\film.py balance <mp4> [--every <seconds>] [--json <file>.json]   free: occupied area and centre of gravity of any finished MP4

Project folder: --project <folder>; otherwise the folder above tools\\ (if script.json lies there), otherwise the current directory.
Outputs: out\\film.mp4, film_web.mp4, poster.jpg, build.json; out\\review\\ (sheets, strips, report.md); out\\_build\\ (intermediate files).
Exit: 0 good, 1 check red or aborted with a reason.
"""
import argparse
import hashlib
import itertools
import json
import math
import operator
import os
import random
import re
import secrets
import shutil
import statistics
import subprocess
import sys
import threading
import time
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
RENDER = HERE / "render"
SOUND = HERE / "sound" / "sound.py"
TEMPLATE = HERE / "template"
LOOK = HERE / "look"
LOOK_MIN_DIFFERENT, LOOK_MAX_SAME_REGISTER, LOOK_ATTEMPTS = 5, 3, 20000
LOOK_LOCKED_AXES, LOOK_LOCKED_LAST = ("ground", "type", "music"), 2   # most visible axes: no value of the last two looks
LOOK_REASONS = {"single": "only this one carries the idea", "lukas": "Lukas chose",
                "agent": "agent's decision after the second draw, reasoning in look.md"}
TRANSITIONS = {"cut", "fade", "push", "wipe", "iris", "zoom"}
DIRECTIONS = {"left", "right", "up", "down"}
CHECK_NAMES = {"margin", "overlap", "font_size", "fallback_font", "reading_time", "empty_first_frame", "empty", "still", "words", "leftover", "font_file", "measurable", "canvas_only", "balance", "standing_still"}
CHECK_THRESHOLDS = {"margin", "min_font", "reading_base", "reading_per_word", "visible_from", "empty_max", "still_max", "max_words", "grid", "overlap", "off"}
# allowed ranges of the thresholds (grid: the lower bound is one frame, set from fps)
CHECK_RANGE = {"margin": (0, 0.3, "share of the short frame side"), "min_font": (0.005, 0.2, "share of the short frame side"),
               "reading_base": (0, 10, "seconds"), "reading_per_word": (0, 3, "seconds per word"),
               "visible_from": (0.05, 1, "opacity"), "empty_max": (0.1, 60, "seconds"), "still_max": (0.5, 600, "seconds"),
               "max_words": (1, 1000, "words"), "grid": (0, 1, "seconds"), "overlap": (0.01, 1, "share of the line height")}
IMAGE_SUFFIXES ={".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif"}
MARKER = re.compile(r"\{([^{}]*)\}")
# Free names that would collide with fixed English names (2026-12-13, Codex review 15): markers with the scene anchors
# of engine.js timeAnchor, segment ids with the sum key in sound.json interpolated_words
RESERVED_MARKERS = ("start", "visible", "end")
RESERVED_SEGMENT_IDS = {"total": "key of the sum in sound.json",
                        "film": "name of the film-wide layers in the check report"}
# a JSON key "__proto__" is lost in the object literal of data.js (Codex review 15, round 2, 2026-12-13)
UNUSABLE_NAMES = ("__proto__",)


class Abort(Exception):
    pass


def say(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- project and script
def project_of(a):
    if getattr(a, "project", None):
        return Path(a.project).resolve()
    if (HERE.parent / "script.json").exists():
        return HERE.parent
    return Path.cwd().resolve()


def load_script(p):
    f = p / "script.json"
    if not f.exists():
        raise Abort(f"{f} missing (right project folder? --project <folder>)")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise Abort(f"script.json is not valid JSON: {e}")
    d.setdefault("title", "Film")
    d.setdefault("language", "de")
    d.setdefault("width", 1920)
    d.setdefault("height", 1080)
    d.setdefault("fps", 30)
    d.setdefault("ai_notice", "")
    d.setdefault("segments", [])
    return d


def speaks(s):
    return bool((s.get("text") or "").strip())


def check_script(p, d):
    f = []
    for k in ("width", "height"):
        v = d[k]
        if not isinstance(v, int) or v < 64 or v % 2:
            f.append(f"{k} = {v!r}: whole even number from 64 needed (yuv420p)")
    if isinstance(d["fps"], bool) or not isinstance(d["fps"], int) or not 1 <= d["fps"] <= 120:
        f.append(f"fps = {d['fps']!r}: whole number between 1 and 120 (29.97 and other fractional rates are not supported)")
    segs = d["segments"]
    if not segs:
        f.append("segments is empty")
    elif not segs[0].get("scene"):
        f.append("the first segment needs a scene")
    ids, markers = set(), set()
    for i, s in enumerate(segs):
        sid = s.get("id")
        if not sid or not re.fullmatch(r"[A-Za-z0-9_]+", str(sid)):
            f.append(f"segment {i + 1}: id {sid!r} missing or contains characters other than letters, digits, _")
            continue
        if sid in ids:
            f.append(f"{sid}: duplicate id")
        if sid in RESERVED_SEGMENT_IDS:
            f.append(f"{sid}: segment id is reserved ({RESERVED_SEGMENT_IDS[sid]}); choose another id")
        if sid in UNUSABLE_NAMES:
            f.append(f"{sid}: segment id cannot be used (JavaScript treats this name specially); choose another id")
        ids.add(sid)
        if not speaks(s):
            if not isinstance(s.get("duration"), (int, float)) or s.get("duration") <= 0:
                f.append(f"{sid}: silent segment without a positive 'duration'")
        for m in MARKER.findall(s.get("text") or ""):
            if not re.fullmatch(r"[A-Za-z0-9_]+", m):
                f.append(f"{sid}: marker {{{m}}} may only contain letters, digits, _")
            elif m in UNUSABLE_NAMES:
                f.append(f"{sid}: marker {{{m}}} cannot be used (JavaScript treats this name specially); choose another name")
            elif m in RESERVED_MARKERS:
                f.append(f"{sid}: marker {{{m}}} is reserved (scene anchor {', '.join(RESERVED_MARKERS)} of the engine); choose another name, such as {{{m}_word}}")
            elif m in markers:
                f.append(f"{sid}: duplicate marker {{{m}}}")
            markers.add(m)
        sc = s.get("scene")
        if sc is not None:
            if not isinstance(sc, dict) or not isinstance(sc.get("kind"), str):
                f.append(f"{sid}: scene needs a field 'kind'")
                continue
            tr = sc.get("transition")
            if tr is not None:
                kind, direction = (tr.split("-") + [None])[:2] if isinstance(tr, str) else (tr.get("kind"), tr.get("direction"))
                if kind not in TRANSITIONS:
                    f.append(f"{sid}: transition {kind!r} does not exist ({', '.join(sorted(TRANSITIONS))})")
                if direction is not None and direction not in DIRECTIONS:
                    f.append(f"{sid}: direction {direction!r} does not exist ({', '.join(sorted(DIRECTIONS))})")
    ch = d.get("checks") or {}
    fps_ok = isinstance(d["fps"], int) and not isinstance(d["fps"], bool) and d["fps"] > 0
    for k in ch:
        if k not in CHECK_THRESHOLDS:
            f.append(f"checks.{k} does not exist ({', '.join(sorted(CHECK_THRESHOLDS))})")
        elif k != "off":
            v, (lo, hi, what) = ch[k], CHECK_RANGE[k]
            if k == "grid" and fps_ok:
                lo = 1 / d["fps"]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo - 1e-9 <= v <= hi:
                f.append(f"checks.{k} = {v!r}: finite number from {lo:g} to {hi:g} ({what})")
    for k, reason in (ch.get("off") or {}).items():
        if k not in CHECK_NAMES:
            f.append(f"checks.off.{k} does not exist ({', '.join(sorted(CHECK_NAMES))})")
        elif not isinstance(reason, str) or not reason.strip():   # true or null is no reason (Codex review 16)
            f.append(f"checks.off.{k}: reason missing")
    if not d.get("series") and not (p / "scenes.js").exists():
        f.append("scenes.js missing (or \"series\": true in the header for the series scene kinds)")
    if not (p / "style.css").exists():
        f.append("style.css missing")
    if f:
        raise Abort("Script has errors:\n  " + "\n  ".join(f))
    return d


def sound_call(p, step):
    if not SOUND.exists():
        raise Abort(f"{SOUND} missing: the sound part of the kit is not installed")
    r = subprocess.run([sys.executable, "-X", "utf8", str(SOUND), str(p), step])
    if r.returncode != 0:
        raise Abort(f"sound.py {step} reports exit {r.returncode} (reason above)")


def timeline(p, d, prefer_sound, stale_ok=False):
    """Finished timeline.json (source sound or reading_text) only after 'sound.py status' = current; otherwise the preview
    estimate. A stale or uncheckable timeline.json aborts, with stale_ok (preview) the estimate applies and one line says why."""
    tl_sound = p / "timeline.json"
    if prefer_sound and tl_sound.exists():
        hint = f"run sound.py assemble again: python -X utf8 \"{SOUND}\" \"{p}\" assemble"
        try:
            if not SOUND.exists():
                raise Abort(f"{SOUND} missing: cannot check whether timeline.json matches the script")
            r = subprocess.run([sys.executable, "-X", "utf8", str(SOUND), str(p), "status"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode != 0:
                line = (r.stderr.strip().splitlines() or [f"sound.py status exit {r.returncode}"])[-1]
                raise Abort(f"timeline.json {line if line.startswith('stale') else 'not checkable: ' + line}; {hint}")
            said = (r.stdout.strip().splitlines() or [""])[-1].strip()
            if said != "current":       # exit 0 is also "no timeline.json" (Codex review 19, 2026-12-21)
                raise Abort(f"timeline.json not confirmed by sound.py status (it says {said or 'nothing'!r}); {hint}")
            tl = json.loads(tl_sound.read_text(encoding="utf-8"))
            if not isinstance(tl.get("silent"), bool):
                raise Abort(f"stale: timeline.json without field \"silent\"; {hint}")
            if tl.get("source", "sound") not in ("sound", "reading_text"):
                # an estimate copied to timeline.json is no finished timeline (Codex review 19b, 2026-12-21)
                raise Abort(f"timeline.json is no finished timeline (source {tl.get('source')!r}, only sound or reading_text); {hint}")
        except Abort as e:
            if not stale_ok:
                raise
            say(f"Timeline: estimate, because {e}")
        else:
            tl.setdefault("source", "sound")
            if stale_ok:
                say(f"Timeline: finished timeline.json ({tl['source']}, current according to sound.py status)")
            return tl
    elif stale_ok:
        say("Timeline: estimate (no timeline.json yet)" if prefer_sound else "Timeline: estimate")
    pre = p / "out" / "_build" / "timeline_preview.json"
    if not SOUND.exists():
        # without sound.py the script_hash of an existing estimate cannot be checked against the script: an estimate
        # of another script version is never taken over (Codex review 19, 2026-12-21)
        raise Abort(f"{SOUND} missing: the estimate needs sound.py preview; an existing {pre.name} cannot be checked "
                    "against the script (its script_hash) without it. Install the sound part of the kit.")
    sound_call(p, "preview")
    tl = json.loads(pre.read_text(encoding="utf-8"))
    tl.setdefault("source", "preview")
    return tl


def sound_expected(tl):
    """Sound only with a finished timeline (source sound or reading_text) with "silent": false; the preview is always silent."""
    return tl.get("source") != "preview" and tl.get("silent") is False


def write_data(p, d, tl):
    build = p / "out" / "_build"
    build.mkdir(parents=True, exist_ok=True)
    images = {}
    idir = p / "assets" / "images"
    if idir.exists():
        for f in sorted(idir.rglob("*")):
            if f.suffix.lower() in IMAGE_SUFFIXES:
                images[f.relative_to(idir).as_posix()] = f.resolve().as_uri()
    tl = {k: v for k, v in tl.items() if not k.startswith("_")}
    data = {"script": d, "timeline": tl, "images": images, "has_scenes": (p / "scenes.js").exists()}
    f = build / "data.js"
    f.write_text("window.FILM = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    return f


# ---------------------------------------------------------------- Node / renderer
def check_node():
    if not shutil.which("node"):
        raise Abort("node missing from PATH (install Node 22)")
    if not (RENDER / "node_modules" / "playwright").exists():
        raise Abort(f"Playwright missing: cd \"{RENDER}\" && npm install")


def node(data, p, *args, log=None):
    return subprocess.Popen(["node", str(RENDER / "render.mjs"), str(data), str(p), *map(str, args)], cwd=str(RENDER),
                            stdout=log, stderr=subprocess.STDOUT if log else None)


def node_run(data, p, *args, what="Renderer"):
    rc = node(data, p, *args).wait()
    if rc == 5:
        raise Abort(f"{what}: Chromium missing. Run once: cd \"{RENDER}\" && npx playwright install chromium")
    if rc != 0:
        raise Abort(f"{what}: render.mjs exit {rc} ({ {2: 'page errors or FFmpeg error', 3: 'error in the page, message with file and line above', 4: 'wrong usage'}.get(rc, 'unknown') })")


def page_check(p, data, every_frame=False):
    """every_frame (render, check): margin, font size, overlap etc. on every actual frame; otherwise a grid (preview)"""
    rp = p / "out" / "_build" / "checks.json"
    node_run(data, p, "check", rp, *(["every-frame"] if every_frame else []), what="Page check")
    r = json.loads(rp.read_text(encoding="utf-8"))
    say(f"Page check: {r['samples']} samples ({'every frame' if every_frame else 'grid ' + str(r['thresholds']['grid']) + ' s'}), "
        f"{r['errors']} errors, {r['warnings']} warnings, {r['disabled']} disabled")
    if r.get("still_unchecked"):
        say(f"  NOTE Standstill not checkable in {', '.join(r['still_unchecked'])}: everyFrame without return value (return a signature)")
    if r.get("canvas"):
        say(f"  NOTE Canvas in {', '.join(r['canvas'])}: nobody checks its content (text belongs in HTML or SVG)")
    for m in r["findings"]:
        z = f"  {m['level'].upper():12s} {m['check']:16s} t={m['t']:7.2f}  {m['scene']:8s} {m['element']}: {m['value']} (threshold {m['threshold']}). {m['text']}"
        if m.get("count", 1) > 1:
            z += f" [{m['count']}×]"
        if m.get("reason"):
            z += f" Disabled: {m['reason']}"
        say(z)
    return r


def fr(t, fps):
    return round(round(t * fps) / fps, 4)


AUTO_SHEETS = ("sheet_", "strip_change", "phone_360px", "mp4_stills", "determinism_t")


def move_old(rv):
    """Move the automatically created sheets of the previous run to out\\review\\_old (not delete; _old holds exactly
    one previous version). Strips made by hand (strip_t…) and crops stay."""
    old = rv / "_old"
    for f in rv.glob("*.png"):
        if f.name.startswith(AUTO_SHEETS):
            old.mkdir(exist_ok=True)
            os.replace(f, old / f.name)


def keyframes(s, k, I, fps):
    """Frame indices of a scene sheet: first frame, per marker the settled state after it (without markers: motion and
    settled), in-between frames for gaps over 3 s, last frame. Whole frame indices; frame 0 and the last frame of the film
    belong to it."""
    N = round(I["total"] * fps)
    n_a = 0 if k == 0 else min(N - 1, math.ceil(s["visible"] * fps - 1e-6))
    n_e = N - 1 if k == len(I["scenes"]) - 1 else max(n_a, math.ceil(s["end"] * fps - 1e-6) - 1)
    t_a, t_e = n_a / fps, n_e / fps
    pick = {n_a: "first frame"}
    pick[n_e] = pick[n_e] + " · last frame" if n_e in pick else "last frame"
    def put(t, name, shared=False):
        n = min(n_e, max(n_a, round(t * fps)))   # limited to a frame of the scene (final marker without lead-out: last frame)
        if n not in pick:
            pick[n] = name
        elif shared:                             # several markers on the same frame: label together
            pick[n] += " · " + name
    markers = s.get("markers") or []
    for i, (name, tm) in enumerate(markers):
        until = next((m[1] for m in markers[i + 1:] if m[1] > tm + 1e-6), t_e)   # next marker at a later word
        ends = [e for a, e in s.get("enter_ends", []) if tm - 0.05 <= a <= tm + 0.6]
        put(min(max(ends) + 0.05 if ends else tm + 0.5, until - 0.5 / fps), f"after {{{name}}}", shared=True)
    if not markers:
        put(s["motion"], "motion")
        put(s["settled"], "settled")
    while True:                                  # fill gaps over 3 s
        ns = sorted(pick)
        gap = next(((a, b) for a, b in zip(ns, ns[1:]) if (b - a) / fps > 3.0), None)
        if not gap:
            return [(n, pick[n]) for n in ns]
        pick[(gap[0] + gap[1]) // 2] = "in-between"


def sheets(p, data, rep, fps):
    I = rep["info"]
    rv = p / "out" / "review"
    rv.mkdir(parents=True, exist_ok=True)
    move_old(rv)
    W, H = I["width"], I["height"]
    spec = []
    lab = lambda sid, t, name: f"<b>{sid}</b> · {t:.2f} s · frame {round(t * fps)} · {name}"
    PER_SHEET = 6                                # 2 columns × 3 rows, tiles large enough to read
    for k, s in enumerate(I["scenes"]):
        frames = keyframes(s, k, I, fps)
        parts = [frames[i:i + PER_SHEET] for i in range(0, len(frames), PER_SHEET)]
        for j, part in enumerate(parts):
            suf = f"_{j + 1}" if len(parts) > 1 else ""
            spec.append({"file": str(rv / f"sheet_{k + 1:02d}_{s['id']}{suf}_{part[0][0] / fps:06.2f}-{part[-1][0] / fps:06.2f}s.png"),
                         "title": f"Scene {k + 1} {s['id']} ({s['kind']}): keyframes" + (f", part {j + 1}/{len(parts)}" if suf else ""),
                         "columns": 2, "scale": 960 / W if W >= H else 480 / W,
                         "tiles": [{"t": n / fps, "label": lab(s["id"], n / fps, name)} for n, name in part]})
        if k:
            tr = s["enter"]
            a = min(tr["boundary"] - 0.2, tr["from"] - 0.07)
            b = max(tr["boundary"] + 0.2, tr["to"] + 0.07)
            n0, n1 = max(0, round(a * fps)), min(round(I["total"] * fps) - 1, round(b * fps))
            prev = I["scenes"][k - 1]["id"]
            spec.append({"file": str(rv / f"strip_change{k:02d}_{prev}-{s['id']}_{n0 / fps:06.2f}-{n1 / fps:06.2f}s.png"),
                         "title": f"Change {k}: {prev} → {s['id']} ({tr['kind']}, {tr['to'] - tr['from']:.2f} s, boundary {tr['boundary']:.2f} s), every frame",
                         "columns": 6, "scale": 300 / W if W >= H else 200 / W,
                         "tiles": [{"t": n / fps, "label": lab(s["id"] if n / fps >= tr["boundary"] else prev, n / fps, "")} for n in range(n0, n1 + 1)]})
    spec.append({"file": str(rv / "phone_360px_keyframes.png"), "title": "Keyframes at phone width (360 px)",
                 "columns": 4, "scale": 360 / W,
                 "tiles": [{"t": fr(s["settled"], fps), "label": lab(s["id"], fr(s["settled"], fps), "settled")} for s in I["scenes"]]})
    # stills for the balance measurement, rendered by the same page on the grid of balance_frames; the scene named is the
    # one the change strips name at that time (from the boundary of its entrance on)
    numbers, step = balance_frames(round(I["total"] * fps), fps)
    bd = p / "out" / "_build" / "balance"
    samples = []
    for n in numbers:
        scene = next((s["id"] for k, s in reversed(list(enumerate(I["scenes"]))) if not k or n / fps >= s["enter"]["boundary"] - 1e-9), I["scenes"][0]["id"])
        samples.append({"t": n / fps, "scene": scene, "file": str(bd / f"b_{n:06d}.png"), "scale": VW / W, "every": step / fps})
    sf = p / "out" / "_build" / "sheets.json"
    # The renderer writes this file only when every still of this run was written without a page error; the token ties
    # it to this run, so that stills left over from an earlier run are never measured as the current film.
    kf = {"frames": samples, "done": str(bd / "_done.json"), "token": secrets.token_hex(8)}
    sf.write_text(json.dumps({"sheets": spec, "frames": samples, "frames_done": {"file": kf["done"], "token": kf["token"]}}, ensure_ascii=False), encoding="utf-8")
    node_run(data, p, "sheets", sf, what="Sheets")
    return [Path(b["file"]).name for b in spec], kf


# ---------------------------------------------------------------- FFmpeg helpers
def ff(*args, output=False):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-y", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise Abort(f"ffmpeg exit {r.returncode}: {r.stderr.strip()[-600:]}")
    return r.stderr if output else None


def ffprobe(mp4):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(mp4)],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise Abort(f"ffprobe: {r.stderr.strip()}")
    return json.loads(r.stdout)


VW, VH, VBLOCK = 480, 270, 30      # comparison resolution and block size (16 × 9 blocks)
SEAM_DEVIATION, SEAM_JUMP = 6.0, 3.0
LOUDNESS_TARGET, LOUDNESS_TOLERANCE, TRUE_PEAK_MAX = -16.0, 1.0, -1.0   # like the mix of the sound part


def gray_frames(source, numbers=None, w=VW, h=VH):
    """Frames as RGB bytes w×h×3 (colour space as in playback): from an MP4 (numbers) or from a list of PNG files."""
    if numbers is not None:
        sel = "+".join(f"eq(n\\,{n})" for n in numbers)
        args = ["-i", str(source), "-vf", f"select='{sel}',scale={w}:{h}:flags=area,format=rgb24", "-fps_mode", "passthrough"]
    else:
        lst = Path(source[0]).parent / "_gray_list.txt"
        lst.write_text("".join(f"file '{Path(x).name}'\nduration 1\n" for x in source), encoding="utf-8")
        args = ["-f", "concat", "-safe", "0", "-i", str(lst), "-vf", f"scale={w}:{h}:flags=area,format=rgb24", "-fps_mode", "passthrough"]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", *args, "-f", "rawvideo", "-"], capture_output=True)
    if r.returncode != 0:
        raise Abort("ffmpeg gray frames: " + r.stderr.decode("utf-8", "replace")[-400:])
    n = w * h * 3
    return [r.stdout[i:i + n] for i in range(0, len(r.stdout) - n + 1, n)]


def diff(a, b, w=VW, h=VH, blk=VBLOCK):
    """largest mean deviation of one block (blk × blk pixels, RGB, 0–255): also finds locally small differences"""
    best = 0.0
    for j in range(h // blk):
        for i in range(w // blk):
            s = 0
            for y in range(j * blk, (j + 1) * blk):
                o = (y * w + i * blk) * 3
                s += sum(map(abs, map(operator.sub, a[o:o + blk * 3], b[o:o + blk * 3])))
            best = max(best, s / (blk * blk * 3))
    return best


# ---------------------------------------------------------------- balance: occupied area and centre of gravity
# Why: in two of our own films the content sat at one side of the frame in many stills and the rest stayed empty; margins and
# overlap were green, because nothing measured where the content stands (2026-12-06 and again 2026-12-21). Calibrated on four
# films at one frame per second (2026-12-21), values in README.md under Checks: the film that prompted the check is far above
# the threshold, a sparse but centred paper-look film below it, two illustrated films at 0 %. Occupied area alone does not
# separate them: a sparse frame is fine while its content is centred. A heuristic on pixels, not a judgement of the picture.
BALANCE_PIXEL, BALANCE_PIXEL_SHARE, BALANCE_GROUND = 24, 0.02, 24   # a block is occupied if 2 % of its pixels lie more than 24
                                                                    # steps off the block median, or its median more than 24 off the ground
BALANCE_SPARSE, BALANCE_OFFSET = 0.5, 0.15       # frame counts: less than half occupied and centre of gravity 15 % of the frame off the middle
BALANCE_FILM, BALANCE_MIN_FRAMES = 0.25, 4       # finding from this share of the measured frames; under 4 frames no finding,
                                                 # because a single frame would already be a quarter
BALANCE_EVERY, BALANCE_SHORT = 1.0, 8            # seconds between two measured frames; a film under 8 s is measured at an
                                                 # eighth of its length, so that a short clip is not judged on two or three frames
# Standing still: the share of the running time in which the whole picture is frozen, from FFmpeg's freezedetect on the
# finished MP4 (holds of HOLD_FROM seconds or more). Why: of two films built from one brief, the one judged boring and
# sterile stood still for 55 % of its running time, the one found much more gripping for 2 %, and the two earlier promo
# films held against the first for 1 % and 0 % (2026-12-21). In those three a held picture still breathes: a slow camera
# drift, a small reaction. One film sets the threshold; every value from 2 % to 55 % separates the four the same way.
HOLD_FROM, HOLD_SHARE = 0.5, 0.25


def balance_frames(N, fps, every=None):
    """Frame numbers of the measurement and their distance in frames: frame 0, then every step-th frame, a whole number of
    frames next to `every` seconds. One grid for a project and for a finished MP4, so that both measure the same frames
    (the first version sampled the MP4 half a second later than the project, Codex review 16)."""
    N = max(1, N)
    if every is None:
        every = min(BALANCE_EVERY, N / fps / BALANCE_SHORT)
    step = max(1, round(min(every * fps, N)))    # never more than the film is long, however large every is
    return list(range(0, N, step)), step


def frame_use(f, w=VW, h=VH, blk=VBLOCK):
    """Occupied share and centre of gravity of one frame (RGB bytes w×h×3) on a grid of blocks (16 × 9), unrounded. The
    ground is the median colour of the block medians: paper grain and soft gradients stay ground, a flat card counts as occupied."""
    gx, gy = w // blk, h // blk
    med, busy = [], []
    for j in range(gy):
        for i in range(gx):
            ch = ([], [], [])
            for y in range(j * blk, (j + 1) * blk):
                o = (y * w + i * blk) * 3
                row = f[o:o + blk * 3]
                for c in range(3):
                    ch[c].extend(row[c::3])
            m = [statistics.median_low(c) for c in ch]
            far = sum(1 for r, g, b in zip(*ch) if max(abs(r - m[0]), abs(g - m[1]), abs(b - m[2])) > BALANCE_PIXEL)
            med.append(m)
            busy.append(far >= BALANCE_PIXEL_SHARE * blk * blk)
    off = lambda m, g: max(abs(m[c] - g[c]) for c in range(3)) > BALANCE_GROUND
    ground = [statistics.median_low(m[c] for m in med) for c in range(3)]
    # A flat shape that covers more than half of the frame would be taken for the ground, and the ground beside it for the
    # content. The ground is taken to be what reaches the frame edge: if most blocks of the outer ring are off the median
    # colour, the ring sets the ground. A guess, not a rule: a shape that also fills most of the ring is still taken for
    # the ground (README.md, What balance does not see).
    ring = [med[j * gx + i] for j in range(gy) for i in range(gx) if i in (0, gx - 1) or j in (0, gy - 1)]
    if sum(off(m, ground) for m in ring) > len(ring) / 2:
        ground = [statistics.median_low(m[c] for m in ring) for c in range(3)]
    occ = [b or off(m, ground) for b, m in zip(busy, med)]
    n = sum(occ)
    if not n:                                    # nothing there: the check "empty" judges that, not this one
        return {"occupied": 0.0, "cx": 0.5, "cy": 0.5, "offset": 0.0}
    cx = (sum(i % gx for i, o in enumerate(occ) if o) / n + 0.5) / gx
    cy = (sum(i // gx for i, o in enumerate(occ) if o) / n + 0.5) / gy
    return {"occupied": n / (gx * gy), "cx": cx, "cy": cy, "offset": max(abs(cx - 0.5), abs(cy - 0.5))}


def balance_of(frames, labels, unit):
    """frames: RGB bytes per frame (any iterable, read one at a time); labels: one dict per frame (t, scene). The finding
    is about the film, not the single frame: one sparse, off-centre frame can be intended, a quarter of all frames is a
    habit. "finding" is what was measured, "warning" whether it is reported as a warning (balance() switches it off for a
    reason, a series or the sample film)."""
    rows = []
    for f, lab in zip(frames, labels):
        u = frame_use(f)
        lop = u["occupied"] < BALANCE_SPARSE and u["offset"] >= BALANCE_OFFSET - 1e-9   # judged on the exact values, rounded only for display
        rows.append({**lab, **{k: round(v, 3) for k, v in u.items()}, "lopsided": lop})
    n, k = len(rows), sum(r["lopsided"] for r in rows)
    finding = n >= BALANCE_MIN_FRAMES and k / n >= BALANCE_FILM
    return {"unit": unit, "count": n, "lopsided": k, "share": round(k / n, 3) if n else 0.0,
            "median_occupied": statistics.median_low(r["occupied"] for r in rows) if n else 0.0,
            "finding": finding, "warning": finding,
            "thresholds": {"sparse_below": BALANCE_SPARSE, "offset_from": BALANCE_OFFSET, "film_share_from": BALANCE_FILM,
                           "min_frames": BALANCE_MIN_FRAMES, "grid": [VW // VBLOCK, VH // VBLOCK]},
            "frames": rows}


def balance(p, d, kf, sample_film=False):
    """Balance of the film on stills spread evenly over the running time (rendered by the sheets step), the same sampling the
    thresholds were calibrated on; keyframes would count build-up states and scene edges more than the time they are on
    screen. Writes out\\_build\\balance.json. A warning never changes the exit; checks.off.balance with a reason marks it
    as intended. A series gets the measurement without the warning: its layout is fixed and approved with the first episode.
    Neither does the template's sample film (sample_film: the note template_look applies): it is not a film to deliver, and
    its own scenes build up from the left edge. The measurement is an addition: if it fails, the run goes on and the
    report says that nothing was measured (Codex review 16: a missing still aborted the build)."""
    samples = (kf or {}).get("frames")
    if not samples:
        return None
    out = p / "out" / "_build" / "balance.json"
    try:
        try:
            mark = json.loads(Path(kf["done"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            mark = {}
        if mark.get("token") != kf["token"] or mark.get("count") != len(samples):
            raise Abort("the renderer did not report the stills of this run as complete")
        files = [k["file"] for k in samples]
        gone = [f for f in files if not Path(f).is_file()]
        if gone:
            raise Abort(f"{len(gone)} of {len(files)} stills missing in {Path(files[0]).parent}")

        def frames(portion=60):                  # in portions: the stills of a long film do not have to fit into memory at once
            for i in range(0, len(files), portion):
                part = gray_frames(files[i:i + portion])
                if len(part) != len(files[i:i + portion]):
                    raise Abort(f"read {len(part)} of {len(files[i:i + portion])} stills from {Path(files[0]).parent}")
                yield from part
        b = balance_of(frames(), [{"t": round(k["t"], 3), "scene": k["scene"]} for k in samples],
                       f"frames (one every {samples[0]['every']:.3g} s)")
        off = ((d.get("checks") or {}).get("off") or {}).get("balance")
        if isinstance(off, str) and off.strip():
            b["disabled"], b["warning"] = off.strip(), False
        if d.get("series") and b["finding"]:
            b["warning"], b["series"] = False, True
        elif sample_film and b["finding"]:
            b["warning"], b["sample_film"] = False, True
        out.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:
        b = {"failed": f"{type(e).__name__}: {e}"[:300]}
        try:                                     # the values of an earlier run must not stand there as the current ones
            out.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
    return b


def standing_still(holds, frames, fps, d, sample_film=False):
    """Share of the running time in which the picture is frozen. holds = [[first frozen frame, first frame after it], ...]
    of the finished MP4, frames = its length in frames. Counted in whole frames: times in seconds are rounded twice on the
    way here, and three holds of 16 frames in 192 added up to 1.599999 s of 6.4 s, a hair under the quarter (Codex review
    17). A hold counts from HOLD_FROM seconds, that is from ceil(HOLD_FROM * fps) frames: 13 at 25 fps, not 12.
    `finding`: the share reaches HOLD_SHARE. `warning`: it is also reported as one, that is not switched off with a reason
    under the check name "standing_still", not a series (a lesson holds a picture while the voice explains it, and no series was
    among the films the threshold was set on) and not the template's sample film (it stands still for 70 % and would
    teach every new project to ignore the warning). The holds come from freezedetect: in order of time, not overlapping,
    each with its end."""
    need = math.ceil(HOLD_FROM * fps - 1e-9)
    spans = [e - a for a, e in ((max(0, a), min(frames, e)) for a, e in holds) if e - a >= need]
    n = sum(spans)
    b = {"from_s": HOLD_FROM, "from_frames": need, "holds": len(spans), "frames": n, "of_frames": frames,
         "seconds": round(n / fps, 2), "longest_s": round(max(spans, default=0) / fps, 2),
         "share": round(n / frames, 3) if frames > 0 else 0.0, "threshold": HOLD_SHARE,
         "finding": frames > 0 and n >= HOLD_SHARE * frames - 1e-9}   # judged on the frames, not on the rounded share
    b["warning"] = b["finding"]
    off = ((d.get("checks") or {}).get("off") or {}).get("standing_still")
    if isinstance(off, str) and off.strip():
        b["disabled"], b["warning"] = off.strip(), False
    if d.get("series") and b["finding"]:
        b["warning"], b["series"] = False, True
    elif sample_film and b["finding"]:
        b["warning"], b["sample_film"] = False, True
    return b


def still_lines(res):
    """Report lines for the share of standing still; the second one is the warning"""
    b = ((res or {}).get("measured") or {}).get("standing_still")
    if not b:
        return []
    z = [f"- Standing still (freezedetect, whole picture frozen for {b['from_s']} s or more): {b['share'] * 100:.0f} % of the running "
         f"time, {b['holds']} holds, {b['seconds']} s, longest {b['longest_s']} s."]
    if b.get("series"):
        z[0] += " No warning in a series: a lesson holds a picture while the voice explains it."
    elif b.get("sample_film"):
        z[0] += " No warning for the template's sample film: it is a placeholder, not a model for how much moves."
    elif b["finding"] and b.get("disabled"):
        z[0] += f" Warning switched off; reason: {b['disabled']}"
    if b["warning"]:
        z.append(f"  - WARNING: {still_text(b)}")
    return z


def still_text(b):
    return (f"Picture stands still for {b['share'] * 100:.0f} % of the running time ({b['holds']} holds of {b['from_s']} s or more, "
            f"longest {b['longest_s']} s; warning from {b['threshold'] * 100:.0f} %). While a read is held, something small stays in "
            "motion (references\\motion.md, \"A hold is not a freeze\"); if the standstill is intended: "
            "\"checks\": {\"off\": {\"standing_still\": \"<reason>\"}}")


def balance_lines(b):
    """Lines for report and console: one line of measurement, plus the warning with the frames it is about"""
    if not b:
        return []
    if b.get("failed"):
        return [f"- Balance: not measured ({b['failed']}). The measurement is an addition; the result of this run does not depend on it."]
    z = [f"- Balance (pixels of {b['count']} {b['unit']}, grid 16 × 9): {b['lopsided']} sparse and off-centre ({b['share']:.0%}), "
         f"median occupied {b['median_occupied']:.0%}. A frame counts if less than {BALANCE_SPARSE:.0%} of it is occupied and the "
         f"centre of gravity of its content lies {BALANCE_OFFSET:.0%} of the frame or more from the middle."]
    if b.get("series"):
        z[0] += " No warning in a series: its layout is fixed and approved with the first episode."
    if b.get("sample_film"):
        z[0] += (" No warning while style.css carries the template's placeholder look: the sample film is not judged. Its scenes "
                 "build up from the left edge; do not copy that into your film.")
    if b["warning"] or (b["finding"] and b.get("disabled") and not (b.get("series") or b.get("sample_film"))):
        bad = [r for r in b["frames"] if r["lopsided"]]
        where = ", ".join(f"{r['t']:.2f} s" + (f" {r['scene']}" if r.get("scene") else "") + f" ({r['occupied']:.0%} occupied, centre {r['cx']:.2f}/{r['cy']:.2f})"
                          for r in bad[:12]) + (f" and {len(bad) - 12} more" if len(bad) > 12 else "")
        z.append(f"  - {'disabled' if b.get('disabled') else 'warning'}: balance, {b['share']:.0%} of the {b['unit']} (threshold {BALANCE_FILM:.0%}): "
                 f"the content sits at one side or in a corner and most of the frame stays empty: {where}. Fill the frame, centre "
                 "the content or give the empty side a job; if it is intended, say why in look.md and set checks.off.balance with the reason"
                 + (f"; reason: {b['disabled']}" if b.get("disabled") else "") + ".")
    return z


def say_balance(b):
    for z in balance_lines(b):
        say(("  " + z.strip().lstrip("- ").replace("warning: balance", "WARNING balance", 1)) if z.startswith("  ") else z.lstrip("- "))


def cmd_balance(a):
    """Balance of any finished MP4 (also films built without this kit): frame 0, then one frame every --every seconds
    (default like the build: 1 s, in a film under 8 s an eighth of its length), counted in frames of the file"""
    mp4 = Path(a.mp4)
    if not mp4.is_file():
        raise Abort(f"{mp4} missing")
    if a.every is not None and not (math.isfinite(a.every) and a.every > 0):
        raise Abort("--every must be a number of seconds above 0 (the time between two measured frames)")
    out = Path(a.json) if a.json else None
    if out is not None:
        # before measuring: --json pointed at the film would replace it with the values (Codex review 16)
        if out.suffix.lower() != ".json":
            raise Abort(f"--json {out}: the file name must end in .json; nothing measured, nothing written")
        if out.resolve() == mp4.resolve() or (out.exists() and os.path.samefile(out, mp4)):
            raise Abort(f"--json {out} is the film itself; nothing measured, nothing written")
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate,r_frame_rate,nb_frames,time_base:format=duration",
                         "-of", "json", str(mp4)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        info = json.loads(pr.stdout)
        st = info["streams"][0]
        num, den = map(int, st["avg_frame_rate"].split("/"))
        fps = num / den
        rn, rd = map(int, st["r_frame_rate"].split("/"))
        base = rn / rd
        tn, td = map(int, st["time_base"].split("/"))
        N = int(st["nb_frames"]) if str(st.get("nb_frames", "")).isdigit() else round(float(info["format"]["duration"]) * fps)
    except (ValueError, KeyError, IndexError, ZeroDivisionError):
        raise Abort(f"{mp4}: no video stream with a frame rate and a length found (ffprobe: {pr.stderr.strip()[-300:] or 'no message'})")
    # Frames are counted, not timed: with a variable frame rate every step-th frame is not every n-th second, and the
    # times shown would be wrong (Codex review 16b: 6 s at 10 fps plus 6 s at 30 fps gave 3 and 9 samples). Two average
    # rates do not show a single gap (review 16c: 30 dropped frames in 60 s changed the verdict), and a test of each
    # distance alone does not show many small ones that add up (review 17: every 50th distance 13 ms longer moved the
    # last of 240 frames by 53 ms and the verdict with it). So every time stamp must lie on the grid of the base rate,
    # counted from the first frame: then frame n is the frame shown at n / rate. The only room is what the file's own
    # time base rounds away (a millisecond in Matroska): the stamps are read as whole ticks, and their deviations from
    # the grid must span less than one tick, so where a frame is a whole number of ticks no stamp deviates at all. Half
    # a frame of room, and then a whole tick each way, still passed one frame early and the next one late, and the
    # frame measured was not the one shown at that second (review 17b and 17c).
    pk = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts", "-of", "csv=p=0", str(mp4)],
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    stamps = []
    for z in pk.stdout.split():
        try:
            stamps.append(int(z.strip(",")))
        except ValueError:
            pass
    stamps.sort()
    frame = Fraction(rd * td, rn * tn) if rn > 0 and tn > 0 else 0          # one frame in ticks, exact
    off = [s - stamps[0] - i * frame for i, s in enumerate(stamps)]
    uneven = frame > 0 and bool(off) and max(off) - min(off) >= 1
    if frame > 0 and stamps and not uneven:
        fps, N = base, len(stamps)
    if not fps > 0 or uneven or abs(base - fps) > 0.02 * fps:
        raise Abort(f"{mp4}: variable frame rate (average {fps:.3f} fps, base {base:.3f} fps); nothing measured. "
                    f"Convert it to a constant rate first, e.g. ffmpeg -i <film> -vf fps={round(base) or 30} -an <copy>.mp4")
    _, step = balance_frames(N, fps, a.every)
    size = VW * VH * 3

    def frames():                                # one frame at a time: a long film does not have to fit into memory
        # -map 0:v:0: the stream ffprobe described above, also when the file marks another one as default
        ffm = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-i", str(mp4), "-map", "0:v:0", "-vf",
                                f"select='not(mod(n\\,{step}))',scale={VW}:{VH}:flags=area,format=rgb24", "-fps_mode", "passthrough",
                                "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        err = []
        reader = threading.Thread(target=lambda: err.append(ffm.stderr.read()), daemon=True)   # read beside stdout, so that neither pipe fills up
        reader.start()
        try:
            while True:
                f = ffm.stdout.read(size)
                if len(f) < size:
                    break
                yield f
        finally:
            ffm.stdout.close()
            rc = ffm.wait()
            reader.join(5)
        if rc != 0:
            raise Abort("ffmpeg balance: " + b"".join(err).decode("utf-8", "replace")[-400:])
    b = balance_of(frames(), ({"t": round(n / fps, 3)} for n in itertools.count(0, step)), f"frames (one every {step / fps:.3g} s)")
    if not b["count"]:
        raise Abort(f"{mp4}: no frame read")
    say("    t   occupied  centre x/y   off-centre")
    for row in b["frames"]:
        say(f"{row['t']:7.2f}  {row['occupied']:7.0%}   {row['cx']:.2f}/{row['cy']:.2f}   {row['offset']:.2f}" + ("   sparse and off-centre" if row["lopsided"] else ""))
    say_balance(b)
    if out is not None:
        out.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


# ---------------------------------------------------------------- final check on the MP4
def final_check(p, data, mp4, rep, d, tl, boundaries, with_sound, sample_film=False):
    I, fps = rep["info"], d["fps"]
    res = {"measured": {}, "errors": [], "warnings": [], "notes": []}
    vp = read_voice_profile(p, tl)   # voice warnings also machine-readable (Codex review 14)
    if vp is not None:
        res["voice_profile"] = {"file": "out/_build/voice-profile.json", **{k: vp[k] for k in ("ok", "evaluable", "warnings", "notes")}}
    mt = mix_transcript(p, tl)       # information only, no effect on errors or the exit
    if mt is not None:
        res["transcript"] = {k: v for k, v in mt.items() if k != "lines"}
    N = round(tl["total"] * fps)
    pr = ffprobe(mp4)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    num, den = map(int, v["r_frame_rate"].split("/"))
    got = {"codec": v["codec_name"], "width": v["width"], "height": v["height"], "fps": round(num / den, 3), "pix_fmt": v.get("pix_fmt"),
           "frames": int(v.get("nb_read_frames") or 0), "duration_s": round(float(pr["format"]["duration"]), 3), "sound": bool(a),
           "size_mb": round(int(pr["format"]["size"]) / 1e6, 2)}
    res["measured"]["ffprobe"] = got
    want = {"codec": "h264", "width": d["width"], "height": d["height"], "pix_fmt": "yuv420p", "frames": N}
    for k, w in want.items():
        if got[k] != w:
            res["errors"].append(f"MP4 {k} = {got[k]}, expected {w}")
    if abs(got["fps"] - fps) > 0.01:
        res["errors"].append(f"MP4 fps = {got['fps']}, expected {fps}")
    if abs(got["duration_s"] - tl["total"]) > 1 / fps + 0.06:
        res["errors"].append(f"MP4 lasts {got['duration_s']} s, timeline {tl['total']:.3f} s")
    if got["sound"] != with_sound:
        res["errors"].append(f"Audio track {'present' if got['sound'] else 'missing'}, expected {'sound' if with_sound else 'silent'}")
    # Loudness in the finished MP4: −16 LUFS ± 1.0 LU, true peak at most −1.0 dBTP; missing measurements are an error
    if got["sound"]:
        s = ff("-nostats", "-i", mp4, "-filter_complex", "ebur128=peak=true", "-f", "null", "-", output=True)
        i = re.findall(r"I:\s+(-?[\d.]+) LUFS", s)
        tp = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", s)
        L = {"integrated_lufs": float(i[-1]) if i else None, "true_peak_dbfs": float(tp[-1]) if tp and tp[-1] != "-inf" else None}
        res["measured"]["loudness"] = L
        if L["integrated_lufs"] is None or L["true_peak_dbfs"] is None:
            res["errors"].append(f"Loudness in the MP4 not measurable (ebur128: {L})")
        else:
            if abs(L["integrated_lufs"] - LOUDNESS_TARGET) > LOUDNESS_TOLERANCE:
                res["errors"].append(f"Loudness in the MP4 {L['integrated_lufs']} LUFS, target {LOUDNESS_TARGET} ± {LOUDNESS_TOLERANCE} LU")
            if L["true_peak_dbfs"] > TRUE_PEAK_MAX:
                res["errors"].append(f"True peak in the MP4 {L['true_peak_dbfs']} dBTP, at most {TRUE_PEAK_MAX} dBTP")
    # black frames and single holds (report only); the share of standing still (warning).
    # freezedetect reports a hold once it has lasted d, measured from frame to frame; a hold that runs to the last frame
    # is one frame short of its length there, so 15 frozen frames at the end of a 30 fps film went unseen (review 17).
    # The detector therefore starts one and a half frames early, a hold without an end is closed at the last frame of the
    # video (not at the container's length), and the real lengths, counted in frames, decide what counts.
    one = den / num
    s = ff("-i", mp4, "-an", "-vf", f"blackdetect=d=0.1:pix_th=0.10,freezedetect=n=-60dB:d={max(one, HOLD_FROM - 1.5 * one):.5f}",
           "-f", "null", "-", output=True)
    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", s)
    frz_s = re.findall(r"freeze_start: ([\d.]+)", s)
    frz_e = re.findall(r"freeze_end: ([\d.]+)", s)
    res["measured"]["black"] = [[float(x), float(y)] for x, y in black]
    # back to whole frames: freezedetect prints times rounded to microseconds, and sums of them decided the warning wrongly
    total = got["frames"] or round(got["duration_s"] / one)
    at = lambda t: min(total, max(0, round(float(t) / one)))
    found = [[at(x), at(frz_e[i]) if i < len(frz_e) else total] for i, x in enumerate(frz_s)]
    res["measured"]["still_from_2s"] = [[round(a * one, 3), round(e * one, 3)] for a, e in found if e - a >= math.ceil(2 / one - 1e-9)]
    st = res["measured"]["standing_still"] = standing_still(found, total, 1 / one, d, sample_film)
    if st["warning"]:
        res["warnings"].append(still_text(st))
    # seams between the parts: MP4 frames against freshly rendered reference frames
    seams = []
    ref_dir = p / "out" / "_build" / "seam"
    ref_dir.mkdir(parents=True, exist_ok=True)
    if boundaries is None:
        res["notes"].append("Seams not checked: part boundaries unknown (out\\build.json missing)")
    for g in (boundaries or [])[1:-1]:
        nums = [n for n in (g - 2, g - 1, g, g + 1) if 0 <= n < N]
        spec = {"frames": [{"t": n / fps, "file": str(ref_dir / f"ref_{n:06d}.png")} for n in nums]}
        sf = ref_dir / "spec.json"
        sf.write_text(json.dumps(spec), encoding="utf-8")
        node_run(data, p, "frames", sf, what="Seam reference")
        m = gray_frames(mp4, nums)
        r = gray_frames([b["file"] for b in spec["frames"]])
        if len(m) != len(nums) or len(r) != len(nums):
            res["errors"].append(f"Seam at frame {g}: could not read all frames")
            continue
        dev = [round(diff(x, y), 2) for x, y in zip(m, r)]
        jump_mp4 = [round(diff(m[i], m[i + 1]), 2) for i in range(len(m) - 1)]
        jump_ref = [round(diff(r[i], r[i + 1]), 2) for i in range(len(r) - 1)]
        # thresholds (block deviation 0–255): encoding error in the test run was 3.3–3.8; changed font size 9.3; shifted frame clearly above
        deviates = max(dev) > SEAM_DEVIATION
        jumps = any(abs(x - y) > max(SEAM_JUMP, 0.25 * y) for x, y in zip(jump_mp4, jump_ref))
        seams.append({"frame": g, "t": round(g / fps, 3), "mp4_vs_reference": dev, "jump_mp4": jump_mp4, "jump_reference": jump_ref, "ok": not (deviates or jumps)})
        if deviates:
            res["errors"].append(f"Seam at frame {g} ({g / fps:.2f} s): MP4 deviates from the freshly rendered reference (block deviation {dev}, threshold {SEAM_DEVIATION}): part shifted or MP4 older than the source")
        elif jumps:
            res["errors"].append(f"Seam at frame {g} ({g / fps:.2f} s): jump the neighbouring frames do not explain (MP4 {jump_mp4}, reference {jump_ref})")
    res["measured"]["seams"] = seams if boundaries is not None else None
    # stills from the MP4 itself as a sheet
    times = [fr(s["settled"], fps) for s in I["scenes"]]
    nums = sorted({min(N - 1, round(t * fps)) for t in times})
    md = p / "out" / "_build" / "mp4frames"
    md.mkdir(parents=True, exist_ok=True)
    sel = "+".join(f"eq(n\\,{n})" for n in nums)
    ff("-v", "error", "-i", mp4, "-vf", f"select='{sel}'", "-fps_mode", "passthrough", str(md / "mp4_%03d.png"))
    W = d["width"]
    tiles = [{"png": str(md / f"mp4_{i + 1:03d}.png"), "label": f"from the MP4 · {n / fps:.2f} s · frame {n}", "display_width": 480 if W >= d["height"] else 270}
             for i, n in enumerate(nums)]
    sf = p / "out" / "_build" / "mp4sheet.json"
    sf.write_text(json.dumps({"sheets": [{"file": str(p / "out" / "review" / "mp4_stills.png"), "title": f"Stills from {mp4.name}", "columns": 4, "tiles": tiles}]}, ensure_ascii=False), encoding="utf-8")
    node_run(data, p, "sheets", sf, what="MP4 sheet")
    res["measured"]["mp4_sheet"] = "out/review/mp4_stills.png"
    return res


def determinism(p, data, rep, fps):
    """Frames over the whole running time: at least one per scene (settled), plus motion, middle of the transition and an
    even grid; at most max(16, number of scenes + 8). On a difference, diff image and region into out\\review."""
    I = rep["info"]
    N = round(I["total"] * fps)
    required = {fr(s["settled"], fps) for s in I["scenes"]}
    rest = set()
    for s in I["scenes"]:
        rest.add(fr(s["motion"], fps))
        if s["enter"] and s["enter"]["to"] > s["enter"]["from"]:
            rest.add(fr((s["enter"]["from"] + s["enter"]["to"]) / 2, fps))
    rest.update(fr(i * (N - 1) / 7 / fps, fps) for i in range(8))
    rest = sorted(rest - required)
    room = max(16, len(required) + 8) - len(required)
    if len(rest) > room:                         # thin out evenly, start and end stay
        rest = [rest[round(i * (len(rest) - 1) / max(1, room - 1))] for i in range(room)]
    ts = sorted(required | set(rest))
    out = p / "out" / "_build" / "determinism.json"
    node_run(data, p, "hash", out, ",".join(f"{t:.4f}" for t in ts), p / "out" / "review", what="Determinism")
    return json.loads(out.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- rendering
def render(p, data, d, tl, parts):
    fps = d["fps"]
    N = round(tl["total"] * fps)
    if parts <= 0:
        parts = max(1, min(4, (os.cpu_count() or 2) // 2, math.ceil(N / 90)))
    parts = min(parts, N)
    boundaries = [round(N * i / parts) for i in range(parts + 1)]
    build = p / "out" / "_build"
    procs, files, logs = [], [], []
    t0 = time.time()
    for i in range(parts):
        f = build / f"part{i}.mp4"
        lp = build / f"part{i}.log"
        log = open(lp, "w", encoding="utf-8")
        procs.append((node(data, p, "video", f, boundaries[i], boundaries[i + 1], log=log), log))
        files.append(f)
        logs.append(lp)
    bad = 0
    for pr, log in procs:
        if pr.wait() != 0:
            bad += 1
        log.close()
    dt = time.time() - t0
    if bad:
        raise Abort(f"{bad} render part(s) failed, logs: {build}\\part*.log")
    reused = 0
    for lp in logs:
        m = re.search(r"(\d+) reused", lp.read_text(encoding="utf-8"))
        reused += int(m.group(1)) if m else 0
    lst = build / "parts.txt"
    lst.write_text("".join(f"file '{f.name}'\n" for f in files), encoding="utf-8")
    return lst, dt, boundaries, reused, N


# ---------------------------------------------------------------- report
def voice_profile_lines(p, tl):
    """Warnings of the voice profile (sound.py assemble, out\\_build\\voice-profile.json) for report and console; only with a
    finished timeline with voice and only if the measurement belongs to the same script state"""
    vp = read_voice_profile(p, tl)
    return vp["lines"] if vp else []


def read_voice_profile(p, tl):
    """Read out\\_build\\voice-profile.json without ever stopping the build: None without voice or file; otherwise {ok, evaluable,
    warnings (count), notes (count), lines}. Read and format errors become "Voice profile not evaluable: …"."""
    f = p / "out" / "_build" / "voice-profile.json"
    if tl.get("source") != "sound" or not f.exists():
        return None
    empty = {"ok": False, "evaluable": False, "warnings": 0, "notes": 0}
    try:
        # first the state of the current sound build: if it reports the measurement as skipped, an older file does not count (14b)
        sj = p / "out" / "_build" / "sound.json"
        snd = json.loads(sj.read_text(encoding="utf-8")) if sj.exists() else {}
        if isinstance(snd, dict) and snd.get("script_hash") == tl.get("script_hash") \
                and isinstance(snd.get("voice_profile"), dict) and snd["voice_profile"].get("skipped"):
            return {**empty, "ok": True, "lines": [f"- {snd['voice_profile']['skipped']}."]}
        vp = json.loads(f.read_text(encoding="utf-8"))
        if vp.get("script_hash") != tl.get("script_hash"):
            return {**empty, "lines": ["- Voice profile: out/_build/voice-profile.json belongs to another script state (run sound.py <project> assemble again)."]}
        if vp.get("skipped"):
            return {**empty, "ok": True, "lines": [f"- {vp['skipped']}."]}
        for k in ("takes", "warnings", "notes"):
            if not isinstance(vp.get(k, []), list) or k == "takes" and k not in vp:
                raise ValueError(f"{k} is not a list")
        ws, ns = [w["text"] for w in vp.get("warnings", [])], [str(h) for h in vp.get("notes", [])]
        lines = ([f"- Voice profile (out/_build/voice-profile.json): {len(vp['takes'])} takes, {len(ws)} warnings "
                  "(tempo, pitch, jumps between neighbours of the same voice; measured, not heard)."]
                 + [f"  - {h}" for h in ns] + [f"  - WARNING: {w}" for w in ws])
        return {"ok": True, "evaluable": True, "warnings": len(ws), "notes": len(ns), "lines": lines}
    except Exception as e:   # side measurement: never stop the build (Codex review 14, 2026-12-13)
        return {**empty, "lines": [f"- Voice profile not evaluable: {type(e).__name__}: {e}"]}


def stt_default():
    """sound.stt_model when the script sets none: read from SOUND_DEFAULTS in sound.py without running it"""
    import ast
    for node in ast.parse(SOUND.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "SOUND_DEFAULTS" for t in node.targets):
            return ast.literal_eval(node.value)["stt_model"]
    raise ValueError("SOUND_DEFAULTS without stt_model in sound.py")


def mix_transcript(p, tl):
    """State of the transcript of the finished mix (sound.py <project> transcript, out\\_build\\mix_transcript.json) for report
    and final_check.json: checked (same sound.wav, compared against today's script, language and model), stale or not
    readable (each with 'reason'), or none. None for a film without spoken narration. 'checked' trusts the stored verdict:
    it checks hashes, model, language and the form of the file, it does not compare the stored text again. Never stops
    the build."""
    if tl.get("source") != "sound" or tl.get("silent") is not False:
        return None
    try:
        d = json.loads((p / "script.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if d.get("no_voice") is True or not any(MARKER.sub("", s.get("text") or "").strip() for s in d.get("segments") or []):
        return None              # music only: nothing spoken, nothing to transcribe (Codex review 19, 2026-12-21)
    b = p / "out" / "_build"
    cmd = "sound.py <project> transcript"
    out = {"file": "out/_build/mix_transcript.json", "state": "none", "lines": []}
    try:
        f, wav = b / "mix_transcript.json", b / "sound.wav"
        if not f.exists():
            out["lines"] = [f"- Transcript of the finished mix: none, wording of the mix not checked ({cmd})."]
            return out
        t = json.loads(f.read_text(encoding="utf-8"))
        problem = mix_transcript_problem(t)
        if problem:
            raise ValueError(problem)
        h = hashlib.sha256()
        if wav.exists():
            with open(wav, "rb") as w:
                for block in iter(lambda: w.read(1 << 20), b""):
                    h.update(block)
        why = None
        if not wav.exists() or t["sha256"] != h.hexdigest():
            why = "made for another sound.wav"
        else:
            now = {"script_hash": tl.get("script_hash"), "language": d.get("language") or "de",
                   "stt_model": (d.get("sound") or {}).get("stt_model") or stt_default()}
            changed = [k for k in now if t["compared_with"][k] != now[k]]
            if changed:
                why = f"compared before {', '.join(changed)} changed"
        if why:
            out.update(state="stale", reason=why)
            out["lines"] = [f"- Transcript of the finished mix: stale, {why}; run {cmd} again."]
            return out
        dev, model = t["deviations"], t["compared_with"]["stt_model"]
        out.update(state="checked", status=t["status"], deviations=len(dev), model=model, transcribed_at=t["transcribed_at"])
        lines = [f"- Transcript of the finished mix ({model}, {t['transcribed_at']}, same sound.wav): "
                 + ("equal to the narration." if t["status"] == "equal" else f"{len(dev)} deviation(s) from the narration.")]
        for x in dev:
            what = {"extra text": f"\"{x['heard']}\" (not in the narration)", "missing": f"\"{x['expected']}\" (not in the transcript)"}
            lines.append(f"  - {x['kind']} " + (f"after \"{x['after']}\"" if x["after"] else "at the start")
                         + (f" (about {x['t']} s)" if x.get("t") is not None else "")
                         + ": " + what.get(x["kind"], f"expected \"{x['expected']}\", heard \"{x['heard']}\""))
        out["lines"] = lines
    except Exception as e:   # side information: never stop the build
        out.update(state="not readable", reason=f"{type(e).__name__}: {e}"[:300])
        out["lines"] = [f"- Transcript of the finished mix: not readable ({out['reason']}); run {cmd} again."]
    return out


MIX_TRANSCRIPT_FIELDS = (("note", str), ("file", str), ("sha256", str), ("transcribed_at", str), ("compared_with", dict),
                         ("status", str), ("deviations", list), ("transcript", str), ("words", list))


def mix_transcript_problem(t):
    """None if mix_transcript.json has every documented field (kit\\sound\\README.md) with its type and a status that fits
    its deviations; otherwise the reason. Why: files with fields missing were reported as checked (Codex reviews 19 and
    19b, 2026-12-21)."""
    if not isinstance(t, dict):
        return "not a JSON object"
    for k, typ in MIX_TRANSCRIPT_FIELDS:
        if not isinstance(t.get(k), typ):
            return f"field {k} missing or not {typ.__name__}"
    for k, typ in (("script_hash", str), ("language", str), ("stt_model", str)):
        if not isinstance(t["compared_with"].get(k), typ):
            return f"compared_with.{k} missing or not {typ.__name__}"
    if not re.fullmatch(r"[0-9a-f]{64}", t["sha256"]):
        return "sha256 is no sha256"
    if t["status"] not in ("equal", "deviation"):
        return f"status {t['status']!r} is neither equal nor deviation"
    if (t["status"] == "equal") != (not t["deviations"]):
        return f"status {t['status']} does not fit {len(t['deviations'])} deviation(s)"
    for x in t["deviations"]:
        if not (isinstance(x, dict) and x.get("kind") in ("extra text", "missing", "different")
                and all(isinstance(x.get(k), str) for k in ("expected", "heard", "after"))
                and (x.get("t") is None or (isinstance(x["t"], (int, float)) and not isinstance(x["t"], bool)))):
            return f"deviation {x!r} lacks kind, expected, heard, after or a number t"
    if not all(isinstance(w, dict) for w in t["words"]):
        return "words holds an entry that is not an object"
    return None


def report(p, d, tl, rep, info, res, det, sheet_list, note=None, bal=None):
    z = [f"# Check report: {d['title']}", "", f"As of {time.strftime('%Y-%m-%d %H:%M')}; timeline {tl['source']} ({tl['total']:.2f} s); "
         f"{d['width']}×{d['height']} at {d['fps']} fps.", ""] + ([note, ""] if note else []) + ["## Measured (by code)", ""]
    how = "every frame" if rep.get("every_frame") else (f"grid {rep['thresholds']['grid']} s plus 3 samples after every scene change; "
                                                      "errors lasting one frame only show in the strip or in 'render'/'check' (every frame)")
    z.append(f"- Page check: {rep['samples']} samples ({how}), "
             f"{rep['errors']} errors, {rep['warnings']} warnings, {rep['disabled']} disabled.")
    for m in rep["findings"]:
        z.append(f"  - {m['level']}: {m['check']} at {m['t']} s, {m['scene']}, {m['element']}: {m['value']} (threshold {m['threshold']})"
                 + (f"; reason: {m['reason']}" if m.get("reason") else ""))
    z += balance_lines(bal)
    z += voice_profile_lines(p, tl)
    z += (mix_transcript(p, tl) or {}).get("lines", [])
    if res:
        g = res["measured"]["ffprobe"]
        z.append(f"- MP4 (ffprobe): {g['codec']}, {g['width']}×{g['height']}, {g['fps']} fps, {g['pix_fmt']}, {g['frames']} frames, {g['duration_s']} s, "
                 f"{'with sound' if g['sound'] else 'silent'}, {g['size_mb']} MB.")
        if "loudness" in res["measured"]:
            l = res["measured"]["loudness"]
            z.append(f"- Loudness (ebur128): {l['integrated_lufs']} LUFS integrated, true peak {l['true_peak_dbfs']} dBFS. Measured, not heard.")
        else:
            z.append("- Loudness: no audio track, not measured.")
        n = res["measured"]["seams"]
        if n is None:
            z.append("- Seams not checked: part boundaries unknown (out/build.json missing).")
        else:
            z.append(f"- Seams of the parts rendered in parallel: {len(n)} checked, {sum(1 for x in n if not x['ok'])} conspicuous "
                     f"(MP4 frames against freshly rendered reference, 4 frames each).")
        z.append(f"- Black frame (blackdetect ≥ 0.1 s): {res['measured']['black'] or 'none'}; still frame (freezedetect ≥ 2 s): {res['measured']['still_from_2s'] or 'none'} (report only).")
        z += still_lines(res)
        for f in res["errors"]:
            z.append(f"  - ERROR: {f}")
    if det:
        z.append(f"- Determinism: {len(det['times'])} frames from {min(det['times']):.2f} to {max(det['times']):.2f} s rendered twice "
                 f"(second page, reverse order), {det_short(det)}.")
        for x in det.get("details", []):
            z.append(f"  - {x['t']} s: {x['pixel']} pixels differ, up to {x['max_diff']} steps, region x {x['region'][0]}–{x['region'][2]}, "
                     f"y {x['region'][1]}–{x['region'][3]}; out/review/{x['diff']}, out/review/{x['region_image']}")
        if det.get("noise"):
            z.append(f"  - Raster noise below the visibility threshold (at most 2 steps on at most max(0.01 % of the area, 64 pixels), does not count as a difference) at "
                     + ", ".join(f"{x['t']} s ({x['pixel']} pixels, {x['max_diff']} steps)" for x in det["noise"]) + ".")
    z += ["", "## Created for viewing (counts as viewed only once someone has opened the images)", ""]
    z += [f"- out/review/{b}" for b in sheet_list]
    if res:
        z.append(f"- {res['measured']['mp4_sheet']}")
    z += ["", "## Checked by nobody", "",
          "- Motion in the running film: judged at most from strips and sheets, not during playback.",
          "- Sound: " + ("measured (loudness), not heard; pronunciation, stress, mix are only heard by a person." if res and res["measured"]["ffprobe"]["sound"] else "no sound in the film."),
          "- Colour contrast, content, facts, effect and legal matters (AI notice, image rights) are checked by no code."]
    if rep.get("canvas"):
        z.append(f"- Canvas content in {', '.join(rep['canvas'])}: what is drawn in the canvas (text too) is not seen by the page check.")
    if rep.get("still_unchecked"):
        z.append(f"- Standstill not checkable in {', '.join(rep['still_unchecked'])}: everyFrame without return value (signature).")
    z.append("")
    f = p / "out" / "review" / "report.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(z), encoding="utf-8")
    return f


# ---------------------------------------------------------------- commands
def prepare(p, prefer_sound, stale_ok=False):
    d = check_script(p, load_script(p))
    tl = timeline(p, d, prefer_sound, stale_ok)
    say(f"Timeline: {tl['total']:.2f} s, {len(tl['segments'])} segments ({tl['source']})")
    check_node()
    return d, tl, write_data(p, d, tl)


COLOR_VARIABLE = re.compile(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8}|(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch)\([^)]*\))\s*(?=[;}])")


def color_variables(f):
    """CSS variables with a colour value (#hex, rgb(), hsl(), …) from a style.css, comments excluded"""
    t = re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S)
    return {n: re.sub(r"\s+", "", v).lower() for n, v in COLOR_VARIABLE.findall(t)}


def placeholder_note(p, d):
    """Note template_look: style.css still carries all colour values of the template under tools\\. Not a page check
    (not in checks.json, no effect on the exit), so that phase 1 stays green; series projects do not get it."""
    template, own = TEMPLATE / "style.css", p / "style.css"
    if d.get("series") or not template.exists() or not own.exists():
        return None
    v, e = color_variables(template), color_variables(own)
    if v and all(e.get(n) == w for n, w in v.items()):
        return "Note: style.css still carries the template's placeholder look; develop the look with film.py look"
    return None


def cmd_preview(p, a):
    # the finished timeline when sound.py status reports it current, otherwise the estimate: after the sound the sheets
    # showed reading time errors of the estimate that the real times do not have (2026-12-21)
    d, tl, data = prepare(p, prefer_sound=True, stale_ok=True)
    nt = placeholder_note(p, d)
    rep = page_check(p, data)
    sl, kf = sheets(p, data, rep, d["fps"])
    bal = balance(p, d, kf, sample_film=bool(nt))
    report(p, d, tl, rep, None, None, None, sl, note=nt, bal=bal)
    say("Sheets: " + ", ".join(sl))
    say_balance(bal)
    if nt:
        say(nt)
    return 1 if rep["errors"] else 0


def cmd_check(p, a):
    d, tl, data = prepare(p, prefer_sound=True)
    nt = placeholder_note(p, d)
    rep = page_check(p, data, every_frame=True)
    if nt:
        say(nt)
    if a.page_only:
        return 1 if rep["errors"] else 0
    sl, kf = sheets(p, data, rep, d["fps"])
    bal = balance(p, d, kf, sample_film=bool(nt))
    say_balance(bal)
    res = det = None
    build_f = p / "out" / "build.json"
    mp4 = p / "out" / "film.mp4"
    if mp4.exists():
        # an existing MP4 is always measured against the timeline; without build.json only the part boundaries are missing
        build = json.loads(build_f.read_text(encoding="utf-8")) if build_f.exists() else {}
        res = final_check(p, data, mp4, rep, d, tl, build.get("boundaries"), sound_expected(tl) or build.get("sound") == "sound.wav",
                          sample_film=bool(nt))
        (p / "out" / "_build" / "final_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        for f in res["errors"]:
            say("  ERROR " + f)
        for f in res["warnings"]:
            say("  WARNING " + f)
        for f in res["notes"]:
            say("  NOTE " + f)
    det = determinism(p, data, rep, d["fps"])
    print_determinism(det)
    f = report(p, d, tl, rep, None, res, det, sl, note=nt, bal=bal)
    for z in voice_profile_lines(p, tl) + (mix_transcript(p, tl) or {}).get("lines", []):
        say(z.strip().lstrip("- "))
    say(f"Report: {f}")
    return 1 if rep["errors"] or (res and res["errors"]) or not det["equal"] else 0


def det_short(det):
    """exact equality kept apart from tolerated raster noise"""
    if not det["equal"]:
        return "DIFFERENCE at " + ", ".join(map(str, det["differing"]))
    if det.get("hashes_equal", not det.get("noise")):
        return "all hashes equal"
    return f"equal except for raster noise in {len(det['noise'])} frames (hashes differ there)"


def print_determinism(det):
    say(f"Determinism: {len(det['times'])} frames, {det_short(det)}")
    for x in det.get("details", []):
        say(f"  ERROR Determinism at {x['t']} s: {x['pixel']} pixels, up to {x['max_diff']} steps, region {x['region']}; out\\review\\{x['diff']}")


def cmd_render(p, a):
    d, tl, data = prepare(p, prefer_sound=True)
    fps = d["fps"]
    nt = placeholder_note(p, d)
    rep = page_check(p, data, every_frame=True)
    if nt:
        say(nt)
    if rep["errors"] and not a.anyway:
        raise Abort(f"Page check: {rep['errors']} errors (above); fix them or disable them with a reason (checks.off), --anyway only for viewing")
    if rep["errors"]:
        say(f"WARNING --anyway: rendering for viewing, exit stays 1 because of {rep['errors']} check errors")
    sl, kf = sheets(p, data, rep, fps)
    bal = balance(p, d, kf, sample_film=bool(nt))
    out = p / "out"
    wav = out / "_build" / "sound.wav"
    with_sound = sound_expected(tl)
    if with_sound and not wav.exists():
        raise Abort(f"timeline.json expects sound (\"silent\": false), but {wav} is missing; run again: python -X utf8 \"{SOUND}\" \"{p}\" assemble")
    if wav.exists() and not with_sound:
        say("WARNING out\\_build\\sound.wav is there, but the timeline is only estimated or silent; building silent")
    lst, dt, boundaries, reused, N = render(p, data, d, tl, a.parts)
    mp4 = out / "film.mp4"
    cmd = ["-v", "error", "-f", "concat", "-safe", "0", "-i", lst]
    if with_sound:
        cmd += ["-i", wav, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
    cmd += ["-c:v", "copy", "-movflags", "+faststart", "-t", f"{tl['total']:.3f}", mp4]
    ff(*cmd)
    web = out / "film_web.mp4"
    ff("-v", "error", "-i", mp4, "-c:v", "libx264", "-preset", "slow", "-crf", "24", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p",
       "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", *(["-c:a", "aac", "-b:a", "128k"] if with_sound else ["-an"]),
       "-movflags", "+faststart", web)
    pt = d.get("poster")
    pt = float(pt) if isinstance(pt, (int, float)) else (tl["markers"].get(pt) if isinstance(pt, str) else rep["info"]["scenes"][0]["settled"])
    pn = min(N - 1, round(pt * fps))
    poster = out / "poster.jpg"
    ff("-v", "error", "-i", mp4, "-vf", f"select='eq(n\\,{pn})'", "-frames:v", "1", "-q:v", "2", poster)
    say(f"MP4: {mp4} ({mp4.stat().st_size / 1e6:.2f} MB), rendering {dt:.1f} s, {reused} of {N} frames reused")
    res = final_check(p, data, mp4, rep, d, tl, boundaries, with_sound, sample_film=bool(nt))
    det = determinism(p, data, rep, fps)
    info = {"title": d["title"], "project": str(p), "width": d["width"], "height": d["height"], "fps": fps, "duration_s": tl["total"],
            "timeline": tl["source"], "sound": "sound.wav" if with_sound else f"silent ({'timeline silent' if tl.get('silent') else 'only estimated timeline'})",
            "mp4": str(mp4), "web": str(web), "web_mb": round(web.stat().st_size / 1e6, 2), "poster": str(poster), "poster_t": round(pn / fps, 3),
            "size_mb": round(mp4.stat().st_size / 1e6, 2), "render_time_s": round(dt, 1),
            "render_time_per_video_minute_s": round(dt / max(1e-6, tl["total"] / 60), 1), "parts": len(boundaries) - 1, "boundaries": boundaries,
            "frames": N, "reused": reused,
            "checks": {"errors": rep["errors"], "warnings": rep["warnings"], "disabled": rep["disabled"]},
            "balance": {k: v for k, v in (bal or {}).items() if k != "frames"} or None,
            "final_check": res, "determinism": {"equal": det["equal"], "differing": det["differing"], "frames": len(det["times"])}}
    (out / "build.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "_build" / "final_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    f = report(p, d, tl, rep, info, res, det, sl, note=nt, bal=bal)
    for x in res["errors"]:
        say("  ERROR " + x)
    for x in res["warnings"]:
        say("  WARNING " + x)
    say_balance(bal)
    print_determinism(det)
    for z in voice_profile_lines(p, tl) + (mix_transcript(p, tl) or {}).get("lines", []):
        say(z.strip().lstrip("- "))
    say(f"Report: {f}")
    return 1 if rep["errors"] or res["errors"] or not det["equal"] else 0


def cmd_strip(p, a):
    d, tl, data = prepare(p, prefer_sound=True)
    fps, W = d["fps"], d["width"]
    n0 = max(0, round((a.t - a.duration / 2) * fps))
    n1 = min(round(tl["total"] * fps) - 1, round((a.t + a.duration / 2) * fps))
    file = p / "out" / "review" / f"strip_t{a.t:06.2f}_{a.duration:.2f}s.png"
    spec = {"sheets": [{"file": str(file), "title": f"Strip around {a.t:.2f} s, every frame ({n1 - n0 + 1} frames)",
                        "columns": max(1, min(6, 1800 // a.tile)), "scale": a.tile / W,
                        "tiles": [{"t": n / fps, "label": f"{n / fps:.2f} s · frame {n}"} for n in range(n0, n1 + 1)]}]}
    sf = p / "out" / "_build" / "strip.json"
    sf.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    node_run(data, p, "sheets", sf, what="Strip")
    say(f"Strip: {file}")
    return 0


def cmd_crop(p, a):
    d, tl, data = prepare(p, prefer_sound=True)
    b, h = a.width or 640, a.height or 360
    x, y = max(0, min(d["width"] - b, a.x - b // 2)), max(0, min(d["height"] - h, a.y - h // 2))
    t = fr(a.t, d["fps"])
    file = p / "out" / "review" / f"crop_t{t:06.2f}_x{a.x}_y{a.y}.png"
    spec = {"sheets": [{"file": str(file), "title": f"Crop around ({a.x}, {a.y}) at {t:.2f} s, full resolution", "columns": 1, "scale": 1,
                        "tiles": [{"t": t, "label": f"{t:.2f} s · frame {round(t * d['fps'])} · x {x}–{x + b}, y {y}–{y + h}", "clip": {"x": x, "y": y, "width": b, "height": h}}]}]}
    sf = p / "out" / "_build" / "crop.json"
    sf.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    node_run(data, p, "sheets", sf, what="Crop")
    say(f"Crop: {file}")
    return 0


def cmd_sound(p, a):
    check_script(p, load_script(p))
    sound_call(p, "takes")
    sound_call(p, "assemble")
    return 0


def cmd_transcript(p, a):
    """sound.py <project> transcript (paid, one transcription): its output and its exit, 1 on a deviation"""
    if not SOUND.exists():
        raise Abort(f"{SOUND} missing: the sound part of the kit is not installed")
    return subprocess.run([sys.executable, "-X", "utf8", str(SOUND), str(p), "transcript"]).returncode


def load_look():
    """axes.json and used.json from look\\; check the structure so that a typo in the register does not silently exclude nothing"""
    try:
        axes = json.loads((LOOK / "axes.json").read_text(encoding="utf-8"))["axes"]
        reg_f = LOOK / "used.json"
        reg_d = json.loads(reg_f.read_text(encoding="utf-8")) if reg_f.exists() else {"looks": []}
    except (OSError, json.JSONDecodeError, KeyError, AttributeError) as e:
        raise Abort(f"{LOOK}: axes.json or used.json not readable ({e})")
    # register strict: a typo in a key must not silently switch off the repetition guard
    if not isinstance(reg_d, dict) or not isinstance(reg_d.get("looks"), list) or set(reg_d) - {"note", "looks"}:
        raise Abort(f"{reg_f}: expected {{\"note\"?, \"looks\": [...]}}, found keys {sorted(reg_d) if isinstance(reg_d, dict) else type(reg_d).__name__}")
    reg = reg_d["looks"]
    f, ids = [], {}
    for i, e in enumerate(reg):
        if not isinstance(e, dict):
            raise Abort(f"{reg_f}: entry {i + 1} is not an object ({e!r})")
        foreign = set(e) - {"film", "date"} - set(axes)
        if foreign:
            f.append(f"used.json, {e.get('film', '?')}: unknown keys {sorted(foreign)}")
    for ax, values in axes.items():
        ok = isinstance(values, list) and all(isinstance(w, dict) and all(isinstance(w.get(k), str) and w[k].strip() for k in ("id", "name", "description")) for w in values)
        if not ok or len(values) < 2:
            f.append(f"axes.json, {ax}: at least two values with id, name, description")
            continue
        ids[ax] = [w["id"] for w in values]
        if len(set(ids[ax])) != len(ids[ax]):
            f.append(f"axes.json, {ax}: duplicate id")
    if len(axes) < LOOK_MIN_DIFFERENT:
        f.append(f"axes.json: {len(axes)} axes, at least {LOOK_MIN_DIFFERENT} needed")
    for e in reg:
        for ax in ids:
            if e.get(ax) not in ids[ax]:
                f.append(f"used.json, {e.get('film', '?')}: {ax} = {e.get(ax)!r} does not exist in axes.json")
    if f:
        raise Abort("Look files have errors:\n  " + "\n  ".join(f))
    return axes, reg


def look_min_different(drawn):
    """pairwise distance of the candidates: LOOK_MIN_DIFFERENT axes, with fewer drawn axes at most their number minus one,
    at least one"""
    return max(1, min(LOOK_MIN_DIFFERENT, drawn - 1))


def given_axes(text, axes):
    """--given ground,music: axes the brief fixes, in the order of axes.json; unknown names abort"""
    if (text or "").strip() == "none":
        return []                       # --redraw without the given axes of the previous draw
    names = [x.strip() for x in (text or "").split(",") if x.strip()]
    if not names:
        raise Abort(f"--given needs axis names with commas, such as ground,music ({', '.join(axes)})")
    unknown = [n for n in names if n not in axes]
    if unknown:
        raise Abort(f"--given: unknown axis {', '.join(unknown)}; the axes in look\\axes.json are {', '.join(axes)}")
    if set(names) == set(axes):
        raise Abort(f"--given names all {len(axes)} axes: there is nothing to draw. Then look.md holds the look from the "
                    "brief, without film.py look and without look-draw.json")
    return [ax for ax in axes if ax in names]


def draw_look(axes, reg, seed, count, given=()):
    """count candidates (one id per drawn axis): different from each other in at least look_min_different axes, equal to no
    register entry in more than LOOK_MAX_SAME_REGISTER axes. Axes the brief fixes (given) are not drawn, and distance,
    register and lock count only the drawn axes. Same seed, same given and same files: same draw."""
    rng = random.Random(seed)
    drawn = [ax for ax in axes if ax not in given]
    need = look_min_different(len(drawn))
    same = lambda x, y: sum(x[ax] == y.get(ax) for ax in drawn)
    # the most visible axes repeat no value of the last two built looks
    locked = {ax: {e.get(ax) for e in reg[-LOOK_LOCKED_LAST:]} for ax in LOOK_LOCKED_AXES if ax in drawn}
    free = {ax: [w for w in values if w["id"] not in locked.get(ax, ())] for ax, values in axes.items() if ax in drawn}
    empty = [ax for ax, w in free.items() if not w]
    if empty:
        raise Abort(f"Axis {', '.join(empty)}: all values are in the last {LOOK_LOCKED_LAST} looks of the register; "
                    "more values in look\\axes.json")
    cand = []
    for _ in range(LOOK_ATTEMPTS):
        if len(cand) == count:
            break
        k = {ax: rng.choice(values)["id"] for ax, values in free.items()}
        if all(same(k, r) <= LOOK_MAX_SAME_REGISTER for r in reg) and all(len(drawn) - same(k, x) >= need for x in cand):
            cand.append(k)
    if len(cand) < count:
        raise Abort(f"after {LOOK_ATTEMPTS} attempts only {len(cand)} of {count} candidates that differ pairwise in at least "
                    f"{need} axes and match no register entry in more than {LOOK_MAX_SAME_REGISTER} "
                    "axes; fewer candidates (--count) or more values in look\\axes.json")
    return cand


def choose_look(p, a):
    """Choice among the candidates that carry the idea (the agent's judgement or Lukas' choice): the script draws one of them
    with the seed of the draw and writes it to look-draw.json. Why: in two of two trial runs, two agents chose the same look
    type with the same reasoning from different draws; the chance was in the draw, the preference in the choice."""
    target = p / "look-draw.json"
    if not target.exists():
        raise Abort(f"{target} missing; run film.py look first")
    draw = json.loads(target.read_text(encoding="utf-8"))
    if draw.get("choice"):
        raise Abort(f"{target} already holds a choice ({draw['choice']}); nothing changed. New draw: film.py look --redraw")
    had_none = any((x.get("choice") or {}).get("reason") == "none" for x in [draw] + [json.loads(f.read_text(encoding="utf-8")) for f in earlier_draws(p)])
    if a.reason == "agent" and not had_none:   # agent's choice only after the second draw (Codex review 14b)
        raise Abort("--reason agent applies only once none carried (--choose none); nothing written. "
                    "Before that: --choose <numbers> with the candidates that carry, or Lukas' choice with --reason lukas")
    if a.choose.strip() == "none":   # none carries: draw again at most once per project, then the agent decides
        if had_none:
            raise Abort("Already drew again once because none carried; nothing written. Now you decide with "
                        "a reason in look.md and record the choice: film.py look --choose <one number> --reason agent")
        if a.reason:
            raise Abort("--reason applies only to a single number")
        say("None carries the idea: new draw (once).")
        # the old draw is only marked when it is set aside, i.e. only once the new one is drawn
        # the axes the brief fixes stay fixed in the new draw (--redraw takes them from look-draw.json)
        return cmd_look(p, argparse.Namespace(**{**vars(a), "choose": None, "redraw": True, "given": None}),
                        old_choice={"carry": [], "number": None, "drawn": False, "reason": "none"})
    try:
        carry = sorted({int(x) for x in a.choose.split(",") if x.strip()})
    except ValueError:
        raise Abort(f"--choose expects numbers with commas, such as 1,3, or none (got: {a.choose})")
    numbers = [k["number"] for k in draw["candidates"]]
    wrong = [n for n in carry if n not in numbers]
    if not carry or wrong:
        raise Abort(f"--choose: candidates {numbers} exist, not {wrong or a.choose}")
    if len(carry) == 1 and a.reason not in LOOK_REASONS:
        raise Abort(f"--choose with one number needs --reason: {', '.join(f'{k} ({v})' for k, v in LOOK_REASONS.items())}")
    if len(carry) > 1 and a.reason:
        raise Abort("--reason applies only to a single number; among several the script draws")
    # the salt "/wahl" stays German on purpose: changing it would change which candidate the same seed draws
    number = carry[0] if len(carry) == 1 else random.Random(f"{draw['seed']}/wahl").choice(carry)
    draw["choice"] = {"carry": carry, "number": number, "drawn": len(carry) > 1, "reason": a.reason or "drawn"}
    target.write_text(json.dumps(draw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    k = next(x for x in draw["candidates"] if x["number"] == number)
    say(f"Carry the idea: {', '.join(map(str, carry))}. " + (f"Drawn with seed {draw['seed']}: candidate {number}" if len(carry) > 1
        else f"Candidate {number}: {LOOK_REASONS[a.reason]}"))
    for ax, w in k["axes"].items():
        say(f"  {ax}: {w['name']} ({w['id']})")
    for ax in draw.get("given") or []:
        say(f"  {ax}: from the brief")
    say(f"Written: {target} (choice). In look.md: per candidate carries/does not carry with a one-sentence reason, then this choice.")
    return 0


def earlier_draws(p):
    """set-aside draws look-draw.old-<n>.json, sorted by n; never overwritten (nothing gets lost)"""
    nr = lambda f: int(f.stem.rsplit("-", 1)[1])
    return sorted((f for f in p.glob("look-draw.old-*.json") if f.stem.rsplit("-", 1)[1].isdigit()), key=nr)


def cmd_look(p, a, old_choice=None):
    if a.choose is not None:
        if a.given is not None:
            raise Abort("--given belongs to the draw; --choose takes the given axes from look-draw.json")
        return choose_look(p, a)
    if a.reason:
        raise Abort("--reason belongs to --choose")
    axes, reg = load_look()
    target = p / "look-draw.json"
    if a.given is not None:
        given, source = given_axes(a.given, axes), "--given"
    elif a.redraw and target.exists():
        # --redraw keeps the axes the brief fixes, like --choose none; --given replaces them (Codex review 19, 2026-12-21)
        given = json.loads(target.read_text(encoding="utf-8")).get("given") or []
        unknown = [ax for ax in given if ax not in axes]
        if unknown:
            raise Abort(f"the previous draw gives {', '.join(unknown)}, not in look\\axes.json; state the given axes anew with --given (or --given none)")
        source = f"the previous draw ({target.name}); --given replaces them, --given none draws all"
    else:
        given, source = [], None
    drawn = [ax for ax in axes if ax not in given]
    if a.count < 1:
        raise Abort("--count must be at least 1")
    if not p.is_dir():
        raise Abort(f"Project folder {p} missing")
    earlier = earlier_draws(p)
    old = p / f"look-draw.old-{(int(earlier[-1].stem.rsplit('-', 1)[1]) if earlier else 0) + 1}.json"
    if target.exists() and not a.redraw:
        keep = given if a.given is not None else (json.loads(target.read_text(encoding="utf-8")).get("given") or [])
        again = ((f" --seed {a.seed}" if a.seed is not None else "") + (f" --count {a.count}" if a.count != 3 else "")
                 + (f" --given {','.join(keep) or 'none'}" if a.given is not None else ""))
        raise Abort(f"{target} already exists; nothing written. Draw again: film.py look --redraw{again} (the old one is set aside "
                    f"as {old.name}). " + (f"Given from the brief: {', '.join(keep)}" + (" (kept from the previous draw; --given replaces "
                    "them, --given none draws all)." if a.given is None else ".") if keep else "No axes given from the brief."))
    rnd = len(earlier) + (2 if target.exists() else 1)   # every draw in the project counts, also after --redraw
    seed = a.seed if a.seed is not None else secrets.randbelow(2 ** 32)
    cand = draw_look(axes, reg, seed, a.count, given)
    by_id = {ax: {w["id"]: w for w in values} for ax, values in axes.items()}
    draw = {"seed": seed, "round": rnd, "candidates": [{"number": i + 1, "axes": {ax: {k: by_id[ax][wid][k] for k in ("id", "name", "description")} for ax, wid in kd.items()}}
                                        for i, kd in enumerate(cand)]}
    if given:
        draw["given"] = given
    again = (f" --count {a.count}" if a.count != 3 else "") + (f" --given {','.join(given)}" if given else "")
    say(f"Look draw, seed {seed}" + ("" if a.seed is not None else " (from the operating system)") + f"; the same draw again: film.py look --seed {seed}{again}")
    if given:
        say(f"From the brief, not drawn: {', '.join(given)} (given by {source}). look.md names the brief's value for each and, "
            "for the register, the nearest value in look\\axes.json.")
    locked = [ax for ax in LOOK_LOCKED_AXES if ax in drawn]
    say(f"Register: {len(reg)} built looks; no candidate matches one in more than {LOOK_MAX_SAME_REGISTER} "
        f"{'drawn ' if given else ''}axes, any two candidates differ in at least {look_min_different(len(drawn))} of {len(drawn)}"
        f"{' drawn axes' if given else ''}" + (f"; {', '.join(locked)} without a value of the last {LOOK_LOCKED_LAST} looks" if locked else "") + "."
        + (f" Round {rnd}; earlier draws stay as look-draw.old-<n>.json." if rnd > 1 else ""))
    width = max(map(len, axes))
    for k in draw["candidates"]:
        say(f"\nCandidate {k['number']}")
        for ax, w in k["axes"].items():
            say(f"  {ax:{width}s}  {w['name']} ({w['id']}): {w['description']}")
    if target.exists():
        os.rename(target, old)   # old-<n> is free (next number); rename never overwrites
        if old_choice:
            old_draw = json.loads(old.read_text(encoding="utf-8"))
            old_draw["choice"] = old_choice
            old.write_text(json.dumps(old_draw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        say(f"\nOld version: {old}")
    target.write_text(json.dumps(draw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    say(f"\nWritten: {target}\nNext: per candidate one keyframe of the same key moment (look trial in look-trial\\), "
        "per candidate carries/does not carry with a one-sentence reason in look.md, then film.py look --choose <numbers> (references\\picture.md, \"The look comes from the material and from the draw\").")
    return 0


def cmd_new(a):
    target = Path(a.target).resolve()
    source = TEMPLATE / "series" if a.series else TEMPLATE
    files = [f for f in sorted(source.iterdir()) if f.is_file()]
    if not files:
        raise Abort(f"{source} missing or empty")
    # Check all target paths before the first write: project files and every file that would go into tools\.
    # --overwrite updates the tools: tools\ is replaced, existing project files stay untouched.
    ign = shutil.ignore_patterns("node_modules", "__pycache__", "*.pyc", "out", ".test-tmp")
    tools = [(HERE / n, Path(n)) for n in ("film.py", "README.md") if (HERE / n).exists()]
    tools += [(f, Path(f.name)) for f in HERE.glob("*.md") if f.name != "README.md"]
    # template\: comparison for the note template_look; fonts\: so that tools\film.py new (look trial) creates fonts
    for sub in ("render", "sound", "look", "template", "fonts"):
        for root, folders, names in os.walk(HERE / sub):
            skip = ign(root, folders + names)
            folders[:] = [o for o in folders if o not in skip]
            tools += [(Path(root) / n, (Path(root) / n).relative_to(HERE)) for n in names if n not in skip]
    project_files = {"script.json", "scenes.js", "style.css", "timeline.json"} | {f.name for f in files}
    there = sorted(n for n in project_files if (target / n).exists())
    # any file under tools\ (also lock files of the npm step, own files): without --overwrite write nothing
    tools_target = target / "tools"
    first = next((f for f in tools_target.rglob("*") if f.is_file()), None) if tools_target.is_dir() else None
    there_tools = [str(first.relative_to(target))] if first else []
    if (there or there_tools) and not a.overwrite:
        lst = there + there_tools
        raise Abort(f"{target} already contains {', '.join(lst)}; nothing copied "
                    "(--overwrite replaces tools\\ and leaves existing project files in place)")
    target.mkdir(parents=True, exist_ok=True)
    for f in files:
        if (target / f.name).exists():
            say(f"stays: {target / f.name} (exists, not overwritten)")
            continue
        shutil.copy2(f, target / f.name)
    if a.series and (target / "scenes.js").exists():
        say(f"WARNING {target / 'scenes.js'} is still there and gets loaded too; set it aside for the pure series")
    for u in ("assets/images", "assets/fonts", "assets/music", "assets/sfx", "takes", "out/review", "out/_build"):
        (target / u).mkdir(parents=True, exist_ok=True)
    # free fonts with OFL.txt (kit\fonts\README.md); what is already in assets\fonts stays untouched
    kept = 0
    for fam in sorted(d for d in (HERE / "fonts").glob("*") if d.is_dir()):
        for f in sorted(x for x in fam.iterdir() if x.is_file()):
            z = target / "assets" / "fonts" / fam.name / f.name
            if z.exists():
                kept += 1
                continue
            z.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, z)
    if kept:
        say(f"stays: {kept} existing file(s) in {target / 'assets' / 'fonts'} (not overwritten)")
    tl = target / "tools"
    for src_f, rel in tools:
        (tl / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_f, tl / rel)
    say(f"Tools updated: {tl}" if there_tools else f"Project created: {target}")
    npm_cmd = f'cd "{tl / "render"}" && npm install'
    if a.no_npm:
        if (HERE / "render" / "node_modules").is_dir():   # from the tools of a project, e.g. the look trial
            say(f"Build without npm with these tools: python -X utf8 \"{HERE / 'film.py'}\" --project \"{target}\" preview")
        else:
            say(f"Still needed (once, loads Playwright 1.61.0): {npm_cmd}")
        return 0
    npm = shutil.which("npm")
    if not npm:
        raise Abort(f"npm missing from PATH; afterwards: {npm_cmd}")
    say(f"npm install in {tl / 'render'} ...")
    r = subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=str(tl / "render"))
    if r.returncode != 0:
        raise Abort(f"npm install exit {r.returncode}; by hand: {npm_cmd}")
    say(f"Done. Next: python -X utf8 \"{tl / 'film.py'}\" preview")
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", help="project folder (default: folder above tools\\ or the current directory)")
    sp = ap.add_subparsers(dest="command", required=True)
    x = sp.add_parser("new"); x.add_argument("target"); x.add_argument("--no-npm", action="store_true"); x.add_argument("--overwrite", action="store_true")
    x.add_argument("--series", action="store_true", help="series project: example script with the eight scene kinds, without scenes.js")
    x = sp.add_parser("look", help="free: draw a look (look-draw.json in the project)")
    x.add_argument("--seed", type=int, help="same seed, same files: same draw (default: from the operating system)")
    x.add_argument("--count", type=int, default=3); x.add_argument("--redraw", action="store_true", help="set an existing look-draw.json aside as look-draw.old-<n>.json (never overwritten)")
    x.add_argument("--choose", metavar="1,3", help="candidates that carry the idea; the script draws one of them with the seed")
    x.add_argument("--reason", choices=["single", "lukas", "agent"], help="required with a single number: why this one")
    x.add_argument("--given", metavar="ground,music", help="axes the brief fixes: not drawn, recorded as given in look-draw.json. "
                   "--redraw and --choose none keep the given axes of the previous draw; --given on --redraw replaces them, "
                   "--given none draws all axes")
    sp.add_parser("preview", help="free: finished timeline.json if sound.py status reports it current, otherwise the estimate; page check, sheets")
    x = sp.add_parser("check"); x.add_argument("--page-only", action="store_true")
    x = sp.add_parser("render"); x.add_argument("--parts", type=int, default=0); x.add_argument("--anyway", action="store_true")
    sp.add_parser("sound")
    sp.add_parser("transcript", help="paid: sound.py transcript, the finished mix against the narration")
    x = sp.add_parser("all"); x.add_argument("--parts", type=int, default=0); x.add_argument("--anyway", action="store_true")
    x = sp.add_parser("strip"); x.add_argument("t", type=float); x.add_argument("duration", type=float, nargs="?", default=0.5)
    x.add_argument("--tile", type=int, default=300, help="width of a tile in px (default 300; larger = more readable, fewer columns)")
    x = sp.add_parser("crop"); x.add_argument("t", type=float); x.add_argument("x", type=int); x.add_argument("y", type=int)
    x.add_argument("width", type=int, nargs="?"); x.add_argument("height", type=int, nargs="?")
    x = sp.add_parser("balance", help="free: occupied area and centre of gravity of any finished MP4")
    x.add_argument("mp4"); x.add_argument("--every", type=float, default=None, help="seconds between two measured frames (default 1, in a film under 8 s an eighth of its length)")
    x.add_argument("--json", help="also write the measurement to this file")
    a = ap.parse_args()
    try:
        if a.command == "new":
            return cmd_new(a)
        if a.command == "balance":
            return cmd_balance(a)
        p = project_of(a)
        if a.command == "all":
            cmd_sound(p, a)
            return cmd_render(p, a)
        return {"look": cmd_look, "preview": cmd_preview, "check": cmd_check, "render": cmd_render, "sound": cmd_sound,
                "transcript": cmd_transcript, "strip": cmd_strip, "crop": cmd_crop}[a.command](p, a)
    except Abort as e:
        print(f"Aborted: {e}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
