"""The template in a fresh project: all checks green, MP4 properties, determinism, seams, sound mux.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import shutil
import subprocess
import unittest

from test_picture_helper import BASE, FILM, KIT, TEST_DIR, base, check, copy_fonts, findings, py, set_aside


class PreviewFresh(unittest.TestCase):
    """preview alone in its own fresh project: nothing from 'render' lies there before."""

    def test_preview_all_checks_green(self):
        base()
        v = TEST_DIR / "preview only"
        for f in ("out/_build/checks.json", "out/_build/timeline_preview.json", "script.json", "style.css", "scenes.js"):
            set_aside(v / f)
        r = py(KIT / "film.py", "new", v, "--overwrite", "--no-npm")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        preview = py(FILM, "--project", v, "preview")    # tools of the base project (Playwright lies there)
        self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
        rep = json.loads((v / "out" / "_build" / "checks.json").read_text(encoding="utf-8"))
        self.assertEqual((rep["errors"], rep["warnings"]), (0, 0), rep["findings"])
        self.assertGreater(rep["samples"], 100)
        self.assertFalse(rep["every_frame"])                # preview samples on a grid
        names = sorted(f.name for f in (v / "out" / "review").glob("*.png"))
        self.assertEqual(sum(n.startswith("sheet_") for n in names), 3, names)
        self.assertEqual(sum(n.startswith("strip_change") for n in names), 2, names)
        self.assertIn("phone_360px_keyframes.png", names)
        self.assertFalse((v / "out" / "film.mp4").exists())


class Template(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p = base()
        for f in ("build.json", "film.mp4"):
            set_aside(p / "out" / f)
        cls.render = py(FILM, "render")
        cls.build = json.loads((p / "out" / "build.json").read_text(encoding="utf-8")) if (p / "out" / "build.json").exists() else None

    def test_render_mp4_properties(self):
        self.assertEqual(self.render.returncode, 0, self.render.stdout + self.render.stderr)
        g = self.build["final_check"]["measured"]["ffprobe"]
        self.assertEqual((g["codec"], g["width"], g["height"], g["fps"], g["pix_fmt"], g["frames"], g["sound"]),
                         ("h264", 1920, 1080, 30.0, "yuv420p", 520, False))
        self.assertAlmostEqual(g["duration_s"], 17.33, delta=0.05)
        self.assertIn("every frame", self.render.stdout)        # render checks the page on every actual frame
        self.assertEqual(self.build["final_check"]["errors"], [])
        self.assertTrue(all(n["ok"] for n in self.build["final_check"]["measured"]["seams"]))
        self.assertTrue(self.build["determinism"]["equal"])
        self.assertTrue(self.build["sound"].startswith("silent"))
        for f in ("film_web.mp4", "poster.jpg", "review/report.md", "review/mp4_stills.png"):
            self.assertTrue((BASE / "out" / f).stat().st_size > 1000, f)

    def test_strip_and_crop(self):
        r = py(FILM, "strip", "3.6", "0.3")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((BASE / "out" / "review" / "strip_t003.60_0.30s.png").exists())
        r = py(FILM, "crop", "9", "1300", "500")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((BASE / "out" / "review" / "crop_t009.00_x1300_y500.png").exists())

    def test_shifted_part_is_noticed(self):
        """Damage: a part starts one frame too late (classic error in parallel rendering)."""
        v = TEST_DIR / "damage seam"
        (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
        copy_fonts(v)
        for f in ("script.json", "style.css", "scenes.js"):
            shutil.copy2(BASE / f, v / f)
        boundaries = self.build["boundaries"]
        # choose the seam with the most motion (at a calm place a shifted frame is invisible and harmless)
        seams = self.build["final_check"]["measured"]["seams"]
        g = max(seams, key=lambda n: max(n["jump_reference"]))["frame"]
        i = boundaries.index(g)
        rc, _, out = check(v, "--page-only")          # creates data.js of the variant
        self.assertEqual(rc, 0, out)
        parts = []
        for k in range(len(boundaries) - 1):
            src = BASE / "out" / "_build" / f"part{k}.mp4"
            dst = v / "out" / "_build" / f"part{k}.mp4"
            if k == i:
                r = subprocess.run(["node", str(BASE / "tools" / "render" / "render.mjs"), str(v / "out" / "_build" / "data.js"), str(v),
                                    "video", str(dst), str(boundaries[k] + 1), str(boundaries[k + 1] + 1)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            else:
                shutil.copy2(src, dst)
            parts.append(dst.name)
        (v / "out" / "_build" / "parts.txt").write_text("".join(f"file '{t}'\n" for t in parts), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(v / "out" / "_build" / "parts.txt"),
                        "-c:v", "copy", str(v / "out" / "film.mp4")], check=True)
        (v / "out" / "build.json").write_text(json.dumps({"boundaries": boundaries, "sound": "silent"}), encoding="utf-8")
        rc, rep, out = check(v)
        self.assertEqual(rc, 1, out)
        self.assertIn(f"Seam at frame {g}", out)

    def test_sound_is_muxed_and_measured(self):
        """sound.wav and timeline.json as from the sound part: sine tone normalised to −16 LUFS, preview timeline with
        the script_hash that sound.py status expects, and "silent": false. Then two damaged masters as a counter-check."""
        v = TEST_DIR / "with sound"
        (v / "out" / "_build").mkdir(parents=True, exist_ok=True)
        copy_fonts(v)
        for f in ("script.json", "style.css", "scenes.js"):
            shutil.copy2(BASE / f, v / f)
        set_aside(v / "timeline.json")
        r = py(FILM, "--project", v, "check", "--page-only")        # writes timeline_preview.json including script_hash
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tl = json.loads((v / "out" / "_build" / "timeline_preview.json").read_text(encoding="utf-8"))
        tl.update(source="sound", silent=False)
        (v / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={tl['total']}:sample_rate=48000",
                        "-af", "loudnorm=I=-16:TP=-2:LRA=7", "-ar", "48000", "-ac", "2", str(v / "out" / "_build" / "sound.wav")], check=True)
        set_aside(v / "out" / "build.json")
        r = py(FILM, "--project", v, "render", "--parts", "2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        build = json.loads((v / "out" / "build.json").read_text(encoding="utf-8"))
        self.assertEqual(build["sound"], "sound.wav")
        self.assertTrue(build["final_check"]["measured"]["ffprobe"]["sound"])
        l = build["final_check"]["measured"]["loudness"]
        self.assertAlmostEqual(l["integrated_lufs"], -16.0, delta=1.0)
        self.assertLessEqual(l["true_peak_dbfs"], -1.0)
        # damaged masters: sound in the MP4 replaced, check measures the MP4 and must turn red
        quiet = ["-f", "lavfi", "-i", f"sine=frequency=600:duration={tl['total']}:sample_rate=48000", "-af", "volume=-24dB"]
        peak = ["-f", "lavfi", "-i", f"aevalsrc=sin(2*PI*440*t)*(0.234+1.106*between(t\\,1.0\\,1.004)):s=48000:d={tl['total']}"]
        for name, source, expected in (("quiet", quiet, "Loudness in the MP4"), ("peak", peak, "True peak in the MP4")):
            w = TEST_DIR / f"with sound {name}"
            (w / "out" / "_build").mkdir(parents=True, exist_ok=True)
            copy_fonts(w)
            for f in ("script.json", "style.css", "scenes.js", "timeline.json", "out/build.json", "out/_build/sound.wav"):
                shutil.copy2(v / f, w / f)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(v / "out" / "film.mp4"), *source, "-map", "0:v", "-map", "1:a",
                            "-ac", "2", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(w / "out" / "film.mp4")], check=True)
            set_aside(w / "out" / "_build" / "final_check.json")
            r = py(FILM, "--project", w, "check")
            e = json.loads((w / "out" / "_build" / "final_check.json").read_text(encoding="utf-8"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertTrue(any(expected in f for f in e["errors"]), (name, e["measured"].get("loudness"), e["errors"]))


if __name__ == "__main__":
    unittest.main()
