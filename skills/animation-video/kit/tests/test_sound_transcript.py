"""Transcript of the finished mix (sound.py <project> transcript) and the word check of the takes (2026-12-21), against
the local fake HTTP server: no network, no money. The German narration and transcripts are test data."""
import hashlib, json, os, random, subprocess, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h
import sound

TEXT1 = "Kvasir hilft kleinen Teams dabei, ihre Rechnungen ohne Stress und ohne lange Suche zu ordnen."
TEXT2 = "Am Ende des Monats liegt alles sortiert bereit, und niemand muss mehr nach Belegen fragen."


def script(**header):
    d = {"title": "Transcript test", "voice": "Testerin", "budget_usd": 1.0,
         "segments": [{"id": "s1", "text": TEXT1, "mood": "ruhig"}, {"id": "s2", "text": TEXT2, "mood": "ruhig"}]}
    d.update(header)
    return d


def ledger(p):
    f = os.path.join(p, "costs.jsonl")
    if not os.path.exists(f):
        return []
    with open(f, encoding="utf-8") as x:
        return [json.loads(l) for l in x if l.strip()]


class Base(unittest.TestCase):
    def setUp(self):
        self.fake = h.FakeServer()
        self.p = h.temp_project("transcript")

    def tearDown(self):
        self.fake.close()

    def run_sound(self, command):
        return h.sound_cli(self.p, command, env=self.fake.env())


