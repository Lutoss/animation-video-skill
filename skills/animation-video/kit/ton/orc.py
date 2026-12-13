"""Kleiner OpenRouter-Client mit Kostenprotokoll je Projekt und Stoppgrenze. Nur Standardbibliothek.

- Schlüssel (erst beim Aufruf gelesen, nie ausgegeben): Umgebungsvariable OPENROUTER_API_KEY, sonst die Datei aus
  OPENROUTER_SECRETS_FILE, sonst die erste .secrets\\.env.txt oberhalb des Projektordners (Zeile OPENROUTER_API_KEY=...).
- Schwärzen an einer Stelle: _saeubern() läuft über jede Antwort (JSON, Kopfzeilen, Stream-Stücke) und jede
  Fehlermeldung, bevor etwas davon in eine Datei oder auf die Konsole gehen kann.
- Protokoll <projekt>\\kosten.jsonl, eine Zeile je Sendeversuch:
  {t, id, model, kind, status, reserviert_usd, gen_id, cost_usd, note}. Vor dem Senden wird die Zeile mit dem
  erwarteten Preis als "reserviert" geschrieben; nach der Antwort "abgeschlossen" mit den belegten Kosten,
  bei einer Fehlerantwort des Servers "http_<code>" mit 0 USD. Bleibt der Ausgang unklar (Abbruch, Zeitüberschreitung,
  unlesbare Antwort), bleibt die Reservierung als "unklar" stehen und zählt mit ihrem Betrag. Wiederholungen zählen
  je Versuch.
- Stoppgrenze, keine harte Grenze: vor jedem Versuch muss Protokoll + erwarteter Preis <= budget_usd sein. Die Grenze
  rechnet mit erwarteten Preisen. Sind alle Versuche abgerechnet, liegt eine Überschreitung höchstens beim Mehrpreis
  des letzten Aufrufs. Unklare Versuche zählen nur mit ihrer Reservierung; ihr tatsächlicher Betrag ist unbekannt und
  wird in kostentext() und in der STOPPGRENZE-Meldung als solcher ausgewiesen. Eine harte Grenze gibt es nur über ein
  Limit am Schlüssel beim Anbieter.
- Ein Audio-Stream gilt nur mit Endsignal [DONE] als abgeschlossen; endet er vorher, ist der Ausgang unklar.
- budget_usd muss eine endliche Zahl > 0 sein; sonst (auch ohne Angabe) kein bezahlter Aufruf.
- Sperrdatei <projekt>\\.kosten.lock: nur ein bezahlter Aufruf zur Zeit (parallele Aufrufe ergaben HTTP 402).
- Wiederholung bei 402, 429, 5xx und Netzfehlern (höchstens 3 Versuche).
- OPENROUTER_BASE_URL ersetzt die Adresse (Tests mit einer HTTP-Attrappe); ORC_PAUSE_S die Wartezeit je Wiederholung.
"""
import base64, json, math, os, re, sys, time, uuid
import urllib.error, urllib.request

BASE_STANDARD = "https://openrouter.ai/api/v1"
SCHAETZ_MIN = 0.005
SCHAETZ_OHNE_DATEN = {"tts": 0.02, "stt": 0.005, "chat": 0.10, "music": 0.10, "image": 0.25}
ERWARTET = {"tts": 0.02, "stt": 0.005, "chat": 0.05, "music": 0.15, "image": 0.30}   # Preis, der vor dem Aufruf noch passen muss
RETRY_CODES = (402, 429, 500, 502, 503, 504)
VERSUCHE = 3


