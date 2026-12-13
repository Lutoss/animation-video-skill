"""Paid paths against a local fake HTTP server (no network, no money): budget gate before the call, key in
no output, request shape, cost ledger, retry, and 'sound.py takes' from start to end
(wrong word -> rejected and kept, take too fast -> warning, cache -> no second call).
The German narration and transcripts are test data."""
import json, os, shutil, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h
import orc

TEXT = "Heute geht es um einen einfachen Gedanken, der beim Erklären von Software wirklich hilft."   # 14 words


def script(**header):
    d = {"title": "Takes test", "voice": "Testerin", "budget_usd": 1.0,
         "segments": [{"id": "s1", "text": TEXT, "mood": "ruhig"}]}
    d.update(header)
    return d


def ledger(p):
    pf = os.path.join(p, "costs.jsonl")
    if not os.path.exists(pf):
        return []
    with open(pf, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


class Base(unittest.TestCase):
    def setUp(self):
        self.fake = h.FakeServer()
        self.p = h.temp_project("orc")
        self.old_env = {k: os.environ.get(k) for k in ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "ORC_PAUSE_S")}
        os.environ.update(self.fake.env())

    def tearDown(self):
        self.fake.close()
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class TestOrc(Base):
    def wav(self):
        p = os.path.join(self.p, "sample.wav")
        h.write_bytes(p, h.wav_bytes(0.5))
        return p

    def test_no_budget_no_call(self):
        c = orc.Client(self.p, None)
        with self.assertRaises(SystemExit) as e:
            c.tts("m/tts", "Hallo", "Voice")
        self.assertIn("budget_usd", str(e.exception))
        self.assertEqual(self.fake.requests, [])
        self.assertEqual(ledger(self.p), [])

    def test_exhausted_budget_blocks_before_the_call(self):
        with open(os.path.join(self.p, "costs.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"model": "m/tts", "kind": "tts", "cost_usd": 0.99}) + "\n")
        c = orc.Client(self.p, 1.0)
        with self.assertRaises(SystemExit) as e:
            c.tts("m/tts", "Hallo", "Voice")            # expected 0.02 -> 1.01 > 1.00
        self.assertIn("STOP LIMIT", str(e.exception))
        self.assertEqual(len(self.fake.paid()), 0)
        c.stt("m/stt", self.wav())                      # 0.99 + expected 0.005 still fits: the call goes out
        self.assertEqual(len(self.fake.paid()), 1)
        with self.assertRaises(SystemExit):              # now 0.9903 + 0.02 > 1
            c.tts("m/tts", "Hallo", "Voice")
        self.assertEqual(len(self.fake.paid()), 1)

    def test_call_without_cost_figure_counts_flat(self):
        with open(os.path.join(self.p, "costs.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"model": "m/image", "kind": "image", "cost_usd": None}) + "\n")
        k = orc.summarize(os.path.join(self.p, "costs.jsonl"))
        self.assertEqual((k["estimated_n"], k["total"]), (1, 0.25))

    def test_request_shape_and_ledger(self):
        c = orc.Client(self.p, 1.0)
        pcm, gid, cost = c.tts("google/gemini-3.8-flash-tts", "Profil und Text", "Vindemiatrix", note="sample")
        self.assertGreater(len(pcm), 1000)
        a = self.fake.paid()[0]
        self.assertEqual((a["method"], a["path"]), ("POST", "/audio/speech"))
        self.assertEqual(a["body"], {"model": "google/gemini-3.8-flash-tts", "input": "Profil und Text",
                                     "voice": "Vindemiatrix", "response_format": "pcm"})
        self.assertEqual(a["headers"]["Authorization"], "Bearer " + h.FAKE_KEY)
        self.assertEqual(a["headers"]["X-Title"], "animation-video")
        d = c.stt("openai/whisper-large-v3", self.wav(), language="de")
        b = self.fake.paid()[1]
        self.assertEqual(b["path"], "/audio/transcriptions")
        self.assertEqual((b["body"]["language"], b["body"]["response_format"], b["body"]["input_audio"]["format"]),
                         ("de", "verbose_json", "wav"))
        rows = ledger(self.p)
        self.assertEqual([(r["model"], r["kind"], r["cost_usd"]) for r in rows],
                         [("google/gemini-3.8-flash-tts", "tts", 0.004), ("openai/whisper-large-v3", "stt", 0.0003)])
        self.assertEqual(rows[0]["note"], "sample")
        self.assertFalse(os.path.exists(os.path.join(self.p, ".costs.lock")))

    def test_retry_on_429_and_503(self):
        self.fake.errors_first = [429, 503]
        pcm, _, _ = orc.Client(self.p, 1.0).tts("m/tts", "x", "v")
        self.assertEqual(len(self.fake.paid()), 3)
        rows = ledger(self.p)                            # one line per attempt (fix round 1)
        self.assertEqual([r["status"] for r in rows], ["http_429", "http_503", "completed"])
        self.assertEqual([r["cost_usd"] for r in rows], [0.0, 0.0, 0.004])

    # ---------------------------------------------------------------- fix round 1, items 1 and 2
    def test_budget_must_be_finite_number_above_zero(self):
        for raw in ("NaN", "Infinity", float("nan"), float("inf"), "-1", 0, "abc", True):
            with self.subTest(budget=raw):
                with self.assertRaises(SystemExit) as e:
                    orc.Client(self.p, raw).tts("m/tts", "Hallo", "Voice")
                self.assertIn("finite number > 0", str(e.exception))
        self.assertEqual(self.fake.requests, [])
        self.assertEqual(ledger(self.p), [])

    def test_unclear_outcome_stays_as_reservation(self):
        self.fake.abort = 3                              # every request is dropped without a response
        c = orc.Client(self.p, 1.0)
        with self.assertRaises(RuntimeError) as e:
            c.tts("m/tts", "x", "v")
        self.assertIn("unclear", str(e.exception))
        self.assertEqual(len(self.fake.paid()), 3)
        rows = ledger(self.p)
        self.assertEqual([(r["status"], r["reserved_usd"], r["cost_usd"]) for r in rows], [("unclear", 0.02, None)] * 3)
        self.assertEqual(c.costs()["total"], 0.06)       # three attempts count with their reservation
        # fix round 2, T5: the open amount is reported as unknown, in the total and in the stop message
        self.assertIn("3 unclear attempts: actual amount unknown", orc.costs_text(c.costs()))
        with self.assertRaises(SystemExit) as e:
            orc.Client(self.p, 0.07).tts("m/tts", "x", "v")
        self.assertIn("computed with expected prices; including 3 unclear attempts with unknown actual amount",
                      str(e.exception))

    def test_reservation_is_written_before_sending(self):
        c = orc.Client(self.p, 1.0)
        seen = []
        original = c._once
        def once(*a, **kw):
            seen.append([r["status"] for r in ledger(self.p)])
            return original(*a, **kw)
        c._once = once
        c.tts("m/tts", "x", "v", expected=0.03)
        self.assertEqual(seen[0], ["reserved"])
        r = ledger(self.p)[0]
        self.assertEqual((r["status"], r["reserved_usd"], r["cost_usd"]), ("completed", 0.03, 0.004))

    def test_stop_limit_exceeded_by_at_most_one_call(self):
        self.fake.gen_cost = 0.04                        # real price twice the expected one
        c = orc.Client(self.p, 0.02)
        c.tts("m/tts", "x", "v")                         # 0 + 0.02 <= 0.02: goes out, costs 0.04
        self.assertEqual(c.costs()["total"], 0.04)
        with self.assertRaises(SystemExit) as e:
            c.tts("m/tts", "x", "v")
        self.assertIn("STOP LIMIT", str(e.exception))
        self.assertEqual(len(self.fake.paid()), 1)

    def test_key_does_not_appear_on_the_success_path(self):
        self.fake.mirror_success = True
        self.fake.stt_texts = ["Hallo"]
        c = orc.Client(self.p, 1.0)
        _, gid, _ = c.tts("m/tts", "x", "v")
        d = c.stt("m/stt", self.wav())
        ledger_text = h.read_bytes(os.path.join(self.p, "costs.jsonl")).decode()
        for where, text in (("gen_id", gid), ("stt", json.dumps(d)), ("costs.jsonl", ledger_text)):
            self.assertNotIn(h.FAKE_KEY, text, where)
        self.assertIn("***", d["text"])

    def test_key_does_not_appear_in_errors(self):
        self.fake.mirror_key = True                      # the server mirrors the Authorization header into the error message
        with self.assertRaises(RuntimeError) as e:
            orc.Client(self.p, 1.0).tts("m/tts", "x", "v")
        self.assertIn("HTTP 400", str(e.exception))
        self.assertNotIn(h.FAKE_KEY, str(e.exception))
        self.assertIn("***", str(e.exception))

    def test_key_from_secrets_file_above(self):
        os.environ.pop("OPENROUTER_API_KEY")
        below = os.path.join(self.p, "a", "b")
        os.makedirs(os.path.join(self.p, ".secrets"))
        os.makedirs(below)
        with open(os.path.join(self.p, ".secrets", ".env.txt"), "w", encoding="utf-8") as f:
            f.write("OTHER=1\nOPENROUTER_API_KEY=sk-or-v1-FROMFILE123456\n")
        self.assertEqual(orc.find_key(below), "sk-or-v1-FROMFILE123456")


class TestTakes(Base):
    def project(self, d):
        h.write_script(self.p, d)
        return self.p

    def outputs(self, r):
        return r.stdout + r.stderr + "".join(h.read_bytes(os.path.join(dp, f)).decode("utf-8", "replace")
                                             for dp, _, fs in os.walk(self.p) for f in fs if f.endswith((".json", ".jsonl")))

    def test_no_budget_no_call(self):
        r = h.sound_cli(self.project(script(budget_usd=None)), "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 1)
        self.assertIn("budget_usd", r.stderr)
        self.assertEqual(self.fake.requests, [])

    def test_key_on_the_success_path_not_in_takes_and_output(self):
        self.fake.mirror_success = True
        self.fake.stt_texts = [TEXT]
        r = h.sound_cli(self.project(script(sound={"attempts": 1})), "takes", env=self.fake.env())
        self.assertGreater(len(self.fake.paid()), 1, r.stderr)
        self.assertIn("***", r.stdout)                   # the transcript was printed, redacted
        self.assertNotIn(h.FAKE_KEY, self.outputs(r))

    def test_wrong_word_is_rejected_and_kept(self):
        self.fake.stt_texts = ["Heute geht es um einen schwierigen Gedanken, der beim Erklären von Software wirklich hilft.", TEXT]
        self.fake.tts_duration = [5.8]                   # 14 words in 5.8 s = 144.8 WPM, target 145
        r = h.sound_cli(self.project(script()), "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("s1 attempt 1: mismatch", r.stdout)
        self.assertIn("s1 attempt 2: equal", r.stdout)
        rejected = [f for f in os.listdir(os.path.join(self.p, "takes")) if ".rejected-" in f]
        self.assertEqual(len(rejected), 1)
        info = h.read_json(os.path.join(self.p, "takes", "s1.json"))
        self.assertTrue(info["ok"])
        self.assertEqual(info["attempts"][0]["diff"], [["replace", "einfachen", "schwierigen"]])
        self.assertEqual(info["attempts"][0]["file"], rejected[0])
        self.assertIsNone(info["tempo_warning"])
        self.assertNotIn("WARNING", r.stderr)
        self.assertEqual([x["kind"] for x in ledger(self.p)], ["tts", "stt", "tts", "stt"])
        # the prompt contains the direction (default profile, target tempo) and exactly the text
        prompt = self.fake.paid()[0]["body"]["input"]
        self.assertIn("about 145 words per minute", prompt)
        self.assertTrue(prompt.endswith("#### TRANSCRIPT\n" + TEXT))
        self.assertNotIn(h.FAKE_KEY, self.outputs(r))
        # cache: a second run without changes makes no call
        n = len(self.fake.requests)
        r2 = h.sound_cli(self.p, "takes", env=self.fake.env())
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertEqual(len(self.fake.requests), n)
        # a picture change (scene) costs nothing, a text change does
        d = script(); d["segments"][0]["scene"] = {"kind": "title"}
        h.write_script(self.p, d)
        h.sound_cli(self.p, "takes", env=self.fake.env())
        self.assertEqual(len(self.fake.requests), n)

    def test_always_wrong_aborts_after_attempts(self):
        self.fake.stt_texts = ["Etwas ganz anderes wird hier gesagt, und zwar ohne jeden Bezug zum Skript."]
        r = h.sound_cli(self.project(script(sound={"attempts": 2})), "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 1)
        self.assertIn("without a matching take", r.stderr.strip().splitlines()[-1])
        self.assertEqual(len([f for f in os.listdir(os.path.join(self.p, "takes")) if ".rejected-" in f]), 2)
        self.assertFalse(h.read_json(os.path.join(self.p, "takes", "s1.json"))["ok"])

    def test_too_fast_take_warns(self):
        self.fake.stt_texts = [TEXT]
        self.fake.tts_duration = [4.0]                   # 14 words in 4 s = 210 WPM
        r = h.sound_cli(self.project(script()), "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        # 4 s of sound plus 30/60 ms of remaining silence after the cut: about 205 WPM
        self.assertRegex(r.stderr, r"WARNING: Take s1: 20[0-9]\.\d WPM, target 145 WPM \(\+4[0-9]%, threshold ±12%\): too fast")
        self.assertIn("too fast", h.read_json(os.path.join(self.p, "takes", "s1.json"))["tempo_warning"])

    def test_overrun_is_cut(self):
        self.fake.stt_texts = [TEXT + " Danke."]
        words = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.3} for i, w in enumerate((TEXT + " Danke.").split())]
        self.fake.stt_words = words
        self.fake.tts_duration = [6.5]
        r = h.sound_cli(self.project(script(sound={"target_wpm": 145, "tempo_tolerance": 0.5})), "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stderr)
        info = h.read_json(os.path.join(self.p, "takes", "s1.json"))
        self.assertEqual(info["attempts"][0]["status"], "equal (overrun trimmed)")
        cut = info["attempts"][0]["trimmed_at"]
        self.assertAlmostEqual(cut, 14 * 0.4 - 0.02, places=3)   # 20 ms before "Danke", after the last script word (5.5 s)
        self.assertAlmostEqual(info["duration"], cut, delta=0.03)


if __name__ == "__main__":
    unittest.main()
