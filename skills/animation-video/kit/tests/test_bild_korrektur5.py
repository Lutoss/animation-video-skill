"""Korrekturrunde 5 (11.12.2026): zwei Befunde aus dem Bau eines echten Films (erklaerfilm-skill), je ein Test.
Keine bezahlten Dienste.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import os
import subprocess
import unittest

from test_bild_hilfe import BASIS, klein, meldungen, pruefen, szene

# bildfüllender Canvas (640×360 wie die Bühne von klein), deckend gefüllt; markiert oder nicht
VOLL = ("const c = document.createElement('canvas'); c.width = 640; c.height = 360; {mark}"
        " c.style.cssText = 'position:absolute; left:0; top:0; width:640px; height:360px'; root.append(c);"
        " const g = c.getContext('2d'); g.fillStyle = '#c33'; g.fillRect(0, 0, 640, 360);")


class CanvasBildfuellend(unittest.TestCase):
    """Befund 1: ein als canvas-inhalt markierter Canvas bleibt Inhalt, auch wenn er das ganze Bild füllt; macht nur er
    das Bild nicht leer, meldet die Prüfung nur_canvas (Review 07: sonst würde ein ungezeichneter Canvas still grün)."""

    def test_markierter_bildfuellender_canvas_ist_inhalt_mit_warnung(self):
        # kein Leerfehler, aber die Warnung nur_canvas: ob der Canvas etwas zeigt, prüft niemand
        js = szene(VOLL.format(mark="c.dataset.pruefung = 'canvas-inhalt';"))
        rc, rep, aus = pruefen(klein("canvas bildfuellend markiert", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "leer_erstes_bild") + meldungen(rep, "leer"), [], aus)
        ms = meldungen(rep, "nur_canvas", "warnung")
        self.assertEqual([(m["element"], m["wert"]) for m in ms], [("0 bis 2 s", "60 Bilder nur markierter Canvas")], aus)
        self.assertIn("prüft niemand", aus)
        self.assertEqual(rc, 0, aus)

    def test_canvas_mit_weiterem_inhalt_ohne_warnung(self):
        js = szene(VOLL.format(mark="c.dataset.pruefung = 'canvas-inhalt';") +
                   " const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);")
        rc, rep, aus = pruefen(klein("canvas bildfuellend mit text", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "nur_canvas", "warnung") + meldungen(rep, "leer"), [], aus)
        self.assertEqual(rc, 0, aus)

    def test_bildfuellendes_div_ist_hintergrund(self):
        # Gegenprobe zur Vollflächenbedingung selbst: ein deckendes, bildfüllendes div allein ist kein Inhalt
        js = szene("const f = api.el('div'); f.style.cssText = 'position:absolute; left:0; top:0; width:640px; height:360px; background:#c33'; root.append(f);")
        rc, rep, aus = pruefen(klein("div bildfuellend", js), "--nur-seite")
        self.assertTrue(meldungen(rep, "leer_erstes_bild"), aus)
        self.assertTrue(meldungen(rep, "leer"), aus)
        self.assertEqual(rc, 1, aus)

    def test_unmarkierter_bildfuellender_canvas_bleibt_leer(self):
        # Gegenprobe: ein Canvas als Hintergrund (Körnung, Verlauf) macht ohne Markierung kein Bild voll
        rc, rep, aus = pruefen(klein("canvas bildfuellend unmarkiert", szene(VOLL.format(mark=""))), "--nur-seite")
        self.assertTrue(meldungen(rep, "leer_erstes_bild"), aus)
        self.assertTrue(meldungen(rep, "leer"), aus)
        self.assertEqual(rc, 1, aus)


TEXT_AB_BILD_1 = ("const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial';"
                  " root.append(e); api.jeBild(t => { const n = Math.round(t * 30); e.style.opacity = n < {ab} ? '0' : '1'; return n; });")
UEBER = ("const c = api.el({tag}); {inhalt} c.style.cssText = 'position:absolute; left:{x}px; top:{x}px; width:{b}px; height:{h}px; font:20px Arial';"
         " api.ueberlagerung.append(c); api.bewege(c, {{ deckkraft: [[0, 1], [2, 1]] }});")


class ErstesBildUndFilmende(unittest.TestCase):
    """Review 09: Bild 0 sieht dieselben Wurzeln wie die Szenenprüfung (entflohene Elemente) und wertet 'canvas' aus;
    Bildzahlen sind an der Ausgabebildzahl gekappt, wenn die Filmlänge kein Vielfaches eines Bilds ist."""

    def test_canvas_auf_filmebene_in_bild_0_warnt(self):
        js = (szene(TEXT_AB_BILD_1.replace("{ab}", "1")) +
              "Motor.ebene('unter', (root, api) => { const c = document.createElement('canvas'); c.width = 640; c.height = 360;"
              " c.dataset.pruefung = 'canvas-inhalt'; c.style.cssText = 'position:absolute; left:0; top:0; width:640px; height:360px'; root.append(c); });\n")
        rc, rep, aus = pruefen(klein("canvas filmebene bild 0", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "leer_erstes_bild"), [], aus)
        ms = meldungen(rep, "nur_canvas", "warnung")
        self.assertEqual([(m["element"], m["wert"]) for m in ms], [("0 bis 0.03 s", "1 Bilder nur markierter Canvas")], aus)

    def test_canvas_in_ueberlagerung_einmal_gezaehlt(self):
        js = szene(UEBER.format(tag="'canvas'", inhalt="c.width = 640; c.height = 360; c.dataset.pruefung = 'canvas-inhalt';", x=0, b=640, h=360))
        rc, rep, aus = pruefen(klein("canvas ueberlagerung bild 0", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "leer_erstes_bild") + meldungen(rep, "leer"), [], aus)
        ms = meldungen(rep, "nur_canvas", "warnung")
        self.assertEqual([(m["element"], m["wert"]) for m in ms], [("0 bis 2 s", "60 Bilder nur markierter Canvas")], aus)

    def test_text_in_ueberlagerung_ist_inhalt_in_bild_0(self):
        js = szene(UEBER.format(tag="'div', 'test', 'Titel'", inhalt="", x=100, b=200, h=40))
        rc, rep, aus = pruefen(klein("text ueberlagerung bild 0", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "leer_erstes_bild") + meldungen(rep, "nur_canvas", "warnung"), [], aus)
        self.assertEqual(rc, 0, aus)

    def test_filmende_ohne_bildgrenze_nur_canvas(self):
        # 2,01 s bei 30 fps: 60 Ausgabebilder, nicht 61
        js = szene(VOLL.format(mark="c.dataset.pruefung = 'canvas-inhalt';"))
        seg = [{"id": "a", "text": "", "dauer": 2.01, "szene": {"art": "a"}}]
        rc, rep, aus = pruefen(klein("canvas 2,01 s", js, seg), "--nur-seite")
        self.assertEqual([m["wert"] for m in meldungen(rep, "nur_canvas", "warnung")], ["60 Bilder nur markierter Canvas"], aus)

    def test_filmende_ohne_bildgrenze_leer(self):
        # Text in Bild 0 bis 14, danach leer bis zum letzten Ausgabebild 59: 45 leere Bilder, also kein Fehler
        js = szene(TEXT_AB_BILD_1.replace("n < {ab} ? '0' : '1'", "n < 15 ? '1' : '0'"))
        seg = [{"id": "a", "text": "", "dauer": 2.01, "szene": {"art": "a"}}]
        rc, rep, aus = pruefen(klein("leer 2,01 s", js, seg), "--nur-seite")
        # erst belegen, dass die Prüfung lief (rc taugt nicht: die kurze Titeleinblendung löst lesezeit aus)
        self.assertIsNotNone(rep, aus)
        self.assertEqual((rep["proben"], rep["jedes_bild"]), (60, True), aus)
        self.assertEqual(meldungen(rep, "leer"), [], aus)


class OhneGpu(unittest.TestCase):
    """Befund 2: render.mjs startet Chromium mit --disable-gpu. Mit GPU hing das Pixelbild skalierter Canvas mit
    Verläufen davon ab, was die Seite vorher gerendert hatte (Film erklaerfilm-skill: 13 von 16 Determinismusbildern,
    bis 82 Stufen). Auf diesem Rechner tritt das nur gelegentlich auf (Probe mit 12 Canvas unter Kamerafahrt, 1080p:
    ohne den Schalter 4 von 12 Läufen rot, mit ihm 0 von 5), also in keiner kleinen Szene zuverlässig. Schwächerer Beleg:
    Der Test liest die tatsächliche Startzeile von Chromium aus dem Playwright-Protokoll (DEBUG=pw:browser) und schützt
    nur gegen das Entfernen des Schalters; dass er die Abweichung behebt, zeigt er nicht."""

    def test_chromium_startet_ohne_gpu(self):
        p = klein("ohne gpu", szene(""))
        (p / "seite.html").write_text("<!DOCTYPE html><p>x</p>", encoding="utf-8")
        env = dict(os.environ, DEBUG="pw:browser")
        r = subprocess.run(["node", str(BASIS / "werkzeug" / "render" / "render.mjs"), "-", "-", "shot", str(p / "seite.html"),
                            str(p / "out" / "seite.png"), "64", "64"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=300, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        start = [z for z in (r.stdout + r.stderr).splitlines() if "<launching>" in z]
        self.assertEqual(len(start), 1, r.stderr)
        self.assertIn("--disable-gpu", start[0].split())


if __name__ == "__main__":
    unittest.main()
