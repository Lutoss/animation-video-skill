"""Fix round 4 (2026-12-07): C1 to C3, per cause one test that is red without the fix. Scenes from
review-01\\repo\\proben4. No paid services.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import unittest

from test_picture_helper import KIT, TEST_DIR, base, check, findings, py, scene, set_aside, small

TITLE = "const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);"
CONTENT = b'{"name": "local-tools", "version": "2.0.0", "lockfileVersion": 3}'


class New(unittest.TestCase):
    """C1: any file under tools\\ stops new without --overwrite; it stays byte-identical."""

    def test_any_file_under_tools_aborts(self):
        base()
        for name in ("package-lock.json", "npm-shrinkwrap.json", "my-note.txt"):
            with self.subTest(name=name):
                p = TEST_DIR / f"new tools file {name}"
                (p / "tools" / "render").mkdir(parents=True, exist_ok=True)
                for f in ("script.json", "scenes.js", "style.css"):
                    set_aside(p / f)
                file = p / "tools" / "render" / name
                file.write_bytes(CONTENT)
                r = py(KIT / "film.py", "new", p, timeout=600)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(name, r.stderr)
                self.assertEqual(file.read_bytes(), CONTENT)
                self.assertFalse((p / "script.json").exists())


class Scaling(unittest.TestCase):
    """C2: the individual CSS property scale counts toward the effective matrix (font height and circle clip)."""

    def test_individual_scale_squashes_font(self):
        js = scene(TITLE + "e.style.scale = '1 0.2'; e.style.transformOrigin = 'top left';")
        rc, rep, out = check(small("font individual scale", js), "--page-only")
        ms = findings(rep, "font_size")
        self.assertTrue(ms, out)
        self.assertEqual(ms[0]["value"], "4 px")
        self.assertEqual(rc, 1, out)

    def test_individual_scale_with_circle_is_not_measurable(self):
        clip = ";width:100px;height:40px;line-height:40px;transform-origin:top left;text-align:center;clip-path:circle(56% at 50px 20px)"
        for kind, scale in (("individual", ";scale:2"), ("transform", ";transform:scale(2)")):
            with self.subTest(kind=kind):
                rc, rep, out = check(small(f"circle {kind} scale", scene(TITLE + f"e.style.cssText += '{clip}{scale}';")), "--page-only")
                self.assertEqual(findings(rep, "reading_time"), [], out)
                self.assertTrue(findings(rep, "measurable", "warning"), out)
                self.assertEqual(rc, 0, out)

    def test_without_scaling_as_before(self):
        rc, rep, out = check(small("circle without scale", scene(TITLE + "e.style.clipPath = 'circle(100% at 50% 50%)';")), "--page-only")
        self.assertEqual(findings(rep, "reading_time") + findings(rep, "measurable", "warning") + findings(rep, "font_size"), [], out)
        self.assertEqual(rc, 0, out)


class Empty(unittest.TestCase):
    """C3: more than empty_max × fps empty frames are an error, exactly that many are not; every remainder is reported."""

    def _run(self, name, visible_from, duration_one, duration_two):
        js = scene(TITLE + f"api.everyFrame(t => {{ const n = Math.round(t * 30); e.style.opacity = n < 6 || n >= {visible_from} ? '1' : '0'; return n; }});")
        seg = [{"id": "one", "text": "", "duration": duration_one, "scene": {"kind": "a"}},
               {"id": "two", "text": "", "duration": duration_two, "allow_empty": True},
               {"id": "three", "text": "", "duration": 5}]
        return check(small(name, js, seg), "--page-only")

    def test_45_frames_green_46_red(self):
        rc, rep, out = self._run("empty 45", 66, 0.5, 0.2)       # empty frames 21 to 65 after the allowed window: 45 frames
        self.assertEqual(findings(rep, "empty"), [], out)
        self.assertEqual(rc, 0, out)
        rc, rep, out = self._run("empty 46", 67, 0.5, 0.2)
        self.assertEqual(len(findings(rep, "empty")), 1, out)
        self.assertEqual(rc, 1, out)

    def test_two_remainders_two_findings(self):
        rc, rep, out = self._run("empty two remainders", 190, 3, 1)  # empty 0.2 to 3 s and 4 to 6.33 s around the allowed window
        self.assertEqual(len(findings(rep, "empty")), 2, out)
        self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main()
