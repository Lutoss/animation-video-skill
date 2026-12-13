"""Shared helpers of the sound tests (contains no tests itself): set up a project, call sound.py, fake HTTP server,
synthetic music bed, independent level measurement. All offline; audio is created only at run time in temp folders."""
import base64, io, json, math, os, shutil, struct, subprocess, sys, tempfile, threading, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SOUND_DIR = os.environ.get("SOUND_TEST_SOUND_DIR") or os.path.join(KIT, "sound")   # redirect only to show tests red against an old state
SOUND_PY = os.path.join(SOUND_DIR, "sound.py")
SOURCE_TAKES = os.environ.get("SOUND_TEST_TAKES", "")   # folder with real takes; without it the assemble test skips itself
PY312 = os.environ.get("SOUND_TEST_PY312", sys.executable)
PY314 = os.environ.get("SOUND_TEST_PY314", sys.executable)
FAKE_KEY = "sk-or-v1-FAKEKEYforTests00123456789abcdef"
SR = 48000

if SOUND_DIR not in sys.path:
    sys.path.insert(0, SOUND_DIR)


def temp_project(name):
    base = os.environ.get("SOUND_TEST_TMP") or tempfile.gettempdir()
    p = tempfile.mkdtemp(prefix=f"sound_{name}_", dir=base)
    return p


def read_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def read_bytes(p):
    with open(p, "rb") as f:
        return f.read()


def write_bytes(p, b):
    with open(p, "wb") as f:
        f.write(b)


