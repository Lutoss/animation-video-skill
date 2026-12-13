"""sound.py assemble with real speech takes and real local alignment (Python 3.14 with torch/transformers).
The takes are copied from the course demo at run time; if the source folder is missing, the test skips itself.
Checked with an own measurement (ffmpeg ebur128, RMS from the stems), not with the figures from sound.json.
The German narration of the demo takes is test data."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h

REASON = None
if not os.path.isdir(os.path.join(h.SOURCE_TAKES, "takes")):
    REASON = f"source folder of the real takes missing: {h.SOURCE_TAKES} (set SOUND_TEST_TAKES)"
elif not os.path.isfile(h.PY314):
    REASON = f"Python 3.14 with torch/transformers missing: {h.PY314} (set SOUND_TEST_PY314)"


def demo(**music):
    d = h.demo_script()
    d["segments"][2]["pause_before"] = 2.5              # a measurable pause between s2 and s3
    if music:
        d["music"] = dict({"file": "assets/music/bed.wav", "start": 0.0, "fade_out": 3.5}, **music)
        d["sfx"] = [{"file": "assets/sfx/tone.wav", "marker": "r1b", "level_db": -12}]
    return d


def band_db(x, f0, width=25):
    import numpy as np
    X = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / h.SR)
    return float(20 * np.log10(X[(f > f0 - width) & (f < f0 + width)].max() + 1e-12))


@unittest.skipIf(REASON, REASON)
class TestAssemble(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = h.temp_project("assemble")
        h.set_up_demo(cls.p, demo())
        cls.r1 = h.sound_cli(cls.p, "assemble", python=h.PY314)
        cls.tl1 = h.read_json(os.path.join(cls.p, "timeline.json")) if cls.r1.returncode == 0 else None
        build = os.path.join(cls.p, "out", "_build")
        cls.meas1 = h.ebur128(os.path.join(build, "sound.wav")) if cls.r1.returncode == 0 else None
        cls.json1 = h.read_json(os.path.join(build, "sound.json")) if cls.r1.returncode == 0 else None
        cls.format1 = h.ffprobe_stream(os.path.join(build, "sound.wav")) if cls.r1.returncode == 0 else None
        # second run in the same project with music bed and sound effect (alignment comes from the take cache)
        h.synth_music(os.path.join(cls.p, "assets", "music", "bed.wav"))
        h.synth_sfx(os.path.join(cls.p, "assets", "sfx", "tone.wav"))
        h.write_script(cls.p, demo(gap_db=12))
        cls.r2 = h.sound_cli(cls.p, "assemble", python=h.PY314)
        cls.tl2 = h.read_json(os.path.join(cls.p, "timeline.json")) if cls.r2.returncode == 0 else None
        cls.meas2 = h.ebur128(os.path.join(build, "sound.wav")) if cls.r2.returncode == 0 else None
        cls.gaps2 = cls.gaps() if cls.r2.returncode == 0 else None

    @classmethod
    def gaps(cls):
        """Voice minus bed in dB: during speech (spoken segments) and in the pause s2 -> s3."""
        import numpy as np
        build = os.path.join(cls.p, "out", "_build")
        v = h.load_audio(os.path.join(build, "voice.wav"), 1)[:, 0]
        b = h.load_audio(os.path.join(build, "bed.wav"), 2)
        tl = h.read_json(os.path.join(cls.p, "timeline.json"))
        m = np.zeros(len(v), bool)
        for s in tl["segments"]:
            if not s["silent"]:
                m[int(s["start"] * h.SR):int(s["end"] * h.SR)] = True
        s2, s3 = tl["segments"][1], tl["segments"][2]
        p0, p1 = int((s2["end"] + 1.0) * h.SR), int((s3["start"] - 0.35) * h.SR)   # after hold+recover, before the lead
        V = h.rms_db(v[m])
        return {"speech": V - h.rms_db(b[m]), "pause": V - h.rms_db(b[p0:p1]), "pause_s": (p1 - p0) / h.SR, "bed": b, "v": v}

    # ---------------------------------------------------------------- voice only
    def test_1_runs(self):
        self.assertEqual(self.r1.returncode, 0, self.r1.stderr)
        self.assertEqual(self.r2.returncode, 0, self.r2.stderr)

    def test_timeline_in_contract_format(self):
        tl = self.tl1
        self.assertEqual(set(tl), {"source", "script_hash", "takes_state", "silent", "total", "fps", "segments", "markers"})   # takes_state since 14b
        self.assertIs(tl["silent"], False)
        self.assertEqual((tl["source"], tl["fps"]), ("sound", 30))
        self.assertEqual([s["id"] for s in tl["segments"]], ["s1", "s2", "s3", "s4", "abspann"])
        for s in tl["segments"]:
            self.assertEqual(set(s), {"id", "start", "end", "silent", "words"})
            for w in s["words"]:
                self.assertLessEqual(set(w), {"w", "s", "e", "markers", "interpolated"})
                self.assertTrue({"w", "s", "e", "markers"} <= set(w))
                self.assertTrue(s["start"] <= w["s"] <= w["e"] <= s["end"] + 0.05, (s["id"], w))
        self.assertEqual(list(tl["markers"]), ["l1", "r1", "r1b", "m1", "m2", "m3", "f1", "f2"])
        self.assertAlmostEqual(tl["total"], tl["segments"][-1]["end"] + 0.8, places=3)

    def test_markers_on_the_word_start(self):
        tl = self.tl1
        carrier = {m: w for s in tl["segments"] for w in s["words"] for m in w["markers"]}
        for m, t in tl["markers"].items():
            self.assertEqual(t, carrier[m]["s"], m)
        self.assertEqual(carrier["r1b"]["w"], "Backstube.")
        self.assertEqual(carrier["f2"]["w"], "Nutzen,")
        times = list(tl["markers"].values())
        self.assertEqual(times, sorted(times))
        # independent of the aligner: l1 sits on the first word of s2; silence before, voice after
        v = h.load_audio(os.path.join(self.p, "out", "_build", "voice.wav"), 1)[:, 0]
        t = tl["markers"]["l1"]
        before = h.rms_db(v[int((t - 0.20) * h.SR):int((t - 0.04) * h.SR)])
        after = h.rms_db(v[int(t * h.SR):int((t + 0.16) * h.SR)])
        self.assertGreater(after - before, 15, (before, after))

    def test_loudness_and_format(self):
        I, TP = self.meas1
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        self.assertEqual(self.format1, (48000, 2))

    def test_sound_json_and_vtt(self):
        j = self.json1
        self.assertIn("not listened to", j["note"])
        self.assertEqual(sorted(j["tempo_per_take"]), ["s1", "s2", "s3", "s4"])
        self.assertIn("too fast", j["tempo_per_take"]["s1"]["warning"])         # real take: 174.9 WPM at target 145
        self.assertIsNone(j["tempo_per_take"]["s3"]["warning"])
        self.assertIsNone(j["mix"])
        n = sum(1 for s in self.tl1["segments"] for w in s["words"] if w.get("interpolated"))
        self.assertEqual(j["interpolated_words"]["total"], n)
        self.assertIs(j["silent"], False)
        with open(os.path.join(self.p, "out", "film.vtt"), encoding="utf-8") as f:
            vtt = f.read()
        self.assertTrue(vtt.startswith("WEBVTT"))
        self.assertIn("Das ist eine Demo des Video-Baukastens.", vtt)

    # ---------------------------------------------------------------- with music bed and sound effect
    def test_with_music_loudness(self):
        I, TP = self.meas2
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        # regression 2026-12-06: with loudnorm's own measured_I, voice + bed landed at -15.7 LUFS
        self.assertLessEqual(abs(I + 16), 0.15, I)

    def test_bed_under_speech_by_the_gap_and_higher_in_pauses(self):
        a = self.gaps2
        self.assertGreater(a["pause_s"], 0.8)
        self.assertAlmostEqual(a["speech"], 12.0, delta=1.0)
        self.assertLess(a["pause"], a["speech"] - 4.0, a)

    def test_sound_effect_sits_at_the_marker(self):
        b, t = self.gaps2["bed"].mean(1), self.tl2["markers"]["r1b"]
        after = band_db(b[int(t * h.SR):int((t + 0.25) * h.SR)], 880)
        before = band_db(b[int((t - 0.5) * h.SR):int((t - 0.25) * h.SR)], 880)
        self.assertGreater(after - before, 10, (before, after))

    def test_timeline_independent_of_the_music(self):
        without = lambda tl: {k: v for k, v in tl.items() if k != "script_hash"}   # music belongs in the fingerprint
        self.assertEqual(without(self.tl1), without(self.tl2))
        self.assertNotEqual(self.tl1["script_hash"], self.tl2["script_hash"])

    # ---------------------------------------------------------------- built-in faults
    def test_z_different_gap_is_measured(self):
        h.write_script(self.p, demo(gap_db=18))
        r = h.sound_cli(self.p, "assemble", python=h.PY314)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertAlmostEqual(type(self).gaps()["speech"], 18.0, delta=1.0)

    def test_z_duplicate_marker_aborts(self):
        d = demo()
        d["segments"][3]["text"] = d["segments"][3]["text"].replace("{f2}", "{l1}")
        h.write_script(self.p, d)
        r = h.sound_cli(self.p, "assemble", python=h.PY314)
        self.assertEqual(r.returncode, 1)
        self.assertIn("marker {l1} occurs twice", r.stderr)

    def test_z_stale_take_aborts(self):
        d = demo()
        d["segments"][1]["text"] = d["segments"][1]["text"].replace("Echtzeit", "Sekunden")
        h.write_script(self.p, d)
        r = h.sound_cli(self.p, "assemble", python=h.PY314)
        self.assertEqual(r.returncode, 1)
        self.assertIn("stale: s2", r.stderr)

    def test_z_missing_music_file_aborts(self):
        d = demo(gap_db=12)
        d["music"]["file"] = "assets/music/doesnotexist.wav"
        h.write_script(self.p, d)
        r = h.sound_cli(self.p, "assemble", python=h.PY314)
        self.assertEqual(r.returncode, 1)
        self.assertIn("doesnotexist.wav", r.stderr)

    def test_z_voice_profile_error_does_not_stop_the_sound(self):
        """Codex review 14: an error in the side measurement becomes one line, sound.wav and timeline.json are still made"""
        h.write_script(self.p, demo())
        sound_dir = os.path.dirname(h.SOUND_PY)
        prelude = (f"import sys; sys.path.insert(0, {sound_dir!r}); import voice_profile\n"
                   "def broken(*a, **k): raise ValueError('measurement broken')\n"
                   "voice_profile.measure = broken")
        r = h.sound_cli(self.p, "assemble", python=h.PY314, prelude=prelude)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Voice profile not evaluable: ValueError: measurement broken", r.stderr)
        build = os.path.join(self.p, "out", "_build")
        vp = h.read_json(os.path.join(build, "voice-profile.json"))
        self.assertIn("not evaluable", vp["skipped"])
        self.assertEqual(vp["script_hash"], h.read_json(os.path.join(self.p, "timeline.json"))["script_hash"])
        self.assertIn("not evaluable", h.read_json(os.path.join(build, "sound.json"))["voice_profile"]["skipped"])


class TestMusicOnly(unittest.TestCase):
    """Film without speech, music bed only (e.g. a short animation): no ducking, still -16 LUFS.
    Regression 2026-12-06: without a voice the reference was missing, the bed landed at -60 dB and was not normalised."""

    def test_music_only(self):
        p = h.temp_project("musiconly")
        h.synth_music(os.path.join(p, "assets", "music", "bed.wav"), 20.0)
        h.write_script(p, {"title": "Music only", "lead_in": 0, "pause": 0, "lead_out": 0,
                           "music": {"file": "assets/music/bed.wav", "fade_out": 2.0},
                           "segments": [{"id": "a", "text": "", "duration": 6.0}, {"id": "b", "text": "", "duration": 6.0}]})
        r = h.sound_cli(p, "assemble")
        self.assertEqual(r.returncode, 0, r.stderr)
        I, TP = h.ebur128(os.path.join(p, "out", "_build", "sound.wav"))
        self.assertLessEqual(abs(I + 16), 0.5, I)
        self.assertLessEqual(TP, -1.5, TP)
        self.assertIs(h.read_json(os.path.join(p, "timeline.json"))["silent"], False)
        mix = h.read_json(os.path.join(p, "out", "_build", "sound.json"))["mix"]
        self.assertEqual({b["gain_db"] for b in mix["music"]["regions"]}, {0.0})


if __name__ == "__main__":
    unittest.main()
