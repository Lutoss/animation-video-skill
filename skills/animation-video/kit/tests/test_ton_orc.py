"""Bezahlte Pfade gegen eine lokale HTTP-Attrappe (kein Netz, kein Geld): Budgetschranke vor dem Aufruf, Schlüssel in
keiner Ausgabe, Anfrageform, Kostenprotokoll, Wiederholung, und 'ton.py takes' von Anfang bis Ende
(falsches Wort -> abgelehnt und liegen gelassen, Take zu schnell -> Warnung, Cache -> kein zweiter Aufruf)."""
import json, os, shutil, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ton_hilfe as h
import orc

TEXT = "Heute geht es um einen einfachen Gedanken, der beim Erklären von Software wirklich hilft."   # 14 Wörter


def drehbuch(**kopf):
    d = {"titel": "Takes-Test", "stimme": "Testerin", "budget_usd": 1.0,
         "segmente": [{"id": "s1", "text": TEXT, "stimmung": "ruhig"}]}
    d.update(kopf)
    return d


def ledger(p):
    pf = os.path.join(p, "kosten.jsonl")
    if not os.path.exists(pf):
        return []
    with open(pf, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


class Basis(unittest.TestCase):
    def setUp(self):
        self.att = h.Attrappe()
        self.p = h.temp_projekt("orc")
        self.alt_env = {k: os.environ.get(k) for k in ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "ORC_PAUSE_S")}
        os.environ.update(self.att.env())

    def tearDown(self):
        self.att.schliessen()
        for k, v in self.alt_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class TestOrc(Basis):
    def wav(self):
        p = os.path.join(self.p, "probe.wav")
        h.schreib_bytes(p, h.wav_bytes(0.5))
        return p

    def test_ohne_budget_kein_aufruf(self):
        c = orc.Client(self.p, None)
        with self.assertRaises(SystemExit) as e:
            c.tts("m/tts", "Hallo", "Stimme")
        self.assertIn("budget_usd", str(e.exception))
        self.assertEqual(self.att.anfragen, [])
        self.assertEqual(ledger(self.p), [])

    def test_erschoepftes_budget_blockt_vor_dem_aufruf(self):
        with open(os.path.join(self.p, "kosten.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"model": "m/tts", "kind": "tts", "cost_usd": 0.99}) + "\n")
        c = orc.Client(self.p, 1.0)
        with self.assertRaises(SystemExit) as e:
            c.tts("m/tts", "Hallo", "Stimme")           # erwartet 0,02 -> 1,01 > 1,00
        self.assertIn("STOPPGRENZE", str(e.exception))
        self.assertEqual(len(self.att.bezahlte()), 0)
        c.stt("m/stt", self.wav())                      # 0,99 + erwartet 0,005 passt noch: Aufruf geht raus
        self.assertEqual(len(self.att.bezahlte()), 1)
        with self.assertRaises(SystemExit):              # jetzt 0,9903 + 0,02 > 1
            c.tts("m/tts", "Hallo", "Stimme")
        self.assertEqual(len(self.att.bezahlte()), 1)

    def test_aufruf_ohne_kostenangabe_zaehlt_pauschal(self):
        with open(os.path.join(self.p, "kosten.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"model": "m/bild", "kind": "image", "cost_usd": None}) + "\n")
        k = orc.summe(os.path.join(self.p, "kosten.jsonl"))
        self.assertEqual((k["geschaetzt_n"], k["gesamt"]), (1, 0.25))

    def test_anfrageform_und_protokoll(self):
        c = orc.Client(self.p, 1.0)
        pcm, gid, cost = c.tts("google/gemini-3.8-flash-tts", "Profil und Text", "Vindemiatrix", note="probe")
        self.assertGreater(len(pcm), 1000)
        a = self.att.bezahlte()[0]
        self.assertEqual((a["methode"], a["pfad"]), ("POST", "/audio/speech"))
        self.assertEqual(a["body"], {"model": "google/gemini-3.8-flash-tts", "input": "Profil und Text",
                                     "voice": "Vindemiatrix", "response_format": "pcm"})
        self.assertEqual(a["kopf"]["Authorization"], "Bearer " + h.FAKE_KEY)
        self.assertEqual(a["kopf"]["X-Title"], "animation-video")
        d = c.stt("openai/whisper-large-v3", self.wav(), language="de")
        b = self.att.bezahlte()[1]
        self.assertEqual(b["pfad"], "/audio/transcriptions")
        self.assertEqual((b["body"]["language"], b["body"]["response_format"], b["body"]["input_audio"]["format"]),
                         ("de", "verbose_json", "wav"))
        rows = ledger(self.p)
        self.assertEqual([(r["model"], r["kind"], r["cost_usd"]) for r in rows],
                         [("google/gemini-3.8-flash-tts", "tts", 0.004), ("openai/whisper-large-v3", "stt", 0.0003)])
        self.assertEqual(rows[0]["note"], "probe")
        self.assertFalse(os.path.exists(os.path.join(self.p, ".kosten.lock")))

    def test_wiederholung_bei_429_und_503(self):
        self.att.fehler_zuerst = [429, 503]
        pcm, _, _ = orc.Client(self.p, 1.0).tts("m/tts", "x", "v")
        self.assertEqual(len(self.att.bezahlte()), 3)
        rows = ledger(self.p)                            # je Versuch eine Zeile (Korrekturrunde 1)
        self.assertEqual([r["status"] for r in rows], ["http_429", "http_503", "abgeschlossen"])
        self.assertEqual([r["cost_usd"] for r in rows], [0.0, 0.0, 0.004])

    # ---------------------------------------------------------------- Korrekturrunde 1, Punkt 1 und 2
    def test_budget_muss_endliche_zahl_groesser_null_sein(self):
        for roh in ("NaN", "Infinity", float("nan"), float("inf"), "-1", 0, "abc", True):
            with self.subTest(budget=roh):
                with self.assertRaises(SystemExit) as e:
                    orc.Client(self.p, roh).tts("m/tts", "Hallo", "Stimme")
                self.assertIn("endliche Zahl > 0", str(e.exception))
        self.assertEqual(self.att.anfragen, [])
        self.assertEqual(ledger(self.p), [])

    def test_unklarer_ausgang_bleibt_als_reservierung_stehen(self):
        self.att.abbruch = 3                             # jede Anfrage bricht ohne Antwort ab
        c = orc.Client(self.p, 1.0)
        with self.assertRaises(RuntimeError) as e:
            c.tts("m/tts", "x", "v")
        self.assertIn("unklar", str(e.exception))
        self.assertEqual(len(self.att.bezahlte()), 3)
        rows = ledger(self.p)
        self.assertEqual([(r["status"], r["reserviert_usd"], r["cost_usd"]) for r in rows], [("unklar", 0.02, None)] * 3)
        self.assertEqual(c.kosten()["gesamt"], 0.06)     # drei Versuche zählen mit ihrer Reservierung
        # Korrekturrunde 2, T5: offener Betrag wird als unbekannt ausgewiesen, in Summe und Stoppmeldung
        self.assertIn("3 unklare Versuche: tatsächlicher Betrag unbekannt", orc.kostentext(c.kosten()))
        with self.assertRaises(SystemExit) as e:
            orc.Client(self.p, 0.07).tts("m/tts", "x", "v")
        self.assertIn("gerechnet mit erwarteten Preisen; darin 3 unklare Versuche mit unbekanntem tatsächlichem Betrag",
                      str(e.exception))

    def test_reservierung_wird_vor_dem_senden_geschrieben(self):
        c = orc.Client(self.p, 1.0)
        gesehen = []
        alt = c._einmal
        def einmal(*a, **kw):
            gesehen.append([r["status"] for r in ledger(self.p)])
            return alt(*a, **kw)
        c._einmal = einmal
        c.tts("m/tts", "x", "v", expected=0.03)
        self.assertEqual(gesehen[0], ["reserviert"])
        r = ledger(self.p)[0]
        self.assertEqual((r["status"], r["reserviert_usd"], r["cost_usd"]), ("abgeschlossen", 0.03, 0.004))

    def test_stoppgrenze_um_hoechstens_einen_aufruf_ueberschritten(self):
        self.att.gen_kosten = 0.04                       # wirklicher Preis doppelt so hoch wie erwartet
        c = orc.Client(self.p, 0.02)
        c.tts("m/tts", "x", "v")                         # 0 + 0,02 <= 0,02: geht raus, kostet 0,04
        self.assertEqual(c.kosten()["gesamt"], 0.04)
        with self.assertRaises(SystemExit) as e:
            c.tts("m/tts", "x", "v")
        self.assertIn("STOPPGRENZE", str(e.exception))
        self.assertEqual(len(self.att.bezahlte()), 1)

    def test_schluessel_erscheint_nicht_auf_dem_erfolgsweg(self):
        self.att.spiegel_erfolg = True
        self.att.stt_texte = ["Hallo"]
        c = orc.Client(self.p, 1.0)
        _, gid, _ = c.tts("m/tts", "x", "v")
        d = c.stt("m/stt", self.wav())
        protokoll = h.lies_bytes(os.path.join(self.p, "kosten.jsonl")).decode()
        for wo, text in (("gen_id", gid), ("stt", json.dumps(d)), ("kosten.jsonl", protokoll)):
            self.assertNotIn(h.FAKE_KEY, text, wo)
        self.assertIn("***", d["text"])

    def test_schluessel_erscheint_nicht_in_fehlern(self):
        self.att.spiegel_schluessel = True               # Server spiegelt den Authorization-Kopf in die Fehlermeldung
        with self.assertRaises(RuntimeError) as e:
            orc.Client(self.p, 1.0).tts("m/tts", "x", "v")
        self.assertIn("HTTP 400", str(e.exception))
        self.assertNotIn(h.FAKE_KEY, str(e.exception))
        self.assertIn("***", str(e.exception))

    def test_schluessel_aus_secrets_datei_oberhalb(self):
        os.environ.pop("OPENROUTER_API_KEY")
        unten = os.path.join(self.p, "a", "b")
        os.makedirs(os.path.join(self.p, ".secrets"))
        os.makedirs(unten)
        with open(os.path.join(self.p, ".secrets", ".env.txt"), "w", encoding="utf-8") as f:
            f.write("ANDERES=1\nOPENROUTER_API_KEY=sk-or-v1-AUSDATEI123456\n")
        self.assertEqual(orc.finde_schluessel(unten), "sk-or-v1-AUSDATEI123456")


class TestTakes(Basis):
    def projekt(self, d):
        h.schreibe_drehbuch(self.p, d)
        return self.p

    def ausgaben(self, r):
        return r.stdout + r.stderr + "".join(h.lies_bytes(os.path.join(dp, f)).decode("utf-8", "replace")
                                             for dp, _, fs in os.walk(self.p) for f in fs if f.endswith((".json", ".jsonl")))

    def test_ohne_budget_kein_aufruf(self):
        r = h.ton_cli(self.projekt(drehbuch(budget_usd=None)), "takes", env=self.att.env())
        self.assertEqual(r.returncode, 1)
        self.assertIn("budget_usd", r.stderr)
        self.assertEqual(self.att.anfragen, [])

    def test_schluessel_auf_dem_erfolgsweg_nicht_in_takes_und_ausgabe(self):
        self.att.spiegel_erfolg = True
        self.att.stt_texte = [TEXT]
        r = h.ton_cli(self.projekt(drehbuch(ton={"versuche": 1})), "takes", env=self.att.env())
        self.assertGreater(len(self.att.bezahlte()), 1, r.stderr)
        self.assertIn("***", r.stdout)                   # Transkript wurde ausgegeben, geschwärzt
        self.assertNotIn(h.FAKE_KEY, self.ausgaben(r))

    def test_falsches_wort_wird_abgelehnt_und_bleibt_liegen(self):
        self.att.stt_texte = ["Heute geht es um einen schwierigen Gedanken, der beim Erklären von Software wirklich hilft.", TEXT]
        self.att.tts_dauer = [5.8]                       # 14 Wörter in 5,8 s = 144,8 WpM, Ziel 145
        r = h.ton_cli(self.projekt(drehbuch()), "takes", env=self.att.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("s1 Versuch 1: abweichung", r.stdout)
        self.assertIn("s1 Versuch 2: gleich", r.stdout)
        abgelehnt = [f for f in os.listdir(os.path.join(self.p, "takes")) if ".abgelehnt-" in f]
        self.assertEqual(len(abgelehnt), 1)
        info = h.lies_json(os.path.join(self.p, "takes", "s1.json"))
        self.assertTrue(info["ok"])
        self.assertEqual(info["versuche"][0]["diff"], [["replace", "einfachen", "schwierigen"]])
        self.assertEqual(info["versuche"][0]["datei"], abgelehnt[0])
        self.assertIsNone(info["tempo_warnung"])
        self.assertNotIn("WARNUNG", r.stderr)
        self.assertEqual([x["kind"] for x in ledger(self.p)], ["tts", "stt", "tts", "stt"])
        # Prompt enthält Regie (Standardprofil, Zieltempo) und genau den Text
        prompt = self.att.bezahlte()[0]["body"]["input"]
        self.assertIn("about 145 words per minute", prompt)
        self.assertTrue(prompt.endswith("#### TRANSCRIPT\n" + TEXT))
        self.assertNotIn(h.FAKE_KEY, self.ausgaben(r))
        # Cache: zweiter Lauf ohne Änderung macht keinen Aufruf
        n = len(self.att.anfragen)
        r2 = h.ton_cli(self.p, "takes", env=self.att.env())
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(len(self.att.anfragen), n)
        # Bildänderung (szene) kostet nichts, Textänderung schon
        d = drehbuch(); d["segmente"][0]["szene"] = {"art": "titel"}
        h.schreibe_drehbuch(self.p, d)
        h.ton_cli(self.p, "takes", env=self.att.env())
        self.assertEqual(len(self.att.anfragen), n)

    def test_immer_falsch_bricht_nach_versuchen_ab(self):
        self.att.stt_texte = ["Etwas ganz anderes wird hier gesagt, und zwar ohne jeden Bezug zum Skript."]
        r = h.ton_cli(self.projekt(drehbuch(ton={"versuche": 2})), "takes", env=self.att.env())
        self.assertEqual(r.returncode, 1)
        self.assertIn("ohne passenden Take", r.stderr.strip().splitlines()[-1])
        self.assertEqual(len([f for f in os.listdir(os.path.join(self.p, "takes")) if ".abgelehnt-" in f]), 2)
        self.assertFalse(h.lies_json(os.path.join(self.p, "takes", "s1.json"))["ok"])

    def test_zu_schneller_take_warnt(self):
        self.att.stt_texte = [TEXT]
        self.att.tts_dauer = [4.0]                       # 14 Wörter in 4 s = 210 WpM
        r = h.ton_cli(self.projekt(drehbuch()), "takes", env=self.att.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        # 4 s Ton plus 30/60 ms Rest-Stille nach dem Kappen: rund 205 WpM
        self.assertRegex(r.stderr, r"WARNUNG: Take s1: 20[0-9]\.\d WpM, Ziel 145 WpM \(\+4[0-9]%, Schwelle ±12%\): zu schnell")
        self.assertIn("zu schnell", h.lies_json(os.path.join(self.p, "takes", "s1.json"))["tempo_warnung"])

    def test_ueberhang_wird_geschnitten(self):
        self.att.stt_texte = [TEXT + " Danke."]
        woerter = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.3} for i, w in enumerate((TEXT + " Danke.").split())]
        self.att.stt_woerter = woerter
        self.att.tts_dauer = [6.5]
        r = h.ton_cli(self.projekt(drehbuch(ton={"zieltempo_wpm": 145, "tempo_toleranz": 0.5})), "takes", env=self.att.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        info = h.lies_json(os.path.join(self.p, "takes", "s1.json"))
        self.assertEqual(info["versuche"][0]["status"], "gleich (überhang gekürzt)")
        schnitt = info["versuche"][0]["gekuerzt_bei"]
        self.assertAlmostEqual(schnitt, 14 * 0.4 - 0.02, places=3)   # 20 ms vor "Danke", nach dem letzten Skriptwort (5,5 s)
        self.assertAlmostEqual(info["dauer"], schnitt, delta=0.03)


if __name__ == "__main__":
    unittest.main()
