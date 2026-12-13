"""Free fonts in the kit: new puts them in place with their OFL.txt, existing files in assets\\fonts stay unchanged.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import tempfile
import unittest
from pathlib import Path

from test_picture_helper import KIT, TEST_DIR, py

FONTS = KIT / "fonts"


def fresh(name):
    """new, empty target folder (old runs stay in place, nothing is deleted)"""
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f"fonts {name} ", dir=TEST_DIR))


class Fonts(unittest.TestCase):
    def test_every_font_file_has_its_licence(self):
        ttf = sorted(FONTS.rglob("*.ttf"))
        self.assertEqual(sorted(f.parent.name for f in ttf),
                         ["bitter", "bitter", "caveat", "fraunces", "fraunces", "instrumentsans", "instrumentsans", "instrumentserif",
                          "instrumentserif", "jetbrainsmono", "oswald"])
        for f in ttf:
            licence = f.parent / "OFL.txt"
            self.assertTrue(licence.is_file(), f"{f} without OFL.txt")
            self.assertIn("SIL OPEN FONT LICENSE Version 1.1", licence.read_text(encoding="utf-8"), licence)

    def test_readme_names_every_file_with_its_hash(self):
        """origin documented: every file in the kit stands with its SHA-256 in kit\\fonts\\README.md"""
        import hashlib, re
        text = (FONTS / "README.md").read_text(encoding="utf-8")
        named = dict(re.findall(r"\| `([^`]+\.ttf)` \|[^|]*\| `([0-9a-f]{64})` \|", text))
        for f in FONTS.rglob("*.ttf"):
            self.assertEqual(named.get(f.name), hashlib.sha256(f.read_bytes()).hexdigest(), f)

    def test_new_puts_fonts_with_licence_in_place(self):
        for series in (False, True):
            with self.subTest(series=series):
                target = fresh("series" if series else "film")
                r = py(KIT / "film.py", "new", target, "--no-npm", *(["--series"] if series else []))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                fonts = target / "assets" / "fonts"
                self.assertEqual(sorted(str(f.relative_to(fonts)) for f in fonts.rglob("*") if f.is_file()), [
                    "bitter\\Bitter-Italic-Variable.ttf", "bitter\\Bitter-Variable.ttf", "bitter\\OFL.txt",
                    "caveat\\Caveat-Variable.ttf", "caveat\\OFL.txt",
                    "fraunces\\Fraunces-Italic-Variable.ttf", "fraunces\\Fraunces-Variable.ttf", "fraunces\\OFL.txt",
                    "instrumentsans\\InstrumentSans-Italic-Variable.ttf", "instrumentsans\\InstrumentSans-Variable.ttf",
                    "instrumentsans\\OFL.txt", "instrumentserif\\InstrumentSerif-Italic.ttf",
                    "instrumentserif\\InstrumentSerif-Regular.ttf", "instrumentserif\\OFL.txt",
                    "jetbrainsmono\\JetBrainsMono-Variable.ttf", "jetbrainsmono\\OFL.txt",
                    "oswald\\OFL.txt", "oswald\\Oswald-Variable.ttf"])
                for f in fonts.rglob("*.ttf"):
                    self.assertEqual(f.read_bytes(), (FONTS / f.relative_to(fonts)).read_bytes(), f)

    def test_existing_file_in_fonts_stays(self):
        target = fresh("existing")
        own = target / "assets" / "fonts" / "instrumentsans" / "OFL.txt"
        own.parent.mkdir(parents=True)
        own.write_text("own licence file", encoding="utf-8")
        r = py(KIT / "film.py", "new", target, "--no-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(own.read_text(encoding="utf-8"), "own licence file")
        self.assertTrue((own.parent / "InstrumentSans-Variable.ttf").is_file())
        # updating the tools: even then every file in assets\fonts stays as it is
        ttf = target / "assets" / "fonts" / "jetbrainsmono" / "JetBrainsMono-Variable.ttf"
        ttf.write_bytes(b"changed")
        r = py(KIT / "film.py", "new", target, "--no-npm", "--overwrite")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(ttf.read_bytes(), b"changed")
        self.assertEqual(own.read_text(encoding="utf-8"), "own licence file")


if __name__ == "__main__":
    unittest.main()