def finde_schluessel(projekt):
    k = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if k:
        return k
    kandidaten = []
    if os.environ.get("OPENROUTER_SECRETS_FILE"):
        kandidaten.append(os.environ["OPENROUTER_SECRETS_FILE"])
    d = os.path.abspath(projekt)
    while True:
        kandidaten.append(os.path.join(d, ".secrets", ".env.txt"))
        hoch = os.path.dirname(d)
        if hoch == d:
            break
        d = hoch
    for p in kandidaten:
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                m = re.search(r"^\s*OPENROUTER_API_KEY\s*=\s*['\"]?([^'\"\s]+)", f.read(), re.M)
            if m:
                return m.group(1)
            if p == os.environ.get("OPENROUTER_SECRETS_FILE"):
                raise SystemExit("OPENROUTER_SECRETS_FILE enthält keine Zeile OPENROUTER_API_KEY=")
    raise SystemExit("Kein OpenRouter-Schlüssel: OPENROUTER_API_KEY setzen, OPENROUTER_SECRETS_FILE angeben "
                     "oder .secrets\\.env.txt oberhalb des Projektordners anlegen")


def budget_wert(roh):
    """budget_usd als endliche Zahl > 0, sonst None (dann sind bezahlte Aufrufe gesperrt)."""
    if roh is None or isinstance(roh, bool):
        return None
    try:
        b = float(roh)
    except (TypeError, ValueError):
        return None
    return b if math.isfinite(b) and b > 0 else None


