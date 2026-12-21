"""Sound track of a film: preview timeline, takes (paid), assembly with mix, timeline and subtitles.

  python -X utf8 sound.py <project> preview     free, standard library only: out\\_build\\timeline_preview.json
  python -X utf8 sound.py <project> takes       paid (budget_usd): takes\\<id>.flac + .json, costs.jsonl
  python -X utf8 sound.py <project> assemble    free, local: timeline.json, out\\film.vtt, out\\_build\\voice.wav,
                                                out\\_build\\sound.wav (-16 LUFS, 48 kHz, stereo), out\\_build\\sound.json;
                                                no sound at all: no sound.wav, timeline.json with "silent": true;
                                                "no_voice": true: reading text, no takes, source "reading_text"
  python -X utf8 sound.py <project> status      free, standard library only: "current" (exit 0),
                                                "no timeline.json" (exit 0) or "stale: <reason>" (stderr, exit 1)
  python -X utf8 sound.py <project> transcript  paid (one transcription, budget_usd): out\\_build\\sound.wav against the
                                                narration, out\\_build\\mix_transcript.json; exit 1 on a deviation

Exit 0 = fine; otherwise one line with the reason on stderr. Warnings go to stderr and into the JSON concerned.
File formats and fields: README.md. Standard library only at the top, everything else is loaded when needed.
"""
import difflib, hashlib, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SR_TAKE = 24000
SR_MIX = 48000
WPM_PREVIEW = 140
MARKER = re.compile(r"\{([A-Za-z0-9_]+)\}")
# scene anchors of the engine; the same names as in film.py, so the direct sound commands refuse them too
# (Codex review 15, round 2, 2026-12-13: sound.py takes would have paid for a script film.py refuses)
RESERVED_MARKERS = ("start", "visible", "end")
LANGUAGE_NAME = {"de": "German", "en": "English", "fr": "French", "es": "Spanish", "it": "Italian", "nl": "Dutch"}
SOUND_DEFAULTS = {
    "tts_model": "google/gemini-3.8-flash-tts",
    "stt_model": "openai/whisper-large-v3",
    "target_wpm": 145,             # goes into the direction profile ({tempo}) and is the yardstick of the tempo check
    "tempo_tolerance": 0.12,       # warning if a take deviates from the target tempo by more than 12 %
    "min_words": 12,               # warning below: short texts tempt the model to speak beyond the script
    "attempts": 3,                 # takes per segment before aborting
    "alignment_model": None,       # None = default of the language (align.DEFAULT_MODELS)
    "alignment_spelling": {},      # {word: spelling for the alignment}
}
DEFAULT_VOICE = "Vindemiatrix"


class Aborted(SystemExit):
    pass


