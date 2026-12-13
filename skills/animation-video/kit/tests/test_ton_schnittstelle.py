"""Korrekturrunde 1: Schnittstelle zum Bild-Teil ('ton.py <projekt> stand', drehbuch_hash, stumm), Bildrate, Lücken in
der Ausrichtung und Cache-Schlüssel der Ausrichtung. Offline, ohne Takes aus dem Kurs; ffmpeg nötig."""
import os, sys, types, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ton_hilfe as h
from test_ton_vorschau import NUR_STDLIB, interpreter
import ton


def stummes_drehbuch(**kopf):
    d = {"titel": "Stumm", "vorlauf": 0, "pause": 0, "nachlauf": 0.5, "budget_usd": 1.0,
         "segmente": [{"id": "a", "text": "{start}", "dauer": 2.0, "szene": {"art": "titel"}},
                      {"id": "b", "text": "", "dauer": 3.0}]}
    d.update(kopf)
    return d


class TestStand(unittest.TestCase):
    def projekt(self, d):
        p = h.temp_projekt("stand")
        h.schreibe_drehbuch(p, d)
        return p

    def test_stand_beide_interpreter_nur_stdlib(self):
        self.assertTrue(interpreter())
        for name, py in interpreter():
            with self.subTest(python=name):
                p = self.projekt(stummes_drehbuch())
                r = h.ton_cli(p, "stand", python=py, vorlauf=NUR_STDLIB)
                self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "keine timeline.json", ""))
                r = h.ton_cli(p, "zusammenbau", python=py, vorlauf=NUR_STDLIB)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = h.ton_cli(p, "stand", python=py, vorlauf=NUR_STDLIB)
                self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "aktuell", ""))
                d = stummes_drehbuch()
                d["segmente"][1]["dauer"] = 4.0                  # der Fall aus dem Bild-Teil: 3 -> 4 s
                h.schreibe_drehbuch(p, d)
                r = h.ton_cli(p, "stand", python=py, vorlauf=NUR_STDLIB)
                self.assertEqual(r.returncode, 1)
                self.assertEqual(r.stdout, "")
                self.assertEqual(len(r.stderr.strip().splitlines()), 1)
                self.assertTrue(r.stderr.startswith("veraltet: "), r.stderr)

    def test_was_in_den_fingerabdruck_geht(self):
        p = self.projekt(stummes_drehbuch())
        self.assertEqual(h.ton_cli(p, "zusammenbau").returncode, 0)
        tl = h.lies_json(os.path.join(p, "timeline.json"))
        self.assertEqual(tl["drehbuch_hash"], ton.drehbuch_hash(p, ton.lade(p)))
        unkritisch = [lambda d: d["segmente"][0].update(szene={"art": "bild"}), lambda d: d.update(budget_usd=5),
                      lambda d: d.update(pruefung={"x": 1}), lambda d: d["segmente"][0].update(bild="a.png")]
        kritisch = {"dauer": lambda d: d["segmente"][1].update(dauer=3.5),
                    "pause_davor": lambda d: d["segmente"][1].update(pause_davor=1.0),
                    "text": lambda d: d["segmente"][1].update(text="{neu}"),
                    "fps": lambda d: d.update(fps=25), "nachlauf": lambda d: d.update(nachlauf=1.0),
                    "musik": lambda d: d.update(musik={"datei": "x.wav"}), "stimme": lambda d: d.update(stimme="Kore"),
                    "ton": lambda d: d.update(ton={"zieltempo_wpm": 150}), "sprache": lambda d: d.update(sprache="en")}
        for aendern in unkritisch:
            d = stummes_drehbuch(); aendern(d); h.schreibe_drehbuch(p, d)
            r = h.ton_cli(p, "stand")
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "aktuell"), d)
        for name, aendern in kritisch.items():
            with self.subTest(feld=name):
                d = stummes_drehbuch(); aendern(d); h.schreibe_drehbuch(p, d)
                r = h.ton_cli(p, "stand")
                self.assertEqual(r.returncode, 1, name)
                self.assertIn("veraltet: ", r.stderr)

    # ---------------------------------------------------------------- Korrekturrunde 2, T1 und T4
    def zeitleiste_aus_vorschau(self, p):
        """timeline.json mit dem Fingerabdruck des aktuellen Drehbuchs (ohne Takes, ohne Ton)."""
        self.assertEqual(h.ton_cli(p, "vorschau").returncode, 0)
        h.schreib_bytes(os.path.join(p, "timeline.json"), h.lies_bytes(os.path.join(p, "out", "_bau", "timeline_vorschau.json")))
        self.assertEqual(h.ton_cli(p, "stand").stdout.strip(), "aktuell")

    def test_titel_zaehlt_genau_wenn_er_gesprochen_wird(self):
        text = "Hier spricht jemand ruhig über einen einfachen Gedanken, der beim Erklären von Software hilft."
        for regie, erwartet in (("Titel {titel}\n{text}", 1), ("Sprich ruhig.\n{text}", 0)):
            with self.subTest(regie=regie):
                d = {"titel": "A", "regie": regie, "segmente": [{"id": "a", "text": text}]}
                p = self.projekt(d)
                self.zeitleiste_aus_vorschau(p)
                d["titel"] = "B"
                h.schreibe_drehbuch(p, d)
                r = h.ton_cli(p, "stand")
                self.assertEqual(r.returncode, erwartet, r.stdout + r.stderr)

    def test_ersetzte_oder_fehlende_musik_und_sfx(self):
        for feld in ("musik", "sfx"):
            with self.subTest(feld=feld):
                d = stummes_drehbuch(**({"musik": {"datei": "assets/bett.wav"}} if feld == "musik"
                                        else {"sfx": [{"datei": "assets/bett.wav", "marke": "start"}]}))
                p = self.projekt(d)
                os.makedirs(os.path.join(p, "assets"))
                datei = os.path.join(p, "assets", "bett.wav")
                h.schreib_bytes(datei, h.wav_bytes(1.0))
                self.zeitleiste_aus_vorschau(p)
                h.schreib_bytes(datei, h.wav_bytes(1.5))          # gleicher Name, anderer Inhalt
                r = h.ton_cli(p, "stand")
                self.assertEqual(r.returncode, 1)
                self.assertTrue(r.stderr.startswith("veraltet: Drehbuch geändert"), r.stderr)
                os.replace(datei, datei + ".weg")
                r = h.ton_cli(p, "stand")
                self.assertEqual((r.returncode, r.stderr.strip()), (1, "veraltet: Datei aus musik/sfx fehlt: assets/bett.wav"))

    def test_timeline_ohne_hash_ist_veraltet(self):
        p = self.projekt(stummes_drehbuch())
        h.schreib_bytes(os.path.join(p, "timeline.json"), b'{"quelle": "ton", "total": 5.5}')
        r = h.ton_cli(p, "stand")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.strip(), "veraltet: timeline.json hat keinen drehbuch_hash")

    def test_vorschau_schreibt_hash(self):
        p = self.projekt(stummes_drehbuch())
        self.assertEqual(h.ton_cli(p, "vorschau").returncode, 0)
        tl = h.lies_json(os.path.join(p, "out", "_bau", "timeline_vorschau.json"))
        self.assertEqual(tl["drehbuch_hash"], ton.drehbuch_hash(p, ton.lade(p)))
        self.assertIs(tl["stumm"], True)


