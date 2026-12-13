"""Small OpenRouter client with a cost ledger per project and a stop limit. Standard library only.

- Key (read only at call time, never printed): environment variable OPENROUTER_API_KEY, else the file from
  OPENROUTER_SECRETS_FILE, else the first .secrets\\.env.txt above the project folder (line OPENROUTER_API_KEY=...).
- Redaction in one place: _scrub() runs over every response (JSON, headers, stream chunks) and every
  error message before any of it can reach a file or the console.
- Ledger <project>\\costs.jsonl, one line per send attempt:
  {t, id, model, kind, status, reserved_usd, gen_id, cost_usd, note}. Before sending, the line is written with the
  expected price as "reserved"; after the response as "completed" with the billed cost,
  on an error response from the server as "http_<code>" with 0 USD. If the outcome stays unclear (abort, timeout,
  unreadable response), the reservation stays as "unclear" and counts with its amount. Retries count
  per attempt.
- Stop limit, not a hard limit: before every attempt, ledger + expected price must be <= budget_usd. The limit
  works with expected prices. Once all attempts are billed, an overrun is at most the extra price
  of the last call. Unclear attempts count only with their reservation; their actual amount is unknown and
  is reported as such in costs_text() and in the STOP LIMIT message. A hard limit exists only as a
  limit on the key at the provider.
- An audio stream counts as completed only with the end signal [DONE]; if it ends earlier, the outcome is unclear.
- budget_usd must be a finite number > 0; otherwise (also when missing) no paid call.
- Lock file <project>\\.costs.lock: only one paid call at a time (parallel calls returned HTTP 402).
- Retry on 402, 429, 5xx and network errors (at most 3 attempts).
- OPENROUTER_BASE_URL replaces the address (tests with a fake HTTP server); ORC_PAUSE_S the wait per retry.
"""
import base64, json, math, os, re, sys, time, uuid
import urllib.error, urllib.request

BASE_DEFAULT = "https://openrouter.ai/api/v1"
ESTIMATE_MIN = 0.005
ESTIMATE_NO_DATA = {"tts": 0.02, "stt": 0.005, "chat": 0.10, "music": 0.10, "image": 0.25}
EXPECTED = {"tts": 0.02, "stt": 0.005, "chat": 0.05, "music": 0.15, "image": 0.30}   # price that must still fit before the call
RETRY_CODES = (402, 429, 500, 502, 503, 504)
ATTEMPTS = 3


def find_key(project):
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if k:
        return k
    candidates = []
    if os.environ.get("OPENROUTER_SECRETS_FILE"):
        candidates.append(os.environ["OPENROUTER_SECRETS_FILE"])
    d = os.path.abspath(project)
    while True:
        candidates.append(os.path.join(d, ".secrets", ".env.txt"))
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
    for p in candidates:
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                m = re.search(r"^\s*OPENROUTER_API_KEY\s*=\s*['\"]?([^'\"\s]+)", f.read(), re.M)
            if m:
                return m.group(1)
            if p == os.environ.get("OPENROUTER_SECRETS_FILE"):
                raise SystemExit("OPENROUTER_SECRETS_FILE has no line OPENROUTER_API_KEY=")
    raise SystemExit("No OpenRouter key: set OPENROUTER_API_KEY, name OPENROUTER_SECRETS_FILE "
                     "or create .secrets\\.env.txt above the project folder")


def budget_value(raw):
    """budget_usd as a finite number > 0, else None (then paid calls are blocked)."""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        b = float(raw)
    except (TypeError, ValueError):
        return None
    return b if math.isfinite(b) and b > 0 else None


