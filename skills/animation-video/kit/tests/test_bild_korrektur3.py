"""Korrekturrunde 3 (07.12.2026): je behobenem Befund der dritten Gegenprüfung (B1 bis B6) ein Test, der ohne die
Korrektur rot ist. Die Szenen sind die Gegenproben aus review-01\\repo\\proben3. Keine bezahlten Dienste.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import json
import unittest

from test_bild_hilfe import KIT, TESTORDNER, basis, klein, meldungen, pruefen, py, szene, zur_seite

TITEL = "const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);"


class Neu(unittest.TestCase):
    """B1: mit npm-Schritt gehört die Lockdatei zur Vorprüfung."""

    def test_vorhandene_lockdatei_bricht_ab(self):
        basis()
        p = TESTORDNER / "neu lock"
        (p / "werkzeug" / "render").mkdir(parents=True, exist_ok=True)
        for f in ("drehbuch.json", "szenen.js", "stil.css"):
            zur_seite(p / f)
        lock = p / "werkzeug" / "render" / "package-lock.json"
        lock.write_text('{"name": "meine-werkzeuge", "lockfileVersion": 3}', encoding="utf-8")
        r = py(KIT / "film.py", "neu", p, timeout=600)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("package-lock.json", r.stderr)
        self.assertEqual(lock.read_text(encoding="utf-8"), '{"name": "meine-werkzeuge", "lockfileVersion": 3}')


class Schrift(unittest.TestCase):
    """B2: Höhe senkrecht zur Grundlinie; Scherung mit Stauchung ist zu klein."""

    def test_gescherte_schrift_ist_zu_klein(self):
        js = szene(TITEL + "e.style.transform = 'matrix(1, 0, 4, 0.2, 0, 0)'; e.style.transformOrigin = 'top left';")
        rc, rep, aus = pruefen(klein("schrift scherung", js), "--nur-seite")
        ms = meldungen(rep, "schrift")
        self.assertTrue(ms, aus)
        self.assertEqual(ms[0]["wert"], "4 px")
        self.assertEqual(rc, 1, aus)


class Kreis(unittest.TestCase):
    """B3: Kreis-Clip unter Skalierung wird nicht falsch ausgewertet, sondern als nicht messbar gemeldet."""

    def test_skalierter_kreis_ist_nicht_messbar(self):
        js = szene(TITEL + "e.style.cssText += ';width:100px;height:40px;line-height:40px;transform-origin:top left;transform:scale(2);"
                           "text-align:center;clip-path:circle(56% at 50px 20px)';")
        rc, rep, aus = pruefen(klein("kreis skaliert", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "lesezeit"), [], aus)
        self.assertTrue(meldungen(rep, "messbar", "warnung"), aus)
        self.assertEqual(rc, 0, aus)


class Messbar(unittest.TestCase):
    """B4: unmessbare Sichtbarkeit verdeckt keinen sicheren Lesezeitfehler."""

    def test_kurz_eingeblendet_trotz_ellipse(self):
        js = szene(TITEL + "const z = api.el('div', 'test', 'Diesen Satz kann niemand so schnell lesen'); root.append(z);"
                           " z.style.cssText = 'position:absolute; left:100px; top:160px; font:20px Arial';"
                           " api.jeBild(t => { z.style.opacity = t < 0.1 ? '1' : '0'; z.style.clipPath = t < 0.02 ? 'ellipse(100% 100%)' : 'none'; return t; });")
        rc, rep, aus = pruefen(klein("clip kurz", js), "--nur-seite")
        self.assertTrue(any("niemand" in m["element"] for m in meldungen(rep, "lesezeit")), aus)
        self.assertEqual(meldungen(rep, "messbar", "warnung"), [], aus)
        self.assertEqual(rc, 1, aus)


class Rauschen(unittest.TestCase):
    """B5: Sichtbarkeitsschwelle mindestens 64 Pixel; ein Pixel mit einer Stufe blockiert kleine Formate nicht."""

    def test_einzelpixel_im_kleinen_format(self):
        js = szene("const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:12px; top:10px; font:20px Arial'; root.append(e);"
                   " const px = api.el('div'); px.style.cssText = 'position:absolute; left:60px; top:50px; width:1px; height:1px'; root.append(px);"
                   " let vorher = 0; api.jeBild(t => { const g = t < vorher ? 101 : 100; px.style.background = `rgb(${g},${g},${g})`; vorher = t; return g; });")
        p = klein("einzelpixel klein", js, kopf={"breite": 120, "hoehe": 78})
        zur_seite(p / "out" / "_bau" / "determinismus.json")
        rc, rep, aus = pruefen(p)
        det = json.loads((p / "out" / "_bau" / "determinismus.json").read_text(encoding="utf-8"))
        self.assertTrue(det["gleich"], det)
        self.assertFalse(det.get("hashes_gleich", True), det)
        self.assertNotIn("ABWEICHUNG", aus)


class Leer(unittest.TestCase):
    """B6: leer_erlaubt nimmt nur seine Zeit aus; ein langer Leerlauf danach ist ein Fehler."""

    def test_leerlauf_nach_erlaubter_pause(self):
        js = szene(TITEL) + szene("", art="b")
        seg = [{"id": "eins", "text": "", "dauer": 2, "szene": {"art": "a"}},
               {"id": "zwei", "text": "", "dauer": 1, "pause_davor": 4, "szene": {"art": "b", "uebergang": {"art": "schnitt"}}, "leer_erlaubt": True},
               {"id": "drei", "text": "", "dauer": 5}]
        rc, rep, aus = pruefen(klein("leer ueberzug", js, seg), "--nur-seite")
        ms = meldungen(rep, "leer")
        self.assertTrue(ms, aus)
        self.assertGreater(ms[0]["t"], 6.5, ms)
        self.assertEqual(rc, 1, aus)


if __name__ == "__main__":
    unittest.main()
