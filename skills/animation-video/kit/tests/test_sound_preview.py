"""sound.py preview: runs under Python 3.12 and 3.14 with the standard library only, writes only
out\\_build\\timeline_preview.json in the contract format and overwrites nothing finished. Offline, without takes.
The German narration in the scripts is test data."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h

# import block: everything outside the standard library and the kit modules raises ImportError
STDLIB_ONLY = """
import sys, importlib.abc
_ALLOWED = set(sys.stdlib_module_names) | {"sound", "number_words", "orc"}
class _Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name.split(".")[0] not in _ALLOWED:
            raise ImportError("blocked (not standard library): " + name)
        return None
sys.meta_path.insert(0, _Block())
"""

SEGS = [
    {"id": "a", "text": "{opening}Hallo und willkommen zu diesem kurzen Film über einen ganz einfachen Gedanken, der hilft.",
     "scene": {"kind": "title"}},
    {"id": "b", "text": "Dann folgt der zweite Teil mit {pointe}genau dem Wort, auf das es ankommt, und einem Schluss.",
     "pause_before": 1.0},
    {"id": "ende", "text": "", "duration": 2.0},
]


def script(segs=None, **header):
    d = {"title": "Preview test", "segments": segs or SEGS}
    d.update(header)
    return d


def interpreters():
    return [(n, p) for n, p in (("3.12", h.PY312), ("3.14", h.PY314)) if os.path.isfile(p)]


class TestPreview(unittest.TestCase):
    def project(self, d):
        p = h.temp_project("preview")
        h.write_script(p, d)
        return p

    def test_import_block_works(self):
        """Counter-check: without this certainty 'standard library only' would not be proven."""
        import subprocess
        py = interpreters()[0][1]
        r = subprocess.run([py, "-X", "utf8", "-c", STDLIB_ONLY + "\nimport numpy"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("blocked", r.stderr)

    def test_both_interpreters_stdlib_only(self):
        self.assertTrue(interpreters(), "neither Python 3.12 nor 3.14 found")
        for name, py in interpreters():
            with self.subTest(python=name):
                p = self.project(script(fps=25))
                r = h.sound_cli(p, "preview", python=py, prelude=STDLIB_ONLY)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertNotIn("WARNING", r.stderr)
                tl = h.read_json(os.path.join(p, "out", "_build", "timeline_preview.json"))
                self.assertEqual(set(tl), {"source", "script_hash", "silent", "total", "fps", "segments", "markers"})
                self.assertIs(tl["silent"], False)
                self.assertEqual((tl["source"], tl["fps"]), ("preview", 25))
                self.assertEqual([s["id"] for s in tl["segments"]], ["a", "b", "ende"])
                self.assertEqual(tl["segments"][2]["silent"], True)
                self.assertAlmostEqual(tl["segments"][2]["end"] - tl["segments"][2]["start"], 2.0, places=3)
                self.assertAlmostEqual(tl["segments"][1]["start"] - tl["segments"][0]["end"], 1.0, places=3)
                w = tl["segments"][0]["words"][0]
                self.assertEqual(set(w), {"w", "s", "e", "markers"})
                self.assertEqual((w["w"], w["s"], w["markers"]), ("Hallo", 0.6, ["opening"]))
                pointe = next(x for x in tl["segments"][1]["words"] if x["markers"] == ["pointe"])
                self.assertEqual(pointe["w"], "genau")
                self.assertEqual(tl["markers"], {"opening": 0.6, "pointe": pointe["s"]})
                # 140 WPM: 14 words in a -> 14 * 60/140 s plus 0.25 s after the sentence period
                self.assertAlmostEqual(tl["segments"][0]["end"] - 0.6, 14 * 60 / 140 + 0.25, places=2)

    def test_overwrites_nothing_finished(self):
        p = self.project(script())
        os.makedirs(os.path.join(p, "out"), exist_ok=True)
        finished = {"timeline.json": b'{"source": "sound"}', os.path.join("out", "film.vtt"): b"WEBVTT\n\nREAL",
                    os.path.join("out", "film.mp4"): b"\x00MP4", os.path.join("out", "film_web.mp4"): b"\x00WEB"}
        for rel, content in finished.items():
            h.write_bytes(os.path.join(p, rel), content)
        before = {rel: os.stat(os.path.join(p, rel)).st_mtime_ns for rel in finished}
        r = h.sound_cli(p, "preview")
        self.assertEqual(r.returncode, 0, r.stderr)
        for rel, content in finished.items():
            self.assertEqual(h.read_bytes(os.path.join(p, rel)), content, rel)
            self.assertEqual(os.stat(os.path.join(p, rel)).st_mtime_ns, before[rel], rel)
        written = sorted(os.path.relpath(os.path.join(d, f), p) for d, _, fs in os.walk(p) for f in fs)
        self.assertEqual(written, sorted(list(finished) + ["script.json", os.path.join("out", "_build", "timeline_preview.json")]))

    def test_duplicate_marker_aborts(self):
        segs = [dict(SEGS[0]), dict(SEGS[1], text=SEGS[1]["text"].replace("{pointe}", "{opening}"))]
        p = self.project(script(segs))
        r = h.sound_cli(p, "preview")
        self.assertEqual(r.returncode, 1)
        self.assertIn("twice", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)
        self.assertFalse(os.path.exists(os.path.join(p, "out", "_build", "timeline_preview.json")))

    def test_short_segment_warns(self):
        segs = SEGS[:2] + [{"id": "kurz", "text": "Nur fünf Wörter hier drin."}]
        r = h.sound_cli(self.project(script(segs)), "preview")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("WARNING: Segment kurz has 5 words (< 12)", r.stderr)
        self.assertNotIn("Segment a ", r.stderr)

    def test_silent_segment_without_duration_aborts(self):
        r = h.sound_cli(self.project(script(SEGS[:2] + [{"id": "leer", "text": ""}])), "preview")
        self.assertEqual(r.returncode, 1)
        self.assertIn("leer", r.stderr)


if __name__ == "__main__":
    unittest.main()
