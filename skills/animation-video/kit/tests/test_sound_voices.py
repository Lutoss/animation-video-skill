"""One voice per role (Lukas, 2026-12-13): field "voice" on the segment, optional "voice_directions" in the header. Against
the local fake HTTP server (no network, no money): the request carries the segment's voice and its direction text, the
cache tells the voice apart, the cost ledger names it, and a script without the new fields keeps its script_hash.
The German narration and voice names are test data."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper as h
import sound
from test_sound_orc import Base, ledger

def contents(folder):
    from pathlib import Path
    return {f.name: f.read_bytes() for f in Path(folder).iterdir()}


A = "Heute geht es um einen einfachen Gedanken, der beim Erklären von Software wirklich hilft."   # 14 words
B = "Das klingt gut, aber woran merke ich im Alltag, dass der Gedanke wirklich etwas taugt?"       # 15 words


def script(**header):
    d = {"title": "Voices test", "voice": "Erzaehlerin", "budget_usd": 1.0,
         "segments": [{"id": "s1", "text": A, "mood": "ruhig"},
                      {"id": "s2", "text": B, "mood": "neugierig", "voice": "Gast"}]}
    d.update(header)
    return d


class Voices(Base):
    def test_segment_voice_and_own_direction_text(self):
        direction = "Speak as a curious guest, {mood}, in {language}.\n#### TRANSCRIPT\n{text}"
        h.write_script(self.p, script(voice_directions={"Gast": direction}))
        self.fake.stt_texts = [A, B]
        self.fake.tts_duration = [5.8, 6.2]
        r = h.sound_cli(self.p, "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tts = [a["body"] for a in self.fake.paid() if a["path"] == "/audio/speech"]
        self.assertEqual([b["voice"] for b in tts], ["Erzaehlerin", "Gast"])
        self.assertNotIn("curious guest", tts[0]["input"])          # narrator: default profile
        self.assertTrue(tts[1]["input"].startswith("Speak as a curious guest, neugierig, in "), tts[1]["input"])
        self.assertTrue(tts[1]["input"].endswith("#### TRANSCRIPT\n" + B))
        self.assertEqual(h.read_json(os.path.join(self.p, "takes", "s2.json"))["voice"], "Gast")
        self.assertEqual(h.read_json(os.path.join(self.p, "takes", "s1.json"))["voice"], "Erzaehlerin")
        notes = [x.get("note") for x in ledger(self.p) if x["kind"] == "tts"]
        self.assertEqual(notes, ["take s1 v1", "take s2 v1 (Gast)"])
        # cache: unchanged no call; only the voice of s2 changed -> exactly one new take
        n = len(self.fake.paid())
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)
        self.assertEqual(len(self.fake.paid()), n)
        d = script(voice_directions={"Gast": direction}); d["segments"][1]["voice"] = "Zweitgast"
        h.write_script(self.p, d)
        self.fake.stt_texts = [B]
        r = h.sound_cli(self.p, "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        new = [a["body"] for a in self.fake.paid()[n:] if a["path"] == "/audio/speech"]
        self.assertEqual([b["voice"] for b in new], ["Zweitgast"])
        self.assertNotIn("curious guest", new[0]["input"])          # no own direction text for Zweitgast

    def test_without_new_fields_the_hash_stays(self):
        """Films without voice on the segment and without voice_directions: script_hash and take hash as before 2026-12-13"""
        d = script(); del d["segments"][1]["voice"]
        h.write_script(self.p, d)
        d = sound.load(self.p)
        import hashlib, json
        header = {k: d.get(k) for k in sound.HASH_HEADER}
        header["direction"] = sound.direction_template(self.p, d)
        segs = []
        for s in d["segments"]:
            e = {k: s.get(k) for k in sound.HASH_SEGMENT}
            key = {"v": 1, "model": sound.sound_cfg(d)["tts_model"], "voice": d["voice"], "prompt": sound.prompt(self.p, d, s)}
            e["take"] = hashlib.sha256(json.dumps(key, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]
            segs.append(e)
        old = hashlib.sha256(json.dumps({"header": header, "segments": segs, "files": {}}, ensure_ascii=False,
                                        sort_keys=True).encode("utf-8")).hexdigest()[:16]
        self.assertEqual(sound.script_hash(self.p, d), old)

    def test_wrong_fields_abort_before_any_call(self):
        for d, text in ((script(), None), (script(voice_directions={"Gast": ""}), "voice_directions")):
            if text is None:
                d["segments"][1]["voice"] = ""
                text = "voice must be a voice name"
            h.write_script(self.p, d)
            r = h.sound_cli(self.p, "takes", env=self.fake.env())
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(text, r.stderr)
        self.assertEqual(self.fake.requests, [])

    def test_broken_role_profile_aborts_before_the_first_take(self):
        """Codex review 14: s1 (narrator) was paid for before s2 failed on the guest profile without {text}"""
        h.write_script(self.p, script(voice_directions={"Gast": "Speak as a guest, {mood}."}))
        self.fake.stt_texts = [A, B]
        r = h.sound_cli(self.p, "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("{text}", r.stderr)
        self.assertEqual(self.fake.requests, [])
        self.assertFalse(os.path.exists(os.path.join(self.p, "takes", "s1.flac")))

    def test_only_the_voice_changes(self):
        """same prompt (no own direction text for either name), different voice: new take"""
        h.write_script(self.p, script())
        self.fake.stt_texts = [A, B]
        self.fake.tts_duration = [5.8, 6.2]
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)
        n = len(self.fake.paid())
        before = [a["body"] for a in self.fake.paid() if a["path"] == "/audio/speech"][1]
        d = script(); d["segments"][1]["voice"] = "Zweitgast"
        h.write_script(self.p, d)
        self.fake.stt_texts = [B]
        r = h.sound_cli(self.p, "takes", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        new = [a["body"] for a in self.fake.paid()[n:] if a["path"] == "/audio/speech"]
        self.assertEqual([b["voice"] for b in new], ["Zweitgast"])
        self.assertEqual(new[0]["input"], before["input"])            # only the voice differs
        self.assertEqual(h.read_json(os.path.join(self.p, "takes", "s2.json"))["voice"], "Zweitgast")
        # the take of the old voice is not overwritten but set aside
        self.assertEqual(h.read_json(os.path.join(self.p, "takes", "s2.attempt-1.json"))["voice"], "Gast")
        self.assertTrue(os.path.exists(os.path.join(self.p, "takes", "s2.attempt-1.flac")))


class Rerecord(Base):
    def test_set_aside_and_take_the_better_attempt(self):
        """sound.py <project> set-aside <id>: set the take aside, record anew; set-aside <id> <n>: restore attempt n"""
        h.write_script(self.p, script())
        self.fake.stt_texts = [A, B]
        self.fake.tts_duration = [5.8, 6.2]
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)
        t = lambda n: os.path.join(self.p, "takes", n)
        first = h.read_json(t("s1.json"))
        r = h.sound_cli(self.p, "set-aside", "s1", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(t("s1.flac")))
        self.assertEqual(h.read_json(t("s1.attempt-1.json")), first)
        n = len(self.fake.paid())
        self.fake.stt_texts = [A]
        self.fake.tts_duration = [7.0]
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)
        self.assertEqual([a["body"]["voice"] for a in self.fake.paid()[n:] if a["path"] == "/audio/speech"], ["Erzaehlerin"])
        second = h.read_json(t("s1.json"))
        self.assertNotEqual(second["duration"], first["duration"])
        # the first was better: back; the second becomes attempt 2, nothing is lost
        r = h.sound_cli(self.p, "set-aside", "s1", "1", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(h.read_json(t("s1.json")), first)
        self.assertEqual(h.read_json(t("s1.attempt-2.json")), second)
        self.assertFalse(os.path.exists(t("s1.attempt-1.json")))
        n = len(self.fake.paid())
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)
        self.assertEqual(len(self.fake.paid()), n)                 # restored = current, no call
        # an attempt for a different prompt is not restored
        d = script(); d["segments"][0]["mood"] = "heiter"
        h.write_script(self.p, d)
        r = h.sound_cli(self.p, "set-aside", "s1", "2", env=self.fake.env())
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("different prompt", r.stderr)
        self.assertEqual(h.read_json(t("s1.json")), first)

    def two_attempts(self, d):
        """record take s1, set it aside, record anew: afterwards s1 and s1.attempt-1 exist"""
        h.write_script(self.p, d)
        self.fake.stt_texts = [A, B]
        self.fake.tts_duration = [5.8, 6.2]
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)
        self.assertEqual(h.sound_cli(self.p, "set-aside", "s1", env=self.fake.env()).returncode, 0)
        self.fake.stt_texts = [d["segments"][0]["text"]]
        self.fake.tts_duration = [7.0]
        self.assertEqual(h.sound_cli(self.p, "takes", env=self.fake.env()).returncode, 0)

    def test_take_change_makes_the_sound_build_stale(self):
        """Codex review 14b: after restoring a different attempt, status kept reporting 'current'"""
        import sound
        self.two_attempts(script())
        d = sound.load(self.p)
        sound.write_json(os.path.join(self.p, "timeline.json"), sound.timeline(self.p, d, [], 10.0, "sound"))   # like assemble
        r = h.sound_cli(self.p, "status")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "current"), r.stderr)
        r = h.sound_cli(self.p, "set-aside", "s1", "1", env=self.fake.env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = h.sound_cli(self.p, "status")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("stale: takes changed", r.stderr)
        sound.write_json(os.path.join(self.p, "timeline.json"), sound.timeline(self.p, d, [], 10.0, "sound"))   # new assemble
        self.assertEqual(h.sound_cli(self.p, "status").returncode, 0)

    def test_attempt_with_old_word_match_is_not_restored(self):
        """fixed tts, display text changed: hash equal, but the stored transcript only matches the old text"""
        d = script(); d["segments"][0]["tts"] = A.replace("einfachen", "schlichten")   # tts is what is spoken
        self.two_attempts(d)                                 # transcript = A, matched via the display text
        d["segments"][0]["text"] = A.replace("Software", "Programmen")
        h.write_script(self.p, d)
        before, n = h.read_json(os.path.join(self.p, "takes", "s1.json")), len(self.fake.requests)
        r = h.sound_cli(self.p, "set-aside", "s1", "1", env=self.fake.env())
        self.assertEqual(len(self.fake.requests), n)                 # no call, not even a paid one
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("transcript no longer matches", r.stderr)
        self.assertEqual(h.read_json(os.path.join(self.p, "takes", "s1.json")), before)

    def test_failed_rename_is_undone(self):
        import sound
        from unittest import mock
        self.two_attempts(script())
        takes = os.path.join(self.p, "takes")
        before = contents(takes)
        real, counter = os.rename, []
        def rename(a, b):
            counter.append(a)
            if len(counter) == 3:                            # s1.flac, s1.json set aside, restoring fails
                raise PermissionError("locked")
            return real(a, b)
        with mock.patch("os.rename", rename), self.assertRaises(SystemExit) as e:
            sound.set_aside(self.p, "s1", 1)
        self.assertIn("all files are back as they were", str(e.exception.code))
        self.assertEqual(contents(takes), before)
        r = h.sound_cli(self.p, "set-aside", "s1", "1", env=self.fake.env())   # repeatable
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
