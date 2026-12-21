"""Asset tools of the one-off (music.py, images.py, voice_samples.py) against the fake HTTP server: request shape,
budget gate, ledger; plus the local parts (music cut, cutout). No live call.
The German sample sentences are test data."""
import io, json, os, subprocess, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h

try:
    import numpy  # noqa: F401
    import music, images, voice_samples
    REASON = None
except (ImportError, SystemExit) as e:
    REASON = f"numpy/kit modules not loadable: {e}"


def ledger(p):
    pf = os.path.join(p, "costs.jsonl")
    if not os.path.exists(pf):
        return []
    with open(pf, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


@unittest.skipIf(REASON, REASON)
class TestTools(unittest.TestCase):
    def setUp(self):
        self.fake = h.FakeServer()
        self.p = h.temp_project("tool")
        h.write_script(self.p, {"title": "W", "budget_usd": 1.0, "segments": [{"id": "a", "text": "x"}]})
        self.old = {k: os.environ.get(k) for k in ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "ORC_PAUSE_S")}
        os.environ.update(self.fake.env())

    def tearDown(self):
        self.fake.close()
        for k, v in self.old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def budget(self, value):
        d = h.read_json(os.path.join(self.p, "script.json"))
        d["budget_usd"] = value
        h.write_script(self.p, d)

    # ---------------------------------------------------------------- music.py
    def prompt(self, text):
        p = os.path.join(self.p, "bed.txt")
        h.write_bytes(p, text.encode("utf-8"))
        return p

    def test_music_generate_request_and_ledger(self):
        files = music.generate(self.p, self.prompt("Instrumental only.\n[0:00–0:04] soft pad fades in\n[0:04–0:30] calm"), 2)
        self.assertEqual([os.path.basename(x) for x in files], ["bed_v1.wav", "bed_v2.wav"])
        self.assertEqual(h.read_bytes(files[0]), h.wav_bytes())
        a = self.fake.paid()
        self.assertEqual([x["body"]["seed"] for x in a], [1, 2])
        self.assertEqual((a[0]["body"]["model"], a[0]["body"]["modalities"], a[0]["body"]["stream"], a[0]["body"]["audio"]),
                         ("google/lyria-3-pro-preview", ["text", "audio"], True, {"format": "wav"}))
        self.assertIn("[0:00–0:04]", a[0]["body"]["messages"][0]["content"])
        self.assertEqual([(r["kind"], r["cost_usd"]) for r in ledger(self.p)], [("music", 0.08), ("music", 0.08)])
        music.generate(self.p, self.prompt("Instrumental only.\n[0:00–0:04] soft pad fades in\n[0:04–0:30] calm"), 2)
        self.assertEqual(len(self.fake.paid()), 2)           # existing variants cost nothing

    def test_music_without_time_structure_or_budget_no_call(self):
        with self.assertRaises(SystemExit) as e:
            music.generate(self.p, self.prompt("Calm instrumental music, 30 seconds."), 1)
        self.assertIn("time structure", str(e.exception))
        self.budget(0.1)                                     # expected 0.15 > 0.10
        with self.assertRaises(SystemExit) as e:
            music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("STOP LIMIT", str(e.exception))
        self.assertEqual(self.fake.requests, [])

    def test_music_check_two_models_and_suspicion(self):
        f = os.path.join(self.p, "v1.wav")
        h.write_bytes(f, h.wav_bytes(1.0))
        self.fake.stt_texts = ["", "", "", "Thank you."]
        res = music.check(self.p, [f])
        a = self.fake.paid()
        self.assertEqual([(x["body"]["model"], x["body"]["language"]) for x in a],
                         [("openai/whisper-large-v3", "en"), ("openai/whisper-large-v3", "de"),
                          ("deepgram/nova-3", "en"), ("deepgram/nova-3", "de")])
        self.assertTrue(res["v1.wav"]["suspected_voice"])
        self.fake.stt_texts = [""]
        self.assertFalse(music.check(self.p, [f])["v1.wav"]["suspected_voice"])
        self.assertEqual(len(ledger(self.p)), 8)

    def test_music_cut_length(self):
        src, target = os.path.join(self.p, "m.wav"), os.path.join(self.p, "m_short.wav")
        h.synth_music(src, 10.0)
        self.assertAlmostEqual(music.cut(src, 2.0, 5.0, target), 7.0, delta=0.01)
        self.assertAlmostEqual(len(h.load_audio(target, 2)) / h.SR, 7.0, delta=0.01)

    # ---------------------------------------------------------------- images.py
    def prompts(self, **extra):
        p = os.path.join(self.p, "prompts.json")
        d = dict({"style": "STYLE: flat two-colour print.", "images": {"house": "A small house."}}, **extra)
        h.write_bytes(p, json.dumps(d).encode("utf-8"))
        return p

    def test_images_generate_style_block_and_ledger(self):
        out1 = images.generate(self.p, self.prompts(), "house")
        out2 = images.generate(self.p, self.prompts(), "house")
        self.assertEqual([os.path.basename(out1), os.path.basename(out2)], ["house_0.png", "house_1.png"])
        self.assertEqual(h.read_bytes(out1), h.PNG_1x1)
        b = self.fake.paid()[0]["body"]
        content = b["messages"][0]["content"]
        self.assertTrue(content.startswith("A small house.\n\nSTYLE: flat two-colour print."))
        self.assertIn("Absolutely no text", content)
        self.assertEqual((b["modalities"], b["image_config"]), (["image", "text"], {"aspect_ratio": "16:9", "image_size": "2K"}))
        self.assertEqual([(r["kind"], r["cost_usd"]) for r in ledger(self.p)], [("image", 0.14), ("image", 0.14)])

    def test_images_without_style_or_with_empty_budget_no_call(self):
        p = self.prompts(); d = h.read_json(p); d.pop("style"); h.write_bytes(p, json.dumps(d).encode())
        with self.assertRaises(SystemExit):
            images.generate(self.p, p, "house")
        with open(os.path.join(self.p, "costs.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"model": "x", "kind": "image", "cost_usd": 0.8}) + "\n")
        with self.assertRaises(SystemExit) as e:
            images.generate(self.p, self.prompts(), "house")   # 0.8 + 0.30 > 1.0
        self.assertIn("STOP LIMIT", str(e.exception))
        self.assertEqual(self.fake.requests, [])

    def test_cutout(self):
        try:
            import scipy  # noqa: F401
            from PIL import Image
        except ImportError:
            self.skipTest("cutout needs scipy and Pillow (Python 3.14)")
        src = os.path.join(self.p, "motif.png")
        im = Image.new("RGB", (200, 160), (250, 250, 248))
        for x in range(60, 140):
            for y in range(40, 120):
                im.putpixel((x, y), (20, 20, 20) if not (90 <= x < 110 and 70 <= y < 90) else (250, 250, 248))
        im.save(src)
        out = images.cutout(src, os.path.join(self.p, "cut.png"), margin=10)
        with Image.open(out) as r:
            r.load()
        self.assertEqual(r.size, (106, 106))                 # motif 80x80 + 2 x 3 px soft edge + 2 x 10 px margin
        self.assertEqual(r.getpixel((0, 0))[3], 0)           # background transparent
        self.assertEqual(r.getpixel((25, 25))[3], 255)       # motif opaque (away from the soft edge)
        self.assertEqual(r.getpixel((50, 50))[3], 255)       # the hole inside stays (not reachable from the edge)

    # ---------------------------------------------------------------- voice_samples.py
    def test_voice_samples_tempo_and_cache(self):
        self.fake.stt_texts = [voice_samples.TEXT["de"]]
        self.fake.tts_duration = [10.0, 8.0]
        meas = voice_samples.samples(self.p, ["Alpha", "Beta"])
        a = self.fake.paid()
        self.assertEqual([x["path"] for x in a], ["/audio/speech", "/audio/transcriptions"] * 2)
        self.assertEqual([x["body"]["voice"] for x in a if x["path"] == "/audio/speech"], ["Alpha", "Beta"])
        n = meas["voices"]["Alpha"]["words"]
        self.assertEqual(n, 31)
        self.assertAlmostEqual(meas["voices"]["Alpha"]["wpm"], n / 10.09 * 60, delta=1.5)
        self.assertGreater(meas["voices"]["Beta"]["wpm"], meas["voices"]["Alpha"]["wpm"])
        self.assertEqual(meas["voices"]["Alpha"]["comparison"], "equal")
        voice_samples.samples(self.p, ["Alpha", "Beta"])
        self.assertEqual(len(self.fake.paid()), 4)

    # ---------------------------------------------------------------- fix round 1, items 6 and 7
    def test_music_check_confirms_only_with_two_models(self):
        f = os.path.join(self.p, "v1.wav")
        h.write_bytes(f, h.wav_bytes(1.0))
        self.fake.stt_texts = ["", "", "", "Thank you."]          # only one model hears words
        res = music.check(self.p, [f])["v1.wav"]
        self.assertEqual((res["suspected_voice"], res["confirmed_voice"]), (True, False))
        self.fake.stt_texts = ["Hello there.", "", "", "Hallo da."]   # two different models
        res = music.check(self.p, [f])["v1.wav"]
        self.assertEqual((res["suspected_voice"], res["confirmed_voice"]), (True, True))
        stored = h.read_json(os.path.join(self.p, "assets", "music", "check.json"))["v1.wav"]
        self.assertTrue(stored["confirmed_voice"])

    def test_music_cache_only_with_same_prompt_old_file_stays(self):
        target = os.path.join(self.p, "assets", "music")
        music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        h1 = h.read_json(os.path.join(target, "bed_v1.json"))["hash"]
        music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertEqual(len(self.fake.paid()), 1)            # same prompt: reused
        music.generate(self.p, self.prompt("[0:00–0:30] bright"), 1)
        self.assertEqual(len(self.fake.paid()), 2)            # different prompt: generated anew
        self.assertTrue(os.path.exists(os.path.join(target, f"bed_v1.{h1[:8]}.wav")))
        self.assertTrue(os.path.exists(os.path.join(target, f"bed_v1.{h1[:8]}.json")))
        self.assertNotEqual(h.read_json(os.path.join(target, "bed_v1.json"))["hash"], h1)
        music.generate(self.p, self.prompt("[0:00–0:30] bright"), 1, model="other/model")
        self.assertEqual(len(self.fake.paid()), 3)            # different model: generated anew

    def test_music_old_file_without_sidecar_is_not_overwritten(self):
        target = os.path.join(self.p, "assets", "music")
        os.makedirs(target)
        h.write_bytes(os.path.join(target, "bed_v1.wav"), b"OLD")
        music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertEqual(len(self.fake.paid()), 1)
        self.assertEqual(h.read_bytes(os.path.join(target, "bed_v1.old.wav")), b"OLD")

    def test_voice_samples_cache_only_with_same_text_old_sample_stays(self):
        self.fake.stt_texts = [voice_samples.TEXT["de"]]
        meas = voice_samples.samples(self.p, ["Alpha"])
        h1 = meas["voices"]["Alpha"]["hash"]
        voice_samples.samples(self.p, ["Alpha"])
        self.assertEqual(len(self.fake.paid()), 2)            # same: reused
        meas = voice_samples.samples(self.p, ["Alpha"], text="Ein ganz anderer Satz für die Probe dieser Stimme heute.")
        self.assertEqual(len(self.fake.paid()), 4)            # different text: generated anew
        self.assertTrue(os.path.exists(os.path.join(self.p, "voice_samples", f"Alpha.{h1[:8]}.wav")))
        self.assertEqual(meas["old"][0]["file"], f"Alpha.{h1[:8]}.wav")
        self.assertNotEqual(meas["voices"]["Alpha"]["hash"], h1)
        d = h.read_json(os.path.join(self.p, "script.json"))
        d["sound"] = {"tts_model": "other/tts"}
        h.write_script(self.p, d)
        voice_samples.samples(self.p, ["Alpha"], text="Ein ganz anderer Satz für die Probe dieser Stimme heute.")
        self.assertEqual(len(self.fake.paid()), 6)            # different model: generated anew

    # ---------------------------------------------------------------- fix round 2, T3 and T6
    def test_music_stream_without_end_signal_is_not_cached(self):
        target = os.path.join(self.p, "assets", "music")
        self.fake.stream_without_end = True
        with self.assertRaises(RuntimeError) as e:
            music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("without end signal", str(e.exception))
        self.assertEqual([r["status"] for r in ledger(self.p)], ["unclear"] * 3)
        self.assertEqual(os.listdir(target), [])                  # neither WAV nor sidecar
        self.fake.stream_without_end = False
        music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)   # the second run really generates
        self.assertEqual(len(self.fake.paid()), 4)
        self.assertEqual(sorted(os.listdir(target)), ["bed_v1.json", "bed_v1.wav"])

    def test_music_undecodable_audio_is_not_cached(self):
        target = os.path.join(self.p, "assets", "music")
        self.fake.music_data = b"RIFF"                            # 4 bytes as in the counter-check, stream ended normally
        with self.assertRaises(SystemExit) as e:
            music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("not decodable", str(e.exception))
        self.assertEqual(os.listdir(target), ["bed_v1.new.broken.wav"])
        self.fake.music_data = None
        music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertEqual(len(self.fake.paid()), 2)            # no cache hit on the broken file
        self.assertTrue(os.path.exists(os.path.join(target, "bed_v1.wav")))

    def test_unreadable_image_is_not_taken(self):
        self.fake.image_data = b"\x89PNG broken"
        with self.assertRaises(SystemExit) as e:
            images.generate(self.p, self.prompts(), "house")
        self.assertIn("not readable", str(e.exception))
        self.assertEqual(os.listdir(os.path.join(self.p, "assets", "images", "gen")), ["house_0.broken.png"])

    def test_voice_sample_too_short_is_not_taken(self):
        self.fake.tts_duration = [0.3]
        with self.assertRaises(SystemExit) as e:
            voice_samples.samples(self.p, ["Alpha"])
        self.assertIn("too short", str(e.exception))
        self.assertEqual([x["path"] for x in self.fake.paid()], ["/audio/speech"])   # no transcription paid for
        files = os.listdir(os.path.join(self.p, "voice_samples"))
        self.assertNotIn("Alpha.wav", files)
        self.assertNotIn("measurement.json", files)

    def test_measurement_header_only_with_same_text(self):
        self.fake.stt_texts = [voice_samples.TEXT["de"]]
        other = "Ein ganz anderer Satz für die Probe dieser Stimme heute."
        meas = voice_samples.samples(self.p, ["Alpha"])
        self.assertEqual(meas["text"], voice_samples.TEXT["de"])
        meas = voice_samples.samples(self.p, ["Beta"], text=other)
        self.assertNotIn("text", meas)                            # two texts: no shared header
        self.assertEqual((meas["voices"]["Alpha"]["text"], meas["voices"]["Beta"]["text"]), (voice_samples.TEXT["de"], other))
        meas = voice_samples.samples(self.p, ["Alpha"], text=other)
        self.assertEqual(h.read_json(os.path.join(self.p, "voice_samples", "measurement.json"))["text"], other)

    # ---------------------------------------------------------------- fix round 3, T2 to T4
    def test_music_without_audio_stream_is_not_cached(self):
        target = os.path.join(self.p, "assets", "music")
        video = os.path.join(self.p, "silent.mp4")                # 2 s container, no audio stream
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=32x32:d=2", "-an", "-c:v", "mpeg4",
                        video], check=True)
        self.fake.music_data = h.read_bytes(video)
        with self.assertRaises(SystemExit) as e:
            music.generate(self.p, self.prompt("[0:00–0:30] calm"), 1)
        self.assertIn("not decodable", str(e.exception))
        self.assertEqual(os.listdir(target), ["bed_v1.new.broken.wav"])

    def test_music_old_broken_cache_entry_is_generated_anew(self):
        target = os.path.join(self.p, "assets", "music")
        os.makedirs(target)
        p = self.prompt("[0:00–0:30] calm")
        hs = music.generation_hash("[0:00–0:30] calm", music.MUSIC_MODEL, 1)
        h.write_bytes(os.path.join(target, "bed_v1.wav"), b"RIFF")   # entry from an earlier state, the hash matches
        h.write_bytes(os.path.join(target, "bed_v1.json"), json.dumps({"hash": hs}).encode())
        music.generate(self.p, p, 1)
        self.assertEqual(len(self.fake.paid()), 1)            # no cache hit on the broken file
        self.assertEqual(h.read_bytes(os.path.join(target, "bed_v1.wav")), h.wav_bytes())
        self.assertEqual(h.read_bytes(os.path.join(target, "bed_v1.broken.wav")), b"RIFF")   # lies next to it
        self.assertTrue(os.path.exists(os.path.join(target, "bed_v1.broken.json")))

    def test_image_gif_under_png_name_is_not_taken(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (3, 3), "red").save(buf, "GIF")
        self.fake.image_data = buf.getvalue()                     # the response says image/png, the content is GIF
        with self.assertRaises(SystemExit) as e:
            images.generate(self.p, self.prompts(), "house")
        self.assertIn("not readable", str(e.exception))
        self.assertEqual(os.listdir(os.path.join(self.p, "assets", "images", "gen")), ["house_0.broken.png"])

    def test_image_without_pillow_aborts_before_the_call(self):
        with mock.patch.dict(sys.modules, {"PIL": None}):
            with self.assertRaises(SystemExit) as e:
                images.generate(self.p, self.prompts(), "house")
        self.assertIn("pip install pillow", str(e.exception))
        self.assertEqual(self.fake.requests, [])                  # nothing paid
        self.assertFalse(os.path.exists(os.path.join(self.p, "assets", "images")))

    def test_voice_sample_too_short_after_trimming_is_not_taken(self):
        self.fake.tts_duration = [2.0]
        self.fake.stt_texts = ["Eins zwei."]                      # surplus word: trimmed to 0.42 s
        self.fake.stt_words = [{"word": "Eins", "start": 0.05, "end": 0.3}, {"word": "zwei", "start": 0.5, "end": 0.8}]
        with self.assertRaises(SystemExit) as e:
            voice_samples.samples(self.p, ["Alpha"], text="Eins.")
        self.assertIn("too short", str(e.exception))
        files = os.listdir(os.path.join(self.p, "voice_samples"))
        self.assertNotIn("Alpha.wav", files)
        self.assertNotIn("measurement.json", files)

    def test_voice_sample_without_a_separable_word_boundary_is_not_cut(self):
        """"Peter" and the surplus "Paul" come from the same transcript word: no cut (Codex review 19b)"""
        self.fake.tts_duration = [3.0]
        self.fake.stt_texts = ["Wir sehen Peter-Paul."]
        self.fake.stt_words = [{"word": "Wir", "start": 0.05, "end": 0.3}, {"word": "sehen", "start": 0.4, "end": 0.8},
                               {"word": "Peter-Paul", "start": 1.0, "end": 1.8}]
        meas = voice_samples.samples(self.p, ["Alpha"], text="Wir sehen Peter.")
        v = meas["voices"]["Alpha"]
        self.assertIsNone(v["trimmed_at_s"])
        self.assertEqual(v["comparison"], "mismatch (overrun without a separable word boundary)")
        self.assertGreater(v["duration_s"], 2.5)                  # the file is the uncut take


if __name__ == "__main__":
    unittest.main()
