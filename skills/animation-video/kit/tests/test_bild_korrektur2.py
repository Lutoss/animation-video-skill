"""Korrekturrunde 2 (06.12.2026): je behobenem Befund der zweiten Gegenprüfung (B1 bis B6) ein Test, der ohne die
Korrektur rot ist. Die Szenen sind die Gegenproben aus review-01\\repo\\proben2. Keine bezahlten Dienste.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import json
import re
import unittest

from test_bild_hilfe import FILM, KIT, TESTORDNER, basis, klein, meldungen, pruefen, py, szene, zur_seite

TITEL = "const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);"


def lies(p, f):
    return json.loads((p / f).read_text(encoding="utf-8"))


class Neu(unittest.TestCase):
    """B1: neu prüft alle Zielpfade vor dem ersten Schreiben; --ueberschreiben ersetzt nur werkzeug\\."""

    def test_vorhandene_werkzeugdatei_bricht_ab(self):
        basis()
        p = TESTORDNER / "neu werkzeug"
        (p / "werkzeug").mkdir(parents=True, exist_ok=True)
        for f in ("drehbuch.json", "szenen.js", "stil.css"):
            zur_seite(p / f)
        (p / "werkzeug" / "film.py").write_text("# meine Anpassung", encoding="utf-8")
        r = py(KIT / "film.py", "neu", p, "--ohne-npm")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("werkzeug", r.stderr)
        self.assertEqual((p / "werkzeug" / "film.py").read_text(encoding="utf-8"), "# meine Anpassung")
        self.assertFalse((p / "drehbuch.json").exists())

    def test_ueberschreiben_ersetzt_nur_das_werkzeug(self):
        basis()
        p = TESTORDNER / "neu aktualisieren"
        (p / "werkzeug" / "render").mkdir(parents=True, exist_ok=True)
        for f in ("drehbuch.json", "szenen.js", "stil.css"):
            (p / f).write_text(f"mein {f}", encoding="utf-8")
        (p / "werkzeug" / "film.py").write_text("# alt", encoding="utf-8")
        (p / "werkzeug" / "render" / "motor.js").write_text("// alt", encoding="utf-8")
        r = py(KIT / "film.py", "neu", p, "--ueberschreiben", "--ohne-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for f in ("drehbuch.json", "szenen.js", "stil.css"):
            self.assertEqual((p / f).read_text(encoding="utf-8"), f"mein {f}")
        self.assertEqual((p / "werkzeug" / "film.py").read_bytes(), (KIT / "film.py").read_bytes())
        self.assertEqual((p / "werkzeug" / "render" / "motor.js").read_bytes(), (KIT / "render" / "motor.js").read_bytes())


class Schrift(unittest.TestCase):
    """B2: Schrifthöhe aus dem Höhenvektor der Matrix (gestaucht = klein, gedreht = gleich groß)."""

    def test_gestauchte_schrift_ist_zu_klein(self):
        js = szene(TITEL + "e.style.transform = 'scale(4, 0.25)'; e.style.transformOrigin = 'top left';")
        rc, rep, aus = pruefen(klein("duenne schrift", js), "--nur-seite")
        ms = meldungen(rep, "schrift")
        self.assertTrue(ms, aus)
        self.assertEqual(ms[0]["wert"], "5 px")
        self.assertEqual(rc, 1, aus)


class Raster(unittest.TestCase):
    """B3: Standardraster max(0,1, 1/fps); ein gesetztes Raster wird weiter geprüft."""

    def test_fuenf_fps_ohne_eigenes_raster(self):
        p = klein("fuenf fps", szene(TITEL), kopf={"fps": 5})
        r = py(FILM, "--projekt", p, "vorschau")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rc, rep, aus = pruefen(p, "--nur-seite")
        self.assertEqual(rc, 0, aus)

    def test_gesetztes_raster_unter_einem_bild(self):
        p = klein("fuenf fps raster", szene(TITEL), kopf={"fps": 5, "pruefung": {"raster": 0.1}})
        r = py(FILM, "--projekt", p, "vorschau", timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("pruefung.raster", r.stderr)


class Kreis(unittest.TestCase):
    """B4: clip-path circle() mit Prozentwerten und Standardlage; unbekannte Form: eigene Meldung statt Lesezeitfehler."""

    def test_kreis_in_prozent_ist_voll_sichtbar(self):
        rc, rep, aus = pruefen(klein("kreis prozent", szene(TITEL + "e.style.clipPath = 'circle(100% at 50% 50%)';")), "--nur-seite")
        self.assertEqual(meldungen(rep, "lesezeit"), [], aus)
        self.assertEqual(rc, 0, aus)

    def test_kreis_ohne_lage_und_radius(self):
        # circle() = closest-side um die Mitte: schneidet den Titel an, er ist nie ganz lesbar (echter Lesezeitfehler)
        rc, rep, aus = pruefen(klein("kreis standard", szene(TITEL + "e.style.clipPath = 'circle()';")), "--nur-seite")
        self.assertTrue(meldungen(rep, "lesezeit"), aus)
        self.assertEqual(meldungen(rep, "messbar", "warnung"), [], aus)

    def test_unbekannte_form_ist_nicht_messbar(self):
        js = szene(TITEL + "e.style.clipPath = 'polygon(0 0, 100% 0, 100% 100%, 0 100%)';")
        rc, rep, aus = pruefen(klein("polygon", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "lesezeit"), [], aus)
        ms = meldungen(rep, "messbar", "warnung")
        self.assertTrue(ms, aus)
        self.assertIn("Sichtbarkeit nicht messbar", aus)
        self.assertEqual(rc, 0, aus)


class Rauschen(unittest.TestCase):
    """B5: exakte Gleichheit getrennt; toleriert nur räumlich begrenztes Rauschen, großflächig ist ein Fehler."""

    def _lauf(self, name, js):
        p = klein(name, szene(TITEL + js))
        zur_seite(p / "out" / "_bau" / "determinismus.json")
        zur_seite(p / "out" / "pruefung" / "bericht.md")
        rc, rep, aus = pruefen(p)
        return p, rc, lies(p, "out/_bau/determinismus.json"), (p / "out" / "pruefung" / "bericht.md").read_text(encoding="utf-8"), aus

    def test_grossflaechig_zwei_stufen_ist_abweichung(self):
        # Gegenprobe zeitrauschen: Grund 100 oder 102 je nach Vorgängerbild, auf 99,9 % der Fläche
        p, rc, det, ber, aus = self._lauf("zeitrauschen", "const fl = api.el('div'); fl.style.cssText = 'position:absolute; inset:0; z-index:-1'; root.prepend(fl);"
                                          " let vorher = 0; api.jeBild(t => { const g = t < vorher ? 102 : 100; fl.style.background = `rgb(${g},${g},${g})`; vorher = t; return g; });")
        self.assertFalse(det["gleich"], det)
        self.assertFalse(det["hashes_gleich"], det)
        self.assertTrue(det["details"], det)
        self.assertTrue((p / "out" / "pruefung" / det["details"][0]["diff"]).exists())
        self.assertNotIn("alle Hashes gleich", ber)
        self.assertEqual(rc, 1, aus)

    def test_ein_pixel_eine_stufe_ist_rauschen(self):
        p, rc, det, ber, aus = self._lauf("einzelpixel", "const px = api.el('div'); px.style.cssText = 'position:absolute; left:300px; top:200px; width:1px; height:1px'; root.append(px);"
                                          " let vorher = 0; api.jeBild(t => { const g = t < vorher ? 101 : 100; px.style.background = `rgb(${g},${g},${g})`; vorher = t; return g; });")
        self.assertTrue(det["gleich"], det)
        self.assertFalse(det["hashes_gleich"], det)
        self.assertTrue(det["rauschen"], det)
        self.assertNotIn("alle Hashes gleich", ber)
        self.assertIn("Rasterrauschen", ber)
        self.assertEqual(rc, 0, aus)


class Marken(unittest.TestCase):
    """B6: jede Marke der Zeitleiste steht auf einer Kachel (Segment-Zuordnung, gemeinsame Beschriftung, Schlussmarke)."""

    def test_alle_marken_im_bogen(self):
        js = szene("const e = api.el('div', 'test', inh.t); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);")
        seg = [{"id": "a", "text": "{eins}{zwei}Ein Satz zum Lesen hier.", "szene": {"art": "a", "inhalt": {"t": "Ein Satz zum Lesen hier."}}},
               {"id": "b", "text": "{b}Noch ein Satz zum Lesen. {schluss}", "pause_davor": 1.0,
                "szene": {"art": "a", "uebergang": {"art": "blende", "dauer": 0.6}, "inhalt": {"t": "Noch ein Satz zum Lesen."}}}]
        p = klein("marken", js, seg, kopf={"ohne_stimme": True})
        r = py(FILM, "--projekt", p, "vorschau")
        self.assertIn("Bögen", r.stdout, r.stdout + r.stderr)
        tl = lies(p, "out/_bau/timeline_vorschau.json")
        spec = lies(p, "out/_bau/boegen.json")["boegen"]
        namen = {m for b in spec if b["datei"].split("\\")[-1].startswith("bogen_") for k in b["kacheln"] for m in re.findall(r"\{([^}]*)\}", k["label"])}
        self.assertEqual(set(tl["marken"]), {"eins", "zwei", "b", "schluss"})
        self.assertEqual(namen, set(tl["marken"]), [k["label"] for b in spec for k in b["kacheln"] if "nach" in k["label"]])


class Vorlage(unittest.TestCase):
    """B7: im ersten Schub (auftakt → formen) ist keine Schrift mehr zu sehen; Titel und Kicker gehen vorher."""

    def test_kein_text_im_schub(self):
        import subprocess
        from test_bild_hilfe import BASIS, variante
        p = variante("schub")
        rc, rep, aus = pruefen(p, "--nur-seite")
        self.assertEqual(rc, 0, aus)
        ue = rep["info"]["szenen"][1]["ein"]
        nn = range(round(ue["von"] * 30), round(ue["bis"] * 30) + 1)
        spec = {"bilder": [{"t": n / 30, "datei": str(p / "out" / "_bau" / f"schub_{n:03d}.png")} for n in nn]}
        (p / "out" / "_bau" / "schub.json").write_text(json.dumps(spec), encoding="utf-8")
        r = subprocess.run(["node", str(BASIS / "werkzeug" / "render" / "render.mjs"), str(p / "out" / "_bau" / "daten.js"), str(p), "bilder",
                            str(p / "out" / "_bau" / "schub.json")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        dunkel = {}
        for b in spec["bilder"]:
            g = subprocess.run(["ffmpeg", "-v", "error", "-i", b["datei"], "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
            dunkel[round(b["t"], 2)] = sum(1 for v in g if v < 80)     # Tinte ≈ 29, Akzentpunkt ≈ 124, Ringe und Grund hell
        self.assertEqual(max(dunkel.values()), 0, dunkel)


if __name__ == "__main__":
    unittest.main()
