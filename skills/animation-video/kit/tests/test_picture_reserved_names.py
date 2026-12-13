"""Free names (markers, segment ids, scene ids, element ids and classes) must not collide with the fixed English names of
the kit. Since the English kit of 2026-12-13 such collisions are likely (Codex review 15)."""
import unittest

from test_picture_helper import FILM, KIT, check, py, scene, small

TEXT = "const text = api.el('div', 'test', 'Readable'); text.style.cssText = 'position:absolute; top:80px; left:100px'; root.append(text);"
# min_font at its maximum turns every visible text element into a finding, so checks.json lists the texts
SHOW_TEXTS = {"checks": {"min_font": 0.2}}


def texts(rep):
    return {m["element"] for m in (rep or {}).get("findings", [])}


class ReservedNames(unittest.TestCase):
    def test_marker_named_like_a_scene_anchor_is_refused(self):
        for name in ("end", "visible", "start"):
            seg = [{"id": "a", "text": f"One two {{{name}}}three four.", "scene": {"kind": "a"}}]
            r = py(FILM, "--project", small(f"marker {name}", scene(TEXT), seg), "preview", timeout=300)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn(f"a: marker {{{name}}} is reserved", out)
            self.assertIn(f"{{{name}_word}}", out)
        seg = [{"id": "a", "text": "One two {end_word}three four.", "scene": {"kind": "a"}}]
        r = py(FILM, "--project", small("marker end_word", scene(TEXT + "const w = api.el('div', 'test', 'Later'); w.style.cssText = 'position:absolute; top:200px; left:100px'; root.append(w); api.enter(w, 'end_word');"), seg), "preview", timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_segment_id_total_is_refused_by_picture_and_sound(self):
        seg = [{"id": "total", "text": "", "duration": 2, "scene": {"kind": "a"}}]
        p = small("segment total", scene(TEXT), seg)
        r = py(FILM, "--project", p, "preview", timeout=300)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("total: segment id is reserved", r.stdout + r.stderr)
        r = py(KIT / "sound" / "sound.py", p, "preview", timeout=300)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("segment id total is reserved", r.stdout + r.stderr)

    def test_scene_called_frame_is_still_reported_as_not_checkable(self):
        js = scene(TEXT + "api.everyFrame(t => { text.style.color = '#111111'; });")
        js += "Engine.grain({ strength: 0.05 });\n"          # a frame layer: never reported itself
        seg = [{"id": "frame", "text": "", "duration": 5, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("scene frame", js, seg), "--page-only")
        self.assertIsNotNone(rep, out)
        self.assertEqual(rep["still_unchecked"], ["frame"], out)

    def test_document_language_follows_the_script(self):
        js = scene("const e = api.el('div', 'lang', 'lang ' + document.documentElement.lang); e.style.cssText = 'position:absolute; top:80px; left:100px'; root.append(e);")
        for lang in ("de", "en"):
            rc, rep, out = check(small(f"lang {lang}", js, header={**SHOW_TEXTS, "language": lang}), "--page-only")
            self.assertIn(f'div.lang "lang {lang}"', texts(rep), out)

    def test_own_classes_and_ids_named_like_engine_parts(self):
        # an own element with class "scene" or "layer" stays visible and in place; an own element with id "over"
        # does not take over the overlay or the film-wide layers
        js = scene("const s = api.el('div', 'scene', 'Own scene class'); s.style.cssText = 'position:absolute; top:40px; left:100px'; root.append(s);"
                   "const l = api.el('div', 'layer', 'Own layer class'); l.style.cssText = 'position:absolute; top:120px; left:100px'; root.append(l);"
                   "const o = api.el('div', 'box', ''); o.id = 'over'; root.append(o);"
                   "const r = api.el('div', 'probe', api.overlay === o ? 'overlay taken' : 'overlay kept'); r.style.cssText = 'position:absolute; top:200px; left:100px'; root.append(r);")
        js += "Engine.layer('over', (root, api) => { const e = api.el('div', 'logo', 'Logo'); e.style.cssText = 'position:absolute; left:400px; top:280px'; root.append(e); });\n"
        seg = [{"id": "a", "text": "", "duration": 2, "scene": {"kind": "a"}}]
        rc, rep, out = check(small("own engine names", js, seg, header=SHOW_TEXTS), "--page-only")
        found = texts(rep)
        self.assertIn('div.scene "Own scene class"', found, out)
        self.assertIn('div.probe "overlay kept"', found, out)
        logo = [m for m in rep["findings"] if m["element"] == 'div.logo "Logo"']
        self.assertTrue(logo, out)
        self.assertTrue(all(m["scene"] == "film" for m in logo), out)
        layer = [m for m in rep["findings"] if m["element"] == 'div.layer "Own layer class"']
        self.assertTrue(layer, out)
        self.assertFalse([m for m in layer if m["check"] == "margin"], out)   # not pulled to inset 0 by engine.css


if __name__ == "__main__":
    unittest.main()
