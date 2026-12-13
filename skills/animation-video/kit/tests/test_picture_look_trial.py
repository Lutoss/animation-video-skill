"""Look trial without manual steps (2026-12-13): in the trial run tools\\film.py new look-trial created a project without
fonts, because new had not copied the fonts folder into tools\\; the page check aborted with "Font not loaded".
Now: create the trial project from the tools of the main project and check it with the same tools, without npm in the trial project.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import tempfile
import unittest
from pathlib import Path

from test_picture_helper import BASE, FILM, KIT, base, py


class LookTrial(unittest.TestCase):
    def test_trial_from_the_project_tools_can_be_built(self):
        base()
        # source tools and target fresh every time: no old tools\fonts and no remainder of an earlier run carries the
        # test (Codex review 14 and 14b). First a main project from the kit, then the trial from its tools.
        folder = Path(tempfile.mkdtemp(prefix="look-trial ", dir=BASE.parent))
        r = py(KIT / "film.py", "new", folder / "main", "--no-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        trial = folder / "trial"
        r = py(folder / "main" / "tools" / "film.py", "new", trial, "--no-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        fonts = trial / "assets" / "fonts"
        self.assertTrue((fonts / "instrumentsans" / "InstrumentSans-Variable.ttf").is_file(), r.stdout)
        self.assertTrue((fonts / "instrumentsans" / "OFL.txt").is_file())
        self.assertTrue((fonts / "caveat" / "Caveat-Variable.ttf").is_file())
        # checked with the tools of the base project (Playwright lies there); the fresh main project has no npm
        r = py(FILM, "--project", trial, "check", "--page-only")
        out = r.stdout + r.stderr
        # the font checks of checks.js by their names; the old assertion looked for a text no check ever prints
        # (Codex review 15, 2026-12-13)
        self.assertNotIn("font_file", out)
        self.assertNotIn("fallback_font", out)
        self.assertIn("Page check:", out)
        self.assertEqual(r.returncode, 0, out)


if __name__ == "__main__":
    unittest.main()
