"""Series mode: 'film.py new --series' creates a series project; the eight scene kinds from series.js run with
narration (preview timeline) through the page check."""
import json
import shutil
import unittest

from test_picture_helper import KIT, TEST_DIR, base, check, py, set_aside


class Series(unittest.TestCase):
    def test_new_series_passes_the_check(self):
        base()
        v = TEST_DIR / "series"
        for f in ("script.json", "style.css", "scenes.js"):
            set_aside(v / f)                       # fresh path: nothing from an earlier run lies in the project
        r = py(KIT / "film.py", "new", v, "--series", "--no-npm", "--overwrite")   # tools\ is there from the last run
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse((v / "scenes.js").exists())          # no one-off scenes from the template
        d = json.loads((v / "script.json").read_text(encoding="utf-8"))
        self.assertIn("series", d)
        self.assertFalse(d.get("ai_notice"))                  # AI notice only on request (2026-12-11)
        rc, rep, out = check(v, "--page-only")
        self.assertIsNotNone(rep, out)
        self.assertEqual(rep["errors"], 0, out)     # warnings (standstill at the title) are allowed
        self.assertTrue(all(m["check"] == "still" for m in rep["findings"]), out)
        self.assertEqual(rc, 0, out)
        self.assertEqual([s["kind"] for s in rep["info"]["scenes"]],
                         ["title", "statement", "term", "comparison", "list", "text_example", "rule_of_thumb", "credits"])

    def test_default_labels_follow_the_language(self):
        """The same series example with "language": "de" shows the German default labels (as before 2026-12-13), with "en"
        the English ones. min_font at its maximum makes every text element a finding, so the page check lists the texts."""
        base()
        v = TEST_DIR / "series labels"
        (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
        d = json.loads((KIT / "template" / "series" / "script.json").read_text(encoding="utf-8"))
        shutil.copy2(KIT / "template" / "series" / "style.css", v / "style.css")
        expected = {"de": ['div.kicker.accent "Begriff"', 'div.lbl "Zum Beispiel"', 'div.source "Vorher"',
                           'div.source "Nachher"', 'div.kicker.accent "Faustregel"', 'div "Quellen"'],
                    "en": ['div.kicker.accent "Term"', 'div.lbl "For example"', 'div.source "Before"',
                           'div.source "After"', 'div.kicker.accent "Rule of thumb"', 'div "Sources"']}
        for lang, other in (("de", "en"), ("en", "de")):
            (v / "script.json").write_text(json.dumps({**d, "language": lang, "checks": {"min_font": 0.2}}, ensure_ascii=False),
                                           encoding="utf-8")
            rc, rep, out = check(v, "--page-only")
            self.assertIsNotNone(rep, out)
            elements = {m["element"] for m in rep["findings"]}
            for e in expected[lang]:
                self.assertIn(e, elements, f"{lang}: {out}")
            for e in expected[other]:
                self.assertNotIn(e, elements, f"{lang}: {out}")


if __name__ == "__main__":
    unittest.main()
