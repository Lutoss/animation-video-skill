"""Fix round 1: interface to the picture part ('sound.py <project> status', script_hash, silent), frame rate, gaps in
the alignment and cache key of the alignment. Offline, without takes from the course; ffmpeg needed.
The German narration in the scripts is test data."""
import os, sys, types, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h
from test_sound_preview import STDLIB_ONLY, interpreters
import sound


def silent_script(**header):
    d = {"title": "Silent", "lead_in": 0, "pause": 0, "lead_out": 0.5, "budget_usd": 1.0,
         "segments": [{"id": "a", "text": "{opening}", "duration": 2.0, "scene": {"kind": "title"}},
                      {"id": "b", "text": "", "duration": 3.0}]}
    d.update(header)
    return d


class TestStatus(unittest.TestCase):
    def project(self, d):
        p = h.temp_project("status")
        h.write_script(p, d)
        return p

    def test_status_both_interpreters_stdlib_only(self):
        self.assertTrue(interpreters())
        for name, py in interpreters():
            with self.subTest(python=name):
                p = self.project(silent_script())
                r = h.sound_cli(p, "status", python=py, prelude=STDLIB_ONLY)
                self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "no timeline.json", ""))
                r = h.sound_cli(p, "assemble", python=py, prelude=STDLIB_ONLY)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = h.sound_cli(p, "status", python=py, prelude=STDLIB_ONLY)
                self.assertEqual((r.returncode, r.stdout.strip(), r.stderr), (0, "current", ""))
                d = silent_script()
                d["segments"][1]["duration"] = 4.0               # the case from the picture part: 3 -> 4 s
                h.write_script(p, d)
                r = h.sound_cli(p, "status", python=py, prelude=STDLIB_ONLY)
                self.assertEqual(r.returncode, 1)
                self.assertEqual(r.stdout, "")
                self.assertEqual(len(r.stderr.strip().splitlines()), 1)
                self.assertTrue(r.stderr.startswith("stale: "), r.stderr)

    def test_what_goes_into_the_fingerprint(self):
        p = self.project(silent_script())
        self.assertEqual(h.sound_cli(p, "assemble").returncode, 0)
        tl = h.read_json(os.path.join(p, "timeline.json"))
        self.assertEqual(tl["script_hash"], sound.script_hash(p, sound.load(p)))
        harmless = [lambda d: d["segments"][0].update(scene={"kind": "image"}), lambda d: d.update(budget_usd=5),
                    lambda d: d.update(checks={"x": 1}), lambda d: d["segments"][0].update(image="a.png")]
        relevant = {"duration": lambda d: d["segments"][1].update(duration=3.5),
                    "pause_before": lambda d: d["segments"][1].update(pause_before=1.0),
                    "text": lambda d: d["segments"][1].update(text="{neu}"),
                    "fps": lambda d: d.update(fps=25), "lead_out": lambda d: d.update(lead_out=1.0),
                    "music": lambda d: d.update(music={"file": "x.wav"}), "voice": lambda d: d.update(voice="Kore"),
                    "sound": lambda d: d.update(sound={"target_wpm": 150}), "language": lambda d: d.update(language="en")}
        for change in harmless:
            d = silent_script(); change(d); h.write_script(p, d)
            r = h.sound_cli(p, "status")
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "current"), d)
        for name, change in relevant.items():
            with self.subTest(field=name):
                d = silent_script(); change(d); h.write_script(p, d)
                r = h.sound_cli(p, "status")
                self.assertEqual(r.returncode, 1, name)
                self.assertIn("stale: ", r.stderr)

    # ---------------------------------------------------------------- fix round 2, T1 and T4
    def timeline_from_preview(self, p):
        """timeline.json with the fingerprint of the current script (without takes, without sound)."""
        self.assertEqual(h.sound_cli(p, "preview").returncode, 0)
        h.write_bytes(os.path.join(p, "timeline.json"), h.read_bytes(os.path.join(p, "out", "_build", "timeline_preview.json")))
        self.assertEqual(h.sound_cli(p, "status").stdout.strip(), "current")

    def test_title_counts_exactly_when_it_is_spoken(self):
        text = "Hier spricht jemand ruhig über einen einfachen Gedanken, der beim Erklären von Software hilft."
        for direction, expected in (("Title {title}\n{text}", 1), ("Speak calmly.\n{text}", 0)):
            with self.subTest(direction=direction):
                d = {"title": "A", "direction": direction, "segments": [{"id": "a", "text": text}]}
                p = self.project(d)
                self.timeline_from_preview(p)
                d["title"] = "B"
                h.write_script(p, d)
                r = h.sound_cli(p, "status")
                self.assertEqual(r.returncode, expected, r.stdout + r.stderr)

    def test_replaced_or_missing_music_and_sfx(self):
        for field in ("music", "sfx"):
            with self.subTest(field=field):
                d = silent_script(**({"music": {"file": "assets/bed.wav"}} if field == "music"
                                     else {"sfx": [{"file": "assets/bed.wav", "marker": "opening"}]}))
                p = self.project(d)
                os.makedirs(os.path.join(p, "assets"))
                file = os.path.join(p, "assets", "bed.wav")
                h.write_bytes(file, h.wav_bytes(1.0))
                self.timeline_from_preview(p)
                h.write_bytes(file, h.wav_bytes(1.5))             # same name, different content
                r = h.sound_cli(p, "status")
                self.assertEqual(r.returncode, 1)
                self.assertTrue(r.stderr.startswith("stale: script changed"), r.stderr)
                os.replace(file, file + ".gone")
                r = h.sound_cli(p, "status")
                self.assertEqual((r.returncode, r.stderr.strip()), (1, "stale: file from music/sfx missing: assets/bed.wav"))

    def test_timeline_without_hash_is_stale(self):
        p = self.project(silent_script())
        h.write_bytes(os.path.join(p, "timeline.json"), b'{"source": "sound", "total": 5.5}')
        r = h.sound_cli(p, "status")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stderr.strip(), "stale: timeline.json has no script_hash")

    def test_preview_writes_hash(self):
        p = self.project(silent_script())
        self.assertEqual(h.sound_cli(p, "preview").returncode, 0)
        tl = h.read_json(os.path.join(p, "out", "_build", "timeline_preview.json"))
        self.assertEqual(tl["script_hash"], sound.script_hash(p, sound.load(p)))
        self.assertIs(tl["silent"], True)