def read_text(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def read_json(p):
    return json.loads(read_text(p))


def warn(text, collected=None):
    print(f"WARNING: {text}", file=sys.stderr, flush=True)
    if collected is not None:
        collected.append(text)


# ------------------------------------------------------------------ script and text
def load(project):
    p = os.path.join(project, "script.json")
    if not os.path.isfile(p):
        raise Aborted(f"script.json missing in {project}")
    try:
        d = read_json(p)
    except ValueError as e:
        raise Aborted(f"script.json is not valid JSON: {e}") from None
    segs = d.get("segments") or []
    if not segs:
        raise Aborted("script.json has no segments")
    ids = [s.get("id") for s in segs]
    if None in ids or len(set(ids)) != len(ids):
        raise Aborted("segment IDs missing or not unique")
    if "total" in ids:   # key of the sum in sound.json interpolated_words (Codex review 15, 2026-12-13)
        raise Aborted("segment id total is reserved (key of the sum in sound.json); choose another id")
    for s in segs:
        if not speaks(s) and "duration" not in s:
            raise Aborted(f"silent segment {s['id']} needs 'duration'")
    fps = d.get("fps", 30)
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise Aborted(f"fps must be an integer > 0 (is: {fps!r}); 29.97 and the like are not supported")
    for s in segs:
        if "voice" in s and not (isinstance(s["voice"], str) and s["voice"].strip()):
            raise Aborted(f"segment {s['id']}: voice must be a voice name (is: {s['voice']!r})")
    vd = d.get("voice_directions")
    if vd is not None and not (isinstance(vd, dict) and all(isinstance(v, str) and v.strip() for v in vd.values())):
        raise Aborted("voice_directions must be {voice: direction text or path}")
    if not isinstance(d.get("no_voice", False), bool):
        raise Aborted(f"no_voice must be true or false (is: {d['no_voice']!r})")
    return d


# Fingerprint for 'status': timing- and sound-relevant script data (interface to the picture part, do not extend
# without agreement). Not in it: scene, picture fields, budget_usd, checks.
HASH_SEGMENT = ("id", "text", "tts", "duration", "pause_before", "mood")
HASH_HEADER = ("lead_in", "pause", "lead_out", "fps", "voice", "direction", "pronunciation", "language", "music", "sfx",
               "sound", "no_voice")


def script_hash(project, d):
    """sha256 (16 hex) over the fields above, raw values from script.json. 'direction' goes in as resolved text
    (path -> file content, empty -> direction_default.txt), so a changed direction file makes the timeline stale."""
    header = {k: d.get(k) for k in HASH_HEADER}
    if d.get("voice_directions"):                 # like "voice" on the segment: only when set
        header["voice_directions"] = d["voice_directions"]
    try:
        header["direction"] = direction_template(project, d)
    except Aborted:
        pass
    segments = []
    for s in d["segments"]:
        e = {k: s.get(k) for k in HASH_SEGMENT}
        if s.get("voice"):                        # only when set: existing timelines stay current
            e["voice"] = s["voice"]
        if speaks(s) and not no_voice(d):         # spoken request (prompt with {title} etc.) = take hash
            try:
                e["take"] = take_hash(project, d, s)
            except Aborted:
                e["take"] = None
        segments.append(e)
    data = {"header": header, "segments": segments, "files": input_files(project, d)}
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def input_files(project, d):
    """{path: sha256-16 of the content | None (missing)} of the files named in music and sfx: a bed replaced under the
    same name makes the timeline stale."""
    names = [(d.get("music") or {}).get("file")] + [x.get("file") for x in (d.get("sfx") or []) if isinstance(x, dict)]
    out = {}
    for n in filter(None, names):
        p = n if os.path.isabs(n) else os.path.join(project, n)
        if not os.path.isfile(p):
            out[n] = None
            continue
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        out[n] = h.hexdigest()[:16]
    return out


def takes_state(project, d):
    """sha256-16 over the take files of all spoken segments: tells apart two recordings of the same prompt that the
    script_hash does not tell apart (Codex review 14b, 2026-12-13)."""
    h = hashlib.sha256()
    for s in d["segments"]:
        if not speaks(s):
            continue
        fl = paths(project, s["id"])[0]
        h.update(s["id"].encode("utf-8") + b"\0")
        if not os.path.isfile(fl):
            h.update(b"missing\0")
            continue
        with open(fl, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()[:16]


def timeline_state(project, d):
    """("current", None), ("missing", None) or ("stale", reason): the state 'status' reports, without printing."""
    p = os.path.join(project, "timeline.json")
    if not os.path.isfile(p):
        return "missing", None
    tl = {}
    try:
        tl = read_json(p)
        old = tl.get("script_hash")
    except ValueError:
        old = None
        reason = "timeline.json is not valid JSON"
    else:
        reason = "timeline.json has no script_hash"
    missing = [n for n, h in input_files(project, d).items() if h is None]
    if missing:
        return "stale", f"file from music/sfx missing: {', '.join(missing)}"
    new = script_hash(project, d)
    if old == new and tl.get("takes_state") and tl["takes_state"] != takes_state(project, d):
        # same prompt, but a different recording (set-aside, attempt restored, takes): the sound build no longer holds
        return "stale", "takes changed since the last assemble; run 'sound.py <project> assemble' again"
    if old == new:
        return "current", None
    if old:
        reason = f"script changed (timeline {old}, script {new}); run 'sound.py <project> assemble' again"
    return "stale", reason


def status(project):
    """Exit 0 'current' or 'no timeline.json'; exit 1 with 'stale: <reason>' on stderr."""
    state, reason = timeline_state(project, load(project))
    if state == "missing":
        print("no timeline.json")
        return 0
    if state == "current":
        print("current")
        return 0
    print(f"stale: {reason}", file=sys.stderr)
    return 1


def sound_cfg(d):
    cfg = dict(SOUND_DEFAULTS)
    cfg.update(d.get("sound") or {})
    return cfg


def language(d):
    return d.get("language", "de")


def normalise(text, lang="de"):
    """Words for alignment and word count: lower case, hyphen as boundary, letters only.
    Note: words without any letters (digits only) drop out."""
    t = text.lower().replace("-", " ")
    t = re.sub(r"[^a-zäöüß\s]", " ", t) if lang == "de" else re.sub(r"[^\w\s]|[\d_]", " ", t)
    return t.split()


def narration(seg):
    """Display text without markers (subtitles, check)."""
    return re.sub(r"\s+", " ", MARKER.sub("", seg.get("text", ""))).strip()


def tts_text(seg):
    return seg.get("tts") or narration(seg)


def speaks(seg):
    """Segment has text. Whether it is spoken is also decided by no_voice(d)."""
    return bool(narration(seg))


def no_voice(d):
    """Header field "no_voice": true: text is reading text in the picture and is never spoken (no takes, no subtitles)."""
    return d.get("no_voice") is True


def tokens(seg, lang):
    """Display tokens: [{'w': 'Word,', 'n': ['word'], 'markers': [...]}], plus markers at the segment end."""
    out, pending = [], []
    for raw in seg.get("text", "").split():
        names = MARKER.findall(raw)
        word = MARKER.sub("", raw)
        pending += names
        if not word:
            continue
        out.append({"w": word, "n": normalise(word, lang), "markers": pending})
        pending = []
    return out, pending


def voice_of(d, seg):
    """Voice of a segment: field "voice" on the segment (second role, 2026-12-13), else the voice of the header."""
    return seg.get("voice") or d.get("voice") or DEFAULT_VOICE


def direction_template(project, d, voice=None):
    """Direction profile; with voice its own from "voice_directions": {voice: text or path}, if one is there."""
    own = (d.get("voice_directions") or {}).get(voice) if voice else None
    r = own or d.get("direction")
    if not r:
        return read_text(os.path.join(HERE, "direction_default.txt"))
    p = r if os.path.isabs(r) else os.path.join(project, r)
    if "\n" not in r and len(r) < 260 and os.path.isfile(p):
        return read_text(p)
    if r.lower().endswith(".txt") and "\n" not in r:
        raise Aborted(f"direction file {r} not found")
    return r


def prompt(project, d, seg):
    template = direction_template(project, d, voice_of(d, seg))
    if "{text}" not in template:
        raise Aborted("direction profile has no placeholder {text}")
    a = d.get("pronunciation") or []
    a = " ".join(a) if isinstance(a, list) else str(a)
    values = {"{title}": d.get("title", ""), "{language}": LANGUAGE_NAME.get(language(d), language(d)),
              "{tempo}": str(sound_cfg(d)["target_wpm"]), "{pronunciation}": (" " + a) if a else "",
              "{mood}": seg.get("mood", "calm, matter-of-fact")}
    for k, v in values.items():
        template = template.replace(k, v)
    return template.rstrip().replace("{text}", tts_text(seg))   # text last: braces in the text stay untouched


def take_hash(project, d, seg):
    key = {"v": 1, "model": sound_cfg(d)["tts_model"], "voice": voice_of(d, seg),
           "prompt": prompt(project, d, seg)}
    return hashlib.sha256(json.dumps(key, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def paths(project, sid):
    t = os.path.join(project, "takes")
    return os.path.join(t, sid + ".flac"), os.path.join(t, sid + ".json")


def take_current(project, d, seg):
    fl, js = paths(project, seg["id"])
    if not (os.path.exists(fl) and os.path.exists(js)):
        return False
    info = read_json(js)
    return info.get("hash") == take_hash(project, d, seg) and bool(info.get("ok"))


def word_count(seg, lang):
    return len(normalise(tts_text(seg), lang))


def check_script(d, warnings):
    """Free checks before takes and preview: short segments (warning)."""
    cfg = sound_cfg(d)
    for seg in d["segments"]:
        if speaks(seg):
            n = word_count(seg, language(d))
            if n < cfg["min_words"]:
                warn(f"Segment {seg['id']} has {n} words (< {cfg['min_words']}): with short texts the "
                     "model often speaks beyond the script; merge with a neighbouring segment", warnings)


def check_duration(d, warnings):
    """'duration' on a segment with text has no effect: warn instead of ignoring it silently."""
    for seg in d["segments"]:
        if speaks(seg) and "duration" in seg:
            warn(f"Segment {seg['id']}: 'duration' only works with empty text and is ignored here; stretch the length "
                 "with 'pause_before' (of the following segment) or a silent segment", warnings)


def check_tempo(sid, words, duration, cfg, warnings=None):
    """Tempo of a take in words per minute; warning on a deviation above tempo_tolerance from the target tempo."""
    wpm = round(words / duration * 60, 1) if duration > 0 else 0.0
    target = float(cfg["target_wpm"])
    dev = (wpm - target) / target
    w = None
    if abs(dev) > float(cfg["tempo_tolerance"]):
        w = (f"Take {sid}: {wpm} WPM, target {target:g} WPM ({dev:+.0%}, threshold ±{float(cfg['tempo_tolerance']):.0%}): "
             f"{'too fast' if dev > 0 else 'too slow'}")
        warn(w, warnings)
    return {"wpm": wpm, "target_wpm": target, "deviation": round(dev, 3), "warning": w}


# ------------------------------------------------------------------ comparison with the transcription
def comparison_form(text, lang):
    import number_words
    return number_words.comparison_form(MARKER.sub(" ", text), lang)


def compare(target_texts, heard, lang="de"):
    """Word-by-word comparison -> (status, diff, target_tokens); status: equal | overrun | mismatch.
    Numbers count as equal as word or digit (German only); 'equal' also when only the word boundaries between words
    differ (never by joining digits, see number_words.word_groups)."""
    r = compare_detail(target_texts, heard, lang)
    return r["status"], r["diff"], r["target"]


def _diff(a, b, lang):
    """The differences of difflib that number_words.equivalent (word for word) does not cover, with their place:
    [{kind, expected, heard, target_at, heard_at}]"""
    import number_words
    ops = []
    for t, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if t == "equal":
            continue
        if t == "replace" and i2 - i1 == j2 - j1 and all(number_words.equivalent(x, y, lang) for x, y in zip(a[i1:i2], b[j1:j2])):
            continue
        ops.append({"kind": t, "expected": " ".join(a[i1:i2]), "heard": " ".join(b[j1:j2]), "target_at": i1, "heard_at": j1})
    return ops


def compare_detail(target_texts, heard, lang="de"):
    """compare() with details: {status, diff, target, ops: [{kind, expected, heard, target_at, heard_at}]}. target_at and
    heard_at are word indices in the comparison form of target and transcript; heard_at of an overrun is the number of
    heard words to keep. 'equal' over all target texts goes first, so a take that matches the tts text exactly is never
    cut because the display text is a prefix of it (2026-12-21); otherwise as before: per target text overrun if the
    transcript starts with it, else its differences; the target text with the fewest differences is the mismatch."""
    import number_words
    b = comparison_form(heard, lang)
    targets = [comparison_form(t, lang) for t in target_texts]
    for a in targets:
        if a == b or number_words.word_groups(a) == number_words.word_groups(b) or (a and not _diff(a, b, lang)):
            return {"status": "equal", "target": a, "diff": [], "ops": []}
    best = None
    for a in targets:
        if len(b) > len(a) and b[:len(a)] == a:
            ops = [{"kind": "insert", "expected": "", "heard": " ".join(b[len(a):]), "target_at": len(a), "heard_at": len(a)}]
            return {"status": "overrun", "target": a, "diff": [("insert", "", ops[0]["heard"])], "ops": ops}
        ops = _diff(a, b, lang)
        if best is None or len(ops) < len(best["ops"]):
            best = {"status": "mismatch", "target": a, "diff": [(o["kind"], o["expected"], o["heard"]) for o in ops], "ops": ops}
    return best


# ------------------------------------------------------------------ ffmpeg helpers
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Aborted(f"ffmpeg error: {(r.stderr or '').strip().splitlines()[-1:] or r.returncode}")


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                          path]).decode().strip())


def word_spans(words, lang):
    """(tokens, spans): comparison form of all transcript words together, and per token (first, last) index of the
    transcript words it comes from. "zwei Komma fünf" is one token 2.5 from three words. One mapping for the cut of an
    overrun and for the time of a deviation in the mix. Why: counting the comparison form word by word cut "zwei Komma
    fünf" after "zwei" (Codex review 19, 2026-12-21)."""
    ws = [str(w.get("word", "")) if isinstance(w, dict) else "" for w in words or []]
    full = comparison_form(" ".join(ws), lang)
    stable = []                     # per word: how many leading tokens of the whole are final after it
    for i in range(len(ws)):
        p = comparison_form(" ".join(ws[:i + 1]), lang)
        k = 0
        while k < min(len(p), len(full)) and p[k] == full[k]:
            k += 1
        stable.append(k)
    for i in range(len(ws) - 2, -1, -1):
        stable[i] = min(stable[i], stable[i + 1])
    spans, i = [], 0
    for t in range(len(full)):
        while stable[i] <= t:
            i += 1
        first = spans[-1][1] + 1 if spans else 0
        while first < i and not comparison_form(ws[first], lang):
            first += 1
        spans.append((min(first, i), i))
    return full, spans


def trim_overrun(wav, tr, keep, lang):
    """If the model speaks beyond the script: cut after the transcript word that ends token keep-1 of the comparison form
    of the transcript (word end, then up to the middle before the next word, at most 0.35 s further), 50 ms fade-out.
    None (no cut, the attempt is rejected) if the word list does not give the same comparison form as the text, or if the
    last word to keep and the first surplus one come from the same transcript word ("Peter-Paul", "5%") or overlap in
    time: there is no boundary to cut at. Why: such a cut fell before the last needed word (Codex review 19b, 2026-12-21)."""
    ws = tr.get("words") or []
    full, spans = word_spans(ws, lang)
    if keep < 1 or full != comparison_form(tr.get("text") or "", lang) or keep > len(spans):
        return None
    if keep < len(spans) and spans[keep][0] <= spans[keep - 1][1]:
        return None
    try:
        end = float(ws[spans[keep - 1][1]]["end"])
        nxt = float(ws[spans[keep][0]]["start"]) if keep < len(spans) else None
    except (KeyError, TypeError, ValueError):
        return None
    if nxt is not None and nxt < end:
        return None
    cut = end + 0.12
    if nxt is not None:
        cut = min(max(cut, (end + nxt) / 2), nxt - 0.02, end + 0.35)
    tmp = wav[:-4] + "_cut.wav"
    run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af", f"atrim=0:{cut:.3f},afade=t=out:st={max(0, cut - 0.05):.3f}:d=0.05",
         "-c:a", "pcm_s16le", tmp])
    os.replace(tmp, wav)
    return round(cut, 3)