class TestTranscript(Base):
    def mix(self, d, seconds=3.0, freq=440, **timeline):
        """script, a timeline.json that sound.py status reports as current, and a sound.wav as the assemble would leave.
        timeline: fields to set; a value None removes the field."""
        h.write_script(self.p, d)
        build = os.path.join(self.p, "out", "_build")
        os.makedirs(build, exist_ok=True)
        tl = {"source": "sound", "silent": False, "total": seconds, "script_hash": sound.script_hash(self.p, d),
              "segments": [], "markers": {}, **timeline}
        with open(os.path.join(self.p, "timeline.json"), "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in tl.items() if v is not None}, f)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}:sample_rate=48000",
                        "-ac", "2", "-c:a", "pcm_s24le", os.path.join(build, "sound.wav")], check=True)
        return os.path.join(build, "sound.wav")

    def result(self):
        return h.read_json(os.path.join(self.p, "out", "_build", "mix_transcript.json"))

    def test_equal_mix_and_every_run_transcribes_anew(self):
        wav = self.mix(script())
        self.fake.stt_texts = [TEXT1 + " " + TEXT2]
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Equal to the narration of 2 spoken segment(s)", r.stdout)
        x = self.result()
        with open(wav, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(sorted(x), ["compared_with", "deviations", "file", "note", "sha256", "status",
                                     "transcribed_at", "transcript", "words"])     # script hash, language, model once
        self.assertEqual((x["sha256"], x["status"], x["deviations"]), (sha, "equal", []))
        self.assertEqual(x["compared_with"], {"script_hash": sound.script_hash(self.p, script()), "language": "de",
                                              "stt_model": "openai/whisper-large-v3"})
        self.assertEqual(x["transcript"], TEXT1 + " " + TEXT2)
        self.assertEqual([q["path"] for q in self.fake.paid()], ["/audio/transcriptions"])
        self.assertEqual(self.fake.paid()[0]["body"]["language"], "de")
        self.assertEqual([l["kind"] for l in ledger(self.p)], ["stt"])
        # the same sound.wav again: no cache, a new call and a new file
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.fake.paid()), 2)

    def test_extra_text_in_a_pause_and_at_the_end_is_a_deviation_with_its_place(self):
        self.mix(script())
        heard = TEXT1 + " Vielen Dank fürs Zuschauen. " + TEXT2 + " Untertitel im Auftrag des Senders."
        self.fake.stt_texts = [heard]
        self.fake.stt_words = [{"word": w, "start": round(i * 0.4, 2), "end": round(i * 0.4 + 0.3, 2)} for i, w in enumerate(heard.split())]
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        dev = self.result()["deviations"]
        self.assertEqual([(x["kind"], x["heard"], x["after"]) for x in dev],
                         [("extra text", "vielen dank fürs zuschauen", "lange suche zu ordnen"),
                          ("extra text", "untertitel im auftrag des senders", "mehr nach belegen fragen")])
        self.assertEqual(dev[0]["t"], 6.0)                 # "Vielen" is the 16th word of the transcript: 15 × 0.4 s
        self.assertEqual(self.result()["status"], "deviation")
        self.assertIn("extra text \"vielen dank fürs zuschauen\"", r.stderr)
        self.assertIn("(about 6.0 s)", r.stderr)

    def test_place_of_a_deviation_after_a_spoken_number(self):
        """"zwei Komma fünf" is one token from three words: "Danke" is the 7th word (6.0 s), not the 5th"""
        d = script()
        d["segments"] = [{"id": "s1", "text": "Quasir zahlt zwei Komma fünf Euro.", "mood": "ruhig"}]
        self.mix(d)
        heard = "Quasir zahlt zwei Komma fünf Euro Danke."
        self.fake.stt_texts = [heard]
        self.fake.stt_words = [{"word": w, "start": float(i), "end": i + 0.5} for i, w in enumerate(heard.split())]
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual([(x["kind"], x["heard"], x["t"]) for x in self.result()["deviations"]], [("extra text", "danke", 6.0)])

    def test_no_call_without_a_finished_timeline_with_voice(self):
        for fields, said in (({"source": "preview"}, "source 'preview'"), ({"silent": True}, "silent True"),
                             ({"source": None}, "source None")):
            self.mix(script(), **fields)
            r = self.run_sound("transcript")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("timeline.json is no finished sound timeline with voice", r.stderr)
            self.assertIn(said, r.stderr)
        self.assertEqual(self.fake.requests, [])

    def test_wrong_word_is_a_deviation(self):
        self.mix(script())
        self.fake.stt_texts = [TEXT1 + " " + TEXT2.replace("sortiert", "verloren")]
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual([(x["kind"], x["expected"], x["heard"]) for x in self.result()["deviations"]],
                         [("different", "sortiert", "verloren")])

    def test_name_spelt_differently_in_the_mix_is_a_deviation(self):
        """no field explains it away: it is a listening point with its time (references\\sound.md)"""
        self.mix(script())
        self.fake.stt_texts = [TEXT1.replace("Kvasir", "Quasir") + " " + TEXT2]
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual([(x["kind"], x["expected"], x["heard"]) for x in self.result()["deviations"]],
                         [("different", "kvasir", "quasir")])
        self.assertIn("listening point", r.stderr)

    def test_no_call_without_a_current_mix(self):
        # sound.wav missing
        self.mix(script())
        os.replace(os.path.join(self.p, "out", "_build", "sound.wav"), os.path.join(self.p, "out", "_build", "sound.wav.old"))
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("sound.wav missing", r.stderr)
        self.assertIn("assemble", r.stderr)
        # script changed after the assemble: the mix is not the film's
        self.mix(script())
        h.write_script(self.p, script(lead_out=2.0))
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("sound build stale", r.stderr)
        # no budget
        self.mix(script(budget_usd=None))
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("budget_usd", r.stderr)
        # nothing spoken
        self.mix(script(no_voice=True))
        r = self.run_sound("transcript")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("nothing is spoken", r.stderr)
        self.assertEqual(self.fake.requests, [])
        self.assertFalse(os.path.exists(os.path.join(self.p, "out", "_build", "mix_transcript.json")))