class TestSilentFilm(unittest.TestCase):
    def test_no_sound_wav_and_old_one_is_moved(self):
        p = h.temp_project("silent")
        h.write_script(p, silent_script())
        build = os.path.join(p, "out", "_build")
        os.makedirs(build)
        h.write_bytes(os.path.join(build, "sound.wav"), b"OLD SOUND TRACK")
        r = h.sound_cli(p, "assemble")
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = h.read_json(os.path.join(p, "timeline.json"))
        self.assertIs(tl["silent"], True)
        self.assertEqual(tl["total"], 5.5)
        self.assertEqual(tl["markers"], {"opening": 2.0})
        self.assertFalse(os.path.exists(os.path.join(build, "sound.wav")))
        self.assertEqual(h.read_bytes(os.path.join(build, "_old", "sound.wav")), b"OLD SOUND TRACK")
        self.assertIs(h.read_json(os.path.join(build, "sound.json"))["silent"], True)
        r = h.sound_cli(p, "assemble")                            # second run: nothing left to move
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.listdir(os.path.join(build, "_old")), ["sound.wav"])

    def test_film_with_sound_without_sound_wav_aborts(self):
        p = h.temp_project("nowav")
        h.synth_music(os.path.join(p, "assets", "music", "bed.wav"), 8.0)
        h.write_script(p, silent_script(music={"file": "assets/music/bed.wav", "fade_out": 1.0}))
        fake = {"pre_limiter": False, "normalization_type": "linear", "input_I": -20.0, "input_TP": -6.0}
        with mock.patch.object(sound, "normalize", return_value=fake):   # writes no sound.wav
            with self.assertRaises(SystemExit) as e:
                sound.assemble(p)
        self.assertIn("sound.wav was not written", str(e.exception))
        self.assertFalse(os.path.exists(os.path.join(p, "timeline.json")))


