"""Gemeinsame Hilfen der Ton-Tests (enthält selbst keine Tests): Projekt einrichten, ton.py aufrufen, HTTP-Attrappe,
synthetisches Musikbett, unabhängige Pegelmessung. Alles offline; Audio entsteht nur zur Laufzeit in Temp-Ordnern."""
import base64, io, json, math, os, shutil, struct, subprocess, sys, tempfile, threading, wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

KIT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TON = os.environ.get("TON_TEST_TON_DIR") or os.path.join(KIT, "ton")   # Umlenkung nur, um Tests gegen einen alten Stand rot zu zeigen
TON_PY = os.path.join(TON, "ton.py")
QUELLE_TAKES = os.environ.get("TON_TEST_TAKES", "")   # Ordner mit echten Takes; ohne ihn überspringt sich der Zusammenbau-Test
PY312 = os.environ.get("TON_TEST_PY312", sys.executable)
PY314 = os.environ.get("TON_TEST_PY314", sys.executable)
FAKE_KEY = "sk-or-v1-FAKEKEYfuerTests0123456789abcdef"
SR = 48000

if TON not in sys.path:
    sys.path.insert(0, TON)


def temp_projekt(name):
    basis = os.environ.get("TON_TEST_TMP") or tempfile.gettempdir()
    p = tempfile.mkdtemp(prefix=f"ton_{name}_", dir=basis)
    return p


def lies_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def lies_bytes(p):
    with open(p, "rb") as f:
        return f.read()


def schreib_bytes(p, b):
    with open(p, "wb") as f:
        f.write(b)