def _free(path_without_ext, ext):
    k = 1
    while os.path.exists(f"{path_without_ext}-{k}{ext}"):
        k += 1
    return f"{path_without_ext}-{k}{ext}"


def move_aside(project, sid):
    """Move takes\\<id>.flac and .json under the next free number as <id>.attempt-<n>.*; None if there is nothing.
    Why: re-recording and choosing between two attempts without data loss (Codex review 14, 2026-12-13)."""
    n, pairs = _aside_plan(project, sid)
    if n is None:
        return None
    rename_all(pairs)
    print(f"  {sid}: previous take now lies as takes\\{sid}.attempt-{n}.flac (+ .json)")
    return n


def _aside_plan(project, sid):
    """(n, [(from, to)]) for moving the current take aside as attempt-<n>; (None, []) without a take"""
    fl, js = paths(project, sid)
    if not (os.path.exists(fl) or os.path.exists(js)):
        return None, []
    t, n = os.path.join(project, "takes"), 1
    while any(os.path.exists(os.path.join(t, f"{sid}.attempt-{n}{e}")) for e in (".flac", ".json")):
        n += 1
    return n, [(a, os.path.join(t, f"{sid}.attempt-{n}{e}")) for a, e in ((fl, ".flac"), (js, ".json")) if os.path.exists(a)]