class TestFps(unittest.TestCase):
    def test_fps_must_be_integer(self):
        for fps in (29.97, "30", 0, True):
            p = h.temp_project("fps")
            h.write_script(p, silent_script(fps=fps))
            for command in ("preview", "assemble", "status"):
                with self.subTest(fps=fps, command=command):
                    r = h.sound_cli(p, command)
                    self.assertEqual(r.returncode, 1)
                    self.assertIn("fps must be an integer > 0", r.stderr)
            self.assertFalse(os.path.exists(os.path.join(p, "timeline.json")))
        p = h.temp_project("fps")
        h.write_script(p, silent_script(fps=25))
        self.assertEqual(h.sound_cli(p, "assemble").returncode, 0)
        self.assertEqual(h.read_json(os.path.join(p, "timeline.json"))["fps"], 25)


def reading_script(**header):
    d = {"title": "Reading text", "no_voice": True, "lead_in": 0.5, "pause": 0.5, "lead_out": 0.5, "budget_usd": 1.0,
         "segments": [{"id": "a", "text": "{opening}Nur fünf Wörter hier drin."},
                      {"id": "b", "text": "Dann ein zweiter {pointe}Satz zum Lesen.", "pause_before": 1.0},
                      {"id": "ende", "text": "", "duration": 2.0}]}
    d.update(header)
    return d


class TestNoVoice(unittest.TestCase):
    """Fix round 1, item 11: text is reading text, nothing is spoken."""

    def project(self, d):
        p = h.temp_project("reading")
        h.write_script(p, d)
        return p

    def test_preview_without_speech_warnings(self):
        p = self.project(reading_script())
        r = h.sound_cli(p, "preview")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("WARNING", r.stderr)                    # 5 words < 12 would otherwise be a warning
        tl = h.read_json(os.path.join(p, "out", "_build", "timeline_preview.json"))
        self.assertEqual([s["silent"] for s in tl["segments"]], [True, True, True])
        self.assertEqual(sorted(tl["markers"]), ["opening", "pointe"])
        self.assertIs(tl["silent"], True)
        self.assertIn("WARNING: Segment a has 5 words", h.sound_cli(self.project(reading_script(no_voice=False)),
                                                                    "preview").stderr)   # counter-check with voice

    def test_takes_refused_without_network_call(self):
        fake = h.FakeServer()
        try:
            p = self.project(reading_script())
            r = h.sound_cli(p, "takes", env=fake.env())
            self.assertEqual(r.returncode, 1)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)
            self.assertIn("no_voice", r.stderr)
            self.assertEqual(fake.requests, [])
            self.assertEqual(sorted(os.listdir(p)), ["script.json"])
        finally:
            fake.close()

    def test_assemble_without_takes_and_without_music(self):
        p = self.project(reading_script())
        os.makedirs(os.path.join(p, "out"))
        h.write_bytes(os.path.join(p, "out", "film.vtt"), b"WEBVTT\n\nOLD")
        self.assertEqual(h.sound_cli(p, "preview").returncode, 0)
        r = h.sound_cli(p, "assemble")
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = h.read_json(os.path.join(p, "timeline.json"))
        vs = h.read_json(os.path.join(p, "out", "_build", "timeline_preview.json"))
        self.assertEqual((tl["source"], tl["silent"]), ("reading_text", True))
        self.assertEqual((tl["segments"], tl["markers"], tl["total"], tl["script_hash"]),
                         (vs["segments"], vs["markers"], vs["total"], vs["script_hash"]))
        self.assertFalse(os.path.exists(os.path.join(p, "out", "_build", "sound.wav")))
        self.assertFalse(os.path.exists(os.path.join(p, "out", "film.vtt")))
        self.assertEqual(h.read_bytes(os.path.join(p, "out", "_old", "film.vtt")), b"WEBVTT\n\nOLD")
        self.assertEqual(h.sound_cli(p, "status").stdout.strip(), "current")
        h.write_script(p, reading_script(no_voice=False))         # no_voice belongs in the fingerprint
        self.assertEqual(h.sound_cli(p, "status").returncode, 1)

    def test_assemble_without_takes_with_music(self):
        p = self.project(reading_script(music={"file": "assets/music/bed.wav", "fade_out": 1.0}))
        h.synth_music(os.path.join(p, "assets", "music", "bed.wav"), 12.0)
        r = h.sound_cli(p, "assemble")
        self.assertEqual(r.returncode, 0, r.stderr)
        tl = h.read_json(os.path.join(p, "timeline.json"))
        self.assertEqual((tl["source"], tl["silent"]), ("reading_text", False))
        I, TP = h.ebur128(os.path.join(p, "out", "_build", "sound.wav"))
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        mix = h.read_json(os.path.join(p, "out", "_build", "sound.json"))["mix"]
        self.assertEqual({b["gain_db"] for b in mix["music"]["regions"]}, {0.0})   # nothing is ducked
        self.assertFalse(os.path.exists(os.path.join(p, "out", "film.vtt")))

    def test_no_voice_must_be_boolean(self):
        r = h.sound_cli(self.project(reading_script(no_voice="yes")), "preview")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no_voice must be true or false", r.stderr)