class TestStummerFilm(unittest.TestCase):
    def test_keine_ton_wav_und_alte_wird_verschoben(self):
        p = h.temp_projekt("stumm")
        h.schreibe_drehbuch(p, stummes_drehbuch())
        bau = os.path.join(p, "out", "_bau")
        os.makedirs(bau)
        h.schreib_bytes(os.path.join(bau, "ton.wav"), b"ALTE TONSPUR")
        r = h.ton_cli(p, "zusammenbau")
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = h.lies_json(os.path.join(p, "timeline.json"))
        self.assertIs(tl["stumm"], True)
        self.assertEqual(tl["total"], 5.5)
        self.assertEqual(tl["marken"], {"start": 2.0})
        self.assertFalse(os.path.exists(os.path.join(bau, "ton.wav")))
        self.assertEqual(h.lies_bytes(os.path.join(bau, "_alt", "ton.wav")), b"ALTE TONSPUR")
        self.assertIs(h.lies_json(os.path.join(bau, "ton.json"))["stumm"], True)
        r = h.ton_cli(p, "zusammenbau")                          # zweiter Lauf: nichts mehr zu verschieben
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.listdir(os.path.join(bau, "_alt")), ["ton.wav"])

    def test_film_mit_ton_ohne_ton_wav_bricht_ab(self):
        p = h.temp_projekt("ohnewav")
        h.synth_musik(os.path.join(p, "assets", "musik", "bett.wav"), 8.0)
        h.schreibe_drehbuch(p, stummes_drehbuch(musik={"datei": "assets/musik/bett.wav", "ausblende": 1.0}))
        attrappe = {"vorbegrenzer": False, "normalization_type": "linear", "eingang_I": -20.0, "eingang_TP": -6.0}
        with mock.patch.object(ton, "normalisiere", return_value=attrappe):   # schreibt keine ton.wav
            with self.assertRaises(SystemExit) as e:
                ton.zusammenbau(p)
        self.assertIn("ton.wav wurde nicht geschrieben", str(e.exception))
        self.assertFalse(os.path.exists(os.path.join(p, "timeline.json")))


