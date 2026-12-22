"""Look draw (film.py look) and the note template_look, called the way a user does (2026-12-13).

  python -X utf8 -m unittest discover -s kit\\tests -p "test_picture_*.py" -v
"""
import json
import shutil
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

from test_picture_helper import FILM, KIT, TEST_DIR, base, py

NOTE = "Note: style.css still carries the template's placeholder look; develop the look with film.py look"
# register at the time of Codex review 14 (two films), for tests that expect concrete draws of a seed
REGISTER_14 = [
    {"film": "Explainer animation-video", "date": "2026-12-11", "ground": "warm_paper", "palette": "one_accent",
     "type": "grotesque_serif_quote", "shapes": "technical_drawing", "texture": "paper_grain",
     "motion": "camera_move", "music": "felt_piano"},
    {"film": "Explainer for a second project", "date": "2026-12-11", "ground": "warm_paper", "palette": "complementary_pair",
     "type": "grotesque_serif_quote", "shapes": "cards_interface", "texture": "paper_grain",
     "motion": "calm", "music": "felt_piano"}]
AXES = ["ground", "palette", "type", "shapes", "texture", "motion", "music"]


def text_color(text):
    """'light' or 'dark' if a clause fixes the colour of type, text or ink, otherwise None.
    Both word orders and every noun the axes may use for lettering (Codex review 15, 2026-12-13: the English
    recogniser knew only "text", so "white type" or "light font" passed as no statement at all)."""
    import re
    # the colour of the ground is no colour of the type: "white text on a dark ground" is light (review 15, round 2)
    text = re.sub(r"\b(?:light|white|dark|black) (ground|background|surface|surfaces)\b", r"\1", text)
    noun = r"(?:text|type|font|fonts|lettering|ink)"
    light = re.search(rf"\b{noun}\b[^.;,]*\b(?:light|white)\b|\b(?:light|white) {noun}\b", text)
    dark = re.search(rf"\b{noun}\b[^.;,]*\b(?:dark|black)\b|\b(?:dark|black) {noun}\b", text)
    return None if bool(light) == bool(dark) else ("light" if light else "dark")


def contradiction(ground_text_color, palette_text):
    """a palette that explicitly rules light and dark ground contradicts no ground; otherwise the text colour it fixes
    must not stand against that of the ground"""
    if "light ground" in palette_text and "dark ground" in palette_text:
        return False
    f = text_color(palette_text)
    return bool(ground_text_color and f and ground_text_color != f)


def fresh(name, *extra):
    """new project with film.py new (without npm) in a new folder; old runs stay in place"""
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    target = Path(tempfile.mkdtemp(prefix=f"look {name} ", dir=TEST_DIR))
    r = py(KIT / "film.py", "new", target, "--no-npm", *extra)
    assert r.returncode == 0, r.stdout + r.stderr
    return target


def look(p, *args):
    return py(p / "tools" / "film.py", "--project", p, "look", *args)


def draw(p):
    return json.loads((p / "look-draw.json").read_text(encoding="utf-8"))


def ids(candidate):
    return {ax: w["id"] for ax, w in candidate["axes"].items()}