class TestDurationOnTextSegment(unittest.TestCase):
    """Fix round 1, item 12: 'duration' on a segment with text has no effect and is reported."""

    def test_warning_in_preview_and_assemble(self):
        d = reading_script()
        d["segments"][1]["duration"] = 6.0
        for command in ("preview", "assemble"):
            with self.subTest(command=command):
                p = h.temp_project("duration")
                h.write_script(p, d)
                r = h.sound_cli(p, command)
                self.assertEqual(r.returncode, 0, r.stderr)
                lines = [z for z in r.stderr.splitlines() if "'duration'" in z]
                self.assertEqual(len(lines), 1, r.stderr)
                self.assertIn("Segment b: 'duration' only works with empty text", lines[0])
                self.assertIn("pause_before", lines[0])
        p = h.temp_project("duration")
        h.write_script(p, reading_script())                       # duration only on the empty segment: no warning
        self.assertNotIn("'duration'", h.sound_cli(p, "preview").stderr)


class TestGaps(unittest.TestCase):
    def test_contiguous_gap_by_character_count(self):
        seg = {"text": "Start {m1}vier {m2}fünfzehn Ende"}
        w, _ = sound.word_times(seg, [("start", 0.0, 0.2), ("ende", 1.4, 1.7)], 10.0, "de")
        self.assertEqual([(x["w"], x["s"], x["e"]) for x in w],
                         [("Start", 10.0, 10.2), ("vier", 10.2, 10.6), ("fünfzehn", 10.6, 11.4), ("Ende", 11.4, 11.7)])
        self.assertEqual([x.get("interpolated", False) for x in w], [False, True, True, False])
        self.assertNotIn("interpolated", w[0])                   # only interpolated words carry the field
        self.assertTrue(all(x["e"] > x["s"] for x in w))         # no word with duration 0, no marker slides on

    def test_gap_at_the_end_up_to_take_duration(self):
        w, _ = sound.word_times({"text": "Eins zwei drei"}, [("eins", 0.0, 0.3)], 0.0, "de", duration=1.5)
        self.assertEqual([(x["s"], x["e"]) for x in w], [(0.0, 0.3), (0.3, 0.9), (0.9, 1.5)])


class TestAlignmentCache(unittest.TestCase):
    def test_spelling_in_the_key(self):
        p = h.temp_project("alcache")
        d = {"title": "A", "segments": [{"id": "s1", "text": "Kvasir hilft"}], "sound": {"alignment_spelling": {}}}
        h.write_script(p, d)
        os.makedirs(os.path.join(p, "takes")); os.makedirs(os.path.join(p, "out", "_build"))
        fl = os.path.join(p, "takes", "s1.flac")
        h.write_bytes(fl, h.wav_bytes(0.5))
        sound.write_json(os.path.join(p, "takes", "s1.json"), {"hash": "abc", "ok": True})
        calls = []
        fake = types.SimpleNamespace(
            model_for=lambda lang, m: "fake/model",
            align_words=lambda wav, words, model, spell=None: calls.append(spell) or [(w, 0.0, 0.1) for w in words])
        with mock.patch.dict(sys.modules, {"align": fake}):
            sound.align_take(p, d, d["segments"][0], fl)
            sound.align_take(p, d, d["segments"][0], fl)         # same key: from the cache
            self.assertEqual(calls, [None])
            d["sound"]["alignment_spelling"] = {"kvasir": "kwasir"}
            sound.align_take(p, d, d["segments"][0], fl)         # spelling changed: align again
        self.assertEqual(calls, [None, {"kvasir": "kwasir"}])


if __name__ == "__main__":
    unittest.main()