class TestFps(unittest.TestCase):
    def test_fps_muss_ganze_zahl_sein(self):
        for fps in (29.97, "30", 0, True):
            p = h.temp_projekt("fps")
            h.schreibe_drehbuch(p, stummes_drehbuch(fps=fps))
            for befehl in ("vorschau", "zusammenbau", "stand"):
                with self.subTest(fps=fps, befehl=befehl):
                    r = h.ton_cli(p, befehl)
                    self.assertEqual(r.returncode, 1)
                    self.assertIn("fps muss eine ganze Zahl > 0 sein", r.stderr)
            self.assertFalse(os.path.exists(os.path.join(p, "timeline.json")))
        p = h.temp_projekt("fps")
        h.schreibe_drehbuch(p, stummes_drehbuch(fps=25))
        self.assertEqual(h.ton_cli(p, "zusammenbau").returncode, 0)
        self.assertEqual(h.lies_json(os.path.join(p, "timeline.json"))["fps"], 25)


def lesetext_drehbuch(**kopf):
    d = {"titel": "Lesetext", "ohne_stimme": True, "vorlauf": 0.5, "pause": 0.5, "nachlauf": 0.5, "budget_usd": 1.0,
         "segmente": [{"id": "a", "text": "{start}Nur fünf Wörter hier drin."},
                      {"id": "b", "text": "Dann ein zweiter {pointe}Satz zum Lesen.", "pause_davor": 1.0},
                      {"id": "ende", "text": "", "dauer": 2.0}]}
    d.update(kopf)
    return d