class TestTakes(Base):
    """the word check of the takes: equal over all target texts first, the cut of an overrun only at a separable word
    boundary (2026-12-21)"""

    def takes(self, text, heard, tts=None, **header):
        d = {"title": "Takes test", "voice": "Testerin", "budget_usd": 1.0, "sound": {"attempts": 1, "tempo_tolerance": 0.9},
             "segments": [{"id": "s1", "text": text, "mood": "ruhig", **({"tts": tts} if tts else {})}], **header}
        h.write_script(self.p, d)
        self.fake.stt_texts = [heard]
        return self.run_sound("takes")

    def take(self):
        return h.read_json(os.path.join(self.p, "takes", "s1.json"))

    def test_take_equal_to_the_tts_text_is_never_cut(self):
        """the display text is a prefix of the tts text: before, the transcript of the whole tts text was cut as overrun"""
        self.fake.stt_words = [{"word": w, "start": i * 1.0, "end": i * 1.0 + 0.8} for i, w in enumerate("Kvasir hilft gern.".split())]
        self.fake.tts_duration = [3.0]
        r = self.takes("Kvasir hilft.", "Kvasir hilft gern.", tts="Kvasir hilft gern.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        a = self.take()["attempts"][0]
        self.assertEqual(a["status"], "equal")
        self.assertNotIn("trimmed_at", a)

    def test_name_spelt_differently_fails_unless_the_tts_text_spells_it_so(self):
        """what references\\sound.md says: the targets are display text and tts text, nothing else"""
        r = self.takes(TEXT1, TEXT1.replace("Kvasir", "Quasir"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.take()["attempts"][0]["diff"], [["replace", "kvasir", "quasir"]])
        r = self.takes(TEXT1, TEXT1.replace("Kvasir", "Quasir"), tts=TEXT1.replace("Kvasir", "Quasir"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.take()["ok"])

    def test_header_field_heard_as_is_an_unknown_field_like_any_other(self):
        """the field was withdrawn (2026-12-21): it neither aborts nor accepts a spelling"""
        for value in (None, [], {"Kvasir": ["Quasir"]}):
            r = self.takes(TEXT1, TEXT1.replace("Kvasir", "Quasir"), heard_as=value)
            self.assertEqual(r.returncode, 1, (value, r.stdout + r.stderr))
            self.assertNotIn("heard_as", r.stderr)
            self.assertFalse(self.take()["ok"])

    def test_no_cut_inside_one_transcript_word(self):
        """the last needed word and the first surplus one come from the same transcript word: rejected, not cut"""
        for text, heard, words in (("Wir sehen Peter.", "Wir sehen Peter-Paul.", ["Wir", "sehen", "Peter-Paul."]),
                                   ("Kosten fünf.", "Kosten 5%.", ["Kosten", "5%."])):
            self.fake.stt_words = [{"word": w, "start": i * 1.0, "end": i * 1.0 + 0.8} for i, w in enumerate(words)]
            self.fake.tts_duration = [3.0]
            r = self.takes(text, heard)
            self.assertEqual(r.returncode, 1, (text, r.stdout + r.stderr))
            a = self.take()["attempts"][0]
            self.assertFalse(self.take()["ok"])
            self.assertNotIn("trimmed_at", a)
            self.assertEqual(a["status"], "overrun (no cut at a separable word boundary)")
            self.assertFalse(os.path.exists(os.path.join(self.p, "takes", "s1.flac")))

    def test_overrun_after_a_spoken_number_is_cut_after_the_number(self):
        """"zwei Komma fünf" is one token 2.5 from three words: the cut comes after "fünf", not after "zwei" """
        self.fake.stt_words = [{"word": w, "start": round(i * 0.4, 2), "end": round(i * 0.4 + 0.3, 2)}
                               for i, w in enumerate("Quasir zahlt zwei Komma fünf Danke.".split())]
        self.fake.tts_duration = [3.0]
        r = self.takes("Quasir zahlt zwei Komma fünf.", "Quasir zahlt zwei Komma fünf Danke.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        a = self.take()["attempts"][0]
        self.assertEqual((a["status"], a["trimmed_at"]), ("equal (overrun trimmed)", 1.98))   # 20 ms before "Danke" (2.0 s)
        self.assertAlmostEqual(sound.dur(os.path.join(self.p, "takes", "s1.flac")), 1.98, delta=0.03)


class TestCompare(unittest.TestCase):
    def test_equal_to_a_target_text_goes_before_an_overrun(self):
        r = sound.compare_detail(["Kvasir hilft", "Kvasir hilft gern"], "Kvasir hilft gern", "de")
        self.assertEqual((r["status"], r["ops"]), ("equal", []))
        r = sound.compare_detail(["Kvasir hilft"], "Kvasir hilft gern", "de")
        self.assertEqual((r["status"], r["ops"][0]["heard_at"]), ("overrun", 2))

    def test_word_spans_of_a_spoken_number(self):
        words = [{"word": w} for w in "Quasir zahlt zwei Komma fünf Euro Danke".split()]
        self.assertEqual(sound.word_spans(words, "de"),
                         (["quasir", "zahlt", "2.5", "euro", "danke"], [(0, 0), (1, 1), (2, 4), (5, 5), (6, 6)]))

    def test_same_tuples_as_head(self):
        """compare() gives what it gave at HEAD (frozen copy), except overrun -> equal when a later target text is equal"""
        cases = [("Kvasir hilft.", "Quasir hilft."), ("Eins zwei.", "Eins zwei drei."), ("Ein Haus.", "1 Haus."),
                 ("Kosten 2,5 Euro.", "Kosten zwei Komma fünf Euro."), ("A B C", "A C"), ("", "Hallo"), ("Hallo", ""),
                 ("Wir sehen Peter", "Wir sehen Peter-Paul"), ("Danke", "Danke danke danke")]
        words = ["ein", "eins", "eine", "1", "zwei", "2", "haus", "baum", "kvasir", "quasir", "und", "oder", "fünf",
                 "komma", "2,5", "peter-paul", "%", "der", "die"]
        rnd = random.Random(1921)

        def vary(a):
            b = a.split()
            for _ in range(rnd.randint(0, 3)):
                k = rnd.randint(0, 3)
                if k == 0 and b:
                    b.pop(rnd.randrange(len(b)))
                elif k == 1:
                    b.insert(rnd.randint(0, len(b)), rnd.choice(words))
                elif k == 2 and b:
                    b[rnd.randrange(len(b))] = rnd.choice(words)
                else:
                    b.append(rnd.choice(words))
            return " ".join(b)

        for _ in range(3000):
            cases.append((" ".join(rnd.choice(words) for _ in range(rnd.randint(0, 6))), None))
        changed = 0
        for a, b in cases:
            b = vary(a) if b is None else b
            self.assertEqual(sound.compare([a], b, "de"), head_compare([a], b, "de"), (a, b))
            a2 = a + " " + vary(" ".join(rnd.choice(words) for _ in range(rnd.randint(0, 2))))   # a second target text
            new, old = sound.compare([a, a2], b, "de"), head_compare([a, a2], b, "de")
            if new != old:
                self.assertEqual((old[0], new[0], new[1]), ("overrun", "equal", []), (a, a2, b))
                changed += 1
        self.assertGreater(changed, 0)            # the one allowed difference occurs in the sample


def head_compare(target_texts, heard, lang="de"):
    """compare() as it stood at HEAD (frozen copy, commit 063bd42)"""
    import difflib
    import number_words
    b = sound.comparison_form(heard, lang)
    best = None
    for target in target_texts:
        a = sound.comparison_form(target, lang)
        if a == b or number_words.word_groups(a) == number_words.word_groups(b):
            return "equal", [], a
        if len(b) > len(a) and b[:len(a)] == a:
            return "overrun", [("insert", "", " ".join(b[len(a):]))], a
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        ops = []
        for t, i1, i2, j1, j2 in sm.get_opcodes():
            if t == "equal":
                continue
            if t == "replace" and i2 - i1 == j2 - j1 and all(number_words.equivalent(x, y, lang) for x, y in zip(a[i1:i2], b[j1:j2])):
                continue
            ops.append((t, " ".join(a[i1:i2]), " ".join(b[j1:j2])))
        if not ops:
            return "equal", [], a
        if best is None or len(ops) < len(best[1]):
            best = ("mismatch", ops, a)
    return best


if __name__ == "__main__":
    unittest.main()