def write_script(project, d):
    with open(os.path.join(project, "script.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def sound_cli(project, command, *more, python=None, env=None, prelude=None, timeout=900):
    """sound.py as a command line, the way film.py calls it. prelude: Python code that runs before sound.py (e.g. import
    block). more: extra arguments (set-aside <id> [<n>])."""
    e = dict(os.environ)
    e.pop("OPENROUTER_API_KEY", None)
    e.update(env or {})
    py = python or sys.executable
    if prelude:
        code = prelude + "\nimport runpy, sys\nsys.argv = [sys.argv[1]] + sys.argv[2:]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n"
        cmd = [py, "-X", "utf8", "-c", code, SOUND_PY, project, command, *more]
    else:
        cmd = [py, "-X", "utf8", SOUND_PY, project, command, *more]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=e, timeout=timeout)


# ------------------------------------------------------------------ demo project from the real course takes
# The source project predates the English kit: its drehbuch.json and take JSONs carry the German field names. They are
# test data and are read here as they are, then written in the current format.
DEMO_SEGMENTS = ["s1", "s2", "s3", "s4"]
OLD_STATUS = {"gleich": "equal", "ueberlauf": "overrun", "abweichung": "mismatch"}


def demo_script():
    q = read_json(os.path.join(SOURCE_TAKES, "drehbuch.json"))
    names = {"id": "id", "text": "text", "stimmung": "mood", "dauer": "duration"}
    segs = [{new: s[old] for old, new in names.items() if old in s} for s in q["segmente"]]
    return {"title": "Sound test run", "language": "de", "voice": q.get("stimme", "Vindemiatrix"),
            "lead_in": 0.6, "pause": 0.55, "lead_out": 0.8, "segments": segs}


def _take_from_old_format(old):
    """Take JSON of the source project (German fields) in the current field names; no cached alignment."""
    attempts = [{"attempt": a.get("versuch"), "transcript": a.get("transkript"),
                 "status": OLD_STATUS.get(a.get("status"), a.get("status")), "diff": a.get("diff")}
                for a in old.get("versuche") or []]
    return {"hash": old.get("hash"), "ok": old.get("ok"), "voice": old.get("stimme"), "model": old.get("modell"),
            "text": old.get("text"), "tts": old.get("tts"), "duration": old.get("dauer"), "wpm": old.get("wpm"),
            "attempts": attempts}


def set_up_demo(project, d=None):
    """Copies the real takes and adopts them for this script: hash set anew (the takes come from a
    different direction profile), cached alignment removed so the local alignment really runs."""
    import sound
    d = d or demo_script()
    write_script(project, d)
    os.makedirs(os.path.join(project, "takes"), exist_ok=True)
    for seg in d["segments"]:
        if not sound.speaks(seg):
            continue
        sid = seg["id"]
        shutil.copyfile(os.path.join(SOURCE_TAKES, "takes", sid + ".flac"), os.path.join(project, "takes", sid + ".flac"))
        info = _take_from_old_format(read_json(os.path.join(SOURCE_TAKES, "takes", sid + ".json")))
        info["hash"] = sound.take_hash(project, d, seg)
        with open(os.path.join(project, "takes", sid + ".json"), "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
    return d


# ------------------------------------------------------------------ synthetic audio (numpy only)
def synth_music(path, duration=40.0):
    """Four chords of sine tones, 4 s each, stereo, even level; no project material."""
    import numpy as np
    t = np.arange(int(duration * SR)) / SR
    chords = [(220.0, 277.18, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 311.13)]
    y = np.zeros_like(t)
    for i, ch in enumerate(chords * int(duration // 16 + 1)):
        sel = (t >= i * 4) & (t < i * 4 + 4)
        tt = t[sel] - i * 4
        env = np.minimum(1, tt / 0.3) * np.minimum(1, (4 - tt) / 0.3)
        y[sel] = sum(np.sin(2 * np.pi * f * t[sel]) for f in ch) / 3 * env
    st = np.stack([y * 0.5, y * 0.45], 1)
    _write_wav(path, st)


def synth_sfx(path):
    import numpy as np
    t = np.arange(int(0.5 * SR)) / SR
    y = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 8) * 0.6
    _write_wav(path, np.stack([y, y], 1))


def _write_wav(path, st):
    import numpy as np
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(st.shape[1]); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)


def load_audio(path, ch):
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, ch).astype(np.float64)


def rms_db(x):
    import numpy as np
    return float(10 * np.log10(np.mean(np.square(x)) + 1e-20))


def ebur128(path):
    """Own measurement (independent of sound.loudness): integrated loudness and true peak."""
    import re
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    summary = e[e.rindex("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1)),
            float(re.search(r"True peak:\s+Peak:\s+(-?[\d.]+) dBFS", summary, re.S).group(1)))


def ffprobe_stream(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                   "stream=sample_rate,channels", "-of", "json", path]).decode()
    s = json.loads(out)["streams"][0]
    return int(s["sample_rate"]), int(s["channels"])


# ------------------------------------------------------------------ fake HTTP server for OpenRouter
def pcm_tone(duration, sr=24000):
    """Raw PCM s16le mono: tone with 0.2 s silence at the edges (silenceremove cuts it)."""
    n, edge = int(duration * sr), int(0.2 * sr)
    out = bytearray(struct.pack("<h", 0) * edge)
    for i in range(n):
        out += struct.pack("<h", int(9000 * math.sin(2 * math.pi * 180 * i / sr)))
    out += struct.pack("<h", 0) * edge
    return bytes(out)


def wav_bytes(duration=2.0, sr=48000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<hh", int(5000 * math.sin(i / 20)), 0) for i in range(int(duration * sr))))
    return buf.getvalue()


PNG_1x1 = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


class FakeServer:
    """Local HTTP server with OpenRouter paths. Records every request (path, headers, JSON body)."""

    def __init__(self):
        self.requests = []
        self.stt_texts = []          # per /audio/transcriptions the next text (the last one stays)
        self.stt_words = None
        self.tts_duration = [5.0]    # seconds of sound per /audio/speech (the last one stays)
        self.errors_first = []       # status codes that come before the normal responses
        self.mirror_key = False
        self.mirror_success = False  # a success response mirrors the key (generation ID, transcript, response ID)
        self.abort = 0               # this many paid requests are dropped without a response
        self.gen_cost = 0.004        # cost that /generation reports
        self.stream_without_end = False  # music stream ends after the first chunk, without [DONE]
        self.music_data = None       # bytes instead of a valid WAV in the music stream
        self.image_data = None       # bytes instead of a valid PNG
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _respond(self, code, body, ctype="application/json", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _handle(self, method):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                body = json.loads(raw) if raw else None
                u = urlparse(self.path)
                fake.requests.append({"method": method, "path": u.path, "query": parse_qs(u.query),
                                      "headers": dict(self.headers), "body": body})
                if u.path == "/generation":
                    return self._respond(200, json.dumps({"data": {"total_cost": fake.gen_cost}}).encode())
                if fake.abort:
                    fake.abort -= 1
                    self.close_connection = True
                    return                       # connection closed without a response: outcome unclear for the client
                if fake.errors_first:
                    code = fake.errors_first.pop(0)
                    return self._respond(code, json.dumps({"error": {"code": code, "message": "fake"}}).encode())
                if fake.mirror_key:
                    return self._respond(400, json.dumps({"error": "bad request", "auth": self.headers.get("Authorization")}).encode())
                key = (self.headers.get("Authorization") or "")[7:] if fake.mirror_success else ""
                if u.path == "/audio/speech":
                    d = fake.tts_duration.pop(0) if len(fake.tts_duration) > 1 else fake.tts_duration[0]
                    return self._respond(200, pcm_tone(d), "application/octet-stream",
                                         {"X-Generation-Id": f"gen-tts-{len(fake.requests)}{key}"})
                if u.path == "/audio/transcriptions":
                    txt = fake.stt_texts.pop(0) if len(fake.stt_texts) > 1 else (fake.stt_texts[0] if fake.stt_texts else "")
                    answer = {"text": txt + (" " + key if key else ""), "words": fake.stt_words or [],
                              "usage": {"cost": 0.0003}}
                    if key:
                        answer["id"] = key
                    return self._respond(200, json.dumps(answer).encode())
                if u.path == "/chat/completions" and body and body.get("stream"):
                    b64 = base64.b64encode(fake.music_data if fake.music_data is not None else wav_bytes()).decode()
                    parts = [b64[i:i + 4000] for i in range(0, len(b64), 4000)]
                    lines = [f"data: {json.dumps({'id': 'gen-music-1', 'choices': [{'delta': {'audio': {'data': t}}}]})}\n\n"
                             for t in parts]
                    if fake.stream_without_end:
                        lines = lines[:1]
                    else:
                        lines.append(f"data: {json.dumps({'id': 'gen-music-1', 'choices': [], 'usage': {'cost': 0.08}})}\n\n")
                        lines.append("data: [DONE]\n\n")
                    return self._respond(200, "".join(lines).encode(), "text/event-stream")
                if u.path == "/chat/completions":
                    url = "data:image/png;base64," + base64.b64encode(fake.image_data or PNG_1x1).decode()
                    return self._respond(200, json.dumps({"id": "gen-img-1", "choices": [{"message": {"content": "",
                                                          "images": [{"image_url": {"url": url}}]}}],
                                                          "usage": {"cost": 0.14}}).encode())
                return self._respond(404, b"{}")

            def do_POST(self):
                self._handle("POST")

            def do_GET(self):
                self._handle("GET")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def env(self):
        return {"OPENROUTER_API_KEY": FAKE_KEY, "OPENROUTER_BASE_URL": self.url, "ORC_PAUSE_S": "0"}

    def paid(self):
        return [a for a in self.requests if a["path"] != "/generation"]

    def close(self):
        self.server.shutdown()
        self.server.server_close()