def rename_all(pairs):
    """Renames one after another; if one fails, those already done are undone so FLAC and JSON of a
    take stay together (Codex review 14b)."""
    done = []
    try:
        for a, b in pairs:
            os.rename(a, b)
            done.append((a, b))
    except OSError as e:
        for a, b in reversed(done):
            os.rename(b, a)
        raise Aborted(f"renaming failed ({e}); all files are back as they were")


def set_aside(project, sid, restore=None):
    """sound.py <project> set-aside <id> [<n>]: move the current take aside (the next 'takes' records anew); with <n>
    also restore attempt n if it belongs to the current prompt. Free, deletes nothing."""
    d = load(project)
    seg = next((s for s in d["segments"] if s["id"] == sid and speaks(s)), None)
    if seg is None:
        raise Aborted(f"no spoken segment {sid!r} in the script")
    fl, js = paths(project, sid)
    if restore is not None:
        t = os.path.join(project, "takes")
        vf, vj = (os.path.join(t, f"{sid}.attempt-{restore}{e}") for e in (".flac", ".json"))
        if not (os.path.exists(vf) and os.path.exists(vj)):
            raise Aborted(f"takes\\{sid}.attempt-{restore}.flac/.json missing")
        info = read_json(vj)
        if info.get("hash") != take_hash(project, d, seg) or not info.get("ok"):
            raise Aborted(f"attempt {restore} belongs to a different prompt or voice than the script now (hash "
                          f"{info.get('hash')} instead of {take_hash(project, d, seg)}); nothing changed")
        # the hash does not cover the display text when 'tts' is fixed: stored transcript against today's target texts
        last = (info.get("attempts") or [{}])[-1]
        state, diff, _ = compare([narration(seg), tts_text(seg)], last.get("transcript") or "", language(d))
        if not (state == "equal" or (state == "overrun" and last.get("trimmed_at"))):
            raise Aborted(f"attempt {restore}: its transcript no longer matches the text in the script ({state}: {diff}); nothing changed")
    elif not (os.path.exists(fl) or os.path.exists(js)):
        raise Aborted(f"no take {sid} to set aside")
    n, pairs = _aside_plan(project, sid)
    if restore is not None:
        pairs += [(vf, fl), (vj, js)]
    rename_all(pairs)            # set aside and restore as one sequence: if a step fails, everything is as before
    if n is not None:
        print(f"  {sid}: previous take now lies as takes\\{sid}.attempt-{n}.flac (+ .json)")
    if restore is not None:
        print(f"  {sid}: attempt {restore} is the take again")
    print("  sound build stale: next run 'sound.py <project> assemble' (or film.py sound), otherwise render aborts")
    return 0


# ------------------------------------------------------------------ paid: takes
def make_takes(project):
    d = load(project)
    if no_voice(d):                 # before client, key and any file: nothing goes to the network
        raise Aborted("no_voice: true, the text is reading text and is not spoken; 'takes' does not apply, "
                      "continue with 'sound.py <project> assemble'")
    cfg, lang = sound_cfg(d), language(d)
    warnings = []
    check_script(d, warnings)
    check_markers(d)
    pending = [s for s in d["segments"] if speaks(s) and not take_current(project, d, s)]
    if not pending:
        print("All takes current, no call needed.")
        return []
    # prompt, hash and voice of all pending segments before the first paid call: a broken role profile aborts
    # before another take is paid for (Codex review 14)
    plan = {s["id"]: (prompt(project, d, s), take_hash(project, d, s), voice_of(d, s)) for s in pending}
    import orc
    client = orc.Client(project, d.get("budget_usd"))
    client.guard("tts")                    # without a budget it fails here, before any file and any call
    tdir = os.path.join(project, "takes")
    build = os.path.join(project, "out", "_build")
    os.makedirs(tdir, exist_ok=True)
    os.makedirs(build, exist_ok=True)
    print(f"{len(pending)} take(s) to generate; ledger so far {client.costs()['total']:.4f} USD, "
          f"budget_usd {client.budget:.2f}")
    report, failed = [], []
    for seg in pending:
        sid = seg["id"]
        fl, js = paths(project, sid)
        text_prompt, h, voice = plan[sid]   # voice: empty entry (template) = default voice; per role via seg["voice"]
        attempts, ok = [], False
        for k in range(int(cfg["attempts"])):
            pcm, _, _ = client.tts(cfg["tts_model"], text_prompt, voice, note=f"take {sid} v{k + 1}" + (f" ({voice})" if seg.get("voice") else ""))
            raw = os.path.join(build, f"take_{sid}_{k}.pcm")
            wav = os.path.join(build, f"take_{sid}_{k}.wav")
            with open(raw, "wb") as f:
                f.write(pcm)
            run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR_TAKE), "-ac", "1", "-i", raw, "-af",
                 "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.03,areverse,"
                 "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.06,areverse",
                 "-c:a", "pcm_s16le", wav])
            tr = client.stt(cfg["stt_model"], wav, language=lang, note=f"check {sid} v{k + 1}")
            text = (tr.get("text") or "").strip()
            r = compare_detail([narration(seg), tts_text(seg)], text, lang)
            state, diff = r["status"], r["diff"]
            a = {"attempt": k + 1, "transcript": text, "status": state, "diff": diff}
            if state == "overrun":
                cut = trim_overrun(wav, tr, r["ops"][0]["heard_at"], lang)
                if cut:
                    a["trimmed_at"], a["status"], state = cut, "equal (overrun trimmed)", "equal"
                else:
                    a["status"] = "overrun (no cut at a separable word boundary)"
            print(f"  {sid} attempt {k + 1}: {a['status']} | {text}")
            if state == "equal":
                move_aside(project, sid)         # an older take is never overwritten
                run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-ar", str(SR_TAKE), "-ac", "1", "-c:a", "flac",
                     "-compression_level", "8", fl])
                attempts.append(a)
                ok = True
                break
            keep = _free(os.path.join(tdir, f"{sid}.rejected-{h[:8]}"), ".flac")
            run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-c:a", "flac", keep])
            a["file"] = os.path.basename(keep)
            attempts.append(a)
        if not ok:
            failed.append((sid, attempts))
            move_aside(project, sid)
            write_json(js, {"hash": h, "ok": False, "attempts": attempts})
            continue
        D = dur(fl)
        tempo = check_tempo(sid, word_count(seg, lang), D, cfg, warnings)
        info = {"hash": h, "ok": True, "voice": voice, "model": cfg["tts_model"], "text": narration(seg),
                "tts": tts_text(seg), "duration": round(D, 3), "words": word_count(seg, lang), "wpm": tempo["wpm"],
                "tempo_warning": tempo["warning"], "attempts": attempts}
        write_json(js, info)
        report.append((sid, f"new ({len(attempts)} attempt(s), {D:.2f} s, {tempo['wpm']} WPM)"))
    print("Ledger: " + orc.costs_text(client.costs()))
    if failed:
        for sid, att in failed:
            print(f"ERROR {sid}: no word-exact recording after {len(att)} attempts", file=sys.stderr)
            for a in att:
                print(f"   v{a['attempt']}: {a['diff']} | {a['transcript']}", file=sys.stderr)
        raise Aborted(f"{len(failed)} segment(s) without a matching take ({', '.join(s for s, _ in failed)}); "
                      "rejected attempts lie as takes\\<id>.rejected-*.flac")
    return report


