"""Transcript of the finished mix in the check report and in final_check.json (2026-12-21): none, stale (another sound.wav or
another comparison state), not readable, or checked with its result.
Information only, no effect on the exit.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import hashlib
import json
import math
import shutil
import subprocess
import unittest

from test_picture_helper import BASE, FILM, KIT, TEST_DIR, base, copy_fonts, py, scene, set_aside, small

CARD = ("const c = api.el('div', '', 'Music only'); "
        "c.style.cssText = 'position:absolute;left:200px;top:150px;width:200px;padding:12px;background:#cfc6ec;font-size:24px'; "
        "root.appendChild(c); ")

# the substitute film (black picture, sine tone) passes the final check: exit 0 whatever the transcript says
EXIT = 0


class TranscriptInReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base()
        v = cls.v = TEST_DIR / "mix transcript report"
        b = cls.b = v / "out" / "_build"
        b.mkdir(parents=True, exist_ok=True)
        copy_fonts(v)
        for f in ("style.css", "scenes.js"):
            shutil.copy2(BASE / f, v / f)
        d = json.loads((BASE / "script.json").read_text(encoding="utf-8"))
        d["no_voice"] = False                  # a film with spoken narration (the template is reading text)
        (v / "script.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tl = cls.timeline()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={tl['total']}:sample_rate=48000",
                        "-af", "loudnorm=I=-16:TP=-2:LRA=7", "-ar", "48000", "-ac", "2", str(b / "sound.wav")], check=True)
        # substitute MP4 of film length with the sound (its own findings do not matter here), so that check measures it
        # with exactly the frame count of the timeline, so that the final check has no error of its own
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s=1920x1080:r=30:d={tl['total'] + 1}",
                        "-i", str(b / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-pix_fmt", "yuv420p",
                        "-frames:v", str(math.ceil(tl["total"] * 30 - 1e-6)), str(v / "out" / "film.mp4")], check=True)
        cls.sha = hashlib.sha256((b / "sound.wav").read_bytes()).hexdigest()

    @classmethod
    def timeline(cls):
        """timeline.json as from the sound part, with sound, for the script.json in place (hash from the estimate)"""
        set_aside(cls.v / "timeline.json")
        r = py(FILM, "--project", cls.v, "check", "--page-only")       # writes timeline_preview.json including script_hash
        assert r.returncode == 0, r.stdout + r.stderr
        tl = json.loads((cls.b / "timeline_preview.json").read_text(encoding="utf-8"))
        tl.update(source="sound", silent=False)
        (cls.v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        cls.hash = tl["script_hash"]
        return tl

    @classmethod
    def tearDownClass(cls):
        set_aside(cls.v / "out" / "film.mp4")

    def run_check(self, transcript=None):
        set_aside(self.b / "mix_transcript.json")
        if transcript is not None:
            (self.b / "mix_transcript.json").write_text(json.dumps(transcript, ensure_ascii=False), encoding="utf-8")
        set_aside(self.v / "out" / "review" / "report.md")
        set_aside(self.b / "final_check.json")
        r = py(FILM, "--project", self.v, "check")
        report = (self.v / "out" / "review" / "report.md").read_text(encoding="utf-8")
        final = json.loads((self.b / "final_check.json").read_text(encoding="utf-8"))
        return r, report, final

    def transcript(self, sha, status="equal", deviations=(), compared=None):
        d = json.loads((self.v / "script.json").read_text(encoding="utf-8"))
        cw = {"script_hash": self.hash, "language": d.get("language") or "de",
              "stt_model": (d.get("sound") or {}).get("stt_model") or "openai/whisper-large-v3"}
        cw.update(compared or {})
        return {"note": "…", "file": "out/_build/sound.wav", "sha256": sha, "transcribed_at": "2026-12-21T10:00:00",
                "compared_with": cw, "status": status, "deviations": list(deviations), "transcript": "…", "words": []}

    def test_none_stale_and_checked(self):
        r, report, final = self.run_check()
        self.assertIn("- Transcript of the finished mix: none, wording of the mix not checked (sound.py <project> transcript).", report)
        self.assertEqual(final["transcript"], {"file": "out/_build/mix_transcript.json", "state": "none"})
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, EXIT, r.stdout + r.stderr)
        # made for another sound.wav
        r, report, final = self.run_check(self.transcript("0" * 64))
        self.assertIn("- Transcript of the finished mix: stale, made for another sound.wav; run sound.py <project> transcript again", report)
        self.assertEqual((final["transcript"]["state"], final["transcript"]["reason"]), ("stale", "made for another sound.wav"))
        self.assertEqual(r.returncode, EXIT, r.stdout + r.stderr)
        # same sound.wav, with a deviation: named in the report, the exit stays the same
        dev = {"kind": "extra text", "expected": "", "heard": "vielen dank", "after": "zu ordnen", "word": 15, "t": 6.0}
        r, report, final = self.run_check(self.transcript(self.sha, "deviation", [dev]))
        self.assertIn("- Transcript of the finished mix (openai/whisper-large-v3, 2026-12-21T10:00:00, same sound.wav): 1 deviation(s) from the narration.", report)
        self.assertIn("  - extra text after \"zu ordnen\" (about 6.0 s): \"vielen dank\" (not in the narration)", report)
        self.assertEqual((final["transcript"]["state"], final["transcript"]["status"], final["transcript"]["deviations"]), ("checked", "deviation", 1))
        self.assertEqual(r.returncode, EXIT, r.stdout + r.stderr)
        self.assertIn("1 deviation(s) from the narration", r.stdout)
        # equal
        r, report, final = self.run_check(self.transcript(self.sha))
        self.assertIn("same sound.wav): equal to the narration.", report)
        self.assertEqual(r.returncode, EXIT, r.stdout + r.stderr)

    def test_same_wav_but_another_comparison_state_is_stale(self):
        """the verdict was made against another script, language or model: never shown as checked"""
        for field, value in (("script_hash", "0000000000000000"), ("language", "xx"), ("stt_model", "other/model")):
            r, report, final = self.run_check(self.transcript(self.sha, compared={field: value}))
            self.assertEqual(final["transcript"]["state"], "stale", field)
            self.assertEqual(final["transcript"]["reason"], f"compared before {field} changed")
            self.assertIn(f"- Transcript of the finished mix: stale, compared before {field} changed; run sound.py <project> transcript again", report)
            self.assertNotIn("equal to the narration", report)

    def test_broken_file_is_not_readable(self):
        dev = {"kind": "extra text", "expected": "", "heard": "danke", "after": "zu ordnen", "word": 15, "t": 6.0}
        for t, reason in (({"sha256": self.sha}, "field note missing"),
                          (self.transcript(self.sha, "equal", [dev]), "status equal does not fit 1 deviation(s)"),
                          (self.transcript(self.sha, "deviation", []), "status deviation does not fit 0 deviation(s)"),
                          (self.transcript(self.sha, "deviation", [{"kind": "extra text"}]), "deviation {'kind': 'extra text'} lacks kind, expected"),
                          ({k: v for k, v in self.transcript(self.sha).items() if k != "compared_with"}, "field compared_with missing"),
                          ([1, 2], "not a JSON object")):
            r, report, final = self.run_check(t)
            self.assertEqual(final["transcript"]["state"], "not readable", t)
            self.assertTrue(final["transcript"]["reason"].startswith("ValueError: " + reason), final["transcript"])
            self.assertIn("- Transcript of the finished mix: not readable (ValueError: " + reason, report)
            self.assertNotIn("same sound.wav", report)
            self.assertEqual(r.returncode, EXIT, r.stdout + r.stderr)

    def test_every_documented_field_is_required(self):
        """each field missing or of the wrong type: not readable with the field named (Codex review 19b)"""
        good = self.transcript(self.sha)
        for k in good:
            r, report, final = self.run_check({x: v for x, v in good.items() if x != k})
            self.assertEqual(final["transcript"]["state"], "not readable", k)
            self.assertIn(f"field {k} missing", final["transcript"]["reason"])
        for k, bad in (("script_hash", 1), ("language", None), ("stt_model", 3)):
            r, report, final = self.run_check(self.transcript(self.sha, compared={k: bad}))
            self.assertEqual(final["transcript"]["state"], "not readable", k)
            self.assertIn(f"compared_with.{k} missing or not", final["transcript"]["reason"])
        r, report, final = self.run_check({**good, "words": "x"})
        self.assertIn("field words missing or not list", final["transcript"]["reason"])
        self.assertEqual(r.returncode, EXIT, r.stdout + r.stderr)

    def test_every_state_is_documented(self):
        """the states film.py writes stand in both READMEs (Codex review 19: not readable was missing)"""
        for f in (KIT / "README.md", KIT / "sound" / "README.md"):
            text = f.read_text(encoding="utf-8")
            for state in ("checked", "stale", "not readable", "none"):
                self.assertIn(f"`{state}`", text, f"{state} in {f}")

    def test_film_without_spoken_text_gets_no_transcript_line(self):
        """music only: a finished timeline with sound, but no segment has text; no prompt to transcribe"""
        p = small("music only", scene(CARD), segments=[{"id": "a", "text": "", "duration": 3, "allow_still": True, "scene": {"kind": "a"}}])
        b = p / "out" / "_build"
        r = py(FILM, "--project", p, "check", "--page-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tl = json.loads((b / "timeline_preview.json").read_text(encoding="utf-8"))
        tl.update(source="sound", silent=False)
        (p / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={tl['total']}:sample_rate=48000",
                        "-af", "loudnorm=I=-16:TP=-2:LRA=7", "-ar", "48000", "-ac", "2", str(b / "sound.wav")], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s=640x360:r=30:d={tl['total']}",
                        "-i", str(b / "sound.wav"), "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-pix_fmt", "yuv420p",
                        "-shortest", str(p / "out" / "film.mp4")], check=True)
        set_aside(b / "final_check.json")
        r = py(FILM, "--project", p, "check")
        report = (p / "out" / "review" / "report.md").read_text(encoding="utf-8")
        final = json.loads((b / "final_check.json").read_text(encoding="utf-8"))
        self.assertIn("with sound", report)                        # the final check ran on the MP4 with its sound
        self.assertNotIn("Transcript of the finished mix", report)
        self.assertNotIn("transcript", final)
        self.assertNotIn("sound.py <project> transcript", r.stdout)


if __name__ == "__main__":
    unittest.main()
