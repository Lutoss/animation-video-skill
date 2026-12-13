"""Every check turns red on a damage built in for it (the green counter-check on the template is in test_picture_template.py).

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import unittest

from test_picture_helper import check, findings, set_aside, variant

NOTHING = "Engine.kind('nothing', () => {});   // damage: scene without content"


class Damage(unittest.TestCase):
    def red(self, name, check_name, **damage):
        rc, rep, out = check(variant(name, **damage), "--page-only")
        self.assertIsNotNone(rep, out)
        ms = findings(rep, check_name)
        self.assertTrue(ms, f"{check_name} stayed green:\n{out}")
        self.assertEqual(rc, 1, out)
        m = ms[0]
        for k in ("t", "scene", "element", "value", "threshold"):
            self.assertIn(k, m)                    # every finding names time, element and the violated threshold
        return m, rep

    def test_text_out_of_frame(self):
        m, _ = self.red("margin", "margin", replace={"scenes.js": [("title.style.cssText = `left:${0.083 * W}px;", "title.style.cssText = `left:${-0.1 * W}px;")]})
        self.assertEqual(m["scene"], "opening")
        self.assertIn("Motion", m["element"])

    def test_overlap(self):
        m, _ = self.red("overlap", "overlap", replace={"scenes.js": [
            ("sentence.style.cssText = `left:${0.083 * W}px; top:${0.80 * H}px;", "sentence.style.cssText = `left:${0.083 * W}px; top:${0.17 * H + 0.13 * K}px;")]})
        self.assertEqual(m["scene"], "line")
        self.assertIn("frames per second", m["element"])

    def test_font_too_small(self):
        m, rep = self.red("font size", "font_size", replace={"style.css": [("--fs-small: calc(var(--short) * 0.042);", "--fs-small: calc(var(--short) * 0.015);")]})
        self.assertEqual(m["value"], "16.2 px")
        self.assertEqual(rep["thresholds"]["min_font_px"], 28.08)

    def test_missing_font(self):
        m, _ = self.red("font missing", "fallback_font", replace={"style.css": [('--font: "Instrument Sans";', '--font: "No Such Sans", Arial;')]})
        self.assertIn("No Such Sans", m["value"])

    def test_single_character_missing(self):
        def edit(d):
            d["segments"][1]["scene"]["content"]["names"][2] = "Line 漢"
        m, _ = self.red("character missing", "fallback_font", script=edit)
        self.assertIn("U+6F22", m["value"])
        self.assertIn("Line 漢", m["element"])

    def test_font_file_missing(self):
        css = '@font-face { font-family: "File Missing"; src: url("assets/fonts/does-not-exist.woff2") format("woff2"); }\n.hero { font-family: "File Missing"; }'
        self.red("font file", "font_file", append={"style.css": css})

    def test_idle_in_scene(self):
        def edit(d):
            d["segments"].insert(2, {"id": "gap", "text": "", "duration": 2.5, "pause_before": 2.3, "scene": {"kind": "nothing", "transition": "fade"}})
        m, _ = self.red("empty", "empty", script=edit, append={"scenes.js": NOTHING})
        self.assertEqual(m["scene"], "gap")

    def test_idle_allowed_with_reason(self):
        def edit(d):
            d["segments"].insert(2, {"id": "gap", "text": "", "duration": 2.5, "pause_before": 2.3, "allow_empty": True, "scene": {"kind": "nothing", "transition": "fade"}})
        rc, rep, out = check(variant("empty allowed", script=edit, append={"scenes.js": NOTHING}), "--page-only")
        self.assertEqual(findings(rep, "empty"), [], out)
        self.assertEqual(rc, 0, out)

    def test_first_frame_empty(self):
        def edit(d):
            d["segments"].insert(0, {"id": "intro", "text": "", "duration": 0.8, "scene": {"kind": "nothing"}})
            d["segments"][1]["scene"]["transition"] = "fade"
        m, _ = self.red("first frame", "empty_first_frame", script=edit, append={"scenes.js": NOTHING},
                        replace={"scenes.js": [("api.progress(-0.25,", "api.progress(0.6,")]})
        self.assertEqual(m["t"], 0)

    def test_standstill_is_warning(self):
        def edit(d):
            d["lead_out"] = 6.0                   # text sets the length; duration only applies with text ""
        # without the breathing of the leitmotif at the end, the frame stands still after the closing sentence
        rc, rep, out = check(variant("still", script=edit, replace={"scenes.js": [("1 + 0.1 * Math.sin", "1 + 0 * Math.sin")]}), "--page-only")
        ms = findings(rep, "still", "warning")
        self.assertTrue(ms, out)
        self.assertGreater(float(ms[0]["value"].split()[0]), 3.0)
        self.assertEqual(rc, 0, out)              # warnings do not abort

    def test_reading_time_too_short(self):
        m, _ = self.red("reading time", "reading_time", replace={"scenes.js": [(
            "for (const e of [kicker, title, sub]) ",
            "api.exit(sub, 'visible+1.3', 'fade', { duration: 0.35 });\n  for (const e of [kicker, title]) ")]})
        self.assertIn("Arrive", m["element"])
        self.assertIn("1.4 s", m["threshold"])

    def test_too_many_words_is_warning(self):
        many = ("api.enter(sentence, 'sentence', 'lines', { kind: 'mask' });\n  const many = api.el('div', 'small', '" + " ".join(["Word"] * 30) + "');"
                " many.dataset.check = 'free'; many.style.cssText = `left:${0.5 * W}px; top:${0.3 * H}px; width:${0.4 * W}px;`;"
                " root.appendChild(many);")
        rc, rep, out = check(variant("words", replace={"scenes.js": [("api.enter(sentence, 'sentence', 'lines', { kind: 'mask' });", many)]}), "--page-only")
        ms = findings(rep, "words", "warning")
        self.assertTrue(ms, out)
        self.assertIn("line", [m["scene"] for m in ms], out)   # in the transition before, the sample still counts to the old scene
        self.assertEqual(rc, 0, out)              # a warning does not abort

    def test_leftover_of_the_old_scene(self):
        rest = ("const rest = api.el('div', 'text', 'Forgotten'); rest.style.cssText = `left:${0.6 * W}px; top:${0.3 * H}px;`;\n"
                "  api.overlay.appendChild(rest); api.enter(rest, 'visible+0.2');\n  // the camera arrives and stands")
        m, _ = self.red("leftover", "leftover", replace={"scenes.js": [("  // the camera arrives and stands", rest)]})
        self.assertEqual(m["scene"], "shapes")
        self.assertIn("Forgotten", m["element"])

    def test_determinism(self):
        random = "api.enter(sentence, 'sentence', 'lines', { kind: 'mask' });\n  api.everyFrame(() => { number.style.letterSpacing = (Math.random() * 0.05).toFixed(3) + 'em'; });"
        v = variant("random", replace={"scenes.js": [("api.enter(sentence, 'sentence', 'lines', { kind: 'mask' });", random)]})
        set_aside(v / "out" / "_build" / "determinism.json")
        rc, rep, out = check(v)
        det = json.loads((v / "out" / "_build" / "determinism.json").read_text(encoding="utf-8"))
        self.assertFalse(det["equal"], out)
        self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main()
