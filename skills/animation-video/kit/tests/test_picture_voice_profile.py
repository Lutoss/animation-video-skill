"""Voice profile in the check report (film.py, 2026-12-13): warnings from out\\_build\\voice-profile.json stand in report.md
and on the console as long as the measurement belongs to the script state of the timeline; with a foreign hash they do not.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import shutil
import unittest

from test_picture_helper import BASE, FILM, TEST_DIR, base, copy_fonts, py, set_aside

WARNING = "Take two (at 0:05.0): pitch 180.0 Hz, +2.6 semitones from the median 155.0 Hz (threshold ±2.0)"


class VoiceProfileInReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base()
        v = cls.v = TEST_DIR / "voice profile report"
        (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
        copy_fonts(v)
        for f in ("script.json", "style.css", "scenes.js"):
            shutil.copy2(BASE / f, v / f)
        set_aside(v / "timeline.json")
        r = py(FILM, "--project", v, "check", "--page-only")       # writes timeline_preview.json including script_hash
        assert r.returncode == 0, r.stdout + r.stderr
        tl = json.loads((v / "out" / "_build" / "timeline_preview.json").read_text(encoding="utf-8"))
        tl.update(source="sound", silent=True)                         # timeline as from the sound part, without audio track
        (v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        cls.hash = tl["script_hash"]

    def run_check(self, hash_, raw=None):
        vp = {"note": "Voice profile measured, not heard.", "takes": [{"id": "one"}, {"id": "two"}, {"id": "three"}],
              "warnings": [{"take": "two", "metric": "pitch", "value": 180.0, "reference": 155.0, "t": 5.0, "text": WARNING}],
              "script_hash": hash_}
        (self.v / "out" / "_build" / "voice-profile.json").write_text(raw if raw is not None else json.dumps(vp, ensure_ascii=False), encoding="utf-8")
        set_aside(self.v / "out" / "review" / "report.md")
        r = py(FILM, "--project", self.v, "check")                     # whole run: only it writes report.md
        report = (self.v / "out" / "review" / "report.md").read_text(encoding="utf-8")
        return r, report

    def final_check(self):
        return json.loads((self.v / "out" / "_build" / "final_check.json").read_text(encoding="utf-8"))

    def test_matching_hash_lines_are_there(self):
        r, report = self.run_check(self.hash)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Voice profile (out/_build/voice-profile.json): 3 takes, 1 warnings", report)
        self.assertIn("WARNING: " + WARNING, report)
        self.assertIn(WARNING, r.stdout)

    def test_skipped_in_sound_build_beats_old_file(self):
        """Codex review 14b: if measurement and substitute message fail, sound.json says 'skipped'; the old
        voice-profile.json of the same script must then not appear as the current measurement"""
        sj = self.v / "out" / "_build" / "sound.json"
        sj.write_text(json.dumps({"script_hash": self.hash, "voice_profile": {"file": "out/_build/voice-profile.json",
                      "skipped": "Voice profile not evaluable: ValueError: measurement broken", "warnings": 0}}), encoding="utf-8")
        try:
            r, report = self.run_check(self.hash)                   # old file with one warning, matching hash
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Voice profile not evaluable: ValueError: measurement broken", report)
            self.assertNotIn(WARNING, report)
            self.assertNotIn(WARNING, r.stdout)
        finally:
            set_aside(sj)

    def test_final_check_json_names_the_voice_profile(self):
        """Codex review 14: number of warnings and reference also machine-readable. final_check.json only comes with an
        MP4; here a black substitute MP4 of film length (its own findings do not matter), afterwards set aside."""
        import subprocess
        tl = json.loads((self.v / "timeline.json").read_text(encoding="utf-8"))
        mp4 = self.v / "out" / "film.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s=1920x1080:r=30:d={tl['total']}",
                        "-pix_fmt", "yuv420p", str(mp4)], check=True)
        try:
            for raw, expected in ((None, {"file": "out/_build/voice-profile.json", "ok": True, "evaluable": True, "warnings": 1, "notes": 0}),
                                  ("{broken", {"file": "out/_build/voice-profile.json", "ok": False, "evaluable": False, "warnings": 0, "notes": 0})):
                set_aside(self.v / "out" / "_build" / "final_check.json")
                r, _ = self.run_check(self.hash, raw)
                self.assertNotIn("Traceback", r.stderr)
                self.assertEqual(self.final_check()["voice_profile"], expected, r.stdout + r.stderr)
        finally:
            set_aside(mp4)

    def test_broken_voice_profile_does_not_stop_the_build(self):
        """unreadable JSON, wrong type, missing fields: one line "Voice profile not evaluable", the check runs through"""
        for raw in ("{broken", "[1, 2]", json.dumps({"script_hash": self.hash, "takes": [], "warnings": [{"take": "x"}]}),
                    json.dumps({"script_hash": self.hash, "takes": "abc"}),            # 14b: counted as three takes
                    json.dumps({"script_hash": self.hash, "takes": [], "warnings": {"text": "x"}})):
            r, report = self.run_check(self.hash, raw)
            self.assertEqual(r.returncode, 0, (raw, r.stdout + r.stderr))
            self.assertIn("Voice profile not evaluable:", report, raw)
            self.assertIn("Voice profile not evaluable:", r.stdout, raw)
            self.assertNotIn("Traceback", r.stderr, raw)

    def test_foreign_hash_lines_are_not_there(self):
        r, report = self.run_check("0000000000000000")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn(WARNING, report)
        self.assertNotIn(WARNING, r.stdout)
        self.assertIn("belongs to another script state", report)


if __name__ == "__main__":
    unittest.main()
