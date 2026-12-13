"""Fix round 3 (2026-12-07): per fixed finding of the third cross-check (B1 to B6) one test that is red without the
fix. The scenes are the counter-samples from review-01\\repo\\proben3. No paid services.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import unittest

from test_picture_helper import KIT, TEST_DIR, base, check, findings, py, scene, set_aside, small

TITLE = "const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);"


class New(unittest.TestCase):
    """B1: with the npm step the lock file belongs to the pre-check."""

    def test_existing_lock_file_aborts(self):
        base()
        p = TEST_DIR / "new lock"
        (p / "tools" / "render").mkdir(parents=True, exist_ok=True)
        for f in ("script.json", "scenes.js", "style.css"):
            set_aside(p / f)
        lock = p / "tools" / "render" / "package-lock.json"
        lock.write_text('{"name": "my-tools", "lockfileVersion": 3}', encoding="utf-8")
        r = py(KIT / "film.py", "new", p, timeout=600)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("package-lock.json", r.stderr)
        self.assertEqual(lock.read_text(encoding="utf-8"), '{"name": "my-tools", "lockfileVersion": 3}')


class Font(unittest.TestCase):
    """B2: height perpendicular to the baseline; shear with squashing is too small."""

    def test_sheared_font_is_too_small(self):
        js = scene(TITLE + "e.style.transform = 'matrix(1, 0, 4, 0.2, 0, 0)'; e.style.transformOrigin = 'top left';")
        rc, rep, out = check(small("font shear", js), "--page-only")
        ms = findings(rep, "font_size")
        self.assertTrue(ms, out)
        self.assertEqual(ms[0]["value"], "4 px")
        self.assertEqual(rc, 1, out)


class Circle(unittest.TestCase):
    """B3: a circle clip under scaling is not evaluated wrongly but reported as not measurable."""

    def test_scaled_circle_is_not_measurable(self):
        js = scene(TITLE + "e.style.cssText += ';width:100px;height:40px;line-height:40px;transform-origin:top left;transform:scale(2);"
                           "text-align:center;clip-path:circle(56% at 50px 20px)';")
        rc, rep, out = check(small("circle scaled", js), "--page-only")
        self.assertEqual(findings(rep, "reading_time"), [], out)
        self.assertTrue(findings(rep, "measurable", "warning"), out)
        self.assertEqual(rc, 0, out)


class Measurable(unittest.TestCase):
    """B4: unmeasurable visibility does not hide a certain reading time error."""

    def test_briefly_shown_despite_ellipse(self):
        js = scene(TITLE + "const z = api.el('div', 'test', 'Nobody can read this sentence that fast'); root.append(z);"
                           " z.style.cssText = 'position:absolute; left:100px; top:160px; font:20px Arial';"
                           " api.everyFrame(t => { z.style.opacity = t < 0.1 ? '1' : '0'; z.style.clipPath = t < 0.02 ? 'ellipse(100% 100%)' : 'none'; return t; });")
        rc, rep, out = check(small("clip short", js), "--page-only")
        self.assertTrue(any("Nobody" in m["element"] for m in findings(rep, "reading_time")), out)
        self.assertEqual(findings(rep, "measurable", "warning"), [], out)
        self.assertEqual(rc, 1, out)


class Noise(unittest.TestCase):
    """B5: visibility threshold at least 64 pixels; one pixel with one step does not block small formats."""

    def test_single_pixel_in_small_format(self):
        js = scene("const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:12px; top:10px; font:20px Arial'; root.append(e);"
                   " const px = api.el('div'); px.style.cssText = 'position:absolute; left:60px; top:50px; width:1px; height:1px'; root.append(px);"
                   " let before = 0; api.everyFrame(t => { const g = t < before ? 101 : 100; px.style.background = `rgb(${g},${g},${g})`; before = t; return g; });")
        p = small("single pixel small", js, header={"width": 120, "height": 78})
        set_aside(p / "out" / "_build" / "determinism.json")
        rc, rep, out = check(p)
        det = json.loads((p / "out" / "_build" / "determinism.json").read_text(encoding="utf-8"))
        self.assertTrue(det["equal"], det)
        self.assertFalse(det.get("hashes_equal", True), det)
        self.assertNotIn("DIFFERENCE", out)


class Empty(unittest.TestCase):
    """B6: allow_empty exempts only its own time; a long idle stretch after it is an error."""

    def test_idle_after_allowed_pause(self):
        js = scene(TITLE) + scene("", kind="b")
        seg = [{"id": "one", "text": "", "duration": 2, "scene": {"kind": "a"}},
               {"id": "two", "text": "", "duration": 1, "pause_before": 4, "scene": {"kind": "b", "transition": {"kind": "cut"}}, "allow_empty": True},
               {"id": "three", "text": "", "duration": 5}]
        rc, rep, out = check(small("empty overrun", js, seg), "--page-only")
        ms = findings(rep, "empty")
        self.assertTrue(ms, out)
        self.assertGreater(ms[0]["t"], 6.5, ms)
        self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main()
