"""ton.py zusammenbau mit echten Sprach-Takes und echter lokaler Ausrichtung (Python 3.14 mit torch/transformers).
Die Takes werden zur Laufzeit aus dem Kurs-Demo kopiert; fehlt der Quellordner, überspringt sich der Test.
Geprüft wird mit eigener Messung (ffmpeg ebur128, RMS aus den Stems), nicht mit den Zahlen aus ton.json."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ton_hilfe as h

GRUND = None
if not os.path.isdir(os.path.join(h.QUELLE_TAKES, "takes")):
    GRUND = f"Quellordner der echten Takes fehlt: {h.QUELLE_TAKES} (TON_TEST_TAKES setzen)"
elif not os.path.isfile(h.PY314):
    GRUND = f"Python 3.14 mit torch/transformers fehlt: {h.PY314} (TON_TEST_PY314 setzen)"


def demo(**musik):
    d = h.demo_drehbuch()
    d["segmente"][2]["pause_davor"] = 2.5               # eine messbare Pause zwischen s2 und s3
    if musik:
        d["musik"] = dict({"datei": "assets/musik/bett.wav", "einsatz": 0.0, "ausblende": 3.5}, **musik)
        d["sfx"] = [{"datei": "assets/sfx/ton.wav", "marke": "r1b", "pegel_db": -12}]
    return d


def band_db(x, f0, breite=25):
    import numpy as np
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / h.SR)
    return float(20 * np.log10(X[(f > f0 - breite) & (f < f0 + breite)].max() + 1e-12))


@unittest.skipIf(GRUND, GRUND)
class TestZusammenbau(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = h.temp_projekt("zusammenbau")
        h.richte_demo_ein(cls.p, demo())
        cls.r1 = h.ton_cli(cls.p, "zusammenbau", python=h.PY314)
        cls.tl1 = h.lies_json(os.path.join(cls.p, "timeline.json")) if cls.r1.returncode == 0 else None
        bau = os.path.join(cls.p, "out", "_bau")
        cls.mess1 = h.ebur128(os.path.join(bau, "ton.wav")) if cls.r1.returncode == 0 else None
        cls.json1 = h.lies_json(os.path.join(bau, "ton.json")) if cls.r1.returncode == 0 else None
        cls.format1 = h.ffprobe_stream(os.path.join(bau, "ton.wav")) if cls.r1.returncode == 0 else None
        # zweiter Lauf im selben Projekt mit Musikbett und Geräusch (Ausrichtung kommt aus dem Take-Cache)
        h.synth_musik(os.path.join(cls.p, "assets", "musik", "bett.wav"))
        h.synth_sfx(os.path.join(cls.p, "assets", "sfx", "ton.wav"))
        h.schreibe_drehbuch(cls.p, demo(abstand_db=12))
        cls.r2 = h.ton_cli(cls.p, "zusammenbau", python=h.PY314)
        cls.tl2 = h.lies_json(os.path.join(cls.p, "timeline.json")) if cls.r2.returncode == 0 else None
        cls.mess2 = h.ebur128(os.path.join(bau, "ton.wav")) if cls.r2.returncode == 0 else None
        cls.abst2 = cls.abstaende() if cls.r2.returncode == 0 else None

    @classmethod
    def abstaende(cls):
        """Stimme minus Bett in dB: während Sprache (gesprochene Segmente) und in der Pause s2 -> s3."""
        import numpy as np
        bau = os.path.join(cls.p, "out", "_bau")
        v = h.lade_audio(os.path.join(bau, "stimme.wav"), 1)[:, 0]
        b = h.lade_audio(os.path.join(bau, "bett.wav"), 2)
        tl = h.lies_json(os.path.join(cls.p, "timeline.json"))
        m = np.zeros(len(v), bool)
        for s in tl["segmente"]:
            if not s["stumm"]:
                m[int(s["start"] * h.SR):int(s["end"] * h.SR)] = True
        s2, s3 = tl["segmente"][1], tl["segmente"][2]
        p0, p1 = int((s2["end"] + 1.0) * h.SR), int((s3["start"] - 0.35) * h.SR)   # nach Halten+Erholen, vor dem Vorlauf
        V = h.rms_db(v[m])
        return {"sprache": V - h.rms_db(b[m]), "pause": V - h.rms_db(b[p0:p1]), "pause_s": (p1 - p0) / h.SR, "bett": b, "v": v}

    # ---------------------------------------------------------------- nur Stimme
    def test_1_laeuft(self):
        self.assertEqual(self.r1.returncode, 0, self.r1.stderr)
        self.assertEqual(self.r2.returncode, 0, self.r2.stderr)

    def test_zeitleiste_im_vertragsformat(self):
        tl = self.tl1
        self.assertEqual(set(tl), {"quelle", "drehbuch_hash", "stumm", "total", "fps", "segmente", "marken"})
        self.assertIs(tl["stumm"], False)
        self.assertEqual((tl["quelle"], tl["fps"]), ("ton", 30))
        self.assertEqual([s["id"] for s in tl["segmente"]], ["s1", "s2", "s3", "s4", "abspann"])
        for s in tl["segmente"]:
            self.assertEqual(set(s), {"id", "start", "end", "stumm", "woerter"})
            for w in s["woerter"]:
                self.assertLessEqual(set(w), {"w", "s", "e", "marken", "interpoliert"})
                self.assertTrue({"w", "s", "e", "marken"} <= set(w))
                self.assertTrue(s["start"] <= w["s"] <= w["e"] <= s["end"] + 0.05, (s["id"], w))
        self.assertEqual(list(tl["marken"]), ["l1", "r1", "r1b", "m1", "m2", "m3", "f1", "f2"])
        self.assertAlmostEqual(tl["total"], tl["segmente"][-1]["end"] + 0.8, places=3)

    def test_marken_auf_dem_wortbeginn(self):
        tl = self.tl1
        traeger = {m: w for s in tl["segmente"] for w in s["woerter"] for m in w["marken"]}
        for m, t in tl["marken"].items():
            self.assertEqual(t, traeger[m]["s"], m)
        self.assertEqual(traeger["r1b"]["w"], "Backstube.")
        self.assertEqual(traeger["f2"]["w"], "Nutzen,")
        zeiten = list(tl["marken"].values())
        self.assertEqual(zeiten, sorted(zeiten))
        # unabhängig vom Ausrichter: l1 sitzt auf dem ersten Wort von s2; davor Stille, danach Stimme
        v = h.lade_audio(os.path.join(self.p, "out", "_bau", "stimme.wav"), 1)[:, 0]
        t = tl["marken"]["l1"]
        vor = h.rms_db(v[int((t - 0.20) * h.SR):int((t - 0.04) * h.SR)])
        nach = h.rms_db(v[int(t * h.SR):int((t + 0.16) * h.SR)])
        self.assertGreater(nach - vor, 15, (vor, nach))

    def test_lautheit_und_format(self):
        I, TP = self.mess1
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        self.assertEqual(self.format1, (48000, 2))

    def test_ton_json_und_vtt(self):
        j = self.json1
        self.assertIn("nicht gehört", j["hinweis"])
        self.assertEqual(sorted(j["tempo_je_take"]), ["s1", "s2", "s3", "s4"])
        self.assertIn("zu schnell", j["tempo_je_take"]["s1"]["warnung"])        # echter Take: 174,9 WpM bei Ziel 145
        self.assertIsNone(j["tempo_je_take"]["s3"]["warnung"])
        self.assertIsNone(j["mischung"])
        n = sum(1 for s in self.tl1["segmente"] for w in s["woerter"] if w.get("interpoliert"))
        self.assertEqual(j["interpolierte_woerter"]["gesamt"], n)
        self.assertIs(j["stumm"], False)
        with open(os.path.join(self.p, "out", "film.vtt"), encoding="utf-8") as f:
            vtt = f.read()
        self.assertTrue(vtt.startswith("WEBVTT"))
        self.assertIn("Das ist eine Demo des Video-Baukastens.", vtt)

    # ---------------------------------------------------------------- mit Musikbett und Geräusch
    def test_mit_musik_lautheit(self):
        I, TP = self.mess2
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        # Regression 06.12.2026: mit loudnorm-eigenem measured_I landete Stimme + Bett bei -15,7 LUFS
        self.assertLessEqual(abs(I + 16), 0.15, I)

    def test_bett_unter_sprache_um_den_abstand_und_in_pausen_hoeher(self):
        a = self.abst2
        self.assertGreater(a["pause_s"], 0.8)
        self.assertAlmostEqual(a["sprache"], 12.0, delta=1.0)
        self.assertLess(a["pause"], a["sprache"] - 4.0, a)

    def test_geraeusch_liegt_an_der_marke(self):
        b, t = self.abst2["bett"].mean(1), self.tl2["marken"]["r1b"]
        nach = band_db(b[int(t * h.SR):int((t + 0.25) * h.SR)], 880)
        vor = band_db(b[int((t - 0.5) * h.SR):int((t - 0.25) * h.SR)], 880)
        self.assertGreater(nach - vor, 10, (vor, nach))

    def test_zeitleiste_unabhaengig_von_der_musik(self):
        ohne = lambda tl: {k: v for k, v in tl.items() if k != "drehbuch_hash"}   # Musik gehört in den Fingerabdruck
        self.assertEqual(ohne(self.tl1), ohne(self.tl2))
        self.assertNotEqual(self.tl1["drehbuch_hash"], self.tl2["drehbuch_hash"])

    # ---------------------------------------------------------------- eingebaute Schäden
    def test_z_anderer_abstand_wird_gemessen(self):
        h.schreibe_drehbuch(self.p, demo(abstand_db=18))
        r = h.ton_cli(self.p, "zusammenbau", python=h.PY314)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertAlmostEqual(type(self).abstaende()["sprache"], 18.0, delta=1.0)

    def test_z_doppelte_marke_bricht_ab(self):
        d = demo()
        d["segmente"][3]["text"] = d["segmente"][3]["text"].replace("{f2}", "{l1}")
        h.schreibe_drehbuch(self.p, d)
        r = h.ton_cli(self.p, "zusammenbau", python=h.PY314)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Marke {l1} kommt doppelt vor", r.stderr)

    def test_z_veralteter_take_bricht_ab(self):
        d = demo()
        d["segmente"][1]["text"] = d["segmente"][1]["text"].replace("Echtzeit", "Sekunden")
        h.schreibe_drehbuch(self.p, d)
        r = h.ton_cli(self.p, "zusammenbau", python=h.PY314)
        self.assertEqual(r.returncode, 1)
        self.assertIn("veraltet: s2", r.stderr)

    def test_z_fehlende_musikdatei_bricht_ab(self):
        d = demo(abstand_db=12)
        d["musik"]["datei"] = "assets/musik/gibtsnicht.wav"
        h.schreibe_drehbuch(self.p, d)
        r = h.ton_cli(self.p, "zusammenbau", python=h.PY314)
        self.assertEqual(r.returncode, 1)
        self.assertIn("gibtsnicht.wav", r.stderr)


class TestNurMusik(unittest.TestCase):
    """Film ohne Sprache, nur Musikbett (z. B. kurze Animation): keine Absenkung, trotzdem -16 LUFS.
    Regression 06.12.2026: ohne Stimme fehlte der Bezug, das Bett landete bei -60 dB und wurde nicht normalisiert."""

    def test_nur_musik(self):
        p = h.temp_projekt("nurmusik")
        h.synth_musik(os.path.join(p, "assets", "musik", "bett.wav"), 20.0)
        h.schreibe_drehbuch(p, {"titel": "Nur Musik", "vorlauf": 0, "pause": 0, "nachlauf": 0,
                                "musik": {"datei": "assets/musik/bett.wav", "ausblende": 2.0},
                                "segmente": [{"id": "a", "text": "", "dauer": 6.0}, {"id": "b", "text": "", "dauer": 6.0}]})
        r = h.ton_cli(p, "zusammenbau")
        self.assertEqual(r.returncode, 0, r.stderr)
        I, TP = h.ebur128(os.path.join(p, "out", "_bau", "ton.wav"))
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        self.assertIs(h.lies_json(os.path.join(p, "timeline.json"))["stumm"], False)
        mix = h.lies_json(os.path.join(p, "out", "_bau", "ton.json"))["mischung"]
        self.assertEqual({b["verstaerkung_db"] for b in mix["musik"]["bereiche"]}, {0.0})


if __name__ == "__main__":
    unittest.main()