# ------------------------------------------------------------------ timeline
def check_markers(d):
    """Duplicate markers are an error (one marker = one point in time); so are the names of the scene anchors."""
    seen = set()
    for seg in d["segments"]:
        for m in MARKER.findall(seg.get("text", "")):
            if m in RESERVED_MARKERS:
                raise Aborted(f"marker {{{m}}} is reserved (segment {seg['id']}; scene anchor of the engine); "
                              f"choose another name, such as {{{m}_word}}")
            if m in seen:
                raise Aborted(f"marker {{{m}}} occurs twice (segment {seg['id']})")
            seen.add(m)


def film_silent(d):
    """No narration, no music, no sound effects: the film has no sound at all (then no sound.wav)."""
    spoken = not no_voice(d) and any(speaks(s) for s in d["segments"])
    return not spoken and not d.get("music") and not d.get("sfx")


def timeline(project, d, segs, total, source):
    markers = {}
    for s in segs:
        for w in s["words"]:
            for m in w["markers"]:
                if m in markers:
                    raise Aborted(f"marker {{{m}}} occurs twice")
                markers[m] = w["s"]
        for m in s["markers_end"]:
            if m in markers:
                raise Aborted(f"marker {{{m}}} occurs twice")
            markers[m] = s["end"]
    tl = {"source": source, "script_hash": script_hash(project, d), "silent": film_silent(d), "total": total,
          "fps": d.get("fps", 30), "segments": [{k: v for k, v in s.items() if k != "markers_end"} for s in segs], "markers": markers}
    if source == "sound":
        tl["takes_state"] = takes_state(project, d)
    return tl


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def preview(project):
    """Timeline without sound (estimated at 140 WPM). Writes ONLY out\\_build\\timeline_preview.json."""
    d = load(project)
    warnings = []
    if not no_voice(d):             # reading text is never spoken: no speech warnings
        check_script(d, warnings)
    check_duration(d, warnings)
    check_markers(d)
    segs, total = estimate(d)
    tl = timeline(project, d, segs, total, "preview")
    p = os.path.join(project, "out", "_build", "timeline_preview.json")
    write_json(p, tl)
    print(f"Preview: {p} ({total:.2f} s, {len(tl['markers'])} markers, estimated at {WPM_PREVIEW} WPM)")
    return tl


def estimate(d):
    """Word times estimated at WPM_PREVIEW (preview, and assemble with no_voice). With no_voice all
    segments are "silent" (nothing is spoken) but carry words and markers for the picture part."""
    lang = language(d)
    t = float(d.get("lead_in", 0.6))
    pause = float(d.get("pause", 0.55))
    segs = []
    for i, seg in enumerate(d["segments"]):
        start = t if i == 0 else t + float(seg.get("pause_before", pause))
        toks, rest = tokens(seg, lang) if speaks(seg) else ([], MARKER.findall(seg.get("text", "")))
        words, x = [], start
        for tk in toks:
            w = max(1, len(tk["n"])) * 60.0 / WPM_PREVIEW
            words.append({"w": tk["w"], "s": round(x, 3), "e": round(x + w * 0.85, 3), "markers": tk["markers"]})
            x += w + (0.25 if re.search(r"[.!?:]$", tk["w"]) else 0.0)
        D = (x - start) if toks else float(seg["duration"])
        segs.append({"id": seg["id"], "start": round(start, 3), "end": round(start + D, 3),
                     "silent": not toks or no_voice(d), "words": words, "markers_end": rest})
        t = start + D
    return segs, round(t + float(d.get("lead_out", 1.2)), 3)