class LookDraw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = fresh("draw")
        cls.register = json.loads((KIT / "look" / "used.json").read_text(encoding="utf-8"))["looks"]

    def test_new_copies_look_into_the_tools(self):
        for f in ("axes.json", "used.json"):
            self.assertEqual((self.p / "tools" / "look" / f).read_bytes(), (KIT / "look" / f).read_bytes(), f)

    def test_axes_and_register(self):
        axes = json.loads((KIT / "look" / "axes.json").read_text(encoding="utf-8"))["axes"]
        self.assertEqual(list(axes), AXES)
        for ax, values in axes.items():
            self.assertTrue(6 <= len(values) <= 9, ax)
        # every type value can be built from the kit: no condition "free font with licence file in the project" any more (2026-12-13)
        self.assertFalse([w["id"] for w in axes["type"] if "condition" in w["description"].lower()])
        for fam in ("Caveat", "Oswald", "Bitter", "Fraunces"):
            self.assertTrue(any(fam in w["description"] for w in axes["type"]), fam)
        # colour examples are marked as examples and demand contrast (2026-12-13)
        for ax in ("ground", "palette"):
            for w in axes[ax]:
                self.assertNotIn("(about ", w["description"], w["id"])
        # the register grows with every film: the first two entries stay, every entry has valid axes (Codex review 14)
        films = [e["film"] for e in self.register]
        for film in ("Explainer animation-video", "Explainer for a second project"):
            self.assertIn(film, films)
        for e in self.register:
            for ax in AXES:
                self.assertIn(e[ax], [w["id"] for w in axes[ax]], (e["film"], ax))

    def test_same_seed_same_draw(self):
        q = fresh("draw two")
        for p in (self.p, q):
            r = look(p, "--seed", "11", "--redraw")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("seed 11", r.stdout)
            self.assertEqual(draw(p)["seed"], 11)
        without_round = lambda x: {k: v for k, v in x.items() if k != "round"}   # round counts the draws per project
        self.assertEqual(without_round(draw(self.p)), without_round(draw(q)))
        self.assertEqual(draw(q)["seed"], 11)
        self.assertEqual(len(draw(q)["candidates"]), 3)
        for k in draw(q)["candidates"]:
            self.assertEqual(list(k["axes"]), AXES)
            for w in k["axes"].values():
                self.assertEqual(sorted(w), ["description", "id", "name"])

    def test_different_seeds_different_draws(self):
        draws = []
        for seed in ("1", "2"):
            r = look(self.p, "--seed", seed, "--redraw")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            draws.append([ids(k) for k in draw(self.p)["candidates"]])
        self.assertNotEqual(draws[0], draws[1])

    def test_without_seed_it_comes_from_the_system_and_is_named(self):
        r = look(self.p, "--redraw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        seed = draw(self.p)["seed"]
        self.assertIn(f"seed {seed} (from the operating system)", r.stdout)
        first = draw(self.p)
        r = look(self.p, "--seed", str(seed), "--redraw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(self.p)["round"], first["round"] + 1)      # really drawn again, not left in place
        self.assertEqual(draw(self.p)["candidates"], first["candidates"])

    def test_distances_over_many_seeds(self):
        for seed in range(100, 140):
            r = look(self.p, "--seed", str(seed), "--redraw")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            cand = [ids(k) for k in draw(self.p)["candidates"]]
            self.assertEqual(len(cand), 3)
            for a, b in combinations(cand, 2):
                self.assertGreaterEqual(sum(a[x] != b[x] for x in AXES), 5, (seed, a, b))
            for k in cand:
                for e in self.register:
                    self.assertLessEqual(sum(k[x] == e[x] for x in AXES), 3, (seed, k, e["film"]))

    def test_existing_draw_stays_without_redraw(self):
        r = look(self.p, "--seed", "5", "--redraw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        before = (self.p / "look-draw.json").read_text(encoding="utf-8")
        r = look(self.p, "--seed", "6")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("look-draw.json already exists", r.stderr)
        self.assertIn("--redraw", r.stderr)
        self.assertEqual((self.p / "look-draw.json").read_text(encoding="utf-8"), before)
        r = look(self.p, "--seed", "6", "--redraw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        old = sorted(self.p.glob("look-draw.old-*.json"), key=lambda f: int(f.stem.rsplit("-", 1)[1]))
        self.assertEqual(old[-1].read_text(encoding="utf-8"), before)
        self.assertEqual(draw(self.p)["seed"], 6)

    def test_impossible_draw_aborts_with_reason(self):
        """seven axes with two values each: at most 2 candidates differ pairwise in 5 axes, 3 never work"""
        q = fresh("narrow")
        w = lambda i: {"id": f"w{i}", "name": f"Value {i}", "description": "Sample."}
        (q / "tools" / "look" / "axes.json").write_text(json.dumps({"axes": {ax: [w(0), w(1)] for ax in AXES}}), encoding="utf-8")
        (q / "tools" / "look" / "used.json").write_text(json.dumps({"looks": []}), encoding="utf-8")
        r = look(q, "--seed", "1", "--count", "3")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("after 20000 attempts only", r.stderr)
        self.assertIn("--count", r.stderr)
        self.assertFalse((q / "look-draw.json").exists())


class Choice(unittest.TestCase):
    """The draw proposes, the agent or Lukas chooses (film.py look --choose <number> --reason …). Until 2026-12-22 the script
    drew the winner among the candidates that carry."""

    def test_agent_chooses_in_the_first_draw(self):
        p = fresh("choice agent")
        self.assertEqual(look(p, "--seed", "21").returncode, 0)
        candidate = draw(p)["candidates"][2]
        r = look(p, "--choose", "3", "--reason", "agent")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(p)["choice"], {"number": 3, "reason": "agent"})
        self.assertIn("Candidate 3: the agent chose, reason in look.md", r.stdout)
        self.assertIn(f"ground: {candidate['axes']['ground']['name']}", r.stdout)
        self.assertEqual(draw(p)["candidates"][2], candidate)

    def test_lukas_chooses_and_a_choice_stays(self):
        p = fresh("choice lukas")
        look(p, "--seed", "4")
        r = look(p, "--choose", "2", "--reason", "lukas")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(p)["choice"], {"number": 2, "reason": "lukas"})
        self.assertIn("Candidate 2: Lukas chose", r.stdout)
        r = look(p, "--choose", "1", "--reason", "agent")
        self.assertEqual(r.returncode, 1)
        self.assertIn("already holds a choice", r.stderr)
        self.assertEqual(draw(p)["choice"]["number"], 2)

    def test_choice_needs_one_existing_number_and_a_reason(self):
        p = fresh("choice wrong")
        r = look(p, "--choose", "2", "--reason", "agent")                 # nothing drawn yet
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("run film.py look first", r.stderr)
        self.assertFalse((p / "look-draw.json").exists())
        look(p, "--seed", "4")
        r = look(p, "--choose", "2", "--reason", "single")                # gone since 2026-12-22
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("choice", draw(p))
        for args, message in ((("2",), "needs --reason"), (("1,3",), "expects one number"), (("7", "--reason", "agent"), "candidates [1, 2, 3] exist, not 7"),
                              (("1,3", "--reason", "agent"), "expects one number"), (("none", "--reason", "agent"), "applies only to a number")):
            r = look(p, "--choose", *args)
            self.assertEqual(r.returncode, 1, (args, r.stdout + r.stderr))
            self.assertIn(message, r.stderr, args)
            self.assertNotIn("choice", draw(p), args)
        self.assertFalse(list(p.glob("look-draw.old-*.json")))

    def test_if_none_carries_at_most_one_redraw(self):
        p = fresh("choice none")
        look(p, "--seed", "4")
        self.assertEqual(draw(p)["round"], 1)
        r = look(p, "--choose", "none", "--seed", "5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((draw(p)["round"], draw(p)["seed"]), (2, 5))
        self.assertIn("Round 2", r.stdout)
        first = json.loads((p / "look-draw.old-1.json").read_text(encoding="utf-8"))
        self.assertEqual((first["seed"], first["choice"]), (4, {"number": None, "reason": "none"}))   # the first draw stays with its verdict
        r = look(p, "--choose", "none")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Already drew again once", r.stderr)
        self.assertEqual(draw(p)["seed"], 5)
        # a --redraw in between does not reset the count either (Codex review 14): round and limit come from the files
        r = look(p, "--seed", "6", "--redraw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(p)["round"], 3)
        self.assertEqual(json.loads((p / "look-draw.old-2.json").read_text(encoding="utf-8"))["seed"], 5)
        self.assertEqual(json.loads((p / "look-draw.old-1.json").read_text(encoding="utf-8"))["seed"], 4)   # not overwritten
        r = look(p, "--choose", "none")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Already drew again once", r.stderr)
        self.assertEqual(look(p, "--choose", "3", "--reason", "agent").returncode, 0)   # then the best candidate is chosen
        self.assertEqual(draw(p)["choice"], {"number": 3, "reason": "agent"})


class OldDraw(unittest.TestCase):
    """Draws from before 2026-12-22, when composition was an axis (Codex review 20)"""

    def old(self, name, given=()):
        p = fresh(name)
        args = ("--given", ",".join(given)) if given else ()
        self.assertEqual(look(p, "--seed", "8", *args).returncode, 0)
        d = draw(p)
        for k in d["candidates"]:
            k["axes"]["composition"] = {"id": "close_cropped", "name": "Close and large", "description": "Sample."}
        (p / "look-draw.json").write_text(json.dumps(d), encoding="utf-8")
        return p

    def test_no_choice_from_a_draw_with_a_former_axis(self):
        p = self.old("old draw", ["music"])
        before = (p / "look-draw.json").read_bytes()
        for args in (("1", "--reason", "agent"), ("none",)):
            r = look(p, "--choose", *args)
            self.assertEqual(r.returncode, 1, (args, r.stdout + r.stderr))
            self.assertIn("was drawn with composition", r.stderr)
            self.assertIn(f"for the same project ({p}): film.py look --redraw --given music", r.stderr)
            self.assertEqual((p / "look-draw.json").read_bytes(), before)
        r = look(p, "--redraw", "--given", "music")                        # the command it names works
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(list(ids(draw(p)["candidates"][0])), [ax for ax in AXES if ax != "music"])
        self.assertEqual(look(p, "--choose", "1", "--reason", "agent").returncode, 0)

    def test_former_axis_as_given(self):
        p = self.old("old given")
        d = draw(p)
        for k in d["candidates"]:
            del k["axes"]["composition"], k["axes"]["music"]
        d["given"] = ["composition", "music"]
        (p / "look-draw.json").write_text(json.dumps(d), encoding="utf-8")
        r = look(p, "--choose", "none")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("film.py look --redraw --given music", r.stderr)

    def test_all_axes_given_by_the_previous_draw(self):
        """seven given axes were a valid draw while composition was free; --redraw takes them over and has nothing to draw"""
        p = self.old("old all given")
        d = draw(p)
        d["given"] = AXES
        for k in d["candidates"]:
            k["axes"] = {"composition": k["axes"]["composition"]}
        (p / "look-draw.json").write_text(json.dumps(d), encoding="utf-8")
        before = (p / "look-draw.json").read_bytes()
        for args in ((), ("--count", "1")):
            r = look(p, "--redraw", *args)
            self.assertEqual(r.returncode, 1, (args, r.stdout + r.stderr))
            self.assertIn("nothing to draw", r.stderr)
            self.assertEqual((p / "look-draw.json").read_bytes(), before)
        for args in (("1", "--reason", "agent"), ("none",)):               # no command that only leads to the abort above
            r = look(p, "--choose", *args)
            self.assertEqual(r.returncode, 1, (args, r.stdout + r.stderr))
            self.assertIn("nothing left to draw", r.stderr)
            self.assertNotIn("--redraw", r.stderr)
            self.assertEqual((p / "look-draw.json").read_bytes(), before)

    def test_recorded_choice_of_an_old_draw_stays(self):
        p = self.old("old choice")
        d = draw(p)
        d["choice"] = {"carry": [1, 2], "number": 1, "drawn": True, "reason": "drawn"}
        (p / "look-draw.json").write_text(json.dumps(d), encoding="utf-8")
        r = look(p, "--choose", "2", "--reason", "agent")
        self.assertEqual(r.returncode, 1)
        self.assertIn("already holds a choice", r.stderr)
        self.assertEqual(draw(p)["choice"], d["choice"])


class Lock(unittest.TestCase):
    def test_visible_axes_avoid_the_last_two_looks(self):
        p = fresh("lock")
        axes = json.loads((KIT / "look" / "axes.json").read_text(encoding="utf-8"))["axes"]
        nth = lambda ax, i: axes[ax][i]["id"]
        reg = [{"film": f"f{i}", "date": "2026-12-13", **{ax: nth(ax, i) for ax in AXES}} for i in range(3)]
        (p / "tools" / "look" / "used.json").write_text(json.dumps({"looks": reg}), encoding="utf-8")
        seen = {ax: set() for ax in AXES}
        for seed in range(200, 260):
            r = look(p, "--seed", str(seed), "--redraw", "--count", "3")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for k in draw(p)["candidates"]:
                for ax, w in k["axes"].items():
                    seen[ax].add(w["id"])
        for ax in ("ground", "type", "music"):
            self.assertFalse(seen[ax] & {nth(ax, 1), nth(ax, 2)}, ax)   # the last two entries
            self.assertIn(nth(ax, 0), seen[ax], ax)                      # the third from last is free again
        self.assertTrue({nth("texture", 1), nth("texture", 2)} & seen["texture"])   # other axes without lock

    def test_lock_without_free_value_aborts(self):
        """if the lock leaves an axis no value, the draw aborts naming the axis instead of silently lifting the lock"""
        p = fresh("lock empty")
        axes = json.loads((KIT / "look" / "axes.json").read_text(encoding="utf-8"))["axes"]
        axes["music"] = axes["music"][:2]
        (p / "tools" / "look" / "axes.json").write_text(json.dumps({"axes": axes}, ensure_ascii=False), encoding="utf-8")
        reg = [{"film": f"f{i}", "date": "2026-12-13", **{ax: axes[ax][i]["id"] for ax in AXES}} for i in range(2)]
        (p / "tools" / "look" / "used.json").write_text(json.dumps({"looks": reg}), encoding="utf-8")
        r = look(p, "--seed", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Axis music: all values are in the last 2 looks", r.stderr)
        self.assertFalse((p / "look-draw.json").exists())

    def test_register_with_wrong_structure_aborts(self):
        p = fresh("register wrong")
        for content, text in (({"loooks": []}, "found keys ['loooks']"), ({"looks": None}, "expected"),
                              ({"looks": [1]}, "entry 1 is not an object"), ([], "found keys list"),
                              ({"looks": [{"film": "x", "groun": "deep_night"}]}, "unknown keys ['groun']")):
            (p / "tools" / "look" / "used.json").write_text(json.dumps(content), encoding="utf-8")
            r = look(p, "--seed", "1")
            self.assertEqual(r.returncode, 1, (content, r.stdout + r.stderr))
            self.assertIn(text, r.stderr, content)
            self.assertNotIn("Traceback", r.stderr, content)
            self.assertFalse((p / "look-draw.json").exists())


class Given(unittest.TestCase):
    """--given: axes the brief fixes are not drawn (2026-12-21: the draw gave no_music to a brief that asked for music)"""

    def test_given_axes_are_not_drawn_and_recorded(self):
        p = fresh("given")
        register = json.loads((KIT / "look" / "used.json").read_text(encoding="utf-8"))["looks"]
        drawn = [ax for ax in AXES if ax not in ("ground", "music")]
        for seed in range(300, 330):
            r = look(p, "--seed", str(seed), "--redraw", "--given", "music, ground")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            dr = draw(p)
            self.assertEqual(dr["given"], ["ground", "music"])           # order of axes.json
            cand = [ids(k) for k in dr["candidates"]]
            for k in cand:
                self.assertEqual(list(k), drawn)
                for e in register:                                       # register only over the drawn axes
                    self.assertLessEqual(sum(k[x] == e[x] for x in drawn), 3, (seed, k, e["film"]))
            for a, b in combinations(cand, 2):
                self.assertGreaterEqual(sum(a[x] != b[x] for x in drawn), 4, (seed, a, b))
        self.assertIn("From the brief, not drawn: ground, music", r.stdout)
        self.assertIn("differ in at least 4 of 5 drawn axes", r.stdout)
        self.assertIn("type without a value of the last 2 looks", r.stdout)
        self.assertIn("--given ground,music", r.stdout)                 # the command for the same draw again

    def test_same_seed_and_given_same_draw(self):
        p, q = fresh("given same"), fresh("given same two")
        for x in (p, q):
            self.assertEqual(look(x, "--seed", "17", "--given", "palette,motion").returncode, 0)
        self.assertEqual(draw(p), draw(q))
        r = look(q, "--seed", "17", "--redraw", "--given", "palette")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(q)["given"], ["palette"])
        self.assertIn("motion", draw(q)["candidates"][0]["axes"])

    def test_without_given_the_draw_stays_as_before(self):
        """same seed without --given: a fixed register and seed give a fixed candidate (no "given" key)"""
        p = fresh("given none")
        (p / "tools" / "look" / "used.json").write_text(json.dumps({"looks": REGISTER_14}, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(look(p, "--seed", "74").returncode, 0)
        self.assertNotIn("given", draw(p))
        k = ids(draw(p)["candidates"][1])
        self.assertEqual((k["ground"], k["palette"]), ("cool_white", "neon"))

    def test_unknown_axis_and_all_axes_abort(self):
        p = fresh("given wrong")
        for given, text in (("ground,colour", "unknown axis colour"), (",".join(AXES), "nothing to draw"), (" , ", "needs axis names")):
            r = look(p, "--seed", "1", "--given", given)
            self.assertEqual(r.returncode, 1, (given, r.stdout + r.stderr))
            self.assertIn(text, r.stderr, given)
            self.assertFalse((p / "look-draw.json").exists(), given)
        self.assertIn("look.md holds the look from the brief", look(p, "--given", ",".join(AXES)).stderr)

    def test_few_drawn_axes_lower_the_distance(self):
        """one drawn axis: the candidates differ in that one; two drawn axes: in at least one"""
        p = fresh("given few")
        for keep, need in ((["texture"], 1), (["shapes", "texture"], 1), (["palette", "shapes", "texture"], 2)):
            given = ",".join(ax for ax in AXES if ax not in keep)
            r = look(p, "--seed", "8", "--redraw", "--given", given)
            self.assertEqual(r.returncode, 0, (keep, r.stdout + r.stderr))
            self.assertIn(f"differ in at least {need} of {len(keep)} drawn axes", r.stdout)
            cand = [ids(k) for k in draw(p)["candidates"]]
            self.assertEqual(len(cand), 3)
            for a, b in combinations(cand, 2):
                self.assertGreaterEqual(sum(a[x] != b[x] for x in keep), need, (keep, a, b))

    def test_given_axis_is_free_of_the_lock(self):
        """music with all values in the last two looks aborts the draw; given by the brief, it is not drawn at all"""
        p = fresh("given lock")
        axes = json.loads((KIT / "look" / "axes.json").read_text(encoding="utf-8"))["axes"]
        axes["music"] = axes["music"][:2]
        (p / "tools" / "look" / "axes.json").write_text(json.dumps({"axes": axes}, ensure_ascii=False), encoding="utf-8")
        reg = [{"film": f"f{i}", "date": "2026-12-13", **{ax: axes[ax][i]["id"] for ax in AXES}} for i in range(2)]
        (p / "tools" / "look" / "used.json").write_text(json.dumps({"looks": reg}), encoding="utf-8")
        self.assertEqual(look(p, "--seed", "1").returncode, 1)
        r = look(p, "--seed", "1", "--given", "music")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("music", draw(p)["candidates"][0]["axes"])

    def test_redraw_keeps_the_given_axes_and_names_where_from(self):
        """--redraw without --given keeps the given axes of the previous draw, like --choose none (Codex review 19)"""
        p = fresh("given redraw")
        r = look(p, "--seed", "4", "--given", "music,ground")
        self.assertIn("From the brief, not drawn: ground, music (given by --given)", r.stdout)
        r = look(p, "--seed", "5", "--redraw")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(p)["given"], ["ground", "music"])
        self.assertIn("From the brief, not drawn: ground, music (given by the previous draw (look-draw.json); "
                      "--given replaces them, --given none draws all)", r.stdout)
        self.assertIn("the same draw again: film.py look --seed 5 --given ground,music", r.stdout)
        r = look(p, "--seed", "6", "--redraw", "--given", "palette")      # --given replaces them
        self.assertEqual(draw(p)["given"], ["palette"])
        r = look(p, "--seed", "7", "--redraw", "--given", "none")         # --given none: all axes drawn
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("given", draw(p))
        self.assertEqual(list(ids(draw(p)["candidates"][0])), AXES)

    def test_repeat_hint_names_a_different_count(self):
        p = fresh("given count")
        r = look(p, "--seed", "8", "--count", "2", "--given", "music")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("the same draw again: film.py look --seed 8 --count 2 --given music", r.stdout)
        r = look(p, "--seed", "8", "--redraw")
        self.assertIn("the same draw again: film.py look --seed 8 --given music", r.stdout)

    def test_abort_on_an_existing_draw_names_count_and_given_axes(self):
        """the command it names repeats --count and the given axes (Codex review 19b)"""
        p = fresh("given abort")
        self.assertEqual(look(p, "--seed", "8", "--count", "2", "--given", "music").returncode, 0)
        r = look(p, "--seed", "9", "--count", "2")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("Draw again: film.py look --redraw --seed 9 --count 2 (the old one is set aside", r.stderr)
        self.assertIn("Given from the brief: music (kept from the previous draw; --given replaces them, --given none draws all).", r.stderr)
        r = look(p, "--count", "4", "--given", "palette,music")
        self.assertIn("Draw again: film.py look --redraw --count 4 --given palette,music (the old one", r.stderr)
        r = look(p, "--given", "none")
        self.assertIn("Draw again: film.py look --redraw --given none (the old one", r.stderr)
        self.assertIn("No axes given from the brief.", r.stderr)
        r = look(p, "--help")
        self.assertIn("--given none draws all axes", " ".join(r.stdout.split()))

    def test_choose_keeps_the_given_axes(self):
        p = fresh("given choose")
        self.assertEqual(look(p, "--seed", "4", "--given", "music").returncode, 0)
        r = look(p, "--choose", "1", "--given", "music")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("--given belongs to the draw", r.stderr)
        r = look(p, "--choose", "none", "--seed", "5")              # the new draw keeps the axes of the brief
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((draw(p)["seed"], draw(p)["given"]), (5, ["music"]))
        r = look(p, "--choose", "2", "--reason", "agent")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("music: from the brief", r.stdout)
        self.assertEqual((draw(p)["choice"], draw(p)["given"]), ({"number": 2, "reason": "agent"}, ["music"]))


class ColorPairs(unittest.TestCase):
    """Ground and palette are drawn independently; no palette may contradict a ground
    (Codex review 14: seed 12 cool white + "neon on dark", seed 19 deep night + process colours with black text)."""

    def test_all_pairs_without_text_color_contradiction(self):
        """all 64 pairs ground × palette (Codex review 14b: slate "text light" + pastel "text dark")"""
        axes = json.loads((KIT / "look" / "axes.json").read_text(encoding="utf-8"))["axes"]
        grounds = {w["id"]: text_color(w["description"]) for w in axes["ground"]}
        # the classification really works: light and dark grounds are recognised
        self.assertGreaterEqual(list(grounds.values()).count("light"), 2, grounds)
        self.assertGreaterEqual(list(grounds.values()).count("dark"), 2, grounds)
        pairs = [(g["id"], f["id"]) for g in axes["ground"] for f in axes["palette"]]
        self.assertEqual(len(pairs), 64)
        bad = [(g, f["id"]) for g in grounds for f in axes["palette"]
               if contradiction(grounds[g], f["name"] + ": " + f["description"])]
        self.assertEqual(bad, [])

    def test_recogniser_sees_a_deliberate_contradiction(self):
        """the pair test above is only worth something if the recogniser reads the wordings (Codex review 15)"""
        for wording, color in (("white type on the ground", "light"), ("a light font for titles", "light"),
                               ("dark text throughout", "dark"), ("type in black", "dark"),
                               ("lettering stays white", "light"), ("ink a warm dark instead of black", "dark"),
                               ("white text on a dark ground", "light"), ("black ink on a light ground", "dark")):
            self.assertEqual(text_color(wording), color, wording)
        self.assertTrue(contradiction("light", "Pastel: dark text on every surface"))
        self.assertTrue(contradiction("dark", "Neon: white type only"))
        self.assertFalse(contradiction("light", "Neon: white type only"))
        self.assertFalse(contradiction("light", "Print: on a light ground dark text, on a dark ground white type"))

    def test_reported_pairs(self):
        """the two pairs of the report; seeds chosen anew when composition left the axes (2026-12-22)"""
        p = fresh("color pairs")
        # own fixed register (state of the report): a new entry in used.json changes the draws (Codex review 14b)
        (p / "tools" / "look" / "used.json").write_text(json.dumps({"looks": REGISTER_14}, ensure_ascii=False), encoding="utf-8")
        for seed, ground, palette in ((74, "cool_white", "neon"), (218, "deep_night", "process_colors")):
            self.assertEqual(look(p, "--seed", str(seed), "--redraw").returncode, 0)
            k = ids(draw(p)["candidates"][1])
            self.assertEqual((k["ground"], k["palette"]), (ground, palette))   # the pair still occurs ...
            value = draw(p)["candidates"][1]["axes"]["palette"]
            self.assertIn("light ground" if ground == "cool_white" else "dark ground", value["description"])   # ... and rules this ground


class TemplateLook(unittest.TestCase):
    """Note template_look: console and report.md, not in checks.json, no effect on the exit."""

    def preview(self, p):
        r = py(FILM, "--project", p, "preview")       # tools of the base project (Playwright lies there)
        rep = json.loads((p / "out" / "_build" / "checks.json").read_text(encoding="utf-8"))
        report = (p / "out" / "review" / "report.md").read_text(encoding="utf-8")
        return r, rep, report

    def test_fresh_project_shows_note_until_palette_changed(self):
        base()
        p = fresh("note")
        r, rep, report = self.preview(p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(NOTE, r.stdout)
        self.assertIn(NOTE, report)
        self.assertEqual((rep["errors"], rep["warnings"]), (0, 0), rep["findings"])
        self.assertNotIn("template_look", json.dumps(rep))
        css = (p / "style.css").read_text(encoding="utf-8")
        self.assertEqual(css.count("--accent: #474747;"), 1)
        (p / "style.css").write_text(css.replace("--accent: #474747;", "--accent: #9b2c1f;"), encoding="utf-8")
        r, rep, report = self.preview(p)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("placeholder look", r.stdout)
        self.assertNotIn("placeholder look", report)

    def test_series_shows_no_note(self):
        base()
        s = fresh("series", "--series")
        # even with the template's placeholder colours in style.css: the series has its own approved look
        shutil.copy2(KIT / "template" / "style.css", s / "style.css")
        r, rep, report = self.preview(s)
        self.assertIn("Sheets:", r.stdout, r.stdout + r.stderr)
        self.assertNotIn("placeholder look", r.stdout)
        self.assertNotIn("placeholder look", report)


if __name__ == "__main__":
    unittest.main()
