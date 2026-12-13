"""Betriebsart Serie: 'film.py neu --serie' legt ein Serienprojekt an; die acht Szenenarten aus serie.js laufen mit
Sprechtext (Vorschau-Zeitleiste) durch die Seitenprüfung."""
import json
import unittest

from test_bild_hilfe import KIT, TESTORDNER, basis, pruefen, py, zur_seite


class Serie(unittest.TestCase):
    def test_neu_serie_besteht_die_pruefung(self):
        basis()
        v = TESTORDNER / "serie"
        for f in ("drehbuch.json", "stil.css", "szenen.js"):
            zur_seite(v / f)                       # frischer Weg: nichts aus einem früheren Lauf liegt im Projekt
        r = py(KIT / "film.py", "neu", v, "--serie", "--ohne-npm", "--ueberschreiben")   # werkzeug\ liegt vom letzten Lauf da
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((v / "szenen.js").exists())          # keine Einzelstück-Szenen aus der Vorlage
        d = json.loads((v / "drehbuch.json").read_text(encoding="utf-8"))
        self.assertIn("serie", d)
        self.assertFalse(d.get("ki_hinweis"))                 # KI-Hinweis nur auf Wunsch (11.12.2026)
        rc, rep, aus = pruefen(v, "--nur-seite")
        self.assertIsNotNone(rep, aus)
        self.assertEqual(rep["fehler"], 0, aus)     # Warnungen (Stillstand beim Titel) sind erlaubt
        self.assertTrue(all(m["pruefung"] == "stand" for m in rep["meldungen"]), aus)
        self.assertEqual(rc, 0, aus)
        self.assertEqual([s["art"] for s in rep["info"]["szenen"]],
                         ["titel", "aussage", "begriff", "gegenueberstellung", "liste", "textbeispiel", "faustregel", "abspann"])


if __name__ == "__main__":
    unittest.main()