# ------------------------------------------------------------------ free: assemble
def align_take(project, d, seg, fl):
    """Word times in the take by local alignment, cached in the take JSON (key: take hash + model)."""
    _, js = paths(project, seg["id"])
    info = read_json(js)
    cfg, lang = sound_cfg(d), language(d)
    import align
    model = align.model_for(lang, cfg["alignment_model"])
    spell = cfg.get("alignment_spelling") or {}
    key = (f"{info['hash']}|{model}|"               # spelling in the key: realign after a correction
           + hashlib.sha256(json.dumps(spell, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:8])
    if info.get("alignment") and info.get("alignment_hash") == key:
        return info["alignment"]
    tmp = os.path.join(project, "out", "_build", f"al_{seg['id']}.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", fl, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", tmp])
    spans = align.align_words(os.path.abspath(tmp), normalise(tts_text(seg), lang), model,
                              spell=spell or None)
    info["alignment"] = [[w, round(a, 3), round(b, 3)] for w, a, b in spans]
    info["alignment_hash"] = key
    write_json(js, info)
    return info["alignment"]


def word_times(seg, spans, t0, lang, duration=None):
    """Maps the aligned TTS words to the display tokens (difflib). Each contiguous gap of words that were not
    aligned is split by character count between its neighbours (at the end up to the take duration);
    such words carry "interpolated": true."""
    toks, rest = tokens(seg, lang)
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
    seg_end = max(spans[-1][2] if spans else 0.0, duration or 0.0)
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
        weights = [max(1, len("".join(toks[k]["n"]) or toks[k]["w"])) for k in range(i, j)]
        x = prev
        for k, g in zip(range(i, j), weights):
            w = (nxt - prev) * g / sum(weights)
            times[k] = [x, x + w]
            x += w
        i = j
    out = []
    for t, tt, ip in zip(toks, times, interp):
        w = {"w": t["w"], "s": round(t0 + tt[0], 3), "e": round(t0 + tt[1], 3), "markers": t["markers"]}
        if ip:
            w["interpolated"] = True
        out.append(w)
    return out, rest


def process_take(fl, out):
    """Voice chain as tried and tested: no reverb, no time stretch, no de-esser."""
    af = ("aresample=48000:resampler=soxr:precision=28,highpass=f=80:poles=2,"
          "acompressor=threshold=-22dB:ratio=2:attack=15:release=160:makeup=1.5,"
          "afade=t=in:d=0.008,areverse,afade=t=in:d=0.03,areverse")
    run(["ffmpeg", "-y", "-v", "error", "-i", fl, "-af", af, "-ar", str(SR_MIX), "-ac", "1", "-c:a", "pcm_s16le", out])
    return dur(out)


def measure_voice_profile(project, d, entries, target, warnings):
    """Voice profile of the takes (voice_profile.py): tempo, pitch, loudness, timbre per take on the processed track
    (seg_<id>.wav, as it goes into the mix), per voice: deviations from the voice's median and jumps against the
    previous take of the same voice as a warning, under three takes a note line. Without numpy one line and on. Writes out\\_build\\voice-profile.json with script_hash."""
    import voice_profile
    late = voice_profile.late_takes([e["take"] for e in entries])
    takes = [{**{k: v for k, v in e.items() if k != "take"}, "late": e["take"] in late} for e in entries]
    vp = voice_profile.voice_profile(takes, sound_cfg(d))
    if "skipped" in vp:
        print(vp["skipped"], file=sys.stderr, flush=True)
    for n in vp.get("notes", []):
        print("Voice profile: " + n, flush=True)
    for w in vp.get("warnings", []):
        warn("Voice profile: " + w["text"], warnings)
    vp["script_hash"] = script_hash(project, d)
    write_json(target, vp)
    return vp


def loudness(path, pre=""):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"{pre}ebur128=peak=true:framelog=quiet",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return {"I_LUFS": float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]),
            "LRA_LU": float(re.findall(r"LRA:\s+(-?[\d.]+) LU", e)[-1]),
            "TP_dBTP": float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1])}


def _loudnorm_measure(src, extra=""):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-af",
                        f"{extra}loudnorm=I=-16:TP=-2.0:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return json.loads(e[e.rindex("{"):e.rindex("}") + 1])


def normalize(src, dst, total):
    """Two loudnorm passes with linear=true to -16 LUFS, target -2.0 dBTP (AAC raises the peak by about 0.1 dB).
    If the linear gain would push the peak above the target, loudnorm would fall back to dynamic mode;
    then gain + limiter first (proven in promo video A) and measure again. 48 kHz stereo, 24 bit.
    measured_I comes from ebur128 instead of the loudnorm measurement: that was 0.25 LU off for voice + bed, and the
    finished file landed at -15.7 instead of -16.0 LUFS (measured 2026-12-06)."""
    m = _loudnorm_measure(src)
    m["input_i"] = loudness(src)["I_LUFS"]
    pre = ""
    if float(m["input_tp"]) + (-16.0 - float(m["input_i"])) > -2.0:
        g = -16.0 - float(m["input_i"])
        pre = f"volume={g:.2f}dB,alimiter=limit=0.708:attack=5:release=80:level=false,"   # 0.708 = -3 dBFS
        m = _loudnorm_measure(src, pre)
        m["input_i"] = loudness(src, pre)["I_LUFS"]
    af = (f"{pre}loudnorm=I=-16:TP=-2.0:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
          f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
          f":linear=true:print_format=json,aresample={SR_MIX},atrim=0:{total}")
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", src, "-af", af, "-ar", str(SR_MIX), "-ac", "2",
                        "-c:a", "pcm_s24le", dst], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Aborted(f"loudnorm failed: {r.stderr.strip().splitlines()[-1:]}")
    m2 = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    return {"pre_limiter": bool(pre), "normalization_type": m2.get("normalization_type"),
            "input_I": float(m["input_i"]), "input_TP": float(m["input_tp"])}


