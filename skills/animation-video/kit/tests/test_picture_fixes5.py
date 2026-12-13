"""Fix round 5 (2026-12-11): two findings from building a real film (erklaerfilm-skill), one test each.
No paid services.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import os
import subprocess
import unittest

from test_picture_helper import BASE, check, findings, scene, small

# frame-filling canvas (640×360 like the stage of small), filled opaque; marked or not
FULL = ("const c = document.createElement('canvas'); c.width = 640; c.height = 360; {mark}"
        " c.style.cssText = 'position:absolute; left:0; top:0; width:640px; height:360px'; root.append(c);"
        " const g = c.getContext('2d'); g.fillStyle = '#c33'; g.fillRect(0, 0, 640, 360);")


class CanvasFillingTheFrame(unittest.TestCase):
    """Finding 1: a canvas marked as canvas-content stays content, even if it fills the whole frame; if only it keeps
    the frame from being empty, the check reports canvas_only (review 07: otherwise an undrawn canvas would silently be green)."""

    def test_marked_frame_filling_canvas_is_content_with_warning(self):
        # no empty error, but the warning canvas_only: nobody checks whether the canvas shows anything
        js = scene(FULL.format(mark="c.dataset.check = 'canvas-content';"))
        rc, rep, out = check(small("canvas filling marked", js), "--page-only")
        self.assertEqual(findings(rep, "empty_first_frame") + findings(rep, "empty"), [], out)
        ms = findings(rep, "canvas_only", "warning")
        self.assertEqual([(m["element"], m["value"]) for m in ms], [("0 to 2 s", "60 frames only marked canvas")], out)
        self.assertIn("nobody checks", out)
        self.assertEqual(rc, 0, out)

    def test_canvas_with_further_content_without_warning(self):
        js = scene(FULL.format(mark="c.dataset.check = 'canvas-content';") +
                   " const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);")
        rc, rep, out = check(small("canvas filling with text", js), "--page-only")
        self.assertEqual(findings(rep, "canvas_only", "warning") + findings(rep, "empty"), [], out)
        self.assertEqual(rc, 0, out)

    def test_frame_filling_div_is_background(self):
        # counter-check of the full-area condition itself: an opaque frame-filling div alone is no content
        js = scene("const f = api.el('div'); f.style.cssText = 'position:absolute; left:0; top:0; width:640px; height:360px; background:#c33'; root.append(f);")
        rc, rep, out = check(small("div filling", js), "--page-only")
        self.assertTrue(findings(rep, "empty_first_frame"), out)
        self.assertTrue(findings(rep, "empty"), out)
        self.assertEqual(rc, 1, out)

    def test_unmarked_frame_filling_canvas_stays_empty(self):
        # counter-check: a canvas as background (grain, gradient) does not fill a frame without the mark
        rc, rep, out = check(small("canvas filling unmarked", scene(FULL.format(mark=""))), "--page-only")
        self.assertTrue(findings(rep, "empty_first_frame"), out)
        self.assertTrue(findings(rep, "empty"), out)
        self.assertEqual(rc, 1, out)


TEXT_FROM_FRAME_1 = ("const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial';"
                     " root.append(e); api.everyFrame(t => { const n = Math.round(t * 30); e.style.opacity = n < {from} ? '0' : '1'; return n; });")
OVER = ("const c = api.el({tag}); {content} c.style.cssText = 'position:absolute; left:{x}px; top:{x}px; width:{w}px; height:{h}px; font:20px Arial';"
        " api.overlay.append(c); api.move(c, {{ opacity: [[0, 1], [2, 1]] }});")


class FirstFrameAndFilmEnd(unittest.TestCase):
    """Review 09: frame 0 sees the same roots as the scene check (escaped elements) and evaluates 'canvas';
    frame counts are capped at the output frame count when the film length is not a multiple of a frame."""

    def test_canvas_on_film_layer_in_frame_0_warns(self):
        js = (scene(TEXT_FROM_FRAME_1.replace("{from}", "1")) +
              "Engine.layer('under', (root, api) => { const c = document.createElement('canvas'); c.width = 640; c.height = 360;"
              " c.dataset.check = 'canvas-content'; c.style.cssText = 'position:absolute; left:0; top:0; width:640px; height:360px'; root.append(c); });\n")
        rc, rep, out = check(small("canvas film layer frame 0", js), "--page-only")
        self.assertEqual(findings(rep, "empty_first_frame"), [], out)
        ms = findings(rep, "canvas_only", "warning")
        self.assertEqual([(m["element"], m["value"]) for m in ms], [("0 to 0.03 s", "1 frames only marked canvas")], out)

    def test_canvas_in_overlay_counted_once(self):
        js = scene(OVER.format(tag="'canvas'", content="c.width = 640; c.height = 360; c.dataset.check = 'canvas-content';", x=0, w=640, h=360))
        rc, rep, out = check(small("canvas overlay frame 0", js), "--page-only")
        self.assertEqual(findings(rep, "empty_first_frame") + findings(rep, "empty"), [], out)
        ms = findings(rep, "canvas_only", "warning")
        self.assertEqual([(m["element"], m["value"]) for m in ms], [("0 to 2 s", "60 frames only marked canvas")], out)

    def test_text_in_overlay_is_content_in_frame_0(self):
        js = scene(OVER.format(tag="'div', 'test', 'Title'", content="", x=100, w=200, h=40))
        rc, rep, out = check(small("text overlay frame 0", js), "--page-only")
        self.assertEqual(findings(rep, "empty_first_frame") + findings(rep, "canvas_only", "warning"), [], out)
        self.assertEqual(rc, 0, out)

    def test_film_end_off_the_frame_grid_canvas_only(self):
        # 2.01 s at 30 fps: 60 output frames, not 61
        js = scene(FULL.format(mark="c.dataset.check = 'canvas-content';"))
        seg = [{"id": "a", "text": "", "duration": 2.01, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("canvas 2.01 s", js, seg), "--page-only")
        self.assertEqual([m["value"] for m in findings(rep, "canvas_only", "warning")], ["60 frames only marked canvas"], out)

    def test_film_end_off_the_frame_grid_empty(self):
        # text in frames 0 to 14, then empty until the last output frame 59: 45 empty frames, so no error
        js = scene(TEXT_FROM_FRAME_1.replace("n < {from} ? '0' : '1'", "n < 15 ? '1' : '0'"))
        seg = [{"id": "a", "text": "", "duration": 2.01, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("empty 2.01 s", js, seg), "--page-only")
        # first prove that the check ran (rc is no use: the short title display triggers reading_time)
        self.assertIsNotNone(rep, out)
        self.assertEqual((rep["samples"], rep["every_frame"]), (60, True), out)
        self.assertEqual(findings(rep, "empty"), [], out)


class WithoutGpu(unittest.TestCase):
    """Finding 2: render.mjs starts Chromium with --disable-gpu. With GPU the pixel image of scaled canvases with
    gradients depended on what the page had rendered before (film erklaerfilm-skill: 13 of 16 determinism frames,
    up to 82 steps). On this machine it happens only occasionally (sample with 12 canvases under a camera move, 1080p:
    without the switch 4 of 12 runs red, with it 0 of 5), so in no small scene reliably. Weaker evidence:
    the test reads the actual launch line of Chromium from the Playwright log (DEBUG=pw:browser) and only guards
    against removing the switch; it does not show that the switch fixes the difference."""

    def test_chromium_starts_without_gpu(self):
        p = small("without gpu", scene(""))
        (p / "page.html").write_text("<!DOCTYPE html><p>x</p>", encoding="utf-8")
        env = dict(os.environ, DEBUG="pw:browser")
        r = subprocess.run(["node", str(BASE / "tools" / "render" / "render.mjs"), "-", "-", "shot", str(p / "page.html"),
                            str(p / "out" / "page.png"), "64", "64"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=300, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        start = [z for z in (r.stdout + r.stderr).splitlines() if "<launching>" in z]
        self.assertEqual(len(start), 1, r.stderr)
        self.assertIn("--disable-gpu", start[0].split())


if __name__ == "__main__":
    unittest.main()