def _rows(ledger_path):
    if not os.path.exists(ledger_path):
        return []
    with open(ledger_path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def summarize(ledger_path):
    """{'billed', 'estimated', 'estimated_n', 'total', 'calls', 'models'} from costs.jsonl.
    Per line: billed cost, else the reserved amount, else (old lines) the model's mean or a flat rate."""
    rows = _rows(ledger_path)
    unclear = [r for r in rows if r.get("status") in ("unclear", "reserved") and r.get("cost_usd") is None]
    mod = {}
    for r in rows:
        m = mod.setdefault(r["model"], {"calls": 0, "billed": 0.0, "billed_n": 0, "estimated": 0.0, "estimated_n": 0,
                                        "open_n": 0, "kind": r.get("kind")})
        m["calls"] += 1
        if r.get("cost_usd") is not None:
            m["billed"] += float(r["cost_usd"])
            if not str(r.get("status", "")).startswith("http_"):
                m["billed_n"] += 1
        elif r.get("reserved_usd") is not None:
            m["estimated"] += float(r["reserved_usd"]); m["estimated_n"] += 1
        else:
            m["open_n"] += 1
    for m in mod.values():
        per = max(ESTIMATE_MIN, m["billed"] / m["billed_n"]) if m["billed_n"] else ESTIMATE_NO_DATA.get(m["kind"], 0.10)
        m["estimate_per_call"] = per
        m["estimated"] += per * m["open_n"]
        m["estimated_n"] += m.pop("open_n")
    k = {"billed": round(sum(m["billed"] for m in mod.values()), 6),
         "estimated": round(sum(m["estimated"] for m in mod.values()), 6),
         "estimated_n": sum(m["estimated_n"] for m in mod.values()), "calls": len(rows), "models": mod}
    k["total"] = round(k["billed"] + k["estimated"], 6)
    k["unclear_n"] = len(unclear)       # outcome open: amount unknown, counted with the reservation
    k["unclear_usd"] = round(sum(float(r.get("reserved_usd") or 0) for r in unclear), 6)
    return k


class _Lock:
    def __init__(self, path):
        self.path = path

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self.fd, str(os.getpid()).encode())
                return self
            except FileExistsError:
                try:
                    age = time.time() - os.path.getmtime(self.path)
                except FileNotFoundError:
                    continue
                if age > 900:          # orphaned lock after a crash: take over after 15 min
                    os.replace(self.path, self.path + ".orphaned")
                    continue
                if time.time() - t0 > 600:
                    raise SystemExit(f"Lock {self.path} held for 10 min (is another paid call running?)")
                time.sleep(1)

    def __exit__(self, *a):
        os.close(self.fd)
        os.replace(self.path, self.path + ".released")   # do not delete: a released lock gets overwritten


class _Unclear(Exception):
    pass