class TestOhneStimme(unittest.TestCase):
    """Korrekturrunde 1, Punkt 11: text ist Lesetext, nichts wird gesprochen."""

    def projekt(self, d):
        p = h.temp_projekt("lesetext")
        h.schreibe_drehbuch(p, d)
        return p

    def test_vorschau_ohne_sprechwarnungen(self):
        p = self.projekt(lesetext_drehbuch())
        r = h.ton_cli(p, "vorschau")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("WARNUNG", r.stderr)                    # 5 Wörter < 12 wäre sonst eine Warnung
        tl = h.lies_json(os.path.join(p, "out", "_bau", "timeline_vorschau.json"))
        self.assertEqual([s["stumm"] for s in tl["segmente"]], [True, True, True])
        self.assertEqual(sorted(tl["marken"]), ["pointe", "start"])
        self.assertIs(tl["stumm"], True)
        self.assertIn("WARNUNG: Segment a hat 5 Wörter", h.ton_cli(self.projekt(lesetext_drehbuch(ohne_stimme=False)),
                                                                   "vorschau").stderr)   # Gegenprobe mit Stimme

    def test_takes_verweigert_ohne_netzaufruf(self):
        att = h.Attrappe()
        try:
            p = self.projekt(lesetext_drehbuch())
            r = h.ton_cli(p, "takes", env=att.env())
            self.assertEqual(r.returncode, 1)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)
            self.assertIn("ohne_stimme", r.stderr)
            self.assertEqual(att.anfragen, [])
            self.assertEqual(sorted(os.listdir(p)), ["drehbuch.json"])
        finally:
            att.schliessen()

    def test_zusammenbau_ohne_takes_und_ohne_musik(self):
        p = self.projekt(lesetext_drehbuch())
        os.makedirs(os.path.join(p, "out"))
        h.schreib_bytes(os.path.join(p, "out", "film.vtt"), b"WEBVTT\n\nALT")
        self.assertEqual(h.ton_cli(p, "vorschau").returncode, 0)
        r = h.ton_cli(p, "zusammenbau")
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = h.lies_json(os.path.join(p, "timeline.json"))
        vs = h.lies_json(os.path.join(p, "out", "_bau", "timeline_vorschau.json"))
        self.assertEqual((tl["quelle"], tl["stumm"]), ("lesetext", True))
        self.assertEqual((tl["segmente"], tl["marken"], tl["total"], tl["drehbuch_hash"]),
                         (vs["segmente"], vs["marken"], vs["total"], vs["drehbuch_hash"]))
        self.assertFalse(os.path.exists(os.path.join(p, "out", "_bau", "ton.wav")))
        self.assertFalse(os.path.exists(os.path.join(p, "out", "film.vtt")))
        self.assertEqual(h.lies_bytes(os.path.join(p, "out", "_alt", "film.vtt")), b"WEBVTT\n\nALT")
        self.assertEqual(h.ton_cli(p, "stand").stdout.strip(), "aktuell")
        h.schreibe_drehbuch(p, lesetext_drehbuch(ohne_stimme=False))   # ohne_stimme gehört in den Fingerabdruck
        self.assertEqual(h.ton_cli(p, "stand").returncode, 1)

    def test_zusammenbau_ohne_takes_mit_musik(self):
        p = self.projekt(lesetext_drehbuch(musik={"datei": "assets/musik/bett.wav", "ausblende": 1.0}))
        h.synth_musik(os.path.join(p, "assets", "musik", "bett.wav"), 12.0)
        r = h.ton_cli(p, "zusammenbau")
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = h.lies_json(os.path.join(p, "timeline.json"))
        self.assertEqual((tl["quelle"], tl["stumm"]), ("lesetext", False))
        I, TP = h.ebur128(os.path.join(p, "out", "_bau", "ton.wav"))
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        mix = h.lies_json(os.path.join(p, "out", "_bau", "ton.json"))["mischung"]
        self.assertEqual({b["verstaerkung_db"] for b in mix["musik"]["bereiche"]}, {0.0})   # nichts wird abgesenkt
        self.assertFalse(os.path.exists(os.path.join(p, "out", "film.vtt")))

    def test_ohne_stimme_muss_wahrheitswert_sein(self):
        r = h.ton_cli(self.projekt(lesetext_drehbuch(ohne_stimme="ja")), "vorschau")
        self.assertEqual(r.returncode, 1)
        self.assertIn("ohne_stimme muss true oder false sein", r.stderr)


