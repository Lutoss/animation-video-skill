"""Korrekturrunde 1 (06.12.2026): je behobenem Befund der Gegenprüfung und des Praxistests ein Test, der ohne die
Korrektur rot ist. Kleine Projekte (640×360) unter dem Testordner, keine bezahlten Dienste.

  python -X utf8 -m unittest discover -s kit\\tests -p "test_bild_*.py" -v
"""
import json
import os
import shutil
import subprocess
import unittest

from test_bild_hilfe import BASIS, FILM, KIT, TESTORDNER, basis, klein, meldungen, pruefen, py, szene, zur_seite

RENDER = BASIS / "werkzeug" / "render" / "render.mjs"
TON = BASIS / "werkzeug" / "ton" / "ton.py"
TEXT = "const text = api.el('div', 'test', 'Lesetext'); text.style.cssText = 'position:absolute; top:80px; left:100px'; root.append(text);"


def node(*args):
    return subprocess.run(["node", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def lies(p, f):
    return json.loads((p / f).read_text(encoding="utf-8"))


def grau_max(png):
    """hellster Grauwert eines PNG (über ffmpeg, ohne weitere Python-Pakete)"""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True)
    return max(r.stdout)


class Abtastung(unittest.TestCase):
    """Punkt 6: jedes Bild in bild/pruefen; Übergangsausnahme nur für die beiden beteiligten Szenen."""

    def test_text_ein_einziges_bild_ausserhalb(self):
        js = szene(TEXT + "api.jeBild(t => { text.style.left = (Math.round(t * 30) === 1 ? -150 : 100) + 'px'; return text.style.left; });")
        rc, rep, aus = pruefen(klein("ausflug", js), "--nur-seite")
        ms = meldungen(rep, "rand")
        self.assertTrue(ms, aus)
        self.assertAlmostEqual(ms[0]["t"], 1 / 30, places=2)
        self.assertEqual(rc, 1, aus)

    def test_filmebene_springt_waehrend_blende_hinaus(self):
        js = szene("const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);") + \
            ("Motor.ebene('ueber', (root, api) => { const e = api.el('div', 'test', 'Logo'); e.style.cssText = 'position:absolute; left:200px; top:160px';"
             " root.append(e); api.jeBild(t => { e.style.left = t > 1.8 && t < 2.2 ? '-100px' : '200px'; return e.style.left; }); });")
        seg = [{"id": "s0", "text": "", "dauer": 2, "szene": {"art": "a"}},
               {"id": "s1", "text": "", "dauer": 2, "szene": {"art": "a", "uebergang": {"art": "blende", "dauer": 0.8}}}]
        rc, rep, aus = pruefen(klein("ausflug uebergang", js, seg), "--nur-seite")
        self.assertTrue(any("Logo" in m["element"] for m in meldungen(rep, "rand")), aus)
        self.assertEqual(rc, 1, aus)


class Canvas(unittest.TestCase):
    """Punkt 7: ein Canvas zählt nur markiert als Inhalt und wird als ungeprüft genannt."""

    def test_leerer_canvas_ist_kein_inhalt(self):
        rc, rep, aus = pruefen(klein("canvas leer", szene("root.append(document.createElement('canvas'));")), "--nur-seite")
        self.assertTrue(meldungen(rep, "leer_erstes_bild") or meldungen(rep, "leer"), aus)
        self.assertEqual(rep["canvas"], ["a"])
        self.assertEqual(rc, 1, aus)

    def test_markierter_canvas_zaehlt_und_wird_genannt(self):
        js = szene("const c = document.createElement('canvas'); c.width = 300; c.height = 150; c.dataset.pruefung = 'canvas-inhalt';"
                   " c.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(c);"
                   " const g = c.getContext('2d'); g.fillStyle = '#c33'; g.fillRect(0, 0, 300, 150);")
        rc, rep, aus = pruefen(klein("canvas markiert", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "leer_erstes_bild") + meldungen(rep, "leer"), [], aus)
        self.assertEqual(rep["canvas"], ["a"])
        self.assertIn("Canvas", aus)
        self.assertEqual(rc, 0, aus)


class Text(unittest.TestCase):
    """Punkt 8, 23, 24: wirksame Skalierung, Masken, Textwechsel, Einstieg maske, Wortzahl im Bild."""

    def test_gedrehter_kleiner_text(self):
        js = szene(TEXT + "text.textContent = 'Kleingedrucktes Dokument'; text.style.cssText += ';font-size:5px; width:max-content; transform:rotate(45deg)';")
        rc, rep, aus = pruefen(klein("gedreht", js), "--nur-seite")
        ms = meldungen(rep, "schrift")
        self.assertTrue(ms, aus)
        self.assertEqual(ms[0]["wert"], "5 px")

    def test_weggeschnittener_text_ist_nicht_da(self):
        rc, rep, aus = pruefen(klein("unsichtbar", szene(TEXT + "text.style.clipPath = 'inset(100%)';")), "--nur-seite")
        self.assertTrue(meldungen(rep, "leer_erstes_bild") or meldungen(rep, "leer"), aus)
        self.assertEqual(rc, 1, aus)

    def test_textwechsel_beginnt_neue_lesezeit(self):
        js = szene(TEXT + "api.jeBild(t => { text.textContent = t < 1.94 ? 'Ein Begriff' : 'Ein anderer Begriff'; return text.textContent; });")
        rc, rep, aus = pruefen(klein("wechseltext", js), "--nur-seite")
        self.assertTrue(any("anderer" in m["element"] for m in meldungen(rep, "lesezeit")), aus)
        self.assertEqual(rc, 1, aus)

    def test_zaehler_braucht_nur_den_endwert(self):
        js = szene(TEXT + "const z = api.el('div', 'test', '0'); z.style.cssText = 'position:absolute; top:160px; left:100px'; root.append(z);"
                   " api.zaehler(z, { von: 0, bis: 500, bei: 0.1, dauer: 1.0 });")
        rc, rep, aus = pruefen(klein("zaehler", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "lesezeit"), [], aus)
        self.assertEqual(rc, 0, aus)

    def test_wisch_zaehlt_erst_am_ende_als_lesbar(self):
        # 4 Wörter brauchen 1,7 s. Ganz zu sehen ist der Text erst nach dem Wisch (1,0 s) bis 2,4 s: 1,4 s, zu kurz.
        js = szene(TEXT + "text.textContent = 'Ein kurzer Satz hier'; api.ein(text, 0, 'wisch', { dauer: 1.0 });")
        seg = [{"id": "a", "text": "", "dauer": 2.4, "szene": {"art": "a"}}]
        rc, rep, aus = pruefen(klein("wisch", js, seg), "--nur-seite")
        ms = meldungen(rep, "lesezeit")
        self.assertTrue(ms, aus)
        self.assertLess(float(ms[0]["wert"].split()[0]), 1.7, ms[0])          # ohne Maskenwertung: über 2 s

    def test_maske_ist_kein_rand_oder_ueberlappungsfehler(self):
        js = szene("const a = api.el('div', 'test', 'Oben aus der Maske'); a.style.cssText = 'position:absolute; left:100px; top:100px';"
                   " const b = api.el('div', 'test', 'Untere Zeile steht'); b.style.cssText = 'position:absolute; left:100px; top:128px';"
                   " const c = api.el('div', 'test', 'Wort für Wort'); c.style.cssText = 'position:absolute; left:100px; top:300px';"
                   " root.append(a, b, c); api.ein(a, 0.3, 'maske', { dauer: 0.6 }); api.ein(c, 0.2, 'woerter', { art: 'maske' });"
                   " api.aus(a, 3.2, 'maske', { dauer: 0.5 });")
        seg = [{"id": "a", "text": "", "dauer": 4, "szene": {"art": "a"}}]
        rc, rep, aus = pruefen(klein("maske", js, seg), "--nur-seite")
        self.assertIsNotNone(rep, aus)
        self.assertEqual(meldungen(rep, "rand") + meldungen(rep, "ueberlappung") + meldungen(rep, "lesezeit"), [], aus)
        self.assertEqual(rc, 0, aus)

    def test_wortzahl_nur_im_bild(self):
        viel = " ".join(["Wort"] * 30)
        js = szene(TEXT + f"const v = api.el('div', 'test', '{viel}'); v.dataset.pruefung = 'frei';"
                   " v.style.cssText = 'position:absolute; left:900px; top:80px; width:400px'; root.append(v);")
        rc, rep, aus = pruefen(klein("woerter", js), "--nur-seite")
        self.assertEqual(meldungen(rep, "woerter", "warnung"), [], aus)


class Determinismus(unittest.TestCase):
    """Punkt 9, 19, 20: Sperre für Pseudo-Elemente, Proben über die ganze Laufzeit, Kamera über SVG-Text, Differenzbilder."""

    def test_animation_auf_pseudo_element_ist_gesperrt(self):
        css = ".test::after { content: ' '; display: block; width: 40px; height: 40px; background: red; animation: drift .2s linear infinite alternate; }" \
              " @keyframes drift { to { transform: translateX(100px); } }"
        p = klein("pseudo", szene(TEXT), css=css)
        rc, rep, aus = pruefen(p, "--nur-seite")
        aus_h = p / "out" / "_bau" / "hash_pseudo.json"
        r = node(RENDER, p / "out" / "_bau" / "daten.js", p, "hash", aus_h, "0,0.5,1.0,1.5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(lies(p, "out/_bau/hash_pseudo.json")["abweichend"], [])

    def test_zufall_in_spaeter_szene_mit_differenzbild(self):
        js = szene("const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);"
                   " api.jeBild(t => { e.style.left = (api.id === 's19' ? 50 + Math.random() * 200 : 100) + 'px'; return e.style.left; });")
        seg = [{"id": f"s{i}", "text": "", "dauer": 2, "szene": {"art": "a", "uebergang": "schnitt"}} for i in range(20)]
        p = klein("spaetszene", js, seg)
        zur_seite(p / "out" / "_bau" / "determinismus.json")
        rc, rep, aus = pruefen(p)
        det = lies(p, "out/_bau/determinismus.json")
        self.assertFalse(det["gleich"], aus)
        self.assertTrue(all(t >= 38 for t in det["abweichend"]), det["abweichend"])
        self.assertEqual(rc, 1, aus)
        # Punkt 20: Differenzbild und Bereich liegen in out\pruefung, der Bericht nennt Zeit und Bereich
        x = det["details"][0]
        self.assertTrue((p / "out" / "pruefung" / x["diff"]).exists(), x)
        self.assertTrue((p / "out" / "pruefung" / x["bereich_bild"]).exists(), x)
        self.assertIn(f"{x['t']} s:", (p / "out" / "pruefung" / "bericht.md").read_text(encoding="utf-8"))

    def test_kamera_ueber_svg_text(self):
        # Nachbau des Praxistests: großes gedrehtes SVG mit 40 Feldbeschriftungen, die gestaffelt einblenden, darüber die
        # CSS-Kamera (leichte Drift, dann Sturz auf 2,5). SVG-Text bekommt seine Schrift beim Layout, die Kamera allein löst
        # keins aus: ohne Korrektur hängt ein Bild davon ab, welches davor gerendert wurde (bis 77 Stufen, 2786 Pixel).
        js = szene("const s = api.svg('svg', { width: 2400, height: 1000, class: 'voll' });"
                   " const g = api.svg('g', { transform: 'rotate(-8 320 180) translate(-600 -200)' }); s.appendChild(g);"
                   " for (let i = 0; i < 40; i++) { const tx = api.svg('text', { x: 80 + (i % 8) * 260, y: 120 + Math.floor(i / 8) * 160, 'font-size': 22, fill: '#222' });"
                   " tx.textContent = 'Feld ' + i + ' 0,25 s'; g.appendChild(tx); }"
                   " root.appendChild(s);"
                   " api.staffel([...g.querySelectorAll('text')], 0.3, 'blende', { abstand: 0.03, dauer: 0.3 });"
                   " api.kamera({ zoom: [[0, 1], [1.0, 1.035], [2.0, 1.035], [3, 2.5, 'abgang']] });")
        seg = [{"id": "a", "text": "", "dauer": 3.2, "szene": {"art": "a"}}]
        p = klein("kamera svg", js, seg)
        rc, rep, aus = pruefen(p, "--nur-seite")
        r = node(RENDER, p / "out" / "_bau" / "daten.js", p, "hash", p / "out" / "_bau" / "hash_kamera.json", "0.5,1.0,1.5,2.2,2.5,2.8,3.0,3.1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(lies(p, "out/_bau/hash_kamera.json")["abweichend"], [])


class Uebergaenge(unittest.TestCase):
    """Punkt 22: Blende und Zoom auf deckendem hellem Grund; kein Pixel heller als in beiden Quellbildern."""

    def test_kein_pixel_heller_als_die_quellen(self):
        js = szene("const f = api.el('div'); f.style.cssText = `position:absolute; inset:-10%; background:${inh.farbe}`; root.append(f);"
                   " const e = api.el('div', 'test', api.id); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);")
        for art in ("blende", "zoom"):
            seg = [{"id": "hell", "text": "", "dauer": 1.5, "szene": {"art": "a", "inhalt": {"farbe": "rgb(200,200,200)"}}},
                   {"id": "dunkel", "text": "", "dauer": 1.5, "szene": {"art": "a", "uebergang": {"art": art, "dauer": 0.8}, "inhalt": {"farbe": "rgb(120,120,120)"}}}]
            p = klein(f"uebergang {art}", js, seg)
            rc, rep, aus = pruefen(p, "--nur-seite")
            ue = rep["info"]["szenen"][1]["ein"]
            nn = range(int(ue["von"] * 30) - 1, int(ue["bis"] * 30) + 2)
            spec = {"bilder": [{"t": n / 30, "datei": str(p / "out" / "_bau" / f"ue_{n:03d}.png")} for n in nn]}
            (p / "out" / "_bau" / "ue.json").write_text(json.dumps(spec), encoding="utf-8")
            r = node(RENDER, p / "out" / "_bau" / "daten.js", p, "bilder", p / "out" / "_bau" / "ue.json")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            hellste = {b["t"]: grau_max(b["datei"]) for b in spec["bilder"]}
            self.assertLessEqual(max(hellste.values()), 202, (art, hellste))


class Laufzeit(unittest.TestCase):
    """Punkt 10, 15, 16, 17, 21: Eingaben und Fehlerwege."""

    def test_raster_null_und_negativ_brechen_vor_dem_browser_ab(self):
        for wert in (0, -0.1):
            p = klein(f"raster {wert}", szene(TEXT), kopf={"pruefung": {"raster": wert}})
            r = py(FILM, "--projekt", p, "vorschau", timeout=60)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("raster", r.stdout + r.stderr)
            self.assertNotIn("Seitenprüfung", r.stdout)

    def test_bildrate_nur_ganzzahlig(self):
        p = klein("fps", szene(TEXT), kopf={"fps": 29.97})
        r = py(FILM, "--projekt", p, "vorschau", timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("29.97", r.stdout + r.stderr)
        self.assertIn("ganze Zahl", r.stdout + r.stderr)

    def test_jebild_ohne_rueckgabe_stillstand_nicht_pruefbar(self):
        js = szene(TEXT + "api.jeBild(t => { text.style.color = '#111111'; });")
        seg = [{"id": "a", "text": "", "dauer": 5, "szene": {"art": "a"}}]
        rc, rep, aus = pruefen(klein("ohne signatur", js, seg), "--nur-seite")
        self.assertEqual(rep["stand_nicht_pruefbar"], ["a"], aus)
        self.assertIn("Stillstand nicht prüfbar", aus)

    def test_fehler_in_szenen_js_mit_datei_und_zeile(self):
        # wie im Praxistest: der Fehler fällt erst beim Rendern eines Bilds (in jeBild), nicht beim Aufbau
        p = klein("referenzfehler", "// Zeile 1\nMotor.art('a', (root, inh, api) => {\n  api.jeBild(t => { if (t > 0.5) gibtsNicht(); return ''; });\n"
                  "  const e = api.el('div', 'test', 'Titel'); e.style.cssText = 'position:absolute; left:100px; top:80px'; root.append(e);\n});\n")
        r = py(FILM, "--projekt", p, "pruefen", "--nur-seite")
        aus = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, aus)
        self.assertIn("gibtsNicht", aus)
        self.assertIn("szenen.js:3", aus)
        self.assertIn("FEHLER in der Seite", aus)          # nicht mehr als Node-Absturz "Exit 1 (unbekannt, siehe oben)"
        self.assertNotIn("unbekannt", aus)

    def test_chromium_fehlt_nennt_den_befehl(self):
        leer = TESTORDNER / "leerer browser-cache"
        leer.mkdir(parents=True, exist_ok=True)
        p = klein("ohne chromium", szene(TEXT))
        r = py(FILM, "--projekt", p, "pruefen", "--nur-seite", env={**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(leer)})
        aus = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, aus)
        self.assertIn("npx playwright install chromium", aus)


class Projekt(unittest.TestCase):
    """Punkt 5, 14, 25, 26: neu ohne Datenverlust, Bögen mit Bild 0, letztem Bild und je Marke, Handstreifen bleiben."""

    def test_neu_ueberschreibt_nichts_ohne_erlaubnis(self):
        basis()
        p = TESTORDNER / "neu kollision"
        p.mkdir(parents=True, exist_ok=True)
        (p / "szenen.js").write_text("// meine vorhandene Szene", encoding="utf-8")
        zur_seite(p / "drehbuch.json")
        r = py(KIT / "film.py", "neu", p, "--ohne-npm")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual((p / "szenen.js").read_text(encoding="utf-8"), "// meine vorhandene Szene")
        self.assertFalse((p / "drehbuch.json").exists())

    def test_boegen_bild_0_letztes_bild_und_marken(self):
        js = szene("const z = ['Erstens kommt das', 'Zweitens kommt das', 'Drittens kommt das'].map((s, i) => {"
                   " const e = api.el('div', 'test', s); e.style.cssText = `position:absolute; left:100px; top:${80 + 50 * i}px`; root.append(e);"
                   " api.ein(e, 'p' + (i + 1)); return e; });"
                   " const k = api.el('div', 'test', 'Kopf'); k.style.cssText = 'position:absolute; left:100px; top:30px'; root.append(k);")
        text = ("Am Anfang steht nur der Kopf, und der Sprecher erzählt eine Weile, worum es geht und warum. {p1}Erstens kommt das, "
                "und dazu gibt es einiges zu sagen, das dauert. {p2}Zweitens kommt das, und auch dazu gibt es mehr zu sagen. "
                "{p3}Drittens kommt das, dann ist die Liste vollständig und bleibt stehen.")
        seg = [{"id": "a", "text": text, "szene": {"art": "a"}}]
        p = klein("boegen", js, seg)
        hand = p / "out" / "pruefung" / "streifen_t001.00_0.20s.png"
        zur_seite(hand)
        self.assertEqual(py(FILM, "--projekt", p, "streifen", "1.0", "0.2").returncode, 0)
        self.assertTrue(hand.exists())
        r = py(FILM, "--projekt", p, "vorschau")
        self.assertIn("Bögen", r.stdout, r.stdout + r.stderr)
        spec = lies(p, "out/_bau/boegen.json")["boegen"]
        kacheln = [k for b in spec if os.path.basename(b["datei"]).startswith("bogen_") for k in b["kacheln"]]
        tl = lies(p, "out/_bau/timeline_vorschau.json")
        N = round(tl["total"] * 30)
        zeiten = [round(k["t"] * 30) for k in kacheln]
        self.assertIn(0, zeiten)
        self.assertIn(N - 1, zeiten)
        for m in ("p1", "p2", "p3"):
            nach = [k for k in kacheln if f"nach {{{m}}}" in k["label"]]
            self.assertEqual(len(nach), 1, [k["label"] for k in kacheln])
            self.assertGreater(nach[0]["t"], tl["marken"][m])
        self.assertTrue(hand.exists())                     # von Hand erzeugt: bleibt liegen
        self.assertFalse((p / "out" / "pruefung" / "_alt" / hand.name).exists())


class Endpruefung(unittest.TestCase):
    """Punkt 2, 3, 4: veraltete Zeitleiste, fehlender Ton, pruefen ohne bau.json, bild --trotzdem."""

    @classmethod
    def setUpClass(cls):
        cls.p = klein("mp4", szene(TEXT + "api.ein(text, -0.2, 'hub');"))
        zur_seite(cls.p / "out" / "film.mp4")
        cls.bild = py(FILM, "--projekt", cls.p, "bild", "--teile", "1")

    def test_pruefen_ohne_baujson_misst_das_mp4(self):
        self.assertEqual(self.bild.returncode, 0, self.bild.stdout + self.bild.stderr)
        v = TESTORDNER / "klein ohne baunachweis"
        (v / "out" / "_bau").mkdir(parents=True, exist_ok=True)
        for f in ("drehbuch.json", "stil.css", "szenen.js"):
            shutil.copy2(self.p / f, v / f)
        zur_seite(v / "out" / "bau.json")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(self.p / "out" / "film.mp4"), "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(v / "out" / "film.mp4")], check=True)
        zur_seite(v / "out" / "_bau" / "endpruefung.json")
        r = py(FILM, "--projekt", v, "pruefen")
        e = lies(v, "out/_bau/endpruefung.json")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue(any("dauert" in f for f in e["fehler"]), e["fehler"])
        self.assertIn("Nähte nicht geprüft", r.stdout)

    def test_bild_trotzdem_endet_mit_exit_1(self):
        p = klein("trotzdem", szene(TEXT + "text.style.left = '0px';"))
        zur_seite(p / "out" / "film.mp4")
        r = py(FILM, "--projekt", p, "bild", "--trotzdem", "--teile", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertTrue((p / "out" / "film.mp4").exists())

    def test_lesetext_ganzer_weg_und_veraltete_zeitleiste(self):
        """ohne_stimme mit Marken -> ton.py zusammenbau -> bild: stummes MP4, Exit 0, Bericht nennt lesetext.
        Danach pause_davor geändert -> bild bricht mit der veraltet-Zeile ab. Fehlt bei "stumm": false ton.wav -> Abbruch."""
        js = szene(TEXT + "const a = api.el('div', 'test', inh.zeile); a.style.cssText = 'position:absolute; left:100px; top:160px'; root.append(a);"
                   " api.ein(a, inh.marke, 'hub'); api.bewege(text, { x: [['start', 0], ['ende', 40]] });")
        seg = [{"id": "a", "text": "{m1}Erster Lesetext im Bild, ruhig zu lesen.", "szene": {"art": "a", "inhalt": {"zeile": "Erster Lesetext", "marke": "m1"}}},
               {"id": "b", "text": "Zweiter Lesetext. {m2}Mit Marke, danach noch ein paar Wörter, damit Zeit zum Lesen bleibt.", "pause_davor": 0.5,
                "szene": {"art": "a", "uebergang": "blende", "inhalt": {"zeile": "Zweiter Lesetext", "marke": "m2"}}}]
        p = klein("lesetext", js, seg, kopf={"ohne_stimme": True})
        zur_seite(p / "out" / "bau.json")
        r = py(TON, p, "zusammenbau")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        tl = lies(p, "timeline.json")
        self.assertEqual((tl["quelle"], tl["stumm"]), ("lesetext", True))
        r = py(FILM, "--projekt", p, "bild", "--teile", "1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        bau = lies(p, "out/bau.json")
        self.assertEqual(bau["zeitleiste"], "lesetext")
        self.assertFalse(bau["endpruefung"]["gemessen"]["ffprobe"]["ton"])
        self.assertIn("Zeitleiste lesetext", (p / "out" / "pruefung" / "bericht.md").read_text(encoding="utf-8"))
        # "stumm": false ohne ton.wav: Abbruch (Zeitleiste sonst aktuell)
        tl["stumm"] = False
        (p / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
        zur_seite(p / "out" / "_bau" / "ton.wav")
        r = py(FILM, "--projekt", p, "bild", "--teile", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("ton.wav fehlt", r.stdout + r.stderr)
        # Drehbuch nach dem Zusammenbau geändert: veraltet
        d = lies(p, "drehbuch.json")
        d["segmente"][1]["pause_davor"] = 1.5
        (p / "drehbuch.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        r = py(FILM, "--projekt", p, "bild", "--teile", "1")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("veraltet:", r.stdout + r.stderr)
        self.assertIn("zusammenbau", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