def assemble(project):
    d = load(project)
    cfg, lang = sound_cfg(d), language(d)
    check_markers(d)
    warnings = []
    check_duration(d, warnings)
    build = os.path.join(project, "out", "_build")
    os.makedirs(build, exist_ok=True)
    reading = no_voice(d)           # no takes; times from the same estimate as the preview
    missing = [s["id"] for s in d["segments"] if speaks(s) and not reading and not take_current(project, d, s)]
    if missing:
        raise Aborted(f"takes missing or stale: {', '.join(missing)}; first 'sound.py <project> takes'")
    t = float(d.get("lead_in", 0.6))
    pause = float(d.get("pause", 0.55))
    segs, inputs, filt, tempo, n, interpolated, voiced = [], [], [], {}, 0, {}, []
    for i, seg in enumerate([] if reading else d["segments"]):
        start = t if i == 0 else t + float(seg.get("pause_before", pause))
        if speaks(seg) and not reading:
            fl, js = paths(project, seg["id"])
            wav = os.path.join(build, f"seg_{seg['id']}.wav")
            D = process_take(fl, wav)
            tempo[seg["id"]] = check_tempo(seg["id"], word_count(seg, lang), dur(fl), cfg, warnings)
            spans = align_take(project, d, seg, fl)
            words, rest = word_times(seg, spans, start, lang, D)
            interpolated[seg["id"]] = sum(1 for w in words if w.get("interpolated"))
            voiced.append({"id": seg["id"], "file": wav, "take": fl, "words": word_count(seg, lang), "start_s": round(start, 3),
                           "mood": seg.get("mood"), "voice": voice_of(d, seg)})
            inputs += ["-i", wav]
            filt.append(f"[{n}:a]adelay={int(round(start * 1000))}:all=1[a{n}]")
            n += 1
        else:
            D = float(seg["duration"])
            words, rest = [], MARKER.findall(seg.get("text", ""))
        segs.append({"id": seg["id"], "start": round(start, 3), "end": round(start + D, 3), "silent": not speaks(seg),
                     "words": words, "markers_end": rest})
        t = start + D
    total = round(t + float(d.get("lead_out", 1.2)), 3)
    if reading:
        segs, total = estimate(d)
    tl = timeline(project, d, segs, total, "reading_text" if reading else "sound")
    vp = None
    if voiced:   # side measurement: an error in it never stops the sound build (Codex review 14, 2026-12-13)
        try:
            vp = measure_voice_profile(project, d, voiced, os.path.join(build, "voice-profile.json"), warnings)
        except Exception as e:
            vp = {"skipped": f"Voice profile not evaluable: {type(e).__name__}: {e}"}
            print(vp["skipped"], file=sys.stderr, flush=True)
            try:   # do not leave an old voice-profile.json with foreign warnings behind
                write_json(os.path.join(build, "voice-profile.json"), {**vp, "script_hash": script_hash(project, d)})
            except Exception:
                pass
    sound = os.path.join(build, "sound.wav")
    if tl["silent"]:
        return _silent_film(project, tl, sound, total, warnings)
    voice = os.path.join(build, "voice.wav")
    if n:
        filt.append("".join(f"[a{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,apad=whole_dur={total},atrim=0:{total}[out]")
        run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[out]", "-ar", str(SR_MIX),
             "-ac", "1", "-c:a", "pcm_s16le", voice])
    else:      # music/SFX only: silent voice track as the mix reference
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR_MIX}:cl=mono", "-t", str(total), voice])
    mix_info = None
    if d.get("music") or d.get("sfx"):
        import mix
        premix = os.path.join(build, "premix.wav")
        mix_info = mix.mix(project, d, tl, voice, premix, os.path.join(build, "bed.wav"), warnings)
    else:      # stereo before loudnorm, without the -3 dB ffmpeg otherwise uses to spread mono over two channels
        premix = os.path.join(build, "premix.wav")
        run(["ffmpeg", "-y", "-v", "error", "-i", voice, "-af", "pan=stereo|c0=c0|c1=c0", "-c:a", "pcm_f32le", premix])
    norm = None
    began = time.time()
    norm = normalize(premix, sound, total)
    if norm["normalization_type"] != "linear":
        warn(f"loudnorm did not run linear ({norm['normalization_type']})", warnings)
    if not os.path.isfile(sound) or os.path.getmtime(sound) < began - 2:   # missing or an old file
        raise Aborted("sound.wav was not written (film has sound): assemble aborted, timeline.json unchanged")
    loud = loudness(sound)
    if abs(loud["I_LUFS"] + 16) > 0.5 or loud["TP_dBTP"] > -1.5:
        warn(f"loudness outside the spec: {loud['I_LUFS']} LUFS, {loud['TP_dBTP']} dBTP", warnings)
    if sum(interpolated.values()):
        warn(f"{sum(interpolated.values())} word(s) without alignment, times interpolated "
             f"({', '.join(f'{k}: {v}' for k, v in interpolated.items() if v)})", warnings)
    result = _write_result(project, tl, total, warnings, loudness=loud, normalization=norm, tempo_per_take=tempo,
                           mix=mix_info, interpolated_words={"total": sum(interpolated.values()), **interpolated},
                           voice_profile=None if vp is None else {"file": "out/_build/voice-profile.json", "skipped": vp.get("skipped"),
                                                                  "warnings": len(vp.get("warnings") or [])})
    print(f"sound.wav: {loud['I_LUFS']} LUFS, true peak {loud['TP_dBTP']} dBTP, {total:.2f} s (measured, not listened to)")
    if mix_info:
        print(f"Bed: voice above bed {mix_info['gap_speech_db']} dB during speech, "
              f"{mix_info['gap_pause_db']} dB in pauses")
    print(f"timeline.json: {len(tl['markers'])} markers; {len(warnings)} warning(s)")
    return result


def _move_to_old(path):
    """Moves a file to <folder>\\_old\\ (never delete); with a counter if the name is taken."""
    target_dir = os.path.join(os.path.dirname(path), "_old")
    os.makedirs(target_dir, exist_ok=True)
    stem, ext = os.path.splitext(os.path.basename(path))
    target, k = os.path.join(target_dir, stem + ext), 1
    while os.path.exists(target):
        target, k = os.path.join(target_dir, f"{stem}.{k}{ext}"), k + 1
    os.replace(path, target)
    return target


def _silent_film(project, tl, sound, total, warnings):
    """Neither speech nor music nor sound effects: no sound.wav, timeline.json with "silent": true."""
    if os.path.exists(sound):
        print(f"old sound.wav moved to {_move_to_old(sound)}")
    result = _write_result(project, tl, total, warnings, loudness=None, normalization=None, tempo_per_take={},
                           mix=None, interpolated_words={"total": 0})
    print(f"timeline.json: silent film ({total:.2f} s, no sound.wav), {len(tl['markers'])} markers")
    return result


def _write_result(project, tl, total, warnings, **fields):
    """Write timeline.json, out\\film.vtt and out\\_build\\sound.json (only once the sound stands).
    With reading text (no_voice) no subtitles: the text is in the picture; an old film.vtt moves to out\\_old\\."""
    write_json(os.path.join(project, "timeline.json"), tl)
    vtt = os.path.join(project, "out", "film.vtt")
    if tl["source"] == "reading_text":
        if os.path.exists(vtt):
            print(f"old film.vtt moved to {_move_to_old(vtt)} (reading text: no subtitles)")
    else:
        with open(vtt, "w", encoding="utf-8") as f:
            f.write(webvtt(tl))
    import orc
    k = orc.summarize(os.path.join(project, "costs.jsonl"))
    result = {"note": "Sound measured (ebur128, RMS), not listened to.", "total_s": total, "silent": tl["silent"],
              "script_hash": tl["script_hash"], **fields,
              "costs_usd": {"total": k["total"], "billed": k["billed"], "estimated": k["estimated"],
                            "calls": k["calls"]},
              "warnings": warnings}
    write_json(os.path.join(project, "out", "_build", "sound.json"), result)
    return result


# ------------------------------------------------------------------ paid: transcript of the finished mix
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def compared_with(d, shash):
    """What the verdict in mix_transcript.json depends on besides sound.wav, with the defaults resolved; the only place
    these values stand in the file. film.py reports the transcript as stale when one of them differs today (interface to
    film.py mix_transcript, keep both in step). Why: film.py reported 'checked' after the script had changed (Codex
    reviews 19 and 19b, 2026-12-21)."""
    return {"script_hash": shash, "language": language(d), "stt_model": sound_cfg(d)["stt_model"]}


def _word_time(words, spans, j):
    """Start of the first transcript word of token j of the comparison form (spans from word_spans); None without word
    times or if the word list does not give the comparison form of the text (spans None)"""
    if spans is None or not 0 <= j < len(spans):
        return None
    try:
        return round(float(words[spans[j][0]]["start"]), 2)
    except (KeyError, TypeError, ValueError, IndexError):
        return None


