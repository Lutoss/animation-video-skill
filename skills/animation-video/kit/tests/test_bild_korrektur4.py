"""Korrekturrunde 4 (07.12.2026): C1 bis C3, je Ursache ein Test, der ohne die Korrektur rot ist. Szenen aus
review-01\\repo\\proben4. Keine bezahlten Dienste.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import unittest

from test_bild_hilfe import KIT, TESTORDNER, basis, klein, meldungen, pruefen, py, szene, zur_seite

TITEL = "const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px; font:20px Arial'; root.append(e);"
INHALT = b'{"name": "lokale-werkzeuge", "version": "2.0.0", "lockfileVersion": 3}'


class Neu(unittest.TestCase):
    """C1: irgendeine Datei unter werkzeug\\ hält neu ohne --ueberschreiben an; sie bleibt bytegleich."""

    def test_jede_datei_unter_werkzeug_bricht_ab(self):
        basis()
        for name in ("package-lock.json", "npm-shrinkwrap.json", "meine-notiz.txt"):
            with self.subTest(name=name):
                p = TESTORDNER / f"neu werkzeugdatei {name}"
                (p / "werkzeug" / "render").mkdir(parents=True, exist_ok=True)
                for f in ("drehbuch.json", "szenen.js", "stil.css"):
                    zur_seite(p / f)
                datei = p / "werkzeug" / "render" / name
                datei.write_bytes(INHALT)
                r = py(KIT / "film.py", "neu", p, timeout=600)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(name, r.stderr)
                self.assertEqual(datei.read_bytes(), INHALT)
                self.assertFalse((p / "drehbuch.json").exists())


class Skalierung(unittest.TestCase):
    """C2: die CSS-Einzeleigenschaft scale zählt zur wirksamen Matrix (Schrifthöhe und Kreis-Clip)."""

    def test_einzelskala_staucht_schrift(self):
        js = szene(TITEL + "e.style.scale = '1 0.2'; e.style.transformOrigin = 'top left';")
        rc, rep, aus = pruefen(klein("schrift einzelskala", js), "--nur-seite")
        ms = meldungen(rep, "schrift")
        self.assertTrue(ms, aus)
        self.assertEqual(ms[0]["wert"], "4 px")
        self.assertEqual(rc, 1, aus)

    def test_einzelskala_mit_kreis_ist_nicht_messbar(self):
        clip = ";width:100px;height:40px;line-height:40px;transform-origin:top left;text-align:center;clip-path:circle(56% at 50px 20px)"
        for art, skala in (("einzel", ";scale:2"), ("transform", ";transform:scale(2)")):
            with self.subTest(art=art):
                rc, rep, aus = pruefen(klein(f"kreis {art}skala", szene(TITEL + f"e.style.cssText += '{clip}{skala}';")), "--nur-seite")
                self.assertEqual(meldungen(rep, "lesezeit"), [], aus)
                self.assertTrue(meldungen(rep, "messbar", "warnung"), aus)
                self.assertEqual(rc, 0, aus)

    def test_ohne_skalierung_wie_bisher(self):
        rc, rep, aus = pruefen(klein("kreis ohne skala", szene(TITEL + "e.style.clipPath = 'circle(100% at 50% 50%)';")), "--nur-seite")
        self.assertEqual(meldungen(rep, "lesezeit") + meldungen(rep, "messbar", "warnung") + meldungen(rep, "schrift"), [], aus)
        self.assertEqual(rc, 0, aus)


class Leer(unittest.TestCase):
    """C3: mehr als leer_max × fps leere Bilder sind ein Fehler, genau so viele nicht; jeder Rest wird gemeldet."""

    def _lauf(self, name, sichtbar_ab, dauer_eins, dauer_zwei):
        js = szene(TITEL + f"api.jeBild(t => {{ const n = Math.round(t * 30); e.style.opacity = n < 6 || n >= {sichtbar_ab} ? '1' : '0'; return n; }});")
        seg = [{"id": "eins", "text": "", "dauer": dauer_eins, "szene": {"art": "a"}},
               {"id": "zwei", "text": "", "dauer": dauer_zwei, "leer_erlaubt": True},
               {"id": "drei", "text": "", "dauer": 5}]
        return pruefen(klein(name, js, seg), "--nur-seite")

    def test_45_bilder_gruen_46_rot(self):
        rc, rep, aus = self._lauf("leer 45", 66, 0.5, 0.2)       # leer Bild 21 bis 65 nach dem erlaubten Fenster: 45 Bilder
        self.assertEqual(meldungen(rep, "leer"), [], aus)
        self.assertEqual(rc, 0, aus)
        rc, rep, aus = self._lauf("leer 46", 67, 0.5, 0.2)
        self.assertEqual(len(meldungen(rep, "leer")), 1, aus)
        self.assertEqual(rc, 1, aus)

    def test_zwei_reste_zwei_meldungen(self):
        rc, rep, aus = self._lauf("leer zwei reste", 190, 3, 1)  # leer 0,2 bis 3 s und 4 bis 6,33 s um das erlaubte Fenster
        self.assertEqual(len(meldungen(rep, "leer")), 2, aus)
        self.assertEqual(rc, 1, aus)


if __name__ == "__main__":
    unittest.main()