class Client:
    def __init__(self, project, budget_usd, app="animation-video"):
        self.project = os.path.abspath(project)
        self.budget_raw = budget_usd
        self.budget = budget_value(budget_usd)
        self.app = app
        self.base = os.environ.get("OPENROUTER_BASE_URL", BASE_DEFAULT).rstrip("/")
        self.pause = float(os.environ.get("ORC_PAUSE_S", "5"))
        self.ledger = os.path.join(self.project, "costs.jsonl")
        self.lock = os.path.join(self.project, ".costs.lock")
        self._key = None

    # ---------------------------------------------------------------- budget and ledger
    def costs(self):
        return summarize(self.ledger)

    def guard(self, kind, expected=None):
        """Aborts before a request leaves the machine if no valid budget is set or the price no longer
        fits. Stop limit: the real price of a call can exceed the expected one."""
        exp = EXPECTED.get(kind, 0.10) if expected is None else float(expected)
        if self.budget is None:
            raise SystemExit(f"budget_usd missing or not a finite number > 0 ({self.budget_raw!r}): "
                             "paid calls are blocked")
        s = self.costs()["total"]
        if s + exp > self.budget:
            k = self.costs()
            open_part = (f"; including {k['unclear_n']} unclear attempts with unknown actual amount"
                         if k["unclear_n"] else "")
            raise SystemExit(f"STOP LIMIT: ledger {s:.4f} + expected {exp:.4f} > budget_usd {self.budget:.2f} USD"
                             f" (computed with expected prices{open_part})")
        return s

    def _reserve(self, model, kind, exp, note):
        rid = uuid.uuid4().hex[:12]
        with open(self.ledger, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": rid, "model": model, "kind": kind,
                                "status": "reserved", "reserved_usd": exp, "gen_id": None, "cost_usd": None,
                                "note": self._redact(note)}, ensure_ascii=False) + "\n")
        return rid

    def _complete(self, rid, status, cost=None, gen_id=None, error=None):
        """Continues the reserved line (under the lock; the file is replaced, not deleted)."""
        rows = _rows(self.ledger)
        for r in rows:
            if r.get("id") == rid:
                r.update(status=status, cost_usd=cost, gen_id=self._scrub(gen_id))
                if error:
                    r["error"] = self._redact(error)[:300]
        tmp = self.ledger + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, self.ledger)

    # ---------------------------------------------------------------- redaction (one place)
    def _redact(self, text):
        text = str(text)
        if self._key:
            text = text.replace(self._key, "***")
        return re.sub(r"sk-or-[A-Za-z0-9_\-]{6,}", "sk-or-***", text)

    def _scrub(self, obj):
        """Redacts the key in every string of a response (nested), so none of it reaches the
        ledger, a take JSON or the output."""
        if isinstance(obj, str):
            return self._redact(obj)
        if isinstance(obj, dict):
            return {self._scrub(k): self._scrub(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._scrub(v) for v in obj]
        return obj

    # ---------------------------------------------------------------- HTTP
    def _request(self, method, path, body=None):
        if self._key is None:
            self._key = find_key(self.project)
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method=method)
        r.add_header("Authorization", "Bearer " + self._key)
        r.add_header("Content-Type", "application/json")
        r.add_header("X-Title", self.app)
        return r

    def _once(self, method, path, body=None, raw=False, timeout=600):
        """One send attempt. HTTPError goes up unchanged; anything else without a readable response becomes _Unclear."""
        try:
            with urllib.request.urlopen(self._request(method, path, body), timeout=timeout) as resp:
                content = resp.read()
                headers = self._scrub({k.lower(): v for k, v in resp.headers.items()})
            return (content if raw else self._scrub(json.loads(content))), headers
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
            raise _Unclear(self._redact(f"{type(e).__name__}: {e}")) from None

    def gen_cost(self, gen_id, tries=8):
        """Look up the cost (unpaid). None if the service gives no figure."""
        for i in range(tries):
            try:
                d, _ = self._once("GET", f"/generation?id={gen_id}")
                c = (d.get("data") or {}).get("total_cost")
                if c is not None:
                    return float(c)
            except Exception:
                pass
            time.sleep(min(self.pause, 2 + i))
        return None

    def _paid(self, model, kind, expected, note, send):
        """Per attempt: check the stop limit, write the reservation, send once, complete the line.
        send() returns (result, gen_id, cost)."""
        exp = EXPECTED.get(kind, 0.10) if expected is None else float(expected)
        last = None
        for attempt in range(ATTEMPTS):
            self.guard(kind, exp)                  # fail fast, before waiting
            again = False
            with _Lock(self.lock):
                self.guard(kind, exp)              # another process may have paid in the meantime
                rid = self._reserve(model, kind, exp, note)
                try:
                    result, gid, cost = send()
                except urllib.error.HTTPError as e:
                    msg = self._redact(e.read().decode(errors="replace")[:600])
                    e.close()
                    self._complete(rid, f"http_{e.code}", cost=0.0, error=msg)
                    last = RuntimeError(f"HTTP {e.code} {kind}: {msg}")
                    again = e.code in RETRY_CODES
                except _Unclear as e:
                    self._complete(rid, "unclear", error=str(e))     # the reservation keeps counting
                    last = RuntimeError(f"Outcome unclear ({kind}), reservation {exp:.4f} USD stays: {e}")
                    again = True
                else:
                    self._complete(rid, "completed", cost=cost, gen_id=gid)
                    return result
            if not again or attempt == ATTEMPTS - 1:
                raise last from None
            time.sleep(self.pause * (attempt + 1))
        raise last

    # ---------------------------------------------------------------- call types
    def tts(self, model, text, voice, fmt="pcm", note="", expected=None):
        """Raw audio (for Gemini TTS and fmt=pcm: s16le, 24 kHz, mono). Returns (bytes, gen_id, cost)."""
        def send():
            content, h = self._once("POST", "/audio/speech", {"model": model, "input": text, "voice": voice,
                                                              "response_format": fmt}, raw=True)
            gid = h.get("x-generation-id")
            cost = self.gen_cost(gid) if gid else None
            return (content, gid, cost), gid, cost
        return self._paid(model, "tts", expected, note, send)

    def stt(self, model, audio_path, language="de", fmt="wav", note="", verbose=True, expected=None):
        """Transcription, with verbose=True including word times (verbose_json)."""
        with open(audio_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        body = {"model": model, "input_audio": {"data": b64, "format": fmt}}
        if language:
            body["language"] = language
        if verbose:
            body["response_format"] = "verbose_json"
            body["timestamp_granularities"] = ["segment", "word"]

        def send():
            d, h = self._once("POST", "/audio/transcriptions", body)
            gid = h.get("x-generation-id") or d.get("id")
            cost = (d.get("usage") or {}).get("cost")
            if cost is None and gid:
                cost = self.gen_cost(gid, tries=4)
            return d, gid, cost
        return self._paid(model, "stt", expected, note, send)

    def chat(self, model, messages, kind="chat", note="", expected=None, **kw):
        body = {"model": model, "messages": messages, "usage": {"include": True}}
        body.update(kw)

        def send():
            d, _ = self._once("POST", "/chat/completions", body)
            gid = d.get("id")
            cost = (d.get("usage") or {}).get("cost")
            if cost is None and gid:
                cost = self.gen_cost(gid)
            return d, gid, cost
        return self._paid(model, kind, expected, note, send)

    def chat_audio_stream(self, model, prompt, kind="music", note="", expected=None, **kw):
        """Streaming chat with audio output (Lyria). Returns (audio_bytes, text, gen_id, cost)."""
        body = {"model": model, "messages": [{"role": "user", "content": prompt}], "modalities": ["text", "audio"],
                "audio": {"format": "wav"}, "stream": True, "usage": {"include": True}}
        body.update(kw)

        def send():
            chunks, text, gid, usage, done = [], [], None, None, False
            try:
                with urllib.request.urlopen(self._request("POST", "/chat/completions", body), timeout=900) as resp:
                    for raw in resp:
                        line = raw.decode(errors="replace").strip()
                        if not line.startswith("data: "):
                            continue
                        data = line[6:]
                        if data == "[DONE]":
                            done = True
                            break
                        try:
                            ch = self._scrub(json.loads(data))
                        except ValueError:
                            continue
                        gid = gid or ch.get("id")
                        usage = ch.get("usage") or usage
                        for c in ch.get("choices", []):
                            dl = c.get("delta", {})
                            if (dl.get("audio") or {}).get("data"):
                                chunks.append(dl["audio"]["data"])
                            if dl.get("content"):
                                text.append(dl["content"])
            except urllib.error.HTTPError:
                raise
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                raise _Unclear(self._redact(f"{type(e).__name__}: {e}")) from None
            if not done:                   # connection closed before the service signalled the end: outcome unclear
                raise _Unclear(f"Stream ended without end signal [DONE] ({len(chunks)} audio chunks received)")
            cost = (usage or {}).get("cost")
            if cost is None and gid:
                cost = self.gen_cost(gid)
            try:
                audio = base64.b64decode("".join(chunks))
            except ValueError as e:
                raise _Unclear(f"Audio data unreadable: {e}") from None
            return (audio, "".join(text), gid, cost), gid, cost
        return self._paid(model, kind, expected, note, send)


def costs_text(k):
    s = (f"{k['calls']} attempts: billed {k['billed']:.4f} USD, estimated {k['estimated']:.4f} USD "
         f"({k['estimated_n']} without a cost figure), total {k['total']:.4f} USD")
    if k.get("unclear_n"):
        s += (f"; of these {k['unclear_n']} unclear attempts: actual amount unknown, counted only with the expected price "
              f"({k['unclear_usd']:.4f} USD)")
    return s


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        raise SystemExit("Usage: orc.py <project>   (shows the project's cost ledger)")
    print(costs_text(summarize(os.path.join(sys.argv[1], "costs.jsonl"))))
