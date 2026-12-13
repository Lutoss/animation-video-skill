"""Jede Prüfung wird rot an einem dafür eingebauten Schaden (die grüne Gegenprobe an der Vorlage steht in test_bild_vorlage.py).

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import json
import unittest

from test_bild_hilfe import meldungen, pruefen, variante, zur_seite

NICHTS = "Motor.art('nichts', () => {});   // Schaden: Szene ohne Inhalt"


class Schaeden(unittest.TestCase):
    def rot(self, name, pruefung, **schaden):
        rc, rep, aus = pruefen(variante(name, **schaden), "--nur-seite")
        self.assertIsNotNone(rep, aus)
        ms = meldungen(rep, pruefung)
        self.assertTrue(ms, f"{pruefung} blieb grün:\n{aus}")
        self.assertEqual(rc, 1, aus)
        m = ms[0]
        for k in ("t", "szene", "element", "wert", "schwelle"):
            self.assertIn(k, m)                    # jede Meldung nennt Zeit, Element und verletzte Schwelle
        return m, rep

    def test_text_aus_dem_bild(self):
        m, _ = self.rot("rand", "rand", ersetze={"szenen.js": [("titel.style.cssText = `left:${0.083 * W}px;", "titel.style.cssText = `left:${-0.1 * W}px;")]})
        self.assertEqual(m["szene"], "auftakt")
        self.assertIn("Bewegung", m["element"])

    def test_ueberlappung(self):
        m, _ = self.rot("ueberlappung", "ueberlappung", ersetze={"szenen.js": [
            ("satz.style.cssText = `left:${0.083 * W}px; top:${0.80 * H}px;", "satz.style.cssText = `left:${0.083 * W}px; top:${0.17 * H + 0.13 * K}px;")]})
        self.assertEqual(m["szene"], "linie")
        self.assertIn("Bilder pro Sekunde", m["element"])

    def test_zu_kleine_schrift(self):
        m, rep = self.rot("schrift", "schrift", ersetze={"stil.css": [("--gr-klein: calc(var(--kurz) * 0.042);", "--gr-klein: calc(var(--kurz) * 0.015);")]})
        self.assertEqual(m["wert"], "16.2 px")
        self.assertEqual(rep["schwellen"]["min_schrift_px"], 28.08)

    def test_fehlende_schrift(self):
        m, _ = self.rot("schrift fehlt", "ersatzschrift", ersetze={"stil.css": [('--schrift: "Instrument Sans";', '--schrift: "Gibt Es Nicht Sans", Arial;')]})
        self.assertIn("Gibt Es Nicht Sans", m["wert"])

    def test_einzelnes_zeichen_fehlt(self):
        def dreh(d):
            d["segmente"][1]["szene"]["inhalt"]["namen"][2] = "Linie 漢"
        m, _ = self.rot("zeichen fehlt", "ersatzschrift", drehbuch=dreh)
        self.assertIn("U+6F22", m["wert"])
        self.assertIn("Linie 漢", m["element"])

    def test_schriftdatei_fehlt(self):
        css = '@font-face { font-family: "Datei Fehlt"; src: url("assets/fonts/gibt-es-nicht.woff2") format("woff2"); }\n.held { font-family: "Datei Fehlt"; }'
        self.rot("schriftdatei", "schriftdatei", anhang={"stil.css": css})

    def test_leerlauf_in_szene(self):
        def dreh(d):
            d["segmente"].insert(2, {"id": "luecke", "text": "", "dauer": 2.5, "pause_davor": 2.3, "szene": {"art": "nichts", "uebergang": "blende"}})
        m, _ = self.rot("leer", "leer", drehbuch=dreh, anhang={"szenen.js": NICHTS})
        self.assertEqual(m["szene"], "luecke")

    def test_leerlauf_begruendet_erlaubt(self):
        def dreh(d):
            d["segmente"].insert(2, {"id": "luecke", "text": "", "dauer": 2.5, "pause_davor": 2.3, "leer_erlaubt": True, "szene": {"art": "nichts", "uebergang": "blende"}})
        rc, rep, aus = pruefen(variante("leer erlaubt", drehbuch=dreh, anhang={"szenen.js": NICHTS}), "--nur-seite")
        self.assertEqual(meldungen(rep, "leer"), [], aus)
        self.assertEqual(rc, 0, aus)

    def test_erstes_bild_leer(self):
        def dreh(d):
            d["segmente"].insert(0, {"id": "vorspann", "text": "", "dauer": 0.8, "szene": {"art": "nichts"}})
            d["segmente"][1]["szene"]["uebergang"] = "blende"
        m, _ = self.rot("erstes bild", "leer_erstes_bild", drehbuch=dreh, anhang={"szenen.js": NICHTS},
                        ersetze={"szenen.js": [("api.fortschritt(-0.25,", "api.fortschritt(0.6,")]})
        self.assertEqual(m["t"], 0)

    def test_stillstand_ist_warnung(self):
        def dreh(d):
            d["nachlauf"] = 6.0                   # Text bestimmt die Länge; dauer wirkt nur bei text ""
        # ohne das Atmen des Leitmotivs am Ende steht das Bild nach dem Schlusssatz still
        rc, rep, aus = pruefen(variante("stand", drehbuch=dreh, ersetze={"szenen.js": [("1 + 0.1 * Math.sin", "1 + 0 * Math.sin")]}), "--nur-seite")
        ms = meldungen(rep, "stand", "warnung")
        self.assertTrue(ms, aus)
        self.assertGreater(float(ms[0]["wert"].split()[0]), 3.0)
        self.assertEqual(rc, 0, aus)              # Warnungen brechen nicht ab

    def test_zu_kurze_lesezeit(self):
        m, _ = self.rot("lesezeit", "lesezeit", ersetze={"szenen.js": [(
            "for (const e of [kicker, titel, unter]) ",
            "api.aus(unter, 'sichtbar+1.3', 'blende', { dauer: 0.35 });\n  for (const e of [kicker, titel]) ")]})
        self.assertIn("Ankommen", m["element"])
        self.assertIn("1.4 s", m["schwelle"])

    def test_zu_viele_woerter_ist_warnung(self):
        viel = ("api.ein(satz, 'satz', 'zeilen', { art: 'maske' });\n  const viel = api.el('div', 'klein', '" + " ".join(["Wort"] * 30) + "');"
                " viel.dataset.pruefung = 'frei'; viel.style.cssText = `left:${0.5 * W}px; top:${0.3 * H}px; width:${0.4 * W}px;`;"
                " root.appendChild(viel);")
        rc, rep, aus = pruefen(variante("woerter", ersetze={"szenen.js": [("api.ein(satz, 'satz', 'zeilen', { art: 'maske' });", viel)]}), "--nur-seite")
        ms = meldungen(rep, "woerter", "warnung")
        self.assertTrue(ms, aus)
        self.assertIn("linie", [m["szene"] for m in ms], aus)   # im Übergang davor zählt die Probe noch zur alten Szene
        self.assertEqual(rc, 0, aus)              # Warnung bricht nicht ab

    def test_rest_der_alten_szene(self):
        rest = ("const rest = api.el('div', 'text', 'Vergessen'); rest.style.cssText = `left:${0.6 * W}px; top:${0.3 * H}px;`;\n"
                "  api.ueberlagerung.appendChild(rest); api.ein(rest, 'sichtbar+0.2');\n  // Kamera kommt an und steht")
        m, _ = self.rot("rest", "rest", ersetze={"szenen.js": [("  // Kamera kommt an und steht", rest)]})
        self.assertEqual(m["szene"], "formen")
        self.assertIn("Vergessen", m["element"])

    def test_determinismus(self):
        zufall = "api.ein(satz, 'satz', 'zeilen', { art: 'maske' });\n  api.jeBild(() => { zahl.style.letterSpacing = (Math.random() * 0.05).toFixed(3) + 'em'; });"
        v = variante("zufall", ersetze={"szenen.js": [("api.ein(satz, 'satz', 'zeilen', { art: 'maske' });", zufall)]})
        zur_seite(v / "out" / "_bau" / "determinismus.json")
        rc, rep, aus = pruefen(v)
        det = json.loads((v / "out" / "_bau" / "determinismus.json").read_text(encoding="utf-8"))
        self.assertFalse(det["gleich"], aus)
        self.assertEqual(rc, 1, aus)


if __name__ == "__main__":
    unittest.main()