class TestDauerAmTextsegment(unittest.TestCase):
    """Korrekturrunde 1, Punkt 12: 'dauer' an einem Segment mit Text wirkt nicht und wird gemeldet."""

    def test_warnung_in_vorschau_und_zusammenbau(self):
        d = lesetext_drehbuch()
        d["segmente"][1]["dauer"] = 6.0
        for befehl in ("vorschau", "zusammenbau"):
            with self.subTest(befehl=befehl):
                p = h.temp_projekt("dauer")
                h.schreibe_drehbuch(p, d)
                r = h.ton_cli(p, befehl)
                self.assertEqual(r.returncode, 0, r.stderr)
                zeilen = [z for z in r.stderr.splitlines() if "'dauer'" in z]
                self.assertEqual(len(zeilen), 1, r.stderr)
                self.assertIn("Segment b: 'dauer' wirkt nur bei leerem Text", zeilen[0])
                self.assertIn("pause_davor", zeilen[0])
        p = h.temp_projekt("dauer")
        h.schreibe_drehbuch(p, lesetext_drehbuch())               # dauer nur am leeren Segment: keine Warnung
        self.assertNotIn("'dauer'", h.ton_cli(p, "vorschau").stderr)


class TestLuecken(unittest.TestCase):
    def test_zusammenhaengende_luecke_nach_zeichenzahl(self):
        seg = {"text": "Start {m1}vier {m2}fünfzehn Ende"}
        w, _ = ton.wortzeiten(seg, [("start", 0.0, 0.2), ("ende", 1.4, 1.7)], 10.0, "de")
        self.assertEqual([(x["w"], x["s"], x["e"]) for x in w],
                         [("Start", 10.0, 10.2), ("vier", 10.2, 10.6), ("fünfzehn", 10.6, 11.4), ("Ende", 11.4, 11.7)])
        self.assertEqual([x.get("interpoliert", False) for x in w], [False, True, True, False])
        self.assertNotIn("interpoliert", w[0])                   # nur interpolierte Wörter tragen das Feld
        self.assertTrue(all(x["e"] > x["s"] for x in w))         # kein Wort mit Dauer 0, keine Marke rutscht weiter

    def test_luecke_am_ende_bis_zur_take_dauer(self):
        w, _ = ton.wortzeiten({"text": "Eins zwei drei"}, [("eins", 0.0, 0.3)], 0.0, "de", dauer=1.5)
        self.assertEqual([(x["s"], x["e"]) for x in w], [(0.0, 0.3), (0.3, 0.9), (0.9, 1.5)])


class TestAusrichtungsCache(unittest.TestCase):
    def test_schreibweise_im_schluessel(self):
        p = h.temp_projekt("alcache")
        d = {"titel": "A", "segmente": [{"id": "s1", "text": "Kvasir hilft"}], "ton": {"ausrichtung_schreibweise": {}}}
        h.schreibe_drehbuch(p, d)
        os.makedirs(os.path.join(p, "takes")); os.makedirs(os.path.join(p, "out", "_bau"))
        fl = os.path.join(p, "takes", "s1.flac")
        h.schreib_bytes(fl, h.wav_bytes(0.5))
        ton.schreibe_json(os.path.join(p, "takes", "s1.json"), {"hash": "abc", "ok": True})
        aufrufe = []
        attrappe = types.SimpleNamespace(
            modell_fuer=lambda spr, m: "attrappe/modell",
            align_words=lambda wav, woerter, modell, spell=None: aufrufe.append(spell) or [(w, 0.0, 0.1) for w in woerter])
        with mock.patch.dict(sys.modules, {"align": attrappe}):
            ton.ausrichten(p, d, d["segmente"][0], fl)
            ton.ausrichten(p, d, d["segmente"][0], fl)           # gleicher Schlüssel: aus dem Cache
            self.assertEqual(aufrufe, [None])
            d["ton"]["ausrichtung_schreibweise"] = {"kvasir": "kwasir"}
            ton.ausrichten(p, d, d["segmente"][0], fl)           # Schreibweise geändert: neu ausrichten
        self.assertEqual(aufrufe, [None, {"kvasir": "kwasir"}])


if __name__ == "__main__":
    unittest.main()
