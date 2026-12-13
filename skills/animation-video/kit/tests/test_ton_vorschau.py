"""ton.py vorschau: läuft unter Python 3.12 und 3.14 nur mit der Standardbibliothek, schreibt nur
out\\_bau\\timeline_vorschau.json im Vertragsformat und überschreibt nichts Fertiges. Offline, ohne Takes."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ton_hilfe as h

# Importsperre: alles außerhalb der Standardbibliothek und der Kit-Module wirft ImportError
NUR_STDLIB = """
import sys, importlib.abc
_ERLAUBT = set(sys.stdlib_module_names) | {"ton", "zahlen", "orc"}
class _Sperre(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name.split(".")[0] not in _ERLAUBT:
            raise ImportError("gesperrt (nicht Standardbibliothek): " + name)
        return None
sys.meta_path.insert(0, _Sperre())
"""

SEGS = [
    {"id": "a", "text": "{start}Hallo und willkommen zu diesem kurzen Film über einen ganz einfachen Gedanken, der hilft.",
     "szene": {"art": "titel"}},
    {"id": "b", "text": "Dann folgt der zweite Teil mit {pointe}genau dem Wort, auf das es ankommt, und einem Schluss.",
     "pause_davor": 1.0},
    {"id": "ende", "text": "", "dauer": 2.0},
]


def drehbuch(segs=None, **kopf):
    d = {"titel": "Vorschau-Test", "segmente": segs or SEGS}
    d.update(kopf)
    return d


def interpreter():
    return [(n, p) for n, p in (("3.12", h.PY312), ("3.14", h.PY314)) if os.path.isfile(p)]


class TestVorschau(unittest.TestCase):
    def projekt(self, d):
        p = h.temp_projekt("vorschau")
        h.schreibe_drehbuch(p, d)
        return p

    def test_importsperre_greift(self):
        """Gegenprobe: ohne diese Gewissheit wäre 'nur Standardbibliothek' nicht bewiesen."""
        import subprocess
        py = interpreter()[0][1]
        r = subprocess.run([py, "-X", "utf8", "-c", NUR_STDLIB + "\nimport numpy"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("gesperrt", r.stderr)

    def test_beide_interpreter_nur_stdlib(self):
        self.assertTrue(interpreter(), "weder Python 3.12 noch 3.14 gefunden")
        for name, py in interpreter():
            with self.subTest(python=name):
                p = self.projekt(drehbuch(fps=25))
                r = h.ton_cli(p, "vorschau", python=py, vorlauf=NUR_STDLIB)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertNotIn("WARNUNG", r.stderr)
                tl = h.lies_json(os.path.join(p, "out", "_bau", "timeline_vorschau.json"))
                self.assertEqual(set(tl), {"quelle", "drehbuch_hash", "stumm", "total", "fps", "segmente", "marken"})
                self.assertIs(tl["stumm"], False)
                self.assertEqual((tl["quelle"], tl["fps"]), ("vorschau", 25))
                self.assertEqual([s["id"] for s in tl["segmente"]], ["a", "b", "ende"])
                self.assertEqual(tl["segmente"][2]["stumm"], True)
                self.assertAlmostEqual(tl["segmente"][2]["end"] - tl["segmente"][2]["start"], 2.0, places=3)
                self.assertAlmostEqual(tl["segmente"][1]["start"] - tl["segmente"][0]["end"], 1.0, places=3)
                w = tl["segmente"][0]["woerter"][0]
                self.assertEqual(set(w), {"w", "s", "e", "marken"})
                self.assertEqual((w["w"], w["s"], w["marken"]), ("Hallo", 0.6, ["start"]))
                pointe = next(x for x in tl["segmente"][1]["woerter"] if x["marken"] == ["pointe"])
                self.assertEqual(pointe["w"], "genau")
                self.assertEqual(tl["marken"], {"start": 0.6, "pointe": pointe["s"]})
                # 140 WpM: 14 Wörter in a -> 14 * 60/140 s plus 0,25 s nach dem Satzpunkt
                self.assertAlmostEqual(tl["segmente"][0]["end"] - 0.6, 14 * 60 / 140 + 0.25, places=2)

    def test_ueberschreibt_nichts_fertiges(self):
        p = self.projekt(drehbuch())
        os.makedirs(os.path.join(p, "out"), exist_ok=True)
        fertig = {"timeline.json": b'{"quelle": "ton"}', os.path.join("out", "film.vtt"): b"WEBVTT\n\nECHT",
                  os.path.join("out", "film.mp4"): b"\x00MP4", os.path.join("out", "film_web.mp4"): b"\x00WEB"}
        for rel, inhalt in fertig.items():
            h.schreib_bytes(os.path.join(p, rel), inhalt)
        vorher = {rel: os.stat(os.path.join(p, rel)).st_mtime_ns for rel in fertig}
        r = h.ton_cli(p, "vorschau")
        self.assertEqual(r.returncode, 0, r.stderr)
        for rel, inhalt in fertig.items():
            self.assertEqual(h.lies_bytes(os.path.join(p, rel)), inhalt, rel)
            self.assertEqual(os.stat(os.path.join(p, rel)).st_mtime_ns, vorher[rel], rel)
        geschrieben = sorted(os.path.relpath(os.path.join(d, f), p) for d, _, fs in os.walk(p) for f in fs)
        self.assertEqual(geschrieben, sorted(list(fertig) + ["drehbuch.json", os.path.join("out", "_bau", "timeline_vorschau.json")]))

    def test_doppelte_marke_bricht_ab(self):
        segs = [dict(SEGS[0]), dict(SEGS[1], text=SEGS[1]["text"].replace("{pointe}", "{start}"))]
        p = self.projekt(drehbuch(segs))
        r = h.ton_cli(p, "vorschau")
        self.assertEqual(r.returncode, 1)
        self.assertIn("doppelt", r.stderr)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)
        self.assertFalse(os.path.exists(os.path.join(p, "out", "_bau", "timeline_vorschau.json")))

    def test_kurzes_segment_warnt(self):
        segs = SEGS[:2] + [{"id": "kurz", "text": "Nur fünf Wörter hier drin."}]
        r = h.ton_cli(self.projekt(drehbuch(segs)), "vorschau")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("WARNUNG: Segment kurz hat 5 Wörter (< 12)", r.stderr)
        self.assertNotIn("Segment a ", r.stderr)

    def test_stummes_segment_ohne_dauer_bricht_ab(self):
        r = h.ton_cli(self.projekt(drehbuch(SEGS[:2] + [{"id": "leer", "text": ""}])), "vorschau")
        self.assertEqual(r.returncode, 1)
        self.assertIn("leer", r.stderr)


if __name__ == "__main__":
    unittest.main()
