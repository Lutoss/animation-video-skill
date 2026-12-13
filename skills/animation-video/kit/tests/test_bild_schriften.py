"""Freie Schriften im Kit: neu legt sie samt OFL.txt an, vorhandene Dateien in assets\\fonts bleiben unverändert.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import tempfile
import unittest
from pathlib import Path

from test_bild_hilfe import KIT, TESTORDNER, py

SCHRIFTEN = KIT / "schriften"


def frisch(name):
    """neuer, leerer Zielordner (alte Läufe bleiben liegen, nichts wird gelöscht)"""
    TESTORDNER.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f"schriften {name} ", dir=TESTORDNER))


class Schriften(unittest.TestCase):
    def test_jede_schriftdatei_hat_ihre_lizenz(self):
        ttf = sorted(SCHRIFTEN.rglob("*.ttf"))
        self.assertEqual(sorted(f.parent.name for f in ttf),
                         ["instrumentsans", "instrumentsans", "instrumentserif", "instrumentserif", "jetbrainsmono"])
        for f in ttf:
            lizenz = f.parent / "OFL.txt"
            self.assertTrue(lizenz.is_file(), f"{f} ohne OFL.txt")
            self.assertIn("SIL OPEN FONT LICENSE Version 1.1", lizenz.read_text(encoding="utf-8"), lizenz)

    def test_neu_legt_schriften_mit_lizenz_an(self):
        for serie in (False, True):
            with self.subTest(serie=serie):
                ziel = frisch("serie" if serie else "film")
                r = py(KIT / "film.py", "neu", ziel, "--ohne-npm", *(["--serie"] if serie else []))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                fonts = ziel / "assets" / "fonts"
                self.assertEqual(sorted(str(f.relative_to(fonts)) for f in fonts.rglob("*") if f.is_file()), [
                    "instrumentsans\\InstrumentSans-Italic-Variable.ttf", "instrumentsans\\InstrumentSans-Variable.ttf",
                    "instrumentsans\\OFL.txt", "instrumentserif\\InstrumentSerif-Italic.ttf",
                    "instrumentserif\\InstrumentSerif-Regular.ttf", "instrumentserif\\OFL.txt",
                    "jetbrainsmono\\JetBrainsMono-Variable.ttf", "jetbrainsmono\\OFL.txt"])
                for f in fonts.rglob("*.ttf"):
                    self.assertEqual(f.read_bytes(), (SCHRIFTEN / f.relative_to(fonts)).read_bytes(), f)

    def test_vorhandene_datei_in_fonts_bleibt(self):
        ziel = frisch("vorhanden")
        eigen = ziel / "assets" / "fonts" / "instrumentsans" / "OFL.txt"
        eigen.parent.mkdir(parents=True)
        eigen.write_text("eigene Lizenzdatei", encoding="utf-8")
        r = py(KIT / "film.py", "neu", ziel, "--ohne-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(eigen.read_text(encoding="utf-8"), "eigene Lizenzdatei")
        self.assertTrue((eigen.parent / "InstrumentSans-Variable.ttf").is_file())
        # Werkzeug aktualisieren: auch dann bleibt jede Datei in assets\fonts, wie sie ist
        ttf = ziel / "assets" / "fonts" / "jetbrainsmono" / "JetBrainsMono-Variable.ttf"
        ttf.write_bytes(b"geaendert")
        r = py(KIT / "film.py", "neu", ziel, "--ohne-npm", "--ueberschreiben")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(ttf.read_bytes(), b"geaendert")
        self.assertEqual(eigen.read_text(encoding="utf-8"), "eigene Lizenzdatei")


if __name__ == "__main__":
    unittest.main()
