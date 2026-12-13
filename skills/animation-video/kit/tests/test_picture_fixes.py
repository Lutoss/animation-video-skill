"""Fix round 1 (2026-12-06): per fixed finding of the cross-check and the field test one test that is red without the
fix. Small projects (640×360) under the test folder, no paid services.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import os
import shutil
import subprocess
import unittest

from test_picture_helper import BASE, FILM, KIT, TEST_DIR, base, check, findings, py, scene, set_aside, small

RENDER = BASE / "tools" / "render" / "render.mjs"
SOUND = BASE / "tools" / "sound" / "sound.py"
TEXT = "const text = api.el('div', 'test', 'Readable'); text.style.cssText = 'position:absolute; top:80px; left:100px'; root.append(text);"


def node(*args):
    return subprocess.run(["node", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def read(p, f):
    return json.loads((p / f).read_text(encoding="utf-8"))


def gray_max(png):
    """brightest gray value of a PNG (via ffmpeg, without further Python packages)"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True)
    return max(r.stdout)


class Sampling(unittest.TestCase):
    """Point 6: every frame in render/check; transition exception only for the two scenes involved."""

    def test_text_outside_for_a_single_frame(self):
        js = scene(TEXT + "api.everyFrame(t => { text.style.left = (Math.round(t * 30) === 1 ? -150 : 100) + 'px'; return text.style.left; });")
        rc, rep, out = check(small("excursion", js), "--page-only")
        ms = findings(rep, "margin")
        self.assertTrue(ms, out)
        self.assertAlmostEqual(ms[0]["t"], 1 / 30, places=2)
        self.assertEqual(rc, 1, out)

    def test_film_layer_jumps_out_during_fade(self):
        js = scene("const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);") + \
            ("Engine.layer('over', (root, api) => { const e = api.el('div', 'test', 'Logo'); e.style.cssText = 'position:absolute; left:200px; top:160px';"
             " root.append(e); api.everyFrame(t => { e.style.left = t > 1.8 && t < 2.2 ? '-100px' : '200px'; return e.style.left; }); });")
        seg = [{"id": "s0", "text": "", "duration": 2, "scene": {"kind": "a"}},
               {"id": "s1", "text": "", "duration": 2, "scene": {"kind": "a", "transition": {"kind": "fade", "duration": 0.8}}}]
        rc, rep, out = check(small("excursion transition", js, seg), "--page-only")
        self.assertTrue(any("Logo" in m["element"] for m in findings(rep, "margin")), out)
        self.assertEqual(rc, 1, out)


class Canvas(unittest.TestCase):
    """Point 7: a canvas counts as content only when marked and is named as unchecked."""

    def test_empty_canvas_is_no_content(self):
        rc, rep, out = check(small("canvas empty", scene("root.append(document.createElement('canvas'));")), "--page-only")
        self.assertTrue(findings(rep, "empty_first_frame") or findings(rep, "empty"), out)
        self.assertEqual(rep["canvas"], ["a"])
        self.assertEqual(rc, 1, out)

    def test_marked_canvas_counts_and_is_named(self):
        js = scene("const c = document.createElement('canvas'); c.width = 300; c.height = 150; c.dataset.check = 'canvas-content';"
                   " c.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(c);"
                   " const g = c.getContext('2d'); g.fillStyle = '#c33'; g.fillRect(0, 0, 300, 150);")
        rc, rep, out = check(small("canvas marked", js), "--page-only")
        self.assertEqual(findings(rep, "empty_first_frame") + findings(rep, "empty"), [], out)
        self.assertEqual(rep["canvas"], ["a"])
        self.assertIn("Canvas", out)
        self.assertEqual(rc, 0, out)


