"""Asset-Werkzeuge des Einzelstücks (musik.py, bilder.py, stimmproben.py) gegen die HTTP-Attrappe: Anfrageform,
Budgetschranke, Protokoll; dazu die lokalen Teile (Musikschnitt, Freistellen). Kein Live-Aufruf."""
import io, json, os, subprocess, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ton_hilfe as h

try:
    import numpy  # noqa: F401
    import musik, bilder, stimmproben
    GRUND = None
except (ImportError, SystemExit) as e:
    GRUND = f"numpy/Kit-Module nicht ladbar: {e}"


def ledger(p):
    pf = os.path.join(p, "kosten.jsonl")
    if not os.path.exists(pf):
        return []
    with open(pf, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


@unittest.skipIf(GRUND, GRUND)
class TestWerkzeuge(unittest.TestCase):
    def setUp(self):
        self.att = h.Attrappe()
        self.p = h.temp_projekt("werkzeug")
        h.schreibe_drehbuch(self.p, {"titel": "W", "budget_usd": 1.0, "segmente": [{"id": "a", "text": "x"}]})
        self.alt = {k: os.environ.get(k) for k in ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "ORC_PAUSE_S")}
        os.environ.update(self.att.env())

    def tearDown(self):
        self.att.schliessen()
        for k, v in self.alt.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def budget(self, wert):
        d = h.lies_json(os.path.join(self.p, "drehbuch.json"))
        d["budget_usd"] = wert
        h.schreibe_drehbuch(self.p, d)

    # ---------------------------------------------------------------- musik.py
    def prompt(self, text):
        p = os.path.join(self.p, "bett.txt")
        h.schreib_bytes(p, text.encode("utf-8"))
        return p

    def test_musik_erzeuge_anfrage_und_protokoll(self):
        dateien = musik.erzeuge(self.p, self.prompt("Instrumental only.\n[0:00–0:04] soft pad fades in\n[0:04–0:30] calm"), 2)
        self.assertEqual([os.path.basename(x) for x in dateien], ["bett_v1.wav", "bett_v2.wav"])
        self.assertEqual(h.lies_bytes(dateien[0]), h.wav_bytes())
        a = self.att.bezahlte()
        self.assertEqual([x["body"]["seed"] for x in a], [1, 2])
        self.assertEqual((a[0]["body"]["model"], a[0]["body"]["modalities"], a[0]["body"]["stream"], a[0]["body"]["audio"]),
                         ("google/lyria-3-pro-preview", ["text", "audio"], True, {"format": "wav"}))
        self.assertIn("[0:00–0:04]", a[0]["body"]["messages"][0]["content"])
        self.assertEqual([(r["kind"], r["cost_usd"]) for r in ledger(self.p)], [("music", 0.08), ("music", 0.08)])
        musik.erzeuge(self.p, self.prompt("Instrumental only.\n[0:00–0:04] soft pad fades in\n[0:04–0:30] calm"), 2)
        self.assertEqual(len(self.att.bezahlte()), 2)        # vorhandene Varianten kosten nichts

    def test_musik_ohne_zeitstruktur_oder_budget_kein_aufruf(self):
        with self.assertRaises(SystemExit) as e:
            musik.erzeuge(self.p, self.prompt("Calm instrumental music, 30 seconds."), 1)
        self.assertIn("Zeitstruktur", str(e.exception))
        self.budget(0.1)                                     # erwartet 0,15 > 0,10
        with self.assertRaises(SystemExit) as e:
            musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("STOPPGRENZE", str(e.exception))
        self.assertEqual(self.att.anfragen, [])

    def test_musik_pruefe_zwei_modelle_und_verdacht(self):
        f = os.path.join(self.p, "v1.wav")
        h.schreib_bytes(f, h.wav_bytes(1.0))
        self.att.stt_texte = ["", "", "", "Thank you."]
        erg = musik.pruefe(self.p, [f])
        a = self.att.bezahlte()
        self.assertEqual([(x["body"]["model"], x["body"]["language"]) for x in a],
                         [("openai/whisper-large-v3", "en"), ("openai/whisper-large-v3", "de"),
                          ("deepgram/nova-3", "en"), ("deepgram/nova-3", "de")])
        self.assertTrue(erg["v1.wav"]["verdacht_stimme"])
        self.att.stt_texte = [""]
        self.assertFalse(musik.pruefe(self.p, [f])["v1.wav"]["verdacht_stimme"])
        self.assertEqual(len(ledger(self.p)), 8)

    def test_musik_schnitt_laenge(self):
        src, ziel = os.path.join(self.p, "m.wav"), os.path.join(self.p, "m_kurz.wav")
        h.synth_musik(src, 10.0)
        self.assertAlmostEqual(musik.schnitt(src, 2.0, 5.0, ziel), 7.0, delta=0.01)
        self.assertAlmostEqual(len(h.lade_audio(ziel, 2)) / h.SR, 7.0, delta=0.01)

    # ---------------------------------------------------------------- bilder.py
    def prompts(self, **extra):
        p = os.path.join(self.p, "prompts.json")
        d = dict({"stil": "STIL: flat two-colour print.", "bilder": {"haus": "A small house."}}, **extra)
        h.schreib_bytes(p, json.dumps(d).encode("utf-8"))
        return p

    def test_bilder_erzeuge_stilblock_und_protokoll(self):
        out1 = bilder.erzeuge(self.p, self.prompts(), "haus")
        out2 = bilder.erzeuge(self.p, self.prompts(), "haus")
        self.assertEqual([os.path.basename(out1), os.path.basename(out2)], ["haus_0.png", "haus_1.png"])
        self.assertEqual(h.lies_bytes(out1), h.PNG_1x1)
        b = self.att.bezahlte()[0]["body"]
        inhalt = b["messages"][0]["content"]
        self.assertTrue(inhalt.startswith("A small house.\n\nSTIL: flat two-colour print."))
        self.assertIn("Absolutely no text", inhalt)
        self.assertEqual((b["modalities"], b["image_config"]), (["image", "text"], {"aspect_ratio": "16:9", "image_size": "2K"}))
        self.assertEqual([(r["kind"], r["cost_usd"]) for r in ledger(self.p)], [("image", 0.14), ("image", 0.14)])

    def test_bilder_ohne_stil_oder_mit_leerem_budget_kein_aufruf(self):
        p = self.prompts(); d = h.lies_json(p); d.pop("stil"); h.schreib_bytes(p, json.dumps(d).encode())
        with self.assertRaises(SystemExit):
            bilder.erzeuge(self.p, p, "haus")
        with open(os.path.join(self.p, "kosten.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"model": "x", "kind": "image", "cost_usd": 0.8}) + "\n")
        with self.assertRaises(SystemExit) as e:
            bilder.erzeuge(self.p, self.prompts(), "haus")   # 0,8 + 0,30 > 1,0
        self.assertIn("STOPPGRENZE", str(e.exception))
        self.assertEqual(self.att.anfragen, [])

    def test_freistellen(self):
        try:
            import scipy  # noqa: F401
            from PIL import Image
        except ImportError:
            self.skipTest("freistellen braucht scipy und Pillow (Python 3.14)")
        src = os.path.join(self.p, "motiv.png")
        im = Image.new("RGB", (200, 160), (250, 250, 248))
        for x in range(60, 140):
            for y in range(40, 120):
                im.putpixel((x, y), (20, 20, 20) if not (90 <= x < 110 and 70 <= y < 90) else (250, 250, 248))
        im.save(src)
        out = bilder.freistellen(src, os.path.join(self.p, "frei.png"), rand=10)
        with Image.open(out) as r:
            r.load()
        self.assertEqual(r.size, (106, 106))                 # Motiv 80x80 + 2 x 3 px weiche Kante + 2 x 10 px Rand
        self.assertEqual(r.getpixel((0, 0))[3], 0)           # Hintergrund transparent
        self.assertEqual(r.getpixel((25, 25))[3], 255)       # Motiv deckend (abseits der weichen Kante)
        self.assertEqual(r.getpixel((50, 50))[3], 255)       # Loch innen bleibt (nicht vom Rand erreichbar)

    # ---------------------------------------------------------------- stimmproben.py
    def test_stimmproben_tempo_und_cache(self):
        self.att.stt_texte = [stimmproben.TEXT["de"]]
        self.att.tts_dauer = [10.0, 8.0]
        mess = stimmproben.proben(self.p, ["Alpha", "Beta"])
        a = self.att.bezahlte()
        self.assertEqual([x["pfad"] for x in a], ["/audio/speech", "/audio/transcriptions"] * 2)
        self.assertEqual([x["body"]["voice"] for x in a if x["pfad"] == "/audio/speech"], ["Alpha", "Beta"])
        n = mess["stimmen"]["Alpha"]["woerter"]
        self.assertEqual(n, 31)
        self.assertAlmostEqual(mess["stimmen"]["Alpha"]["wpm"], n / 10.09 * 60, delta=1.5)
        self.assertGreater(mess["stimmen"]["Beta"]["wpm"], mess["stimmen"]["Alpha"]["wpm"])
        self.assertEqual(mess["stimmen"]["Alpha"]["vergleich"], "gleich")
        stimmproben.proben(self.p, ["Alpha", "Beta"])
        self.assertEqual(len(self.att.bezahlte()), 4)

    # ---------------------------------------------------------------- Korrekturrunde 1, Punkt 6 und 7
    def test_musik_pruefe_bestaetigt_nur_bei_zwei_modellen(self):
        f = os.path.join(self.p, "v1.wav")
        h.schreib_bytes(f, h.wav_bytes(1.0))
        self.att.stt_texte = ["", "", "", "Thank you."]          # nur ein Modell hört Wörter
        erg = musik.pruefe(self.p, [f])["v1.wav"]
        self.assertEqual((erg["verdacht_stimme"], erg["bestaetigt_stimme"]), (True, False))
        self.att.stt_texte = ["Hello there.", "", "", "Hallo da."]   # zwei verschiedene Modelle
        erg = musik.pruefe(self.p, [f])["v1.wav"]
        self.assertEqual((erg["verdacht_stimme"], erg["bestaetigt_stimme"]), (True, True))
        datei = h.lies_json(os.path.join(self.p, "assets", "musik", "pruefung.json"))["v1.wav"]
        self.assertTrue(datei["bestaetigt_stimme"])

    def test_musik_cache_nur_bei_gleichem_prompt_alte_datei_bleibt(self):
        ziel = os.path.join(self.p, "assets", "musik")
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        h1 = h.lies_json(os.path.join(ziel, "bett_v1.json"))["hash"]
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertEqual(len(self.att.bezahlte()), 1)            # gleicher Prompt: wiederverwendet
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] bright"), 1)
        self.assertEqual(len(self.att.bezahlte()), 2)            # anderer Prompt: neu erzeugt
        self.assertTrue(os.path.exists(os.path.join(ziel, f"bett_v1.{h1[:8]}.wav")))
        self.assertTrue(os.path.exists(os.path.join(ziel, f"bett_v1.{h1[:8]}.json")))
        self.assertNotEqual(h.lies_json(os.path.join(ziel, "bett_v1.json"))["hash"], h1)
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] bright"), 1, modell="anderes/modell")
        self.assertEqual(len(self.att.bezahlte()), 3)            # anderes Modell: neu erzeugt

    def test_musik_alte_datei_ohne_begleitdatei_wird_nicht_ueberschrieben(self):
        ziel = os.path.join(self.p, "assets", "musik")
        os.makedirs(ziel)
        h.schreib_bytes(os.path.join(ziel, "bett_v1.wav"), b"ALT")
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertEqual(len(self.att.bezahlte()), 1)
        self.assertEqual(h.lies_bytes(os.path.join(ziel, "bett_v1.alt.wav")), b"ALT")

    def test_stimmproben_cache_nur_bei_gleichem_text_alte_probe_bleibt(self):
        self.att.stt_texte = [stimmproben.TEXT["de"]]
        mess = stimmproben.proben(self.p, ["Alpha"])
        h1 = mess["stimmen"]["Alpha"]["hash"]
        stimmproben.proben(self.p, ["Alpha"])
        self.assertEqual(len(self.att.bezahlte()), 2)            # gleich: wiederverwendet
        mess = stimmproben.proben(self.p, ["Alpha"], text="Ein ganz anderer Satz für die Probe dieser Stimme heute.")
        self.assertEqual(len(self.att.bezahlte()), 4)            # anderer Text: neu erzeugt
        self.assertTrue(os.path.exists(os.path.join(self.p, "stimmproben", f"Alpha.{h1[:8]}.wav")))
        self.assertEqual(mess["alt"][0]["datei"], f"Alpha.{h1[:8]}.wav")
        self.assertNotEqual(mess["stimmen"]["Alpha"]["hash"], h1)
        d = h.lies_json(os.path.join(self.p, "drehbuch.json"))
        d["ton"] = {"tts_modell": "anderes/tts"}
        h.schreibe_drehbuch(self.p, d)
        stimmproben.proben(self.p, ["Alpha"], text="Ein ganz anderer Satz für die Probe dieser Stimme heute.")
        self.assertEqual(len(self.att.bezahlte()), 6)            # anderes Modell: neu erzeugt

    # ---------------------------------------------------------------- Korrekturrunde 2, T3 und T6
    def test_musik_stream_ohne_endsignal_wird_nicht_gecacht(self):
        ziel = os.path.join(self.p, "assets", "musik")
        self.att.stream_ohne_ende = True
        with self.assertRaises(RuntimeError) as e:
            musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("ohne Endsignal", str(e.exception))
        self.assertEqual([r["status"] for r in ledger(self.p)], ["unklar"] * 3)
        self.assertEqual(os.listdir(ziel), [])                    # weder WAV noch Begleitdatei
        self.att.stream_ohne_ende = False
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)   # zweiter Lauf erzeugt wirklich
        self.assertEqual(len(self.att.bezahlte()), 4)
        self.assertEqual(sorted(os.listdir(ziel)), ["bett_v1.json", "bett_v1.wav"])

    def test_musik_undekodierbares_audio_wird_nicht_gecacht(self):
        ziel = os.path.join(self.p, "assets", "musik")
        self.att.musik_daten = b"RIFF"                           # 4 Byte wie in der Gegenprobe, Stream regulär beendet
        with self.assertRaises(SystemExit) as e:
            musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("nicht dekodierbar", str(e.exception))
        self.assertEqual(os.listdir(ziel), ["bett_v1.neu.defekt.wav"])
        self.att.musik_daten = None
        musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertEqual(len(self.att.bezahlte()), 2)            # kein Cachetreffer auf die defekte Datei
        self.assertTrue(os.path.exists(os.path.join(ziel, "bett_v1.wav")))

    def test_bild_unlesbar_wird_nicht_uebernommen(self):
        self.att.bild_daten = b"\x89PNG kaputt"
        with self.assertRaises(SystemExit) as e:
            bilder.erzeuge(self.p, self.prompts(), "haus")
        self.assertIn("nicht lesbar", str(e.exception))
        self.assertEqual(os.listdir(os.path.join(self.p, "assets", "bilder", "gen")), ["haus_0.defekt.png"])

    def test_stimmprobe_zu_kurz_wird_nicht_uebernommen(self):
        self.att.tts_dauer = [0.3]
        with self.assertRaises(SystemExit) as e:
            stimmproben.proben(self.p, ["Alpha"])
        self.assertIn("zu kurz", str(e.exception))
        self.assertEqual([x["pfad"] for x in self.att.bezahlte()], ["/audio/speech"])   # keine Transkription bezahlt
        dateien = os.listdir(os.path.join(self.p, "stimmproben"))
        self.assertNotIn("Alpha.wav", dateien)
        self.assertNotIn("messung.json", dateien)

    def test_messung_kopf_nur_bei_gleichem_text(self):
        self.att.stt_texte = [stimmproben.TEXT["de"]]
        anders = "Ein ganz anderer Satz für die Probe dieser Stimme heute."
        mess = stimmproben.proben(self.p, ["Alpha"])
        self.assertEqual(mess["text"], stimmproben.TEXT["de"])
        mess = stimmproben.proben(self.p, ["Beta"], text=anders)
        self.assertNotIn("text", mess)                            # zwei Texte: kein gemeinsamer Kopf
        self.assertEqual((mess["stimmen"]["Alpha"]["text"], mess["stimmen"]["Beta"]["text"]), (stimmproben.TEXT["de"], anders))
        mess = stimmproben.proben(self.p, ["Alpha"], text=anders)
        self.assertEqual(h.lies_json(os.path.join(self.p, "stimmproben", "messung.json"))["text"], anders)

    # ---------------------------------------------------------------- Korrekturrunde 3, T2 bis T4
    def test_musik_ohne_audiospur_wird_nicht_gecacht(self):
        ziel = os.path.join(self.p, "assets", "musik")
        video = os.path.join(self.p, "stumm.mp4")                 # 2 s Container, keine Audiospur
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=32x32:d=2", "-an", "-c:v", "mpeg4",
                        video], check=True)
        self.att.musik_daten = h.lies_bytes(video)
        with self.assertRaises(SystemExit) as e:
            musik.erzeuge(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("nicht dekodierbar", str(e.exception))
        self.assertEqual(os.listdir(ziel), ["bett_v1.neu.defekt.wav"])

    def test_musik_alter_defekter_cacheeintrag_wird_neu_erzeugt(self):
        ziel = os.path.join(self.p, "assets", "musik")
        os.makedirs(ziel)
        p = self.prompt("[0:00–0:30] calm")
        hs = musik.erzeugungs_hash("[0:00–0:30] calm", musik.MUSIK_MODELL, 1)
        h.schreib_bytes(os.path.join(ziel, "bett_v1.wav"), b"RIFF")   # Eintrag eines früheren Stands, Hash passt
        h.schreib_bytes(os.path.join(ziel, "bett_v1.json"), json.dumps({"hash": hs}).encode())
        musik.erzeuge(self.p, p, 1)
        self.assertEqual(len(self.att.bezahlte()), 1)            # kein Cachetreffer auf die defekte Datei
        self.assertEqual(h.lies_bytes(os.path.join(ziel, "bett_v1.wav")), h.wav_bytes())
        self.assertEqual(h.lies_bytes(os.path.join(ziel, "bett_v1.defekt.wav")), b"RIFF")   # liegt daneben
        self.assertTrue(os.path.exists(os.path.join(ziel, "bett_v1.defekt.json")))

    def test_bild_gif_unter_png_namen_wird_nicht_uebernommen(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (3, 3), "red").save(buf, "GIF")
        self.att.bild_daten = buf.getvalue()                      # Antwort sagt image/png, Inhalt ist GIF
        with self.assertRaises(SystemExit) as e:
            bilder.erzeuge(self.p, self.prompts(), "haus")
        self.assertIn("nicht lesbar", str(e.exception))
        self.assertEqual(os.listdir(os.path.join(self.p, "assets", "bilder", "gen")), ["haus_0.defekt.png"])

    def test_bild_ohne_pillow_abbruch_vor_dem_aufruf(self):
        with mock.patch.dict(sys.modules, {"PIL": None}):
            with self.assertRaises(SystemExit) as e:
                bilder.erzeuge(self.p, self.prompts(), "haus")
        self.assertIn("pip install pillow", str(e.exception))
        self.assertEqual(self.att.anfragen, [])                   # nichts bezahlt
        self.assertFalse(os.path.exists(os.path.join(self.p, "assets", "bilder")))

    def test_stimmprobe_nach_kuerzen_zu_kurz_wird_nicht_uebernommen(self):
        self.att.tts_dauer = [2.0]
        self.att.stt_texte = ["Eins zwei."]                       # überzähliges Wort: Kürzen auf 0,42 s
        self.att.stt_woerter = [{"word": "Eins", "start": 0.05, "end": 0.3}, {"word": "zwei", "start": 0.5, "end": 0.8}]
        with self.assertRaises(SystemExit) as e:
            stimmproben.proben(self.p, ["Alpha"], text="Eins.")
        self.assertIn("zu kurz", str(e.exception))
        dateien = os.listdir(os.path.join(self.p, "stimmproben"))
        self.assertNotIn("Alpha.wav", dateien)
        self.assertNotIn("messung.json", dateien)


if __name__ == "__main__":
    unittest.main()
