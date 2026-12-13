"""Die Vorlage in einem frischen Projekt: alle Prüfungen grün, MP4-Eigenschaften, Determinismus, Nähte, Ton-Mux.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import json
import shutil
import subprocess
import unittest

from test_bild_hilfe import BASIS, FILM, KIT, TESTORDNER, basis, meldungen, pruefen, py, schriften, zur_seite


class VorschauFrisch(unittest.TestCase):
    """vorschau allein in einem eigenen frischen Projekt: nichts von 'bild' liegt dort vorher."""

    def test_vorschau_alle_pruefungen_gruen(self):
        basis()
        v = TESTORDNER / "nur vorschau"
        for f in ("out/_bau/pruefung.json", "out/_bau/timeline_vorschau.json", "drehbuch.json", "stil.css", "szenen.js"):
            zur_seite(v / f)
        r = py(KIT / "film.py", "neu", v, "--ueberschreiben", "--ohne-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        vorschau = py(FILM, "--projekt", v, "vorschau")    # Werkzeug des Basisprojekts (dort liegt Playwright)
        self.assertEqual(vorschau.returncode, 0, vorschau.stdout + vorschau.stderr)
        rep = json.loads((v / "out" / "_bau" / "pruefung.json").read_text(encoding="utf-8"))
        self.assertEqual((rep["fehler"], rep["warnungen"]), (0, 0), rep["meldungen"])
        self.assertGreater(rep["proben"], 100)
        self.assertFalse(rep["jedes_bild"])                # vorschau tastet im Raster ab
        namen = sorted(f.name for f in (v / "out" / "pruefung").glob("*.png"))
        self.assertEqual(sum(n.startswith("bogen_") for n in namen), 3, namen)
        self.assertEqual(sum(n.startswith("streifen_wechsel") for n in namen), 2, namen)
        self.assertIn("handy_360px_schluesselbilder.png", namen)
        self.assertFalse((v / "out" / "film.mp4").exists())


class Vorlage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = basis()
        for f in ("bau.json", "film.mp4"):
            zur_seite(p / "out" / f)
        cls.bild = py(FILM, "bild")
        cls.bau = json.loads((p / "out" / "bau.json").read_text(encoding="utf-8")) if (p / "out" / "bau.json").exists() else None

    def test_bild_mp4_eigenschaften(self):
        self.assertEqual(self.bild.returncode, 0, self.bild.stdout + self.bild.stderr)
        g = self.bau["endpruefung"]["gemessen"]["ffprobe"]
        self.assertEqual((g["codec"], g["breite"], g["hoehe"], g["fps"], g["pix_fmt"], g["bilder"], g["ton"]),
                         ("h264", 1920, 1080, 30.0, "yuv420p", 520, False))
        self.assertAlmostEqual(g["dauer_s"], 17.33, delta=0.05)
        self.assertIn("jedes Bild", self.bild.stdout)        # bild prüft die Seite an jedem tatsächlichen Bild
        self.assertEqual(self.bau["endpruefung"]["fehler"], [])
        self.assertTrue(all(n["ok"] for n in self.bau["endpruefung"]["gemessen"]["naehte"]))
        self.assertTrue(self.bau["determinismus"]["gleich"])
        self.assertTrue(self.bau["ton"].startswith("stumm"))
        for f in ("film_web.mp4", "poster.jpg", "pruefung/bericht.md", "pruefung/mp4_standbilder.png"):
            self.assertTrue((BASIS / "out" / f).stat().st_size > 1000, f)

    def test_streifen_und_ausschnitt(self):
        r = py(FILM, "streifen", "3.6", "0.3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((BASIS / "out" / "pruefung" / "streifen_t003.60_0.30s.png").exists())
        r = py(FILM, "ausschnitt", "9", "1300", "500")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((BASIS / "out" / "pruefung" / "ausschnitt_t009.00_x1300_y500.png").exists())

    def test_verschobener_abschnitt_faellt_auf(self):
        """Schaden: ein Abschnitt beginnt ein Bild zu spät (klassischer Fehler beim parallelen Rendern)."""
        v = TESTORDNER / "schaden naht"
        (v / "out" / "_bau").mkdir(parents=True, exist_ok=True)
        schriften(v)
        for f in ("drehbuch.json", "stil.css", "szenen.js"):
            shutil.copy2(BASIS / f, v / f)
        grenzen = self.bau["grenzen"]
        # Naht mit der meisten Bewegung wählen (an einer ruhigen Stelle ist ein verschobenes Bild unsichtbar und harmlos)
        naehte = self.bau["endpruefung"]["gemessen"]["naehte"]
        g = max(naehte, key=lambda n: max(n["sprung_referenz"]))["bild"]
        i = grenzen.index(g)
        rc, _, aus = pruefen(v, "--nur-seite")          # legt daten.js der Variante an
        self.assertEqual(rc, 0, aus)
        teile = []
        for k in range(len(grenzen) - 1):
            src = BASIS / "out" / "_bau" / f"teil{k}.mp4"
            dst = v / "out" / "_bau" / f"teil{k}.mp4"
            if k == i:
                r = subprocess.run(["node", str(BASIS / "werkzeug" / "render" / "render.mjs"), str(v / "out" / "_bau" / "daten.js"), str(v),
                                    "video", str(dst), str(grenzen[k] + 1), str(grenzen[k + 1] + 1)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            else:
                shutil.copy2(src, dst)
            teile.append(dst.name)
        (v / "out" / "_bau" / "teile.txt").write_text("".join(f"file '{t}'\n" for t in teile), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(v / "out" / "_bau" / "teile.txt"),
                        "-c:v", "copy", str(v / "out" / "film.mp4")], check=True)
        (v / "out" / "bau.json").write_text(json.dumps({"grenzen": grenzen, "ton": "stumm"}), encoding="utf-8")
        rc, rep, aus = pruefen(v)
        self.assertEqual(rc, 1, aus)
        self.assertIn(f"Naht bei Bild {g}", aus)

    def test_ton_wird_gemuxt_und_gemessen(self):
        """ton.wav und timeline.json wie vom Ton-Teil: Sinuston auf −16 LUFS normalisiert, Zeitleiste der Vorschau mit
        dem drehbuch_hash, den ton.py stand erwartet, und "stumm": false. Danach zwei beschädigte Master als Gegenprobe."""
        v = TESTORDNER / "mit ton"
        (v / "out" / "_bau").mkdir(parents=True, exist_ok=True)
        schriften(v)
        for f in ("drehbuch.json", "stil.css", "szenen.js"):
            shutil.copy2(BASIS / f, v / f)
        zur_seite(v / "timeline.json")
        r = py(FILM, "--projekt", v, "pruefen", "--nur-seite")        # schreibt timeline_vorschau.json samt drehbuch_hash
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tl = json.loads((v / "out" / "_bau" / "timeline_vorschau.json").read_text(encoding="utf-8"))
        tl.update(quelle="ton", stumm=False)
        (v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={tl['total']}:sample_rate=48000",
                        "-af", "loudnorm=I=-16:TP=-2:LRA=7", "-ar", "48000", "-ac", "2", str(v / "out" / "_bau" / "ton.wav")], check=True)
        zur_seite(v / "out" / "bau.json")
        r = py(FILM, "--projekt", v, "bild", "--teile", "2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        bau = json.loads((v / "out" / "bau.json").read_text(encoding="utf-8"))
        self.assertEqual(bau["ton"], "ton.wav")
        self.assertTrue(bau["endpruefung"]["gemessen"]["ffprobe"]["ton"])
        l = bau["endpruefung"]["gemessen"]["lautheit"]
        self.assertAlmostEqual(l["integriert_lufs"], -16.0, delta=1.0)
        self.assertLessEqual(l["true_peak_dbfs"], -1.0)
        # beschädigte Master: Ton im MP4 ersetzt, pruefen misst das MP4 und muss rot werden
        leise = ["-f", "lavfi", "-i", f"sine=frequency=600:duration={tl['total']}:sample_rate=48000", "-af", "volume=-24dB"]
        spitze = ["-f", "lavfi", "-i", f"aevalsrc=sin(2*PI*440*t)*(0.234+1.106*between(t\\,1.0\\,1.004)):s=48000:d={tl['total']}"]
        for name, quelle, erwartet in (("leise", leise, "Lautheit im MP4"), ("spitze", spitze, "True Peak im MP4")):
            w = TESTORDNER / f"mit ton {name}"
            (w / "out" / "_bau").mkdir(parents=True, exist_ok=True)
            schriften(w)
            for f in ("drehbuch.json", "stil.css", "szenen.js", "timeline.json", "out/bau.json", "out/_bau/ton.wav"):
                shutil.copy2(v / f, w / f)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(v / "out" / "film.mp4"), *quelle, "-map", "0:v", "-map", "1:a",
                            "-ac", "2", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(w / "out" / "film.mp4")], check=True)
            zur_seite(w / "out" / "_bau" / "endpruefung.json")
            r = py(FILM, "--projekt", w, "pruefen")
            e = json.loads((w / "out" / "_bau" / "endpruefung.json").read_text(encoding="utf-8"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertTrue(any(erwartet in f for f in e["fehler"]), (name, e["gemessen"].get("lautheit"), e["fehler"]))


if __name__ == "__main__":
    unittest.main()