def transcript(project):
    """sound.py <project> transcript: transcribes out\\_build\\sound.wav once (paid, budget guard as for the takes) and
    compares it word by word with the narration of all spoken segments in order. Exit 0 equal, 1 deviation or abort.
    Writes out\\_build\\mix_transcript.json anew. Every run transcribes anew (about half a cent); there is no cache (Codex
    review 19b, 2026-12-21: a cache made a file film.py could not read). Why the command: the agent of a promo film wrote
    this as a script of its own, because the kit had no command for it (2026-12-21)."""
    d = load(project)
    spoken = [s for s in d["segments"] if speaks(s)]
    if no_voice(d) or not spoken:
        raise Aborted("nothing is spoken in this film (no_voice or no text): there is no narration to transcribe")
    cfg, lang = sound_cfg(d), language(d)
    build = os.path.join(project, "out", "_build")
    mix_file = os.path.join(build, "sound.wav")
    state, reason = timeline_state(project, d)
    if state != "current" or not os.path.isfile(mix_file):
        why = "no timeline.json" if state == "missing" else (f"sound build stale: {reason}" if state == "stale" else "out\\_build\\sound.wav missing")
        raise Aborted(f"{why}; first 'sound.py <project> assemble' (or film.py sound), then transcribe the mix it builds")
    try:
        tl = read_json(os.path.join(project, "timeline.json"))
    except ValueError:
        tl = {}
    if not isinstance(tl, dict) or tl.get("source") != "sound" or tl.get("silent") is not False:
        # a preview estimate or a silent build has no narration in sound.wav (Codex review 19, 2026-12-21)
        raise Aborted(f"timeline.json is no finished sound timeline with voice (source {tl.get('source')!r}, silent "
                      f"{tl.get('silent')!r}); first 'sound.py <project> assemble' with the takes, then transcribe")
    sha = sha256_file(mix_file)
    target = os.path.join(build, "mix_transcript.json")
    import orc
    client = orc.Client(project, d.get("budget_usd"))
    client.guard("stt")             # without a budget it fails here, before any file and any call
    wav = os.path.join(build, "mix_transcript.wav")
    run(["ffmpeg", "-y", "-v", "error", "-i", mix_file, "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])
    tr = client.stt(cfg["stt_model"], wav, language=lang, note="transcript of the finished mix")
    text = (tr.get("text") or "").strip()
    words = [{"word": w.get("word"), "start": w.get("start"), "end": w.get("end")} for w in tr.get("words") or []
             if isinstance(w, dict)]
    made = time.strftime("%Y-%m-%dT%H:%M:%S")
    print("Ledger: " + orc.costs_text(client.costs()))
    targets = [" ".join(narration(s) for s in spoken), " ".join(tts_text(s) for s in spoken)]
    r = compare_detail(targets, text, lang)
    full, spans = word_spans(words, lang)
    spans = spans if full == comparison_form(text, lang) else None
    deviations = []
    for o in r["ops"]:
        before = r["target"][max(0, o["target_at"] - 4):o["target_at"]]
        deviations.append({"kind": "extra text" if not o["expected"] else ("missing" if not o["heard"] else "different"),
                           "expected": o["expected"], "heard": o["heard"], "after": " ".join(before),
                           "word": o["target_at"], "t": _word_time(words, spans, o["heard_at"])})
    ok = r["status"] == "equal"
    result = {"note": "Transcript of the finished mix against the narration: wording, not pronunciation.",
              "file": "out/_build/sound.wav", "sha256": sha, "transcribed_at": made,
              "compared_with": compared_with(d, script_hash(project, d)), "status": "equal" if ok else "deviation",
              "deviations": deviations, "transcript": text, "words": words}
    write_json(target, result)
    print(f"Transcript ({cfg['stt_model']}, {lang}) of out\\_build\\sound.wav (sha256 {sha[:12]}): {text}")
    if ok:
        print(f"Equal to the narration of {len(spoken)} spoken segment(s). Written: {target}")
        return 0
    for x in deviations:
        where = f"after \"{x['after']}\"" if x["after"] else "at the start"
        when = f" (about {x['t']:.1f} s)" if x["t"] is not None else ""
        if x["kind"] == "extra text":
            print(f"  DEVIATION {where}{when}: extra text \"{x['heard']}\" (not in the narration)", file=sys.stderr)
        elif x["kind"] == "missing":
            print(f"  DEVIATION {where}{when}: \"{x['expected']}\" missing in the transcript", file=sys.stderr)
        else:
            print(f"  DEVIATION {where}{when}: expected \"{x['expected']}\", heard \"{x['heard']}\"", file=sys.stderr)
    print(f"Transcript deviates from the narration in {len(deviations)} place(s); written: {target}. Listen to these places: "
          "a wrong word is a new take; a hallucination in a music pause or a name the transcript spells differently is "
          "not, it goes with its time into the delivery note as a listening point.", file=sys.stderr)
    return 1


# ------------------------------------------------------------------ subtitles
def _ts(x):
    h, r = divmod(max(0.0, x), 3600)
    m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


def webvtt(tl, maxlen=84):
    """One cue per sentence; above maxlen characters split at the last fitting comma, else in the middle."""
    cues = []
    for s in tl["segments"]:
        sent = []
        for w in s["words"]:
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


# ------------------------------------------------------------------ command line
def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    aside = len(argv) in (3, 4) and argv[1] == "set-aside" and (len(argv) == 3 or argv[3].isdigit())
    if not aside and (len(argv) != 2 or argv[1] not in ("preview", "takes", "assemble", "status", "transcript")):
        print("Usage: sound.py <project> preview|takes|assemble|status|transcript  or  sound.py <project> set-aside <id> [<n>]", file=sys.stderr)
        return 2
    project, command = os.path.abspath(argv[0]), argv[1]
    if aside:
        try:
            return set_aside(project, argv[2], int(argv[3]) if len(argv) == 4 else None)
        except SystemExit as e:
            print(str(e.code).splitlines()[0] if str(e.code) else "Aborted", file=sys.stderr)
            return 1
    if command == "status":
        try:
            return status(project)
        except SystemExit as e:
            print(str(e.code).splitlines()[0] if str(e.code) else "Aborted", file=sys.stderr)
            return 1
    if command != "preview" and not shutil.which("ffmpeg"):
        print("ffmpeg not in PATH", file=sys.stderr)
        return 1
    try:
        if command == "transcript":
            return transcript(project)
        {"preview": preview, "takes": make_takes, "assemble": assemble}[command](project)
    except SystemExit as e:
        if e.code in (None, 0):
            return 0
        print(str(e.code).splitlines()[0] if str(e.code) else "Aborted", file=sys.stderr)
        return 1
    except Exception as e:      # one line of reason; SOUND_DEBUG=1 shows the traceback
        if os.environ.get("SOUND_DEBUG"):
            raise
        print(f"Error ({type(e).__name__}): {str(e).splitlines()[0] if str(e) else ''}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
