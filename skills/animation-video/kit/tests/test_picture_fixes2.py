"""Fix round 2 (2026-12-06): per fixed finding of the second cross-check (B1 to B6) one test that is red without the
fix. The scenes are the counter-samples from review-01\\repo\\proben2. No paid services.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import re
import unittest

from test_picture_helper import FILM, KIT, TEST_DIR, base, check, findings, py, scene, set_aside, small

TITLE = "const e = api.el('div', 'test', 'Title'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);"


def read(p, f):
    return json.loads((p / f).read_text(encoding="utf-8"))


class New(unittest.TestCase):
    """B1: new checks all target paths before the first write; --overwrite replaces only tools\\."""

    def test_existing_tools_file_aborts(self):
        base()
        p = TEST_DIR / "new tools"
        (p / "tools").mkdir(parents=True, exist_ok=True)
        for f in ("script.json", "scenes.js", "style.css"):
            set_aside(p / f)
        (p / "tools" / "film.py").write_text("# my adjustment", encoding="utf-8")
        r = py(KIT / "film.py", "new", p, "--no-npm")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("tools", r.stderr)
        self.assertEqual((p / "tools" / "film.py").read_text(encoding="utf-8"), "# my adjustment")
        self.assertFalse((p / "script.json").exists())

    def test_overwrite_replaces_only_the_tools(self):
        base()
        p = TEST_DIR / "new update"
        (p / "tools" / "render").mkdir(parents=True, exist_ok=True)
        for f in ("script.json", "scenes.js", "style.css"):
            (p / f).write_text(f"my {f}", encoding="utf-8")
        (p / "tools" / "film.py").write_text("# old", encoding="utf-8")
        (p / "tools" / "render" / "engine.js").write_text("// old", encoding="utf-8")
        r = py(KIT / "film.py", "new", p, "--overwrite", "--no-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for f in ("script.json", "scenes.js", "style.css"):
            self.assertEqual((p / f).read_text(encoding="utf-8"), f"my {f}")
        self.assertEqual((p / "tools" / "film.py").read_bytes(), (KIT / "film.py").read_bytes())
        self.assertEqual((p / "tools" / "render" / "engine.js").read_bytes(), (KIT / "render" / "engine.js").read_bytes())


class Font(unittest.TestCase):
    """B2: font height from the height vector of the matrix (squashed = small, rotated = same size)."""

    def test_squashed_font_is_too_small(self):
        js = scene(TITLE + "e.style.transform = 'scale(4, 0.25)'; e.style.transformOrigin = 'top left';")
        rc, rep, out = check(small("thin font", js), "--page-only")
        ms = findings(rep, "font_size")
        self.assertTrue(ms, out)
        self.assertEqual(ms[0]["value"], "5 px")
        self.assertEqual(rc, 1, out)


class Grid(unittest.TestCase):
    """B3: default grid max(0.1, 1/fps); a grid that is set is still checked."""

    def test_five_fps_without_own_grid(self):
        p = small("five fps", scene(TITLE), header={"fps": 5})
        r = py(FILM, "--project", p, "preview")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rc, rep, out = check(p, "--page-only")
        self.assertEqual(rc, 0, out)

    def test_grid_set_below_one_frame(self):
        p = small("five fps grid", scene(TITLE), header={"fps": 5, "checks": {"grid": 0.1}})
        r = py(FILM, "--project", p, "preview", timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("checks.grid", r.stderr)


class Circle(unittest.TestCase):
    """B4: clip-path circle() with percentages and default position; unknown shape: own finding instead of a reading time error."""

    def test_circle_in_percent_is_fully_visible(self):
        rc, rep, out = check(small("circle percent", scene(TITLE + "e.style.clipPath = 'circle(100% at 50% 50%)';")), "--page-only")
        self.assertEqual(findings(rep, "reading_time"), [], out)
        self.assertEqual(rc, 0, out)

    def test_circle_without_position_and_radius(self):
        # circle() = closest-side around the center: clips the title, it is never fully readable (a real reading time error)
        rc, rep, out = check(small("circle default", scene(TITLE + "e.style.clipPath = 'circle()';")), "--page-only")
        self.assertTrue(findings(rep, "reading_time"), out)
        self.assertEqual(findings(rep, "measurable", "warning"), [], out)

    def test_unknown_shape_is_not_measurable(self):
        js = scene(TITLE + "e.style.clipPath = 'polygon(0 0, 100% 0, 100% 100%, 0 100%)';")
        rc, rep, out = check(small("polygon", js), "--page-only")
        self.assertEqual(findings(rep, "reading_time"), [], out)
        ms = findings(rep, "measurable", "warning")
        self.assertTrue(ms, out)
        self.assertIn("Visibility not measurable", out)
        self.assertEqual(rc, 0, out)


class Noise(unittest.TestCase):
    """B5: exact equality kept apart; only spatially limited noise is tolerated, over a large area it is an error."""

    def _run(self, name, js):
        p = small(name, scene(TITLE + js))
        set_aside(p / "out" / "_build" / "determinism.json")
        set_aside(p / "out" / "review" / "report.md")
        rc, rep, out = check(p)
        return p, rc, read(p, "out/_build/determinism.json"), (p / "out" / "review" / "report.md").read_text(encoding="utf-8"), out

    def test_two_steps_over_a_large_area_is_a_difference(self):
        # counter-sample time noise: ground 100 or 102 depending on the previous frame, on 99.9 % of the area
        p, rc, det, rpt, out = self._run("time noise", "const fl = api.el('div'); fl.style.cssText = 'position:absolute; inset:0; z-index:-1'; root.prepend(fl);"
                                         " let before = 0; api.everyFrame(t => { const g = t < before ? 102 : 100; fl.style.background = `rgb(${g},${g},${g})`; before = t; return g; });")
        self.assertFalse(det["equal"], det)
        self.assertFalse(det["hashes_equal"], det)
        self.assertTrue(det["details"], det)
        self.assertTrue((p / "out" / "review" / det["details"][0]["diff"]).exists())
        self.assertNotIn("all hashes equal", rpt)
        self.assertEqual(rc, 1, out)

    def test_one_pixel_one_step_is_noise(self):
        p, rc, det, rpt, out = self._run("single pixel", "const px = api.el('div'); px.style.cssText = 'position:absolute; left:300px; top:200px; width:1px; height:1px'; root.append(px);"
                                         " let before = 0; api.everyFrame(t => { const g = t < before ? 101 : 100; px.style.background = `rgb(${g},${g},${g})`; before = t; return g; });")
        self.assertTrue(det["equal"], det)
        self.assertFalse(det["hashes_equal"], det)
        self.assertTrue(det["noise"], det)
        self.assertNotIn("all hashes equal", rpt)
        self.assertIn("Raster noise", rpt)
        self.assertEqual(rc, 0, out)


class Markers(unittest.TestCase):
    """B6: every marker of the timeline is on a tile (segment assignment, shared label, final marker)."""

    def test_all_markers_in_the_sheet(self):
        js = scene("const e = api.el('div', 'test', content.t); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);")
        seg = [{"id": "a", "text": "{one}{two}A sentence to read here.", "scene": {"kind": "a", "content": {"t": "A sentence to read here."}}},
               {"id": "b", "text": "{b}One more sentence to read. {final}", "pause_before": 1.0,
                "scene": {"kind": "a", "transition": {"kind": "fade", "duration": 0.6}, "content": {"t": "One more sentence to read."}}}]
        p = small("markers", js, seg, header={"no_voice": True})
        r = py(FILM, "--project", p, "preview")
        self.assertIn("Sheets", r.stdout, r.stdout + r.stderr)
        tl = read(p, "out/_build/timeline_preview.json")
        spec = read(p, "out/_build/sheets.json")["sheets"]
        names = {m for b in spec if b["file"].split("\\")[-1].startswith("sheet_") for k in b["tiles"] for m in re.findall(r"\{([^}]*)\}", k["label"])}
        self.assertEqual(set(tl["markers"]), {"one", "two", "b", "final"})
        self.assertEqual(names, set(tl["markers"]), [k["label"] for b in spec for k in b["tiles"] if "after" in k["label"]])


class Template(unittest.TestCase):
    """B7: in the first push (opening → shapes) no text is visible any more; title and kicker leave before."""

    def test_no_text_in_the_push(self):
        import subprocess
        from test_picture_helper import BASE, variant
        p = variant("push")
        rc, rep, out = check(p, "--page-only")
        self.assertEqual(rc, 0, out)
        tr = rep["info"]["scenes"][1]["enter"]
        nn = range(round(tr["from"] * 30), round(tr["to"] * 30) + 1)
        spec = {"frames": [{"t": n / 30, "file": str(p / "out" / "_build" / f"push_{n:03d}.png")} for n in nn]}
        (p / "out" / "_build" / "push.json").write_text(json.dumps(spec), encoding="utf-8")
        r = subprocess.run(["node", str(BASE / "tools" / "render" / "render.mjs"), str(p / "out" / "_build" / "data.js"), str(p), "frames",
                            str(p / "out" / "_build" / "push.json")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        dark = {}
        for b in spec["frames"]:
            g = subprocess.run(["ffmpeg", "-v", "error", "-i", b["file"], "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
            # ink (title, hero) ≈ 26; accent dot and kicker ≈ 71, subtitle ≈ 92, rings and ground light (placeholder palette
            # of the template since 2026-12-13; before that threshold 80 at ink ≈ 29 and accent ≈ 124: the same separation, only ink counts)
            dark[round(b["t"], 2)] = sum(1 for v in g if v < 50)
        self.assertEqual(max(dark.values()), 0, dark)


if __name__ == "__main__":
    unittest.main()