def schreibe_drehbuch(projekt, d):
    with open(os.path.join(projekt, "drehbuch.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def ton_cli(projekt, befehl, python=None, env=None, vorlauf=None, timeout=900):
    """ton.py als Kommandozeile, wie film.py es aufruft. vorlauf: Python-Code, der vor ton.py läuft (z. B. Importsperre)."""
    e = dict(os.environ)
    e.pop("OPENROUTER_API_KEY", None)
    e.update(env or {})
    py = python or sys.executable
    if vorlauf:
        code = vorlauf + "\nimport runpy, sys\nsys.argv = [sys.argv[1]] + sys.argv[2:]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n"
        cmd = [py, "-X", "utf8", "-c", code, TON_PY, projekt, befehl]
    else:
        cmd = [py, "-X", "utf8", TON_PY, projekt, befehl]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=e, timeout=timeout)


# ------------------------------------------------------------------ Demo-Projekt aus den echten Kurs-Takes
DEMO_SEGMENTE = ["s1", "s2", "s3", "s4"]


def demo_drehbuch():
    q = lies_json(os.path.join(QUELLE_TAKES, "drehbuch.json"))
    segs = [{k: s[k] for k in ("id", "text", "stimmung", "dauer") if k in s} for s in q["segmente"]]
    return {"titel": "Testlauf Ton", "sprache": "de", "stimme": q.get("stimme", "Vindemiatrix"),
            "vorlauf": 0.6, "pause": 0.55, "nachlauf": 0.8, "segmente": segs}


def richte_demo_ein(projekt, d=None):
    """Kopiert die echten Takes und übernimmt sie für dieses Drehbuch: Hash neu gesetzt (die Takes stammen aus einem
    anderen Regieprofil), zwischengespeicherte Ausrichtung entfernt, damit die lokale Ausrichtung wirklich läuft."""
    import ton
    d = d or demo_drehbuch()
    schreibe_drehbuch(projekt, d)
    os.makedirs(os.path.join(projekt, "takes"), exist_ok=True)
    for seg in d["segmente"]:
        if not ton.spricht(seg):
            continue
        sid = seg["id"]
        shutil.copyfile(os.path.join(QUELLE_TAKES, "takes", sid + ".flac"), os.path.join(projekt, "takes", sid + ".flac"))
        info = lies_json(os.path.join(QUELLE_TAKES, "takes", sid + ".json"))
        info["hash"] = ton.take_hash(projekt, d, seg)
        info.pop("ausrichtung", None)
        info.pop("ausrichtung_hash", None)
        with open(os.path.join(projekt, "takes", sid + ".json"), "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
    return d


# ------------------------------------------------------------------ synthetisches Audio (nur numpy)
def synth_musik(pfad, dauer=40.0):
    """Vier Akkorde aus Sinustönen, je 4 s, Stereo, gleichmäßiger Pegel; kein Projektmaterial."""
    import numpy as np
    t = np.arange(int(dauer * SR)) / SR
    akkorde = [(220.0, 277.18, 329.63), (196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (196.0, 246.94, 311.13)]
    y = np.zeros_like(t)
    for i, ak in enumerate(akkorde * int(dauer // 16 + 1)):
        sel = (t >= i * 4) & (t < i * 4 + 4)
        tt = t[sel] - i * 4
        env = np.minimum(1, tt / 0.3) * np.minimum(1, (4 - tt) / 0.3)
        y[sel] = sum(np.sin(2 * np.pi * f * t[sel]) for f in ak) / 3 * env
    st = np.stack([y * 0.5, y * 0.45], 1)
    _schreibe_wav(pfad, st)


def synth_sfx(pfad):
    import numpy as np
    t = np.arange(int(0.5 * SR)) / SR
    y = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 8) * 0.6
    _schreibe_wav(pfad, np.stack([y, y], 1))


def _schreibe_wav(pfad, st):
    import numpy as np
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    pcm = (np.clip(st, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(pfad, "wb") as w:
        w.setnchannels(st.shape[1]); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)


def lade_audio(pfad, ch):
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", pfad, "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"])
    return np.frombuffer(raw, np.float32).reshape(-1, ch).astype(np.float64)


def rms_db(x):
    import numpy as np
    return float(10 * np.log10(np.mean(np.square(x)) + 1e-20))


def ebur128(pfad):
    """Eigene Messung (unabhängig von ton.lautheit): integrierte Lautheit und True Peak."""
    import re
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", pfad, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    zus = e[e.rindex("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", zus).group(1)),
            float(re.search(r"True peak:\s+Peak:\s+(-?[\d.]+) dBFS", zus, re.S).group(1)))


def ffprobe_stream(pfad):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                                   "stream=sample_rate,channels", "-of", "json", pfad]).decode()
    s = json.loads(out)["streams"][0]
    return int(s["sample_rate"]), int(s["channels"])


# ------------------------------------------------------------------ HTTP-Attrappe für OpenRouter
def pcm_ton(dauer, sr=24000):
    """Roh-PCM s16le mono: Tonfolge mit 0,2 s Stille an den Rändern (silenceremove kappt sie)."""
    n, rand = int(dauer * sr), int(0.2 * sr)
    out = bytearray(struct.pack("<h", 0) * rand)
    for i in range(n):
        out += struct.pack("<h", int(9000 * math.sin(2 * math.pi * 180 * i / sr)))
    out += struct.pack("<h", 0) * rand
    return bytes(out)


def wav_bytes(dauer=2.0, sr=48000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<hh", int(5000 * math.sin(i / 20)), 0) for i in range(int(dauer * sr))))
    return buf.getvalue()


PNG_1x1 = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


class Attrappe:
    """Lokaler HTTP-Server mit OpenRouter-Pfaden. Zeichnet jede Anfrage auf (Pfad, Kopfzeilen, JSON-Körper)."""

    def __init__(self):
        self.anfragen = []
        self.stt_texte = []          # je /audio/transcriptions der nächste Text (letzter bleibt stehen)
        self.stt_woerter = None
        self.tts_dauer = [5.0]       # Sekunden Ton je /audio/speech (letzter bleibt stehen)
        self.fehler_zuerst = []      # Statuscodes, die vor den normalen Antworten kommen
        self.spiegel_schluessel = False
        self.spiegel_erfolg = False  # Erfolgsantwort spiegelt den Schlüssel (Generations-ID, Transkript, Antwort-ID)
        self.abbruch = 0             # so viele bezahlte Anfragen werden ohne Antwort abgebrochen
        self.gen_kosten = 0.004      # Kosten, die /generation meldet
        self.stream_ohne_ende = False  # Musik-Stream endet nach dem ersten Stück, ohne [DONE]
        self.musik_daten = None      # Bytes statt eines gültigen WAV im Musik-Stream
        self.bild_daten = None       # Bytes statt eines gültigen PNG
        att = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _antwort(self, code, body, ctype="application/json", extra=None):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _verarbeite(self, methode):
                n = int(self.headers.get("Content-Length") or 0)
                roh = self.rfile.read(n) if n else b""
                body = json.loads(roh) if roh else None
                u = urlparse(self.path)
                att.anfragen.append({"methode": methode, "pfad": u.path, "query": parse_qs(u.query),
                                     "kopf": dict(self.headers), "body": body})
                if u.path == "/generation":
                    return self._antwort(200, json.dumps({"data": {"total_cost": att.gen_kosten}}).encode())
                if att.abbruch:
                    att.abbruch -= 1
                    self.close_connection = True
                    return                       # Verbindung ohne Antwort zu: Ausgang für den Client unklar
                if att.fehler_zuerst:
                    code = att.fehler_zuerst.pop(0)
                    return self._antwort(code, json.dumps({"error": {"code": code, "message": "attrappe"}}).encode())
                if att.spiegel_schluessel:
                    return self._antwort(400, json.dumps({"error": "bad request", "auth": self.headers.get("Authorization")}).encode())
                schl = (self.headers.get("Authorization") or "")[7:] if att.spiegel_erfolg else ""
                if u.path == "/audio/speech":
                    d = att.tts_dauer.pop(0) if len(att.tts_dauer) > 1 else att.tts_dauer[0]
                    return self._antwort(200, pcm_ton(d), "application/octet-stream",
                                         {"X-Generation-Id": f"gen-tts-{len(att.anfragen)}{schl}"})
                if u.path == "/audio/transcriptions":
                    txt = att.stt_texte.pop(0) if len(att.stt_texte) > 1 else (att.stt_texte[0] if att.stt_texte else "")
                    antwort = {"text": txt + (" " + schl if schl else ""), "words": att.stt_woerter or [],
                               "usage": {"cost": 0.0003}}
                    if schl:
                        antwort["id"] = schl
                    return self._antwort(200, json.dumps(antwort).encode())
                if u.path == "/chat/completions" and body and body.get("stream"):
                    b64 = base64.b64encode(att.musik_daten if att.musik_daten is not None else wav_bytes()).decode()
                    teile = [b64[i:i + 4000] for i in range(0, len(b64), 4000)]
                    zeilen = [f"data: {json.dumps({'id': 'gen-music-1', 'choices': [{'delta': {'audio': {'data': t}}}]})}\n\n"
                              for t in teile]
                    if att.stream_ohne_ende:
                        zeilen = zeilen[:1]
                    else:
                        zeilen.append(f"data: {json.dumps({'id': 'gen-music-1', 'choices': [], 'usage': {'cost': 0.08}})}\n\n")
                        zeilen.append("data: [DONE]\n\n")
                    return self._antwort(200, "".join(zeilen).encode(), "text/event-stream")
                if u.path == "/chat/completions":
                    url = "data:image/png;base64," + base64.b64encode(att.bild_daten or PNG_1x1).decode()
                    return self._antwort(200, json.dumps({"id": "gen-img-1", "choices": [{"message": {"content": "",
                                                          "images": [{"image_url": {"url": url}}]}}],
                                                          "usage": {"cost": 0.14}}).encode())
                return self._antwort(404, b"{}")

            def do_POST(self):
                self._verarbeite("POST")

            def do_GET(self):
                self._verarbeite("GET")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def env(self):
        return {"OPENROUTER_API_KEY": FAKE_KEY, "OPENROUTER_BASE_URL": self.url, "ORC_PAUSE_S": "0"}

    def bezahlte(self):
        return [a for a in self.anfragen if a["pfad"] != "/generation"]

    def schliessen(self):
        self.server.shutdown()
        self.server.server_close()
