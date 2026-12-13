"""Voice profile (2026-12-13): even takes report nothing; a take with a different pitch, one with a different tempo and
a jump between neighbours are reported with take and metric; without numpy the measurement skips itself with one line.
Checked through sound.measure_voice_profile, the place assemble calls. Offline, signals are created at run time.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_sound_*.py" -v
"""
import io, json, math, os, struct, sys, unittest, wave
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import test_sound_helper as h
import sound

SR = 24000
DURATION = 6.0


def voice(path, f0, duration=DURATION, level_db=-20.0):
    """voiced tone: fundamental f0 with ten harmonics (1/k), 0.2 s silence at both edges"""
    n, edge = int(duration * SR), int(0.2 * SR)
    amp = 10 ** (level_db / 20) * 32767 / sum(1 / k for k in range(1, 11))
    values = [0] * edge + [int(amp * sum(math.sin(2 * math.pi * f0 * k * i / SR) / k for k in range(1, 11))) for i in range(n)] + [0] * edge
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(struct.pack(f"<{len(values)}h", *values))


class VoiceProfile(unittest.TestCase):
    def project(self, name, takes):
        """takes: [(id, f0, words)]; 6 s of sound per take, the word count sets the tempo (15 words = 150 WPM)"""
        p = h.temp_project(f"voice_profile_{name}")
        h.write_script(p, {"title": name, "segments": [{"id": x[0], "text": "wort " * x[2]} for x in takes]})
        d = sound.load(p)
        entries, t = [], 0.6
        for i, f0, w, *vc in takes:
            f = os.path.join(p, f"{i}.wav")
            voice(f, f0)
            entries.append({"id": i, "file": f, "take": f, "words": w, "start_s": round(t, 3), "mood": None,
                            "voice": vc[0] if vc else sound.voice_of(d, {})})
            t += DURATION + 1.0
        return p, d, entries

    def check(self, name, takes):
        p, d, e = self.project(name, takes)
        warnings = []
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            vp = sound.measure_voice_profile(p, d, e, os.path.join(p, "voice-profile.json"), warnings)
        self.assertEqual(h.read_json(os.path.join(p, "voice-profile.json"))["warnings"], vp["warnings"])
        return vp, warnings

    def test_measurement_hits_known_values(self):
        vp, _ = self.check("values", [("a", 200, 15), ("b", 120, 20)])
        a, b = vp["takes"]
        self.assertAlmostEqual(a["f0_hz"], 200, delta=2)
        self.assertAlmostEqual(b["f0_hz"], 120, delta=2)
        self.assertAlmostEqual(a["wpm"], 150, delta=3)
        self.assertAlmostEqual(b["wpm"], 200, delta=4)
        self.assertAlmostEqual(a["lufs"], b["lufs"], delta=1.0)

    def test_even_takes_report_nothing(self):
        vp, warnings = self.check("even", [(f"s{k}", 200 + k, 15) for k in range(5)])
        self.assertEqual(vp["warnings"], [])
        self.assertEqual(warnings, [])

    def test_different_pitch(self):
        vp, warnings = self.check("pitch", [("s1", 200, 15), ("s2", 200, 15), ("hoch", 260, 15), ("s4", 200, 15), ("s5", 200, 15)])
        median = {(w["take"], w["metric"]) for w in vp["warnings"] if not w["metric"].startswith("jump")}
        self.assertEqual(median, {("hoch", "pitch")})
        w = next(x for x in vp["warnings"] if x["metric"] == "pitch")
        self.assertAlmostEqual(w["value"], 260, delta=3)
        self.assertEqual(w["t"], vp["takes"][2]["start_s"])
        self.assertTrue(any(x.startswith("Voice profile: Take hoch") and "pitch" in x for x in warnings), warnings)

    def test_different_tempo(self):
        vp, _ = self.check("tempo", [("s1", 200, 15), ("s2", 200, 15), ("schnell", 200, 22), ("s4", 200, 15), ("s5", 200, 15)])
        median = {(w["take"], w["metric"]) for w in vp["warnings"] if not w["metric"].startswith("jump")}
        self.assertEqual(median, {("schnell", "tempo")})

    def test_jump_between_neighbours(self):
        """both takes are within the median's range, but stand audibly against each other"""
        vp, _ = self.check("jump", [("s1", 200, 15), ("s2", 200, 15), ("tief", 180, 13), ("hoch", 222, 17), ("s5", 200, 15)])
        self.assertEqual([w for w in vp["warnings"] if not w["metric"].startswith("jump")], [])
        self.assertEqual({(w["take"], w["metric"]) for w in vp["warnings"]}, {("hoch", "jump_pitch"), ("hoch", "jump_tempo")})

    def test_threshold_in_the_script(self):
        p, d, e = self.project("threshold", [("s1", 200, 15), ("s2", 200, 15), ("hoch", 260, 15), ("s4", 200, 15)])
        d["sound"] = {"voice_profile_pitch_st": None, "voice_profile_jump_st": None}
        with redirect_stderr(io.StringIO()):
            vp = sound.measure_voice_profile(p, d, e, os.path.join(p, "voice-profile.json"), [])
        self.assertEqual(vp["warnings"], [])
        self.assertAlmostEqual(vp["takes"][2]["f0_hz"], 260, delta=3)   # it is still measured

    def test_two_voices_even_in_themselves_report_nothing(self):
        """narrator around 210 Hz, guest around 120 Hz alternating: no median and no jump comparison across the voices"""
        takes = [("e1", 210, 15, "Erzaehlerin"), ("g1", 120, 15, "Gast"), ("e2", 212, 15, "Erzaehlerin"),
                 ("g2", 121, 15, "Gast"), ("e3", 209, 15, "Erzaehlerin"), ("g3", 119, 15, "Gast")]
        vp, warnings = self.check("two voices", takes)
        self.assertEqual(vp["warnings"], [])
        self.assertEqual(warnings, [])
        self.assertEqual(sorted(vp["voices"]), ["Erzaehlerin", "Gast"])
        self.assertAlmostEqual(vp["voices"]["Erzaehlerin"]["median"]["f0_hz"], 210, delta=3)
        self.assertAlmostEqual(vp["voices"]["Gast"]["median"]["f0_hz"], 120, delta=3)
        self.assertEqual([z["voice"] for z in vp["takes"]], [t[3] for t in takes])
        self.assertEqual(vp["notes"], [])

    def test_outlier_within_one_voice(self):
        takes = [("e1", 210, 15, "Erzaehlerin"), ("g1", 120, 15, "Gast"), ("e2", 210, 15, "Erzaehlerin"),
                 ("g2", 155, 15, "Gast"), ("e3", 210, 15, "Erzaehlerin"), ("g3", 120, 15, "Gast"), ("g4", 120, 15, "Gast")]
        vp, warnings = self.check("outlier voice", takes)
        self.assertEqual({(w["take"], w["metric"]) for w in vp["warnings"]},
                         {("g2", "pitch"), ("g2", "jump_pitch"), ("g3", "jump_pitch")})
        w = next(x for x in vp["warnings"] if x["metric"] == "jump_pitch" and x["take"] == "g2")
        self.assertIn("against g1", w["text"])                     # previous take of the same voice, not e2
        self.assertTrue(any("Take g2 (voice Gast," in x for x in warnings), warnings)

    def test_voice_with_two_takes_gives_note_instead_of_warning(self):
        takes = [("e1", 210, 15, "Erzaehlerin"), ("e2", 210, 15, "Erzaehlerin"), ("z1", 120, 15, "Zitat"),
                 ("e3", 210, 15, "Erzaehlerin"), ("z2", 135, 22, "Zitat")]
        p, d, e = self.project("two takes", takes)
        out, warnings = io.StringIO(), []
        with redirect_stderr(io.StringIO()), redirect_stdout(out):
            vp = sound.measure_voice_profile(p, d, e, os.path.join(p, "voice-profile.json"), warnings)
        self.assertEqual([w for w in vp["warnings"] if not w["metric"].startswith("jump")], [])
        self.assertEqual(vp["notes"], ["Voice Zitat: 2 take(s), under 3 no comparison with the median"])
        self.assertIn("Voice profile: Voice Zitat: 2 take(s), under 3 no comparison with the median", out.getvalue())
        self.assertFalse(vp["voices"]["Zitat"]["compared"])

    def test_silence_does_not_count_as_speech(self):
        """Codex review 14: 1 s of null signal with 5 words gave 300 WPM, 20 ms of silence 15,000 WPM"""
        import voice_profile
        p = h.temp_project("voice_profile_silence_measure")
        for name, duration in (("one", 1.0), ("short", 0.02), ("ten ms", 0.01)):
            f = os.path.join(p, f"{name}.wav")
            with wave.open(f, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
                w.writeframes(b"\0\0" * int(duration * SR))
            m = voice_profile.measure(f, 5)
            self.assertEqual((m["speech_time_s"], m["wpm"], m.get("silent")), (0.0, None, True), (name, m))

    def test_silent_take_stays_out_of_median_and_jumps(self):
        takes = [("s1", 200, 15), ("s2", 200, 15), ("leer", 200, 15), ("s4", 200, 15), ("s5", 200, 15)]
        p, d, e = self.project("silence", takes)
        with wave.open(e[2]["file"], "wb") as w:   # the same take, but without signal
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes(b"\0\0" * int(DURATION * SR))
        out, warnings = io.StringIO(), []
        with redirect_stderr(io.StringIO()), redirect_stdout(out):
            vp = sound.measure_voice_profile(p, d, e, os.path.join(p, "voice-profile.json"), warnings)
        empty = vp["takes"][2]
        self.assertEqual((empty["speech_time_s"], empty["wpm"]), (0.0, None))
        self.assertEqual(vp["warnings"], [])
        self.assertEqual([s["takes"] for s in vp["voices"].values()], [4])
        self.assertAlmostEqual(vp["median"]["wpm"], 150, delta=3)
        self.assertEqual(vp["notes"], ["Take leer (at 0:14.6): no signal (silence or under 20 ms), not compared"])
        self.assertIn("no signal", out.getvalue())

    def test_short_take_does_not_count_towards_the_minimum(self):
        """Codex review 14b: takes under 20 ms bypassed the silence marker and counted towards the three takes of the comparison"""
        p, d, e = self.project("short", [("s1", 200, 15), ("s2", 200, 15), ("kurz", 200, 15)])
        with wave.open(e[2]["file"], "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes(b"\0\0" * int(0.01 * SR))
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            vp = sound.measure_voice_profile(p, d, e, os.path.join(p, "voice-profile.json"), [])
        self.assertTrue(vp["takes"][2]["silent"])
        part = next(iter(vp["voices"].values()))
        self.assertEqual((part["takes"], part["compared"]), (2, False))

    def test_without_numpy_skips(self):
        p, d, e = self.project("without_numpy", [("s1", 200, 15), ("s2", 260, 22), ("s3", 200, 15)])
        err, warnings = io.StringIO(), []
        with mock.patch.dict(sys.modules, {"numpy": None}), redirect_stderr(err):
            vp = sound.measure_voice_profile(p, d, e, os.path.join(p, "voice-profile.json"), warnings)
        self.assertIn("Voice profile skipped: numpy missing", err.getvalue())
        self.assertEqual(warnings, [])
        stored = h.read_json(os.path.join(p, "voice-profile.json"))
        self.assertIn("numpy missing", stored["skipped"])


if __name__ == "__main__":
    unittest.main()
