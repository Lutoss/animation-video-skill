"""film.py preview takes the finished timeline.json when sound.py status reports it current, otherwise the estimate, and says
which one applies (2026-12-21: after the sound the sheets of preview showed reading time errors of the estimate).
check and render still abort on a stale timeline.json.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import shutil
import unittest

from test_picture_helper import BASE, FILM, TEST_DIR, base, copy_fonts, py, set_aside


class PreviewTimeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base()
        v = cls.v = TEST_DIR / "preview timeline"
        (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
        copy_fonts(v)
        for f in ("script.json", "style.css", "scenes.js"):
            shutil.copy2(BASE / f, v / f)
        set_aside(v / "timeline.json")

    def preview(self):
        set_aside(self.v / "out" / "review" / "report.md")
        r = py(FILM, "--project", self.v, "preview")
        report = (self.v / "out" / "review" / "report.md").read_text(encoding="utf-8") if (self.v / "out" / "review" / "report.md").exists() else ""
        return r, report

    def finished(self, extra=2.0, **fields):
        """timeline.json as from the sound part: the estimate with the same script_hash and a longer end, so that it
        can be told apart from the estimate"""
        tl = json.loads((self.v / "out" / "_build" / "timeline_preview.json").read_text(encoding="utf-8"))
        tl.update(source="sound", silent=True, total=round(tl["total"] + extra, 3), **fields)
        (self.v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        return tl

    def test_estimate_finished_and_stale(self):
        # no timeline.json: the estimate
        set_aside(self.v / "timeline.json")
        r, report = self.preview()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Timeline: estimate (no timeline.json yet)", r.stdout)
        estimate = json.loads((self.v / "out" / "_build" / "timeline_preview.json").read_text(encoding="utf-8"))["total"]
        self.assertIn(f"timeline preview ({estimate:.2f} s)", report)
        # current timeline.json: preview takes it
        tl = self.finished()
        r, report = self.preview()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Timeline: finished timeline.json (sound, current according to sound.py status)", r.stdout)
        self.assertIn(f"Timeline: {tl['total']:.2f} s", r.stdout)
        self.assertIn(f"timeline sound ({tl['total']:.2f} s)", report)
        data = (self.v / "out" / "_build" / "data.js").read_text(encoding="utf-8")
        self.assertIn(f'"total": {tl["total"]}', data)
        # script changed after the sound: stale, preview falls back to the estimate and says why
        d = json.loads((self.v / "script.json").read_text(encoding="utf-8"))
        d["lead_out"] = d.get("lead_out", 1.2) + 0.5
        (self.v / "script.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        try:
            r, report = self.preview()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Timeline: estimate, because timeline.json stale: script changed", r.stdout)
            new = json.loads((self.v / "out" / "_build" / "timeline_preview.json").read_text(encoding="utf-8"))["total"]
            self.assertAlmostEqual(new, estimate + 0.5, places=3)
            self.assertIn(f"timeline preview ({new:.2f} s)", report)
            # check keeps aborting on the stale timeline
            r = py(FILM, "--project", self.v, "check", "--page-only")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("stale:", r.stderr)
        finally:
            shutil.copy2(BASE / "script.json", self.v / "script.json")

    def test_timeline_without_silent_falls_back(self):
        """a current hash, but the field 'silent' missing: estimate with the reason, no abort"""
        set_aside(self.v / "timeline.json")
        self.assertEqual(self.preview()[0].returncode, 0)
        tl = self.finished()
        del tl["silent"]
        (self.v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        r, _ = self.preview()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Timeline: estimate, because stale: timeline.json without field \"silent\"", r.stdout)

    def test_copied_estimate_is_no_finished_timeline(self):
        """timeline.json with source preview (an estimate copied there): preview takes the estimate, check aborts (Codex review 19b)"""
        set_aside(self.v / "timeline.json")
        self.assertEqual(self.preview()[0].returncode, 0)
        tl = json.loads((self.v / "out" / "_build" / "timeline_preview.json").read_text(encoding="utf-8"))
        tl.update(source="preview", silent=True)
        (self.v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        try:
            r, _ = self.preview()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Timeline: estimate, because timeline.json is no finished timeline (source 'preview', only sound or reading_text)", r.stdout)
            r = py(FILM, "--project", self.v, "check", "--page-only")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("timeline.json is no finished timeline (source 'preview'", r.stderr)
        finally:
            set_aside(self.v / "timeline.json")

    def test_only_an_explicit_current_takes_the_finished_timeline(self):
        """sound.py status with exit 0 but without "current" (here: "no timeline.json"): the estimate, never the file"""
        snd = BASE / "tools" / "sound" / "sound.py"
        real = snd.with_name("sound_real_for_test.py")
        shutil.copy2(snd, real)
        try:
            snd.write_text("import runpy, sys\nif sys.argv[2:3] == ['status']:\n    print('no timeline.json'); sys.exit(0)\n"
                           f"sys.argv[0] = {str(real)!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')\n", encoding="utf-8")
            set_aside(self.v / "timeline.json")
            self.assertEqual(self.preview()[0].returncode, 0)
            tl = self.finished()
            r, report = self.preview()
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Timeline: estimate, because timeline.json not confirmed by sound.py status (it says 'no timeline.json')", r.stdout)
            self.assertNotIn(f"timeline sound ({tl['total']:.2f} s)", report)
        finally:
            shutil.copy2(real, snd)
            real.unlink()

    def test_without_sound_py_no_estimate_of_another_script(self):
        snd = BASE / "tools" / "sound" / "sound.py"
        aside = snd.with_name("sound_aside_for_test.py")
        set_aside(self.v / "timeline.json")
        pre = self.v / "out" / "_build" / "timeline_preview.json"
        self.assertEqual(self.preview()[0].returncode, 0)
        tl = json.loads(pre.read_text(encoding="utf-8"))
        tl["script_hash"] = "FOREIGN"
        pre.write_text(json.dumps(tl), encoding="utf-8")
        snd.rename(aside)
        try:
            r, _ = self.preview()
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("cannot be checked against the script (its script_hash) without it", r.stderr)
        finally:
            aside.rename(snd)


if __name__ == "__main__":
    unittest.main()
