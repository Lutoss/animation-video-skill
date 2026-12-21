"""Share of the running time in which the picture stands still (2026-12-21): the final check reads the holds of the
finished MP4 from FFmpeg's freezedetect (0.5 s or more) and warns from a quarter of the running time. Why: of two films
built from one brief, the one judged boring and sterile stood still for 55 % of its running time, the one found much more
gripping for 2 %. A series and the template's sample film are measured without the warning; a reason under the check
name "standing_still" switches the warning off, the name "still" (one stretch over 3 s in the page check) does not.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import unittest

from test_picture_balance import kit_film
from test_picture_helper import FILM, py, scene, small, variant

TEXT = ("const t = api.el('div', '', 'A picture that is held'); "
        "t.style.cssText = 'position:absolute;left:60px;top:150px;font-size:30px'; root.appendChild(t); ")
# a black box that crosses the frame, about 3 px per frame: far above the noise freezedetect allows
BOX = TEXT + ("const b = api.el('div', '', ''); "
              "b.style.cssText = 'position:absolute;left:60px;top:220px;width:120px;height:100px;background:#000000'; root.appendChild(b); ")
MOVE = BOX + "api.everyFrame(t => { const x = Math.round((t % 4) * 100); b.style.transform = 'translateX(' + x + 'px)'; return 'x' + x; });"


def stepped(x_of_frame):
    """the box at x = x_of_frame(n) for frame n (JavaScript expression in n)"""
    return BOX + ("api.everyFrame(t => { const n = Math.round(t * 30); const x = " + x_of_frame + "; "
                  "b.style.transform = 'translateX(' + x + 'px)'; return 'x' + x; });")


def long(n=8):
    return [{"id": "a", "text": "", "duration": n, "allow_still": True, "scene": {"kind": "a"}}]


def run(p, command="render", *extra):
    r = py(FILM, "--project", p, command, *extra)
    m = json.loads((p / "out" / "_build" / "final_check.json").read_text(encoding="utf-8"))
    return r.returncode, m, r.stdout + r.stderr, (p / "out" / "review" / "report.md").read_text(encoding="utf-8")


class StandingStill(unittest.TestCase):
    def test_frozen_film_is_warned_in_render_check_and_report(self):
        p = small("still frozen", scene(TEXT), segments=long())
        rc, m, out, rep = run(p)
        st = m["measured"]["standing_still"]
        self.assertGreaterEqual(st["share"], 0.9, st)
        self.assertEqual((st["finding"], st["warning"]), (True, True), st)
        self.assertEqual(len(m["warnings"]), 1, m["warnings"])
        self.assertIn("WARNING Picture stands still for", out)
        self.assertIn("- WARNING: Picture stands still for", rep)
        self.assertEqual(rc, 0, out)                 # a warning, the build stays green
        rc, m, out, rep = run(p, "check")            # check with the existing MP4 says the same
        self.assertIn("WARNING Picture stands still for", out)
        self.assertEqual(m["measured"]["standing_still"]["share"], st["share"])
        self.assertEqual(rc, 0, out)

    def test_moving_film_has_no_hold(self):
        p = small("still moving", scene(MOVE), segments=long(4))
        rc, m, out, rep = run(p)
        st = m["measured"]["standing_still"]
        self.assertEqual((st["holds"], st["share"], st["warning"]), (0, 0.0, False), st)
        self.assertEqual(m["warnings"], [])
        self.assertNotIn("stands still", out)
        self.assertIn("Standing still (freezedetect, whole picture frozen for 0.5 s or more): 0 % of the running time", rep)
        self.assertEqual(rc, 0, out)

    def test_half_frozen_half_moving_is_measured_as_half(self):
        seg = [{"id": "a", "text": "", "duration": 4, "allow_still": True, "scene": {"kind": "a"}},
               {"id": "b", "text": "", "duration": 4, "allow_still": True, "scene": {"kind": "b", "transition": "cut"}}]
        p = small("still half", scene(TEXT) + scene(MOVE, "b"), segments=seg)
        rc, m, out, rep = run(p)
        st = m["measured"]["standing_still"]
        self.assertEqual((st["share"], st["holds"], st["seconds"], st["longest_s"]), (0.5, 1, 4.0, 4.0), st)
        self.assertEqual(m["measured"]["still_from_2s"], [[0.0, 4.0]], m["measured"])   # the old list keeps holds from 2 s
        self.assertEqual(rc, 0, out)

    def test_holds_under_half_a_second_do_not_count(self):
        # the box jumps every 10 frames: twelve holds of a third of a second and nothing longer
        p = small("still short holds", scene(stepped("Math.floor(n / 10) * 30")), segments=long(4))
        rc, m, out, rep = run(p)
        st = m["measured"]["standing_still"]
        self.assertEqual((st["holds"], st["share"], st["warning"]), (0, 0.0, False), st)
        self.assertEqual(m["measured"]["still_from_2s"], [])
        self.assertEqual(rc, 0, out)

    def test_hold_of_exactly_half_a_second_counts_at_the_start_and_at_the_end(self):
        # 2 s at 30 fps, 15 frozen frames: a quarter of the running time, so the warning is due. At the end of the film
        # freezedetect sees only 14 frame distances and reported nothing (Codex review 17)
        for name, x in (("start", "Math.max(0, n - 14) * 6"), ("end", "Math.min(n, 45) * 6")):
            with self.subTest(name):
                p = small(f"still half second {name}", scene(stepped(x)), segments=long(2))
                rc, m, out, rep = run(p)
                st = m["measured"]["standing_still"]
                self.assertEqual((st["holds"], st["seconds"], st["share"], st["warning"]), (1, 0.5, 0.25, True), st)
                self.assertEqual(m["measured"]["still_from_2s"], [])
                self.assertEqual(rc, 0, out)

    def test_a_quarter_is_a_quarter_at_lengths_that_do_not_round_evenly(self):
        # 16 of 64 frames at the end and 17 of 68 at the start are exactly a quarter; counted in rounded seconds they came
        # out a hair under it and the warning was missing (Codex review 17, round 2)
        for name, total, x in (("16 of 64 end", 64, "Math.min(n, 48) * 6"), ("17 of 68 start", 68, "Math.max(0, n - 16) * 6")):
            with self.subTest(name):
                p = small(f"still quarter {name}", scene(stepped(x)), segments=long(total / 30))
                rc, m, out, rep = run(p)
                st = m["measured"]["standing_still"]
                self.assertEqual((st["holds"], st["frames"], st["of_frames"], st["share"], st["warning"]), (1, total // 4, total, 0.25, True), st)

    def test_at_25_frames_per_second_twelve_frames_are_no_hold(self):
        # 12 frames at 25 fps are 0.48 s; a tolerance of half a frame counted them (Codex review 17, round 2)
        js = BOX + ("api.everyFrame(t => { const x = Math.floor(Math.round(t * 25) / 12) * 30; "
                    "b.style.transform = 'translateX(' + x + 'px)'; return 'x' + x; });")
        p = small("still 25 fps", scene(js), segments=long(4), header={"fps": 25})
        rc, m, out, rep = run(p)
        st = m["measured"]["standing_still"]
        self.assertEqual((st["from_frames"], st["holds"], st["share"], st["warning"]), (13, 0, 0.0, False), st)
        self.assertEqual(rc, 0, out)

    def test_hold_to_the_end_of_the_film_is_in_the_list_from_two_seconds(self):
        # the box moves for one second and then stands for exactly two, to the last frame
        p = small("still two seconds end", scene(stepped("Math.min(n, 30) * 6")), segments=long(3))
        rc, m, out, rep = run(p)
        self.assertEqual(m["measured"]["still_from_2s"], [[1.0, 3.0]], m["measured"])
        self.assertEqual(m["measured"]["standing_still"]["seconds"], 2.0)

    def test_reason_switches_the_warning_off_and_stays_in_the_report(self):
        p = small("still intended", scene(TEXT), segments=long(4), header={"checks": {"off": {"standing_still": "a poster that is held"}}})
        rc, m, out, rep = run(p)
        st = m["measured"]["standing_still"]
        self.assertEqual((st["finding"], st["warning"], st["disabled"]), (True, False, "a poster that is held"), st)
        self.assertNotIn("WARNING Picture stands still", out)
        self.assertIn("Warning switched off; reason: a poster that is held", rep)

    def test_sample_film_of_the_template_is_measured_but_not_warned(self):
        v = variant("still template")
        rc, m, out, rep = run(v)
        st = m["measured"]["standing_still"]
        self.assertEqual((st["finding"], st["warning"], st.get("sample_film")), (True, False, True), st)
        self.assertNotIn("WARNING Picture stands still", out)
        self.assertIn("No warning for the template's sample film", rep)
        self.assertEqual(rc, 0, out)


class StandingStillMeasure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.film = kit_film()

    def of(self, holds, frames=300, fps=30, header=None, **kw):
        """holds in frames [first frozen, first after]; by default a film of 10 s at 30 fps"""
        return self.film.standing_still(holds, frames, fps, header or {}, **kw)

    def test_warns_from_a_quarter_of_the_running_time(self):
        self.assertEqual(self.of([[0, 75]])["warning"], True)
        self.assertEqual(self.of([[0, 30], [120, 165]])["warning"], True)       # holds add up
        b = self.of([[0, 72]])
        self.assertEqual((b["finding"], b["warning"], b["share"], b["holds"], b["longest_s"]), (False, False, 0.24, 1, 2.4))

    def test_judged_on_the_frames_not_on_the_rounded_share(self):
        b = self.of([[0, 24996]], frames=100000, fps=10000)      # 2.4996 s of 10 s
        self.assertEqual((b["share"], b["finding"]), (0.25, False))

    def test_exactly_a_quarter_is_a_finding(self):
        # both cases of Codex review 17: three holds of 15 frames in 180, and three of 16 in 192 (in seconds 1.599999 of 6.4)
        self.assertEqual(self.of([[33, 48], [69, 84], [108, 123]], frames=180)["warning"], True)
        b = self.of([[0, 16], [60, 76], [120, 136]], frames=192)
        self.assertEqual((b["frames"], b["share"], b["finding"], b["warning"]), (48, 0.25, True, True))

    def test_a_hold_counts_from_half_a_second_in_whole_frames(self):
        self.assertEqual(self.of([[0, 14], [20, 34], [40, 54]])["holds"], 0)                       # 30 fps: 14 frames are 0.47 s
        self.assertEqual(self.of([[0, 15]])["holds"], 1)
        self.assertEqual(self.of([[i * 12, i * 12 + 12] for i in range(8)], frames=96, fps=25)["holds"], 0)   # 25 fps: 12 frames are 0.48 s
        b = self.of([[i * 13, i * 13 + 13] for i in range(7)], frames=96, fps=25)
        self.assertEqual((b["from_frames"], b["holds"], b["frames"], b["warning"]), (13, 7, 91, True))

    def test_no_holds_and_no_length(self):
        self.assertEqual(self.of([])["share"], 0.0)
        self.assertEqual(self.of([], frames=0)["finding"], False)

    def test_hold_is_cut_at_the_end_of_the_film(self):
        b = self.of([[270, 420]])
        self.assertEqual((b["seconds"], b["share"]), (1.0, 0.1))

    def test_only_a_text_is_a_reason(self):
        half = [[0, 150]]
        self.assertEqual(self.of(half, header={"checks": {"off": {"standing_still": True}}})["warning"], True)
        self.assertEqual(self.of(half, header={"checks": {"off": {"standing_still": "  "}}})["warning"], True)
        self.assertEqual(self.of(half, header={"checks": {"off": {"still": "end card"}}})["warning"], True)   # another check
        b = self.of(half, header={"checks": {"off": {"standing_still": "intended"}}})
        self.assertEqual((b["finding"], b["warning"], b["disabled"]), (True, False, "intended"))

    def test_series_and_sample_film_are_measured_without_the_warning(self):
        b = self.of([[0, 150]], header={"series": True})
        self.assertEqual((b["finding"], b["warning"], b.get("series")), (True, False, True))
        b = self.of([[0, 150]], sample_film=True)
        self.assertEqual((b["finding"], b["warning"], b.get("sample_film")), (True, False, True))
        self.assertNotIn("sample_film", self.of([[0, 30]], sample_film=True))   # below the threshold nothing is exempted


if __name__ == "__main__":
    unittest.main()