def _zeilen(ledger_pfad):
    if not os.path.exists(ledger_pfad):
        return []
    with open(ledger_pfad, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def summe(ledger_pfad):
    """{'belegt', 'geschaetzt', 'geschaetzt_n', 'gesamt', 'aufrufe', 'modelle'} aus kosten.jsonl.
    Je Zeile: belegte Kosten, sonst der reservierte Betrag, sonst (alte Zeilen) Mittel des Modells bzw. Pauschale."""
    rows = _zeilen(ledger_pfad)
    unklar = [r for r in rows if r.get("status") in ("unklar", "reserviert") and r.get("cost_usd") is None]
    mod = {}
    for r in rows:
        m = mod.setdefault(r["model"], {"aufrufe": 0, "belegt": 0.0, "belegt_n": 0, "geschaetzt": 0.0, "geschaetzt_n": 0,
                                        "offen_n": 0, "kind": r.get("kind")})
        m["aufrufe"] += 1
        if r.get("cost_usd") is not None:
            m["belegt"] += float(r["cost_usd"])
            if not str(r.get("status", "")).startswith("http_"):
                m["belegt_n"] += 1
        elif r.get("reserviert_usd") is not None:
            m["geschaetzt"] += float(r["reserviert_usd"]); m["geschaetzt_n"] += 1
        else:
            m["offen_n"] += 1
    for m in mod.values():
        je = max(SCHAETZ_MIN, m["belegt"] / m["belegt_n"]) if m["belegt_n"] else SCHAETZ_OHNE_DATEN.get(m["kind"], 0.10)
        m["schaetzwert_je_aufruf"] = je
        m["geschaetzt"] += je * m["offen_n"]
        m["geschaetzt_n"] += m.pop("offen_n")
    k = {"belegt": round(sum(m["belegt"] for m in mod.values()), 6),
         "geschaetzt": round(sum(m["geschaetzt"] for m in mod.values()), 6),
         "geschaetzt_n": sum(m["geschaetzt_n"] for m in mod.values()), "aufrufe": len(rows), "modelle": mod}
    k["gesamt"] = round(k["belegt"] + k["geschaetzt"], 6)
    k["unklar_n"] = len(unklar)       # Ausgang offen: Betrag unbekannt, gezählt mit der Reservierung
    k["unklar_usd"] = round(sum(float(r.get("reserviert_usd") or 0) for r in unklar), 6)
    return k


class _Sperre:
    def __init__(self, pfad):
        self.pfad = pfad

    def __enter__(self):
        t0 = time.time()
        while True:
            try:
                self.fd = os.open(self.pfad, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(self.fd, str(os.getpid()).encode())
                return self
            except FileExistsError:
                try:
                    alt = time.time() - os.path.getmtime(self.pfad)
                except FileNotFoundError:
                    continue
                if alt > 900:          # verwaiste Sperre nach Absturz: nach 15 min übernehmen
                    os.replace(self.pfad, self.pfad + ".verwaist")
                    continue
                if time.time() - t0 > 600:
                    raise SystemExit(f"Sperre {self.pfad} seit 10 min belegt (läuft ein anderer bezahlter Aufruf?)")
                time.sleep(1)

    def __exit__(self, *a):
        os.close(self.fd)
        os.replace(self.pfad, self.pfad + ".frei")   # nicht löschen: frei gewordene Sperre wird überschrieben


class _Unklar(Exception):
    pass


class Client:
    def __init__(self, projekt, budget_usd, app="animation-video"):
        self.projekt = os.path.abspath(projekt)
        self.budget_roh = budget_usd
        self.budget = budget_wert(budget_usd)
        self.app = app
        self.base = os.environ.get("OPENROUTER_BASE_URL", BASE_STANDARD).rstrip("/")
        self.pause = float(os.environ.get("ORC_PAUSE_S", "5"))
        self.ledger = os.path.join(self.projekt, "kosten.jsonl")
        self.sperre = os.path.join(self.projekt, ".kosten.lock")
        self._key = None

    # ---------------------------------------------------------------- Budget und Protokoll
    def kosten(self):
        return summe(self.ledger)

    def guard(self, kind, expected=None):
        """Bricht ab, bevor eine Anfrage das Netz verlässt, wenn kein gültiges Budget gesetzt ist oder der Preis nicht
        mehr passt. Stoppgrenze: der wirkliche Preis eines Aufrufs kann den erwarteten übersteigen."""
        exp = ERWARTET.get(kind, 0.10) if expected is None else float(expected)
        if self.budget is None:
            raise SystemExit(f"budget_usd fehlt oder ist keine endliche Zahl > 0 ({self.budget_roh!r}): "
                             "bezahlte Aufrufe sind gesperrt")
        s = self.kosten()["gesamt"]
        if s + exp > self.budget:
            k = self.kosten()
            offen = (f"; darin {k['unklar_n']} unklare Versuche mit unbekanntem tatsächlichem Betrag"
                     if k["unklar_n"] else "")
            raise SystemExit(f"STOPPGRENZE: Protokoll {s:.4f} + erwartet {exp:.4f} > budget_usd {self.budget:.2f} USD"
                             f" (gerechnet mit erwarteten Preisen{offen})")
        return s

    def _reserviere(self, model, kind, exp, note):
        rid = uuid.uuid4().hex[:12]
        with open(self.ledger, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": rid, "model": model, "kind": kind,
                                "status": "reserviert", "reserviert_usd": exp, "gen_id": None, "cost_usd": None,
                                "note": self._schwaerzen(note)}, ensure_ascii=False) + "\n")
        return rid

    def _abschliessen(self, rid, status, cost=None, gen_id=None, fehler=None):
        """Schreibt die reservierte Zeile fort (unter der Sperre; Datei wird ersetzt, nicht gelöscht)."""
        rows = _zeilen(self.ledger)
        for r in rows:
            if r.get("id") == rid:
                r.update(status=status, cost_usd=cost, gen_id=self._saeubern(gen_id))
                if fehler:
                    r["fehler"] = self._schwaerzen(fehler)[:300]
        tmp = self.ledger + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, self.ledger)

    # ---------------------------------------------------------------- Schwärzen (eine Stelle)
    def _schwaerzen(self, text):
        text = str(text)
        if self._key:
            text = text.replace(self._key, "***")
        return re.sub(r"sk-or-[A-Za-z0-9_\-]{6,}", "sk-or-***", text)

    def _saeubern(self, obj):
        """Schwärzt den Schlüssel in jeder Zeichenkette einer Antwort (verschachtelt), damit nichts davon in
        Protokoll, Take-JSON oder Ausgabe gelangt."""
        if isinstance(obj, str):
            return self._schwaerzen(obj)
        if isinstance(obj, dict):
            return {self._saeubern(k): self._saeubern(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._saeubern(v) for v in obj]
        return obj

    # ---------------------------------------------------------------- HTTP
    def _request(self, method, path, body=None):
        if self._key is None:
            self._key = finde_schluessel(self.projekt)
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method=method)
        r.add_header("Authorization", "Bearer " + self._key)
        r.add_header("Content-Type", "application/json")
        r.add_header("X-Title", self.app)
        return r

    def _einmal(self, method, path, body=None, raw=False, timeout=600):
        """Ein Sendeversuch. HTTPError geht unverändert nach oben; alles andere ohne lesbare Antwort wird _Unklar."""
        try:
            with urllib.request.urlopen(self._request(method, path, body), timeout=timeout) as resp:
                content = resp.read()
                headers = self._saeubern({k.lower(): v for k, v in resp.headers.items()})
            return (content if raw else self._saeubern(json.loads(content))), headers
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
            raise _Unklar(self._schwaerzen(f"{type(e).__name__}: {e}")) from None

    def gen_cost(self, gen_id, tries=8):
        """Kosten nachschlagen (unbezahlt). None, wenn der Dienst keine Angabe liefert."""
        for i in range(tries):
            try:
                d, _ = self._einmal("GET", f"/generation?id={gen_id}")
                c = (d.get("data") or {}).get("total_cost")
                if c is not None:
                    return float(c)
            except Exception:
                pass
            time.sleep(min(self.pause, 2 + i))
        return None

    def _bezahlt(self, model, kind, expected, note, sende):
        """Je Versuch: Stoppgrenze prüfen, Reservierung schreiben, einmal senden, Zeile abschließen.
        sende() liefert (ergebnis, gen_id, cost)."""
        exp = ERWARTET.get(kind, 0.10) if expected is None else float(expected)
        letzter = None
        for versuch in range(VERSUCHE):
            self.guard(kind, exp)                  # schnell scheitern, bevor gewartet wird
            nochmal = False
            with _Sperre(self.sperre):
                self.guard(kind, exp)              # ein anderer Prozess kann inzwischen bezahlt haben
                rid = self._reserviere(model, kind, exp, note)
                try:
                    ergebnis, gid, cost = sende()
                except urllib.error.HTTPError as e:
                    msg = self._schwaerzen(e.read().decode(errors="replace")[:600])
                    e.close()
                    self._abschliessen(rid, f"http_{e.code}", cost=0.0, fehler=msg)
                    letzter = RuntimeError(f"HTTP {e.code} {kind}: {msg}")
                    nochmal = e.code in RETRY_CODES
                except _Unklar as e:
                    self._abschliessen(rid, "unklar", fehler=str(e))     # Reservierung zählt weiter
                    letzter = RuntimeError(f"Ausgang unklar ({kind}), Reservierung {exp:.4f} USD bleibt stehen: {e}")
                    nochmal = True
                else:
                    self._abschliessen(rid, "abgeschlossen", cost=cost, gen_id=gid)
                    return ergebnis
            if not nochmal or versuch == VERSUCHE - 1:
                raise letzter from None
            time.sleep(self.pause * (versuch + 1))
        raise letzter

    # ---------------------------------------------------------------- Aufrufarten
    def tts(self, model, text, voice, fmt="pcm", note="", expected=None):
        """Roh-Audio (bei Gemini-TTS und fmt=pcm: s16le, 24 kHz, mono). Gibt (bytes, gen_id, cost) zurück."""
        def sende():
            content, h = self._einmal("POST", "/audio/speech", {"model": model, "input": text, "voice": voice,
                                                                 "response_format": fmt}, raw=True)
            gid = h.get("x-generation-id")
            cost = self.gen_cost(gid) if gid else None
            return (content, gid, cost), gid, cost
        return self._bezahlt(model, "tts", expected, note, sende)

    def stt(self, model, audio_path, language="de", fmt="wav", note="", verbose=True, expected=None):
        """Transkription, mit verbose=True samt Wortzeiten (verbose_json)."""
        with open(audio_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        body = {"model": model, "input_audio": {"data": b64, "format": fmt}}
        if language:
            body["language"] = language
        if verbose:
            body["response_format"] = "verbose_json"
            body["timestamp_granularities"] = ["segment", "word"]

        def sende():
            d, h = self._einmal("POST", "/audio/transcriptions", body)
            gid = h.get("x-generation-id") or d.get("id")
            cost = (d.get("usage") or {}).get("cost")
            if cost is None and gid:
                cost = self.gen_cost(gid, tries=4)
            return d, gid, cost
        return self._bezahlt(model, "stt", expected, note, sende)

    def chat(self, model, messages, kind="chat", note="", expected=None, **kw):
        body = {"model": model, "messages": messages, "usage": {"include": True}}
        body.update(kw)

        def sende():
            d, _ = self._einmal("POST", "/chat/completions", body)
            gid = d.get("id")
            cost = (d.get("usage") or {}).get("cost")
            if cost is None and gid:
                cost = self.gen_cost(gid)
            return d, gid, cost
        return self._bezahlt(model, kind, expected, note, sende)

    def chat_audio_stream(self, model, prompt, kind="music", note="", expected=None, **kw):
        """Streaming-Chat mit Audioausgabe (Lyria). Gibt (audio_bytes, text, gen_id, cost) zurück."""
        body = {"model": model, "messages": [{"role": "user", "content": prompt}], "modalities": ["text", "audio"],
                "audio": {"format": "wav"}, "stream": True, "usage": {"include": True}}
        body.update(kw)

        def sende():
            chunks, text, gid, usage, fertig = [], [], None, None, False
            try:
                with urllib.request.urlopen(self._request("POST", "/chat/completions", body), timeout=900) as resp:
                    for raw in resp:
                        line = raw.decode(errors="replace").strip()
                        if not line.startswith("data: "):
                            continue
                        data = line[6:]
                        if data == "[DONE]":
                            fertig = True
                            break
                        try:
                            ch = self._saeubern(json.loads(data))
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
                raise _Unklar(self._schwaerzen(f"{type(e).__name__}: {e}")) from None
            if not fertig:                 # Verbindung zu, bevor der Dienst das Ende meldete: Ausgang unklar
                raise _Unklar(f"Stream endete ohne Endsignal [DONE] ({len(chunks)} Audiostücke erhalten)")
            cost = (usage or {}).get("cost")
            if cost is None and gid:
                cost = self.gen_cost(gid)
            try:
                audio = base64.b64decode("".join(chunks))
            except ValueError as e:
                raise _Unklar(f"Audiodaten unlesbar: {e}") from None
            return (audio, "".join(text), gid, cost), gid, cost
        return self._bezahlt(model, kind, expected, note, sende)


def kostentext(k):
    s = (f"{k['aufrufe']} Versuche: belegt {k['belegt']:.4f} USD, geschätzt {k['geschaetzt']:.4f} USD "
         f"({k['geschaetzt_n']} ohne Kostenangabe), gesamt {k['gesamt']:.4f} USD")
    if k.get("unklar_n"):
        s += (f"; davon {k['unklar_n']} unklare Versuche: tatsächlicher Betrag unbekannt, nur mit erwartetem Preis "
              f"({k['unklar_usd']:.4f} USD) gerechnet")
    return s


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        raise SystemExit("Aufruf: orc.py <projekt>   (zeigt das Kostenprotokoll des Projekts)")
    print(kostentext(summe(os.path.join(sys.argv[1], "kosten.jsonl"))))
