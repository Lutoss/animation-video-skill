"""Balance: occupied area and centre of gravity (2026-12-21). In two of our own films the content sat at one side of the
frame in many stills and the rest stayed empty, while margins and overlap were green. film.py now measures one still per
second and warns when a quarter of them or more are sparse (less than half occupied) and off-centre (centre of gravity
15 % of the frame or more from the middle). The warning never changes the exit.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_picture_helper import FILM, KIT, TEST_DIR, base, py, scene, small

CARD = ("const c = api.el('div', '', 'Training, 30 minutes'); "
        "c.style.cssText = 'position:absolute;left:{x}px;top:{y}px;width:200px;padding:12px;background:#cfc6ec;font-size:24px'; "
        "root.appendChild(c); ")
SEG = [{"id": "a", "text": "", "duration": 8, "allow_still": True, "scene": {"kind": "a"}}]


def preview(p):
    r = py(FILM, "--project", p, "preview")
    f = p / "out" / "_build" / "balance.json"
    return r.returncode, json.loads(f.read_text(encoding="utf-8")), r.stdout + r.stderr, (p / "out" / "review" / "report.md").read_text(encoding="utf-8")


class Balance(unittest.TestCase):
    def test_card_in_the_corner_warns_and_exit_stays_green(self):
        p = small("balance corner", scene(CARD.format(x=40, y=40)), segments=SEG)
        rc, b, out, rep = preview(p)
        self.assertEqual((b["count"], b["lopsided"], b["share"], b["warning"]), (8, 8, 1.0, True), out)
        self.assertLess(b["frames"][0]["cx"], 0.35)          # the card stands in the upper left
        self.assertLess(b["frames"][0]["cy"], 0.35)
        self.assertIn("WARNING balance, 100% of the frames", out)
        self.assertIn("warning: balance, 100% of the frames", rep)
        self.assertEqual(rc, 0, out)                          # a warning, not an error

    def test_same_card_centred_does_not_warn(self):
        p = small("balance centred", scene(CARD.format(x=208, y=150)), segments=SEG)
        rc, b, out, rep = preview(p)
        self.assertEqual((b["count"], b["lopsided"], b["warning"]), (8, 0, False), out)
        self.assertLess(b["frames"][0]["offset"], 0.05)       # sparse, but centred: fine
        self.assertLess(b["frames"][0]["occupied"], 0.5)
        self.assertNotIn("WARNING balance", out)
        self.assertEqual(rc, 0, out)

    def test_large_flat_shape_is_content_not_ground(self):
        # a flat shape over 62.5 % of the frame (480 × 300 of 640 × 360, upper left): the ground is what reaches the frame
        # edge, so the shape is measured as the content and the frame is not sparse, whatever its centre of gravity
        js = scene("const c = api.el('div', '', 'Big'); c.style.cssText = 'position:absolute;left:0;top:0;box-sizing:border-box;"
                   "width:480px;height:300px;background:#cfc6ec;font-size:24px;padding:60px'; c.dataset.check = 'margin'; root.appendChild(c);")
        rc, b, out, rep = preview(small("balance full", js, segments=SEG))
        self.assertEqual(b["frames"][0]["occupied"], 0.667, out)   # 12 × 8 of 16 × 9 blocks: a block the shape half covers counts
        self.assertLess(b["frames"][0]["cx"], 0.42)           # the content is the shape in the upper left, not the strip beside it
        self.assertEqual((b["lopsided"], b["warning"]), (0, False), out)

    def test_switched_off_with_a_reason_shows_the_reason(self):
        p = small("balance off", scene(CARD.format(x=40, y=40)), segments=SEG,
                  header={"checks": {"off": {"balance": "the empty right side is the wall the shadow falls on"}}})
        rc, b, out, rep = preview(p)
        self.assertEqual(b["disabled"], "the empty right side is the wall the shadow falls on")
        self.assertEqual((b["finding"], b["warning"]), (True, False), out)   # measured, but no active warning for a program that reads the file
        self.assertNotIn("WARNING balance", out)
        self.assertIn("disabled: balance, 100% of the frames", rep)
        self.assertIn("reason: the empty right side is the wall the shadow falls on", rep)
        self.assertEqual(rc, 0, out)

    def test_series_is_measured_but_not_warned(self):
        p = small("balance series", scene(CARD.format(x=40, y=40)), segments=SEG, header={"series": True})
        rc, b, out, rep = preview(p)
        self.assertEqual((b["lopsided"], b["warning"], b.get("series")), (8, False, True), out)
        self.assertIn("No warning in a series", rep)

    def test_sample_film_of_the_template_is_measured_but_not_warned(self):
        rc, b, out, rep = preview(base())
        self.assertIn("style.css still carries the template's placeholder look", out)
        self.assertGreaterEqual(b["share"], 0.25, out)        # it would warn: its scenes build up from the left edge
        self.assertEqual((b["warning"], b.get("sample_film")), (False, True), out)
        self.assertIn("the sample film is not judged", rep)
        self.assertNotIn("WARNING balance", out)

    def test_command_balance_measures_a_finished_mp4(self):
        p = small("balance mp4", scene(CARD.format(x=40, y=40)), segments=SEG)
        r = py(FILM, "--project", p, "render", "--parts", "1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        build = json.loads((p / "out" / "build.json").read_text(encoding="utf-8"))
        self.assertEqual((build["balance"]["lopsided"], build["balance"]["warning"]), (8, True))
        js = p / "out" / "_build" / "balance_mp4.json"
        r = py(KIT / "film.py", "balance", p / "out" / "film.mp4", "--json", js)   # needs no project and no browser
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, out)
        b = json.loads(js.read_text(encoding="utf-8"))
        self.assertEqual((b["count"], b["lopsided"], b["warning"]), (8, 8, True), out)
        self.assertIn("WARNING balance, 100% of the frames", out)
        # the finished film is measured on the frames the project was measured on (the first version was half a second late)
        project = json.loads((p / "out" / "_build" / "balance.json").read_text(encoding="utf-8"))
        self.assertEqual([x["t"] for x in b["frames"]], [x["t"] for x in project["frames"]])
        self.assertEqual([x["t"] for x in b["frames"]], [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0])
        # --json pointed at the film must not replace the film with the values
        mp4 = p / "out" / "film.mp4"
        before = mp4.read_bytes()
        for target in (mp4, p / "out" / "FILM.MP4", p / "out" / "values.txt"):
            r = py(KIT / "film.py", "balance", mp4, "--json", target)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("nothing measured, nothing written", r.stderr)
        self.assertEqual(mp4.read_bytes(), before)
        self.assertFalse((p / "out" / "values.txt").exists())
        r = py(KIT / "film.py", "balance", p / "out" / "missing.mp4")
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing", r.stderr)


def kit_film():
    spec = importlib.util.spec_from_file_location("kit_film", KIT / "film.py")
    m = importlib.util.module_from_spec(spec)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True   # no __pycache__ in the kit
    try:
        spec.loader.exec_module(m)
    finally:
        sys.dont_write_bytecode = before
    return m


def frame(blocks=(), pixels=(), ground=(255, 255, 255), colour=(40, 40, 40)):
    """480 × 270 RGB frame: blocks = (column, row) of the 16 × 9 grid filled with colour; pixels = (x, y, value) single grey pixels"""
    f = bytearray(bytes(ground) * (480 * 270))
    for i, j in blocks:
        for y in range(j * 30, j * 30 + 30):
            o = (y * 480 + i * 30) * 3
            f[o:o + 90] = bytes(colour) * 30
    for x, y, v in pixels:
        o = (y * 480 + x) * 3
        f[o:o + 3] = bytes((v, v, v))
    return bytes(f)


CORNER = frame([(0, 0), (1, 0), (0, 1), (1, 1)])
CENTRE = frame([(7, 4), (8, 4)])


class BalanceMeasure(unittest.TestCase):
    """the measure itself on synthetic frames, without a browser"""
    @classmethod
    def setUpClass(cls):
        cls.film = kit_film()

    def of(self, frames):
        return self.film.balance_of(frames, [{"t": i} for i in range(len(frames))], "frames")

    def test_a_quarter_of_the_frames_is_the_threshold(self):
        one, two = self.of([CORNER] + [CENTRE] * 7), self.of([CORNER] * 2 + [CENTRE] * 6)
        self.assertEqual((one["lopsided"], one["share"], one["finding"], one["warning"]), (1, 0.125, False, False))
        self.assertEqual((two["lopsided"], two["share"], two["finding"], two["warning"]), (2, 0.25, True, True))

    def test_under_four_frames_there_is_no_finding(self):
        b = self.of([CORNER] * 3)
        self.assertEqual((b["count"], b["lopsided"], b["finding"]), (3, 3, False))
        self.assertTrue(self.of([CORNER] * 4)["finding"])

    def test_a_block_is_occupied_from_two_percent_of_pixels_more_than_24_steps_off(self):
        px = lambda n, v: [(210 + k % 30, 120 + k // 30, v) for k in range(n)]     # inside block (7, 4)
        self.assertEqual(self.film.frame_use(frame(pixels=px(17, 230)))["occupied"], 0.0)      # 17 of 900 pixels: under 2 %
        self.assertEqual(self.film.frame_use(frame(pixels=px(18, 231)))["occupied"], 0.0)      # 24 steps: not more than 24
        self.assertEqual(self.film.frame_use(frame(pixels=px(18, 230)))["occupied"], 1 / 144)  # 18 pixels, 25 steps

    def test_empty_frame_is_centred_and_not_counted(self):
        self.assertEqual(self.film.frame_use(frame()), {"occupied": 0.0, "cx": 0.5, "cy": 0.5, "offset": 0.0})

    def test_frame_is_judged_before_rounding(self):
        # 19 blocks, column sum 97, rows around the middle: offset 0.14967, shown as 0.15, but under the threshold
        blocks = [(i, 4) for i in range(11)] + [(i, j) for j in (3, 5) for i in (3, 4, 6, 8)]
        b = self.of([frame(blocks)])
        self.assertEqual((b["frames"][0]["offset"], b["frames"][0]["cy"], b["frames"][0]["lopsided"]), (0.15, 0.5, False))

    def test_grid_of_frames_is_the_same_for_project_and_mp4(self):
        g = self.film.balance_frames
        self.assertEqual(g(300, 30), (list(range(0, 300, 30)), 30))   # 10 s: frame 0, then every second
        self.assertEqual(g(96, 30, 1.0), ([0, 30, 60, 90], 30))
        self.assertEqual(g(96, 30), (list(range(0, 96, 12)), 12))     # 3.2 s is a short film: 8 frames
        self.assertEqual(g(96, 30, 0.7), ([0, 21, 42, 63, 84], 21))
        self.assertEqual(g(12, 30), ([0, 2, 4, 6, 8, 10], 2))         # 0.4 s: an eighth of the length, in whole frames
        self.assertEqual(g(3, 30), ([0, 1, 2], 1))                    # never a frame before 0 or after the last
        self.assertEqual(g(0, 30), ([0], 1))
        self.assertEqual(g(9000, 30)[0][-1], 8970)                    # 5 minutes: 300 frames, the last one inside the film
        self.assertEqual(g(300, 30, 1e308), ([0], 300))               # a huge distance: the first frame, no overflow

    def test_failed_measurement_is_reported_and_does_not_abort(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "out" / "_build").mkdir(parents=True)
            js = p / "out" / "_build" / "balance.json"
            js.write_text(json.dumps({"warning": False, "count": 8}), encoding="utf-8")       # values of an earlier run
            kf = {"frames": [{"t": 0.0, "scene": "a", "file": str(p / "b_000000.png"), "scale": 1, "every": 1.0}],
                  "done": str(p / "_done.json"), "token": "this run"}
            # a still of an earlier run lies there, the renderer has not reported this run as complete: nothing is measured
            (p / "b_000000.png").write_bytes(b"old still")
            (p / "_done.json").write_text(json.dumps({"token": "earlier run", "count": 1}), encoding="utf-8")
            stale = self.film.balance(p, {}, kf)
            self.assertIn("did not report the stills of this run as complete", stale["failed"])
            self.assertEqual(json.loads(js.read_text(encoding="utf-8")), stale)                  # the old values are gone
            # reported as complete, but the still is missing
            (p / "_done.json").write_text(json.dumps({"token": "this run", "count": 1}), encoding="utf-8")
            kf["frames"][0]["file"] = str(p / "missing.png")
            b = self.film.balance(p, {}, kf)
        self.assertIn("1 of 1 stills missing", b["failed"])
        self.assertEqual(len(self.film.balance_lines(b)), 1)
        self.assertIn("Balance: not measured", self.film.balance_lines(b)[0])


class BalanceGrid(unittest.TestCase):
    def test_mp4_is_measured_on_the_frames_of_the_project(self):
        # the card stands in the corner only in the first quarter second, then in the middle: frame 0 sees the corner,
        # a measurement that starts half a second late (the first version) would not
        js = scene("const c = api.el('div', '', 'Training, 30 minutes'); "
                   "c.style.cssText = 'position:absolute;width:200px;padding:12px;background:#cfc6ec;font-size:24px'; root.appendChild(c); "
                   "api.everyFrame(t => { c.style.left = (t < 0.25 ? 40 : 208) + 'px'; c.style.top = (t < 0.25 ? 40 : 150) + 'px'; return c.style.left; });")
        p = small("balance grid", js, segments=SEG)
        r = py(FILM, "--project", p, "render", "--parts", "1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        project = json.loads((p / "out" / "_build" / "balance.json").read_text(encoding="utf-8"))
        out = p / "out" / "_build" / "balance_mp4.json"
        r = py(KIT / "film.py", "balance", p / "out" / "film.mp4", "--json", out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        mp4 = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual([x["lopsided"] for x in project["frames"]], [True] + [False] * 7)
        self.assertEqual([(x["t"], x["lopsided"]) for x in mp4["frames"]], [(x["t"], x["lopsided"]) for x in project["frames"]])

    def lavfi(self, name, *args):
        """small test film from ffmpeg's own sources, in the test folder"""
        f = TEST_DIR / "balance films" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", *args, "-pix_fmt", "yuv420p", str(f)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return f

    def test_variable_frame_rate_is_refused(self):
        # 3 s at 10 fps, then 3 s at 30 fps: every n-th frame would not be every n-th second
        f = self.lavfi("vfr.mp4", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=10:d=3", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=3",
                       "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-fps_mode", "vfr")
        r = py(KIT / "film.py", "balance", f)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("variable frame rate", r.stderr)
        self.assertIn("nothing measured", r.stderr)
        # one gap is enough: 40 s at 30 fps with frames 30 to 44 dropped and the time stamps kept. The average rate is
        # 29.6 fps, within two percent of 30, so only the time stamps show the gap
        f = self.lavfi("gap.mp4", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=40", "-vf", "select='lt(n\\,30)+gt(n\\,44)'", "-fps_mode", "passthrough")
        r = py(KIT / "film.py", "balance", f)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("variable frame rate", r.stderr)
        # many small steps add up: every 50th distance is 13 ms longer than the others, each one within half a frame of
        # the usual distance, and the last of 240 frames stands 53 ms late (Codex review 17: the verdict changed). As
        # Matroska, because there ffprobe reports base and average rate as 30 and only the time stamps show the drift
        # (as MP4 it reports a base rate of 150, which the comparison of the two rates already refused)
        f = self.lavfi("drift.mkv", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=8", "-vf", "settb=1/30000,setpts=N*1000+floor(N/50)*400",
                       "-fps_mode", "passthrough", "-enc_time_base", "1/30000")
        r = py(KIT / "film.py", "balance", f)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("variable frame rate", r.stderr)
        # two stamps that move against each other: frame 179 comes 0.4 of a frame early, frame 180 0.4 late. Both are
        # within half a frame of the grid, and the frame shown at 6 s is 179, not 180 (Codex review 17, round 2)
        f = self.lavfi("opposite.mkv", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=8", "-vf",
                       "settb=1/30000,setpts=N*1000-400*eq(N\\,179)+400*eq(N\\,180)", "-fps_mode", "passthrough", "-enc_time_base", "1/30000")
        r = py(KIT / "film.py", "balance", f)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("variable frame rate", r.stderr)
        # the same with one tick each: a frame is 4 ticks of 1/120 s, frame 179 comes one tick early and frame 180 one
        # late, 50 ms apart instead of 33 (Codex review 17, round 3); and in Matroska, where a frame is 33 1/3 ticks of a
        # millisecond and rounding alone already moves every stamp by up to half a tick
        for name, args in (("tick120.mp4", ["-vf", "settb=1/120,setpts=N*4-eq(N\\,179)+eq(N\\,180)", "-fps_mode", "passthrough",
                                            "-enc_time_base", "1/120", "-video_track_timescale", "120"]),
                           ("tick1000.mkv", ["-vf", "settb=1/1000,setpts=round(N*1000/30)-eq(N\\,179)+eq(N\\,180)", "-fps_mode", "passthrough",
                                             "-enc_time_base", "1/1000"])):
            f = self.lavfi(name, "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=8", *args)
            r = py(KIT / "film.py", "balance", f)
            self.assertEqual(r.returncode, 1, name + r.stdout + r.stderr)
            self.assertIn("variable frame rate", r.stderr)
        # a film at a constant rate is measured, also where the container rounds the stamps to milliseconds (Matroska)
        f = self.lavfi("plain.mkv", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=8")
        r = py(KIT / "film.py", "balance", f)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # a film at a constant rate that is not a whole number is measured, also where the container rounds the stamps
        # to milliseconds (Matroska)
        for name in ("ntsc.mp4", "ntsc.mkv"):
            f = self.lavfi(name, "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30000/1001:d=4")
            r = py(KIT / "film.py", "balance", f)
            self.assertEqual(r.returncode, 0, name + r.stdout + r.stderr)

    def test_first_video_stream_is_the_one_measured(self):
        # stream 0: a black box in the upper left corner; stream 1: plain white and marked as default, the one ffmpeg would
        # pick by itself, while ffprobe describes stream 0
        f = self.lavfi("two streams.mp4", "-f", "lavfi", "-i", "color=c=white:s=160x90:r=30:d=4,drawbox=x=0:y=0:w=40:h=30:color=black:t=fill",
                       "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=4", "-map", "0:v", "-map", "1:v",
                       "-disposition:v:0", "0", "-disposition:v:1", "default")
        out = f.with_suffix(".json")
        r = py(KIT / "film.py", "balance", f, "--json", out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        b = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual((b["count"], b["lopsided"]), (8, 8), r.stdout)           # 4 s: 8 frames, each with the box in the corner
        self.assertEqual(b["frames"][-1]["t"], 3.5)

    def test_every_must_be_a_usable_number(self):
        for bad in ("inf", "0", "-1", "nan"):
            r = py(KIT / "film.py", "balance", KIT / "film.py", "--every", bad)
            self.assertEqual(r.returncode, 1, bad + r.stdout + r.stderr)
            self.assertIn("--every must be a number of seconds above 0", r.stderr, bad)


class BalanceReason(unittest.TestCase):
    def test_true_is_not_a_reason(self):
        p = small("balance off true", scene(CARD.format(x=40, y=40)), segments=SEG, header={"checks": {"off": {"balance": True}}})
        r = py(FILM, "--project", p, "preview")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("checks.off.balance: reason missing", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