class Text(unittest.TestCase):
    """Point 8, 23, 24: effective scaling, masks, text change, enter mask, word count in the frame."""

    def test_rotated_small_text(self):
        js = scene(TEXT + "text.textContent = 'Fineprint document'; text.style.cssText += ';font-size:5px; width:max-content; transform:rotate(45deg)';")
        rc, rep, out = check(small("rotated", js), "--page-only")
        ms = findings(rep, "font_size")
        self.assertTrue(ms, out)
        self.assertEqual(ms[0]["value"], "5 px")

    def test_clipped_away_text_is_not_there(self):
        rc, rep, out = check(small("invisible", scene(TEXT + "text.style.clipPath = 'inset(100%)';")), "--page-only")
        self.assertTrue(findings(rep, "empty_first_frame") or findings(rep, "empty"), out)
        self.assertEqual(rc, 1, out)

    def test_text_change_starts_new_reading_time(self):
        js = scene(TEXT + "api.everyFrame(t => { text.textContent = t < 1.94 ? 'One term' : 'Another different term'; return text.textContent; });")
        rc, rep, out = check(small("changing text", js), "--page-only")
        self.assertTrue(any("different" in m["element"] for m in findings(rep, "reading_time")), out)
        self.assertEqual(rc, 1, out)

    def test_counter_needs_only_the_final_value(self):
        js = scene(TEXT + "const z = api.el('div', 'test', '0'); z.style.cssText = 'position:absolute; top:160px; left:100px'; root.append(z);"
                   " api.counter(z, { from: 0, to: 500, at: 0.1, duration: 1.0 });")
        rc, rep, out = check(small("counter", js), "--page-only")
        self.assertEqual(findings(rep, "reading_time"), [], out)
        self.assertEqual(rc, 0, out)

    def test_wipe_counts_as_readable_only_at_its_end(self):
        # 4 words need 1.7 s. The text is fully visible only after the wipe (1.0 s) until 2.4 s: 1.4 s, too short.
        js = scene(TEXT + "text.textContent = 'A short sentence here'; api.enter(text, 0, 'wipe', { duration: 1.0 });")
        seg = [{"id": "a", "text": "", "duration": 2.4, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("wipe", js, seg), "--page-only")
        ms = findings(rep, "reading_time")
        self.assertTrue(ms, out)
        self.assertLess(float(ms[0]["value"].split()[0]), 1.7, ms[0])          # without mask evaluation: over 2 s

    def test_mask_is_no_margin_or_overlap_error(self):
        js = scene("const a = api.el('div', 'test', 'Up from the mask'); a.style.cssText = 'position:absolute; left:100px; top:100px';"
                   " const b = api.el('div', 'test', 'Lower line stands'); b.style.cssText = 'position:absolute; left:100px; top:128px';"
                   " const c = api.el('div', 'test', 'Word by word'); c.style.cssText = 'position:absolute; left:100px; top:300px';"
                   " root.append(a, b, c); api.enter(a, 0.3, 'mask', { duration: 0.6 }); api.enter(c, 0.2, 'words', { kind: 'mask' });"
                   " api.exit(a, 3.2, 'mask', { duration: 0.5 });")
        seg = [{"id": "a", "text": "", "duration": 4, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("mask", js, seg), "--page-only")
        self.assertIsNotNone(rep, out)
        self.assertEqual(findings(rep, "margin") + findings(rep, "overlap") + findings(rep, "reading_time"), [], out)
        self.assertEqual(rc, 0, out)

    def test_word_count_only_in_frame(self):
        many = " ".join(["Word"] * 30)
        js = scene(TEXT + f"const v = api.el('div', 'test', '{many}'); v.dataset.check = 'free';"
                   " v.style.cssText = 'position:absolute; left:900px; top:80px; width:400px'; root.append(v);")
        rc, rep, out = check(small("words", js), "--page-only")
        self.assertEqual(findings(rep, "words", "warning"), [], out)


class Determinism(unittest.TestCase):
    """Point 9, 19, 20: lock for pseudo-elements, samples over the whole running time, camera over SVG text, diff images."""

    def test_animation_on_pseudo_element_is_locked(self):
        css = ".test::after { content: ' '; display: block; width: 40px; height: 40px; background: red; animation: drift .2s linear infinite alternate; }" \
              " @keyframes drift { to { transform: translateX(100px); } }"
        p = small("pseudo", scene(TEXT), css=css)
        rc, rep, out = check(p, "--page-only")
        out_h = p / "out" / "_build" / "hash_pseudo.json"
        r = node(RENDER, p / "out" / "_build" / "data.js", p, "hash", out_h, "0,0.5,1.0,1.5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(read(p, "out/_build/hash_pseudo.json")["differing"], [])

    def test_randomness_in_late_scene_with_diff_image(self):
        js = scene("const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);"
                   " api.everyFrame(t => { e.style.left = (api.id === 's19' ? 50 + Math.random() * 200 : 100) + 'px'; return e.style.left; });")
        seg = [{"id": f"s{i}", "text": "", "duration": 2, "scene": {"kind": "a", "transition": "cut"}} for i in range(20)]
        p = small("late scene", js, seg)
        set_aside(p / "out" / "_build" / "determinism.json")
        rc, rep, out = check(p)
        det = read(p, "out/_build/determinism.json")
        self.assertFalse(det["equal"], out)
        self.assertTrue(all(t >= 38 for t in det["differing"]), det["differing"])
        self.assertEqual(rc, 1, out)
        # point 20: diff image and region lie in out\review, the report names time and region
        x = det["details"][0]
        self.assertTrue((p / "out" / "review" / x["diff"]).exists(), x)
        self.assertTrue((p / "out" / "review" / x["region_image"]).exists(), x)
        self.assertIn(f"{x['t']} s:", (p / "out" / "review" / "report.md").read_text(encoding="utf-8"))

    def test_camera_over_svg_text(self):
        # Recreation of the field test: large rotated SVG with 40 field labels that fade in staggered, above it the
        # CSS camera (slight drift, then a plunge to 2.5). SVG text gets its font on layout, the camera alone triggers
        # none: without the fix a frame depends on which one was rendered before (up to 77 steps, 2786 pixels).
        js = scene("const s = api.svg('svg', { width: 2400, height: 1000, class: 'full' });"
                   " const g = api.svg('g', { transform: 'rotate(-8 320 180) translate(-600 -200)' }); s.appendChild(g);"
                   " for (let i = 0; i < 40; i++) { const tx = api.svg('text', { x: 80 + (i % 8) * 260, y: 120 + Math.floor(i / 8) * 160, 'font-size': 22, fill: '#222' });"
                   " tx.textContent = 'Field ' + i + ' 0.25 s'; g.appendChild(tx); }"
                   " root.appendChild(s);"
                   " api.stagger([...g.querySelectorAll('text')], 0.3, 'fade', { gap: 0.03, duration: 0.3 });"
                   " api.camera({ zoom: [[0, 1], [1.0, 1.035], [2.0, 1.035], [3, 2.5, 'leave']] });")
        seg = [{"id": "a", "text": "", "duration": 3.2, "scene": {"kind": "a"}}]
        p = small("camera svg", js, seg)
        rc, rep, out = check(p, "--page-only")
        r = node(RENDER, p / "out" / "_build" / "data.js", p, "hash", p / "out" / "_build" / "hash_camera.json", "0.5,1.0,1.5,2.2,2.5,2.8,3.0,3.1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(read(p, "out/_build/hash_camera.json")["differing"], [])


class Transitions(unittest.TestCase):
    """Point 22: fade and zoom on an opaque light ground; no pixel brighter than in both source frames."""

    def test_no_pixel_brighter_than_the_sources(self):
        js = scene("const f = api.el('div'); f.style.cssText = `position:absolute; inset:-10%; background:${content.color}`; root.append(f);"
                   " const e = api.el('div', 'test', api.id); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);")
        for kind in ("fade", "zoom"):
            seg = [{"id": "light", "text": "", "duration": 1.5, "scene": {"kind": "a", "content": {"color": "rgb(200,200,200)"}}},
                   {"id": "dark", "text": "", "duration": 1.5, "scene": {"kind": "a", "transition": {"kind": kind, "duration": 0.8}, "content": {"color": "rgb(120,120,120)"}}}]
            p = small(f"transition {kind}", js, seg)
            rc, rep, out = check(p, "--page-only")
            tr = rep["info"]["scenes"][1]["enter"]
            nn = range(int(tr["from"] * 30) - 1, int(tr["to"] * 30) + 2)
            spec = {"frames": [{"t": n / 30, "file": str(p / "out" / "_build" / f"tr_{n:03d}.png")} for n in nn]}
            (p / "out" / "_build" / "tr.json").write_text(json.dumps(spec), encoding="utf-8")
            r = node(RENDER, p / "out" / "_build" / "data.js", p, "frames", p / "out" / "_build" / "tr.json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            brightest = {b["t"]: gray_max(b["file"]) for b in spec["frames"]}
            self.assertLessEqual(max(brightest.values()), 202, (kind, brightest))


class Runtime(unittest.TestCase):
    """Point 10, 15, 16, 17, 21: inputs and error paths."""

    def test_grid_zero_and_negative_abort_before_the_browser(self):
        for value in (0, -0.1):
            p = small(f"grid {value}", scene(TEXT), header={"checks": {"grid": value}})
            r = py(FILM, "--project", p, "preview", timeout=60)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("grid", r.stdout + r.stderr)
            self.assertNotIn("Page check", r.stdout)

    def test_frame_rate_whole_numbers_only(self):
        p = small("fps", scene(TEXT), header={"fps": 29.97})
        r = py(FILM, "--project", p, "preview", timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("29.97", r.stdout + r.stderr)
        self.assertIn("whole number", r.stdout + r.stderr)

    def test_everyframe_without_return_standstill_not_checkable(self):
        js = scene(TEXT + "api.everyFrame(t => { text.style.color = '#111111'; });")
        seg = [{"id": "a", "text": "", "duration": 5, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("without signature", js, seg), "--page-only")
        self.assertEqual(rep["still_unchecked"], ["a"], out)
        self.assertIn("Standstill not checkable", out)

    def test_error_in_scenes_js_with_file_and_line(self):
        # as in the field test: the error only occurs when rendering a frame (in everyFrame), not while building
        p = small("reference error", "// line 1\nEngine.kind('a', (root, content, api) => {\n  api.everyFrame(t => { if (t > 0.5) doesNotExist(); return ''; });\n"
                  "  const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);\n});\n")
        r = py(FILM, "--project", p, "check", "--page-only")
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("doesNotExist", out)
        self.assertIn("scenes.js:3", out)
        self.assertIn("ERROR in the page", out)          # no longer as a Node crash "exit 1 (unknown, see above)"
        self.assertNotIn("unknown", out)

    def test_chromium_missing_names_the_command(self):
        empty = TEST_DIR / "empty browser cache"
        empty.mkdir(parents=True, exist_ok=True)
        p = small("without chromium", scene(TEXT))
        r = py(FILM, "--project", p, "check", "--page-only", env={**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(empty)})
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("npx playwright install chromium", out)


class Project(unittest.TestCase):
    """Point 5, 14, 25, 26: new without data loss, sheets with frame 0, last frame and one per marker, hand strips stay."""

    def test_new_overwrites_nothing_without_permission(self):
        base()
        p = TEST_DIR / "new collision"
        p.mkdir(parents=True, exist_ok=True)
        (p / "scenes.js").write_text("// my existing scene", encoding="utf-8")
        set_aside(p / "script.json")
        r = py(KIT / "film.py", "new", p, "--no-npm")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual((p / "scenes.js").read_text(encoding="utf-8"), "// my existing scene")
        self.assertFalse((p / "script.json").exists())

    def test_sheets_frame_0_last_frame_and_markers(self):
        js = scene("const z = ['First comes this', 'Second comes this', 'Third comes this'].map((s, i) => {"
                   " const e = api.el('div', 'test', s); e.style.cssText = `position:absolute; left:100px; top:${80 + 50 * i}px`; root.append(e);"
                   " api.enter(e, 'p' + (i + 1)); return e; });"
                   " const k = api.el('div', 'test', 'Head'); k.style.cssText = 'position:absolute; left:100px; top:30px'; root.append(k);")
        text = ("At the start there is only the head, and the narrator talks for a while about what this is about and why. {p1}First comes this, "
                "and there is quite a bit to say about it, that takes time. {p2}Second comes this, and there is more to say about that too. "
                "{p3}Third comes this, then the list is complete and stays.")
        seg = [{"id": "a", "text": text, "scene": {"kind": "a"}}]
        p = small("sheets", js, seg)
        hand = p / "out" / "review" / "strip_t001.00_0.20s.png"
        set_aside(hand)
        self.assertEqual(py(FILM, "--project", p, "strip", "1.0", "0.2").returncode, 0)
        self.assertTrue(hand.exists())
        r = py(FILM, "--project", p, "preview")
        self.assertIn("Sheets", r.stdout, r.stdout + r.stderr)
        spec = read(p, "out/_build/sheets.json")["sheets"]
        tiles = [k for b in spec if os.path.basename(b["file"]).startswith("sheet_") for k in b["tiles"]]
        tl = read(p, "out/_build/timeline_preview.json")
        N = round(tl["total"] * 30)
        times = [round(k["t"] * 30) for k in tiles]
        self.assertIn(0, times)
        self.assertIn(N - 1, times)
        for m in ("p1", "p2", "p3"):
            after = [k for k in tiles if f"after {{{m}}}" in k["label"]]
            self.assertEqual(len(after), 1, [k["label"] for k in tiles])
            self.assertGreater(after[0]["t"], tl["markers"][m])
        self.assertTrue(hand.exists())                     # made by hand: stays in place
        self.assertFalse((p / "out" / "review" / "_old" / hand.name).exists())


class FinalCheck(unittest.TestCase):
    """Point 2, 3, 4: stale timeline, missing sound, check without build.json, render --anyway."""

    @classmethod
    def setUpClass(cls):
        cls.p = small("mp4", scene(TEXT + "api.enter(text, -0.2, 'rise');"))
        set_aside(cls.p / "out" / "film.mp4")
        cls.render = py(FILM, "--project", cls.p, "render", "--parts", "1")

    def test_check_without_build_json_measures_the_mp4(self):
        self.assertEqual(self.render.returncode, 0, self.render.stdout + self.render.stderr)
        v = TEST_DIR / "small without build record"
        (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
        for f in ("script.json", "style.css", "scenes.js"):
            shutil.copy2(self.p / f, v / f)
        set_aside(v / "out" / "build.json")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(self.p / "out" / "film.mp4"), "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(v / "out" / "film.mp4")], check=True)
        set_aside(v / "out" / "_build" / "final_check.json")
        r = py(FILM, "--project", v, "check")
        e = read(v, "out/_build/final_check.json")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(any("lasts" in f for f in e["errors"]), e["errors"])
        self.assertIn("Seams not checked", r.stdout)

    def test_render_anyway_ends_with_exit_1(self):
        p = small("anyway", scene(TEXT + "text.style.left = '0px';"))
        set_aside(p / "out" / "film.mp4")
        r = py(FILM, "--project", p, "render", "--anyway", "--parts", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue((p / "out" / "film.mp4").exists())

    def test_reading_text_whole_path_and_stale_timeline(self):
        """no_voice with markers -> sound.py assemble -> render: silent MP4, exit 0, report names reading_text.
        Then pause_before changed -> render aborts with the stale line. If sound.wav is missing with "silent": false -> abort."""
        js = scene(TEXT + "const a = api.el('div', 'test', content.line); a.style.cssText = 'position:absolute; left:100px; top:160px'; root.append(a);"
                   " api.enter(a, content.marker, 'rise'); api.move(text, { x: [['start', 0], ['end', 40]] });")
        seg = [{"id": "a", "text": "{m1}First reading text in the frame, calm to read.", "scene": {"kind": "a", "content": {"line": "First reading text", "marker": "m1"}}},
               {"id": "b", "text": "Second reading text. {m2}With a marker, then a few more words, so that there is time to read.", "pause_before": 0.5,
                "scene": {"kind": "a", "transition": "fade", "content": {"line": "Second reading text", "marker": "m2"}}}]
        p = small("reading text", js, seg, header={"no_voice": True})
        set_aside(p / "out" / "build.json")
        r = py(SOUND, p, "assemble")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tl = read(p, "timeline.json")
        self.assertEqual((tl["source"], tl["silent"]), ("reading_text", True))
        r = py(FILM, "--project", p, "render", "--parts", "1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        build = read(p, "out/build.json")
        self.assertEqual(build["timeline"], "reading_text")
        self.assertFalse(build["final_check"]["measured"]["ffprobe"]["sound"])
        self.assertIn("timeline reading_text", (p / "out" / "review" / "report.md").read_text(encoding="utf-8"))
        # "silent": false without sound.wav: abort (timeline otherwise current)
        tl["silent"] = False
        (p / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        set_aside(p / "out" / "_build" / "sound.wav")
        r = py(FILM, "--project", p, "render", "--parts", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("sound.wav is missing", r.stdout + r.stderr)
        # script changed after the assembly: stale
        d = read(p, "script.json")
        d["segments"][1]["pause_before"] = 1.5
        (p / "script.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        r = py(FILM, "--project", p, "render", "--parts", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("stale:", r.stdout + r.stderr)
        self.assertIn("assemble", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
