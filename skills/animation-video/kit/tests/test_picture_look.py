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
     "type": "grotesque_serif_quote", "shapes": "technical_drawing", "composition": "left_edge", "texture": "paper_grain",
     "motion": "camera_move", "music": "felt_piano"},
    {"film": "Explainer for a second project", "date": "2026-12-11", "ground": "warm_paper", "palette": "complementary_pair",
     "type": "grotesque_serif_quote", "shapes": "cards_interface", "composition": "left_edge", "texture": "paper_grain",
     "motion": "calm", "music": "felt_piano"}]
AXES = ["ground", "palette", "type", "shapes", "composition", "texture", "motion", "music"]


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
        first = draw(self.p)["candidates"]
        r = look(self.p, "--seed", str(seed), "--redraw")
        self.assertEqual(draw(self.p)["candidates"], first)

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
        """eight axes with two values each: at most 4 candidates differ pairwise in 5 axes, 5 never work"""
        q = fresh("narrow")
        w = lambda i: {"id": f"w{i}", "name": f"Value {i}", "description": "Sample."}
        (q / "tools" / "look" / "axes.json").write_text(json.dumps({"axes": {ax: [w(0), w(1)] for ax in AXES}}), encoding="utf-8")
        (q / "tools" / "look" / "used.json").write_text(json.dumps({"looks": []}), encoding="utf-8")
        r = look(q, "--seed", "1", "--count", "5")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("after 20000 attempts only", r.stderr)
        self.assertIn("--count", r.stderr)
        self.assertFalse((q / "look-draw.json").exists())


class Choice(unittest.TestCase):
    """The choice is drawn (film.py look --choose): the agent only says which candidates carry (2026-12-13)."""

    def test_choice_among_the_carrying_ones_with_seed(self):
        p, q = fresh("choice"), fresh("choice two")
        chosen = []
        for x in (p, q):
            self.assertEqual(look(x, "--seed", "21").returncode, 0)
            r = look(x, "--choose", "1,3")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            w = draw(x)["choice"]
            self.assertEqual(w["carry"], [1, 3])
            self.assertIn(w["number"], (1, 3))
            self.assertIn(f"Drawn with seed 21: candidate {w['number']}", r.stdout)
            chosen.append(w["number"])
        self.assertEqual(chosen[0], chosen[1])   # same seed, same choice
        # over many seeds both carrying candidates occur, never another one
        hits = set()
        for seed in range(30, 50):
            look(p, "--seed", str(seed), "--redraw")
            self.assertEqual(look(p, "--choose", "1,3").returncode, 0)
            hits.add(draw(p)["choice"]["number"])
        self.assertEqual(hits, {1, 3})

    def test_if_only_one_carries_it_is_that_one(self):
        p = fresh("choice single")
        look(p, "--seed", "4")
        r = look(p, "--choose", "2")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)  # one number without a reason: nothing written
        self.assertIn("needs --reason", r.stderr)
        self.assertNotIn("choice", draw(p))
        r = look(p, "--choose", "2", "--reason", "lukas")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(draw(p)["choice"], {"carry": [2], "number": 2, "drawn": False, "reason": "lukas"})
        self.assertIn("Candidate 2: Lukas chose", r.stdout)
        r = look(p, "--choose", "1,2")
        self.assertEqual(r.returncode, 1)
        self.assertIn("already holds a choice", r.stderr)
        self.assertEqual(draw(p)["choice"]["number"], 2)

    def test_agent_choice_only_after_second_draw(self):
        """Codex review 14b: --reason agent in the first draw then blocked Lukas' choice"""
        p = fresh("choice agent")
        look(p, "--seed", "4")
        r = look(p, "--choose", "1", "--reason", "agent")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("--reason agent applies only", r.stderr)
        self.assertNotIn("choice", draw(p))
        r = look(p, "--choose", "2", "--reason", "lukas")                 # Lukas' choice stays possible
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_wrong_number_aborts(self):
        p = fresh("choice wrong")
        look(p, "--seed", "4")
        r = look(p, "--choose", "1,7")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not [7]", r.stderr)
        self.assertNotIn("choice", draw(p))

    def test_if_none_carries_at_most_one_redraw(self):
        p = fresh("choice none")
        look(p, "--seed", "4")
        self.assertEqual(draw(p)["round"], 1)
        r = look(p, "--choose", "none", "--seed", "5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((draw(p)["round"], draw(p)["seed"]), (2, 5))
        self.assertIn("Round 2", r.stdout)
        first = json.loads((p / "look-draw.old-1.json").read_text(encoding="utf-8"))
        self.assertEqual((first["seed"], first["choice"]["reason"]), (4, "none"))   # the first draw stays with its verdict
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
        self.assertEqual(look(p, "--choose", "3", "--reason", "agent").returncode, 0)   # then the agent decides and records it
        self.assertEqual(draw(p)["choice"]["reason"], "agent")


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

    def test_reported_seeds(self):
        p = fresh("color pairs")
        # own fixed register (state of the report): a new entry in used.json changes the draws (Codex review 14b)
        (p / "tools" / "look" / "used.json").write_text(json.dumps({"looks": REGISTER_14}, ensure_ascii=False), encoding="utf-8")
        for seed, ground, palette in ((12, "cool_white", "neon"), (19, "deep_night", "process_colors")):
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
