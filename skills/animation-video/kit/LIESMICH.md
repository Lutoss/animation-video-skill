# Baukasten animation-video: Bild-Teil

Erklärfilme als Code: Jedes Bild ist eine reine Funktion der Zeit t, gerendert in Chromium (Playwright 1.61.0) und als PNG an ffmpeg (libx264) gereicht. Der Ton-Teil (`ton\`, eigener Abschnitt in `ton\LIESMICH-TON.md`) liefert Zeitleiste und Mischung; der Bild-Teil liest nur `timeline.json` bzw. `out\_bau\timeline_vorschau.json` und `out\_bau\ton.wav`.

Voraussetzungen: Python 3.12 oder 3.14 (nur Standardbibliothek), Node 22 mit npm, ffmpeg und ffprobe im PATH. Immer `python -X utf8`. Chromium für Playwright einmal je Rechner: `npx playwright install chromium` in `werkzeug\render` (fehlt er, bricht `film.py` mit genau diesem Befehl ab).

## Befehle

| Befehl | Kosten | macht |
|---|---|---|
| `python -X utf8 kit\film.py neu <zielordner> [--serie] [--ohne-npm] [--ueberschreiben]` | keine | legt das Projekt aus `vorlage\` an (mit `--serie` aus `vorlage\serie\`: Beispiel-Drehbuch mit den acht Serienarten, `stil.css`, kein `szenen.js`), kopiert `film.py`, `render\`, `ton\` nach `werkzeug\`, führt dort `npm install` aus. Vor dem ersten Schreiben prüft es das Ziel: Liegt dort eine der Projektdateien oder irgendeine Datei unter `werkzeug\`, kopiert es nichts und nennt die erste Fundstelle. Werkzeug in einem bestehenden Projekt aktualisieren: `--ueberschreiben` ersetzt die Dateien unter `werkzeug\` und legt fehlende Projektdateien an; vorhandene `drehbuch.json`, `szenen.js`, `stil.css` bleiben unangetastet |
| `python -X utf8 werkzeug\film.py vorschau` | keine | Drehbuch prüfen, geschätzte Zeitleiste (`ton.py vorschau`, bei jedem Lauf neu), Seitenprüfung im Raster, Bögen, `out\pruefung\bericht.md` |
| `… pruefen [--nur-seite]` | keine | wie vorschau, aber mit der besten Zeitleiste (fertige `timeline.json` vor Vorschau) und Seitenprüfung an jedem Bild; liegt ein `out\film.mp4`, wird es immer gemessen (ohne `out\bau.json` fehlen nur die Nähte: „Nähte nicht geprüft“); schreibt `out\_bau\endpruefung.json` |
| `… bild [--teile N] [--trotzdem]` | keine | Seitenprüfung an jedem Bild (rot = Abbruch; `--trotzdem` rendert zum Ansehen und endet trotzdem mit Exit 1), paralleles Rendern in N Abschnitten (Standard: bis 4), MP4 (+ `ton.wav`, wenn die Zeitleiste `"stumm": false` sagt), Web-Fassung, Poster, Determinismus, Endprüfung, `bau.json`, `out\_bau\endpruefung.json`, Bericht |
| `… ton` | **bezahlt** | `ton.py takes` (Budget aus `budget_usd`), dann `ton.py zusammenbau` |
| `… alles` | **bezahlt** | `ton`, dann `bild` |
| `… streifen <t> [dauer] [--kachel px]` | keine | jedes Bild um t (Standard 0,5 s) als Streifen: der Blick auf Bewegung und Übergänge. Viele Bilder: kürzere `dauer` oder kleinere `--kachel` (Standard 300 px Breite); Einzelheiten mit `ausschnitt` |
| `… ausschnitt <t> <x> <y> [breite hoehe]` | keine | Ausschnitt in voller Auflösung um (x, y), Standard 640×360 |

Projektordner: `--projekt <ordner>` vor dem Befehl; sonst der Ordner über `werkzeug\` (wenn dort `drehbuch.json` liegt), sonst das aktuelle Verzeichnis. Pfade mit Leerzeichen gehen. Exit 0 = gut, 1 = Prüfung rot oder Abbruch (eine Zeile Grund).

Arbeitsweise: `vorschau` nach jeder Änderung, Bögen ansehen, bei Bewegungsfragen `streifen`. Erst wenn die Vorschau grün ist und die Bögen stimmen, `bild`.

## Ordner

```
<projekt>\
  drehbuch.json   szenen.js   stil.css
  assets\bilder\  assets\fonts\  assets\musik\  assets\sfx\
                  (assets\fonts\<familie>\: Schriften aus kit\schriften samt OFL.txt, von neu angelegt, nie überschrieben)
  takes\  timeline.json  kosten.jsonl                      (Ton-Teil)
  out\film.mp4  film_web.mp4  poster.jpg  bau.json  film.vtt
  out\pruefung\   bogen_*.png (je Szene, bei vielen Schlüsselbildern mehrere), streifen_wechsel*.png (jeder Übergang Bild für Bild),
                  handy_360px_schluesselbilder.png, mp4_standbilder.png, determinismus_t*_diff.png und
                  determinismus_t*_bereich_A_B.png (nur bei Abweichung), bericht.md
  out\_bau\       daten.js, timeline_vorschau.json, pruefung.json, endpruefung.json, determinismus.json, teil*.mp4, Logs
  werkzeug\       Kopie von kit\ (film.py, render\, ton\, node_modules nur hier)
```

Die automatisch erzeugten Bögen des vorigen Laufs verschiebt `film.py` nach `out\pruefung\_alt\` statt sie zu löschen; `_alt` hält genau eine Vorgängerfassung. Von Hand erzeugte Streifen (`streifen_t…`) und Ausschnitte bleiben liegen.

Bögen je Szene: erstes Bild (Bild 0 bei Szene 1), je Marke im Sprechtext der gesetzte Zustand kurz danach (die Marke gehört zur Szene ihres Segments; mehrere Marken am selben Bild, auch mit „erstes“ oder „letztes Bild“, stehen gemeinsam auf einer Kachel; ohne Marken: „Bewegung“ und „gesetzt“), ein Zwischenbild bei Lücken über 3 s, letztes Bild (das letzte Bild des Films bei der letzten Szene); sechs Kacheln je Bogen. So hat jeder Beat ein Schlüsselbild.

## drehbuch.json

Kopf (alles optional außer `segmente`):

| Feld | Standard | Bedeutung |
|---|---|---|
| `titel`, `sprache` | –, `de` | |
| `breite`, `hoehe` | 1920, 1080 | ganze gerade Zahlen ab 64; 1080×1920 und 1080×1080 rendern ebenfalls (die Vorlage ist für 16:9 gesetzt, siehe unten) |
| `fps` | 30 | ganze Zahl von 1 bis 120; 29,97 wird abgelehnt (Bild- und Ton-Teil rechnen in ganzen Bildern) |
| `vorlauf`, `pause`, `nachlauf` | Ton-Teil | Sekunden vor dem ersten, zwischen und nach den Segmenten |
| `stimme`, `regie`, `aussprache`, `budget_usd`, `musik` | | Ton-Teil |
| `ohne_stimme` | `false` | `true`: Film ohne Stimme. `text` ist Lesetext im Bild; `ton.py zusammenbau` baut die Zeitleiste aus derselben Schätzung wie die Vorschau (`quelle: "lesetext"`, keine Takes, nichts Bezahltes; Musik und Geräusche bleiben möglich). Lesezeit über `pause_davor` strecken |
| `ki_hinweis` | keiner | Nur auf Wunsch setzen (`references\auftrag.md`, „Recht“): Text oder `{"text": "…", "bis": 4}`; Rahmen-Ebene ab Bild 0. In der Serie zeigt der Abspann eine Hinweiszeile nur, wenn sein Feld `stimme` einen Text hat |
| `serie` | aus | `true` oder `{"kopfzeile": "Kurs · Lektion 3"}`: lädt die acht Szenenarten aus `render\serie.js` (dann ist `szenen.js` optional) |
| `poster` | erste Szene, „gesetzt“ | Zeitpunkt in Sekunden für `poster.jpg` |
| `pruefung` | siehe Prüfungen | Schwellen überschreiben, Prüfungen mit Begründung abschalten |

`segmente[]`: `id`, `text` (Sprech- und Anzeigetext, Marken `{name}` vor einem Wort), `dauer` (Pflicht bei `text: ""` und nur dort wirksam; bei Text bestimmt die Sprech- oder Lesezeit die Länge), `szene`, `leer_erlaubt`, `stand_erlaubt`, dazu die Felder des Ton-Teils (`tts`, `stimmung`, `pause_davor`). Ein Segment mit `szene` beginnt eine Szene; eines ohne setzt die vorige fort.

`szene`: `{"art": "<name aus Motor.art>", "inhalt": {…}, "uebergang": …, "grund": "#f3efe6"}`. Statt `inhalt` dürfen die Inhaltsfelder auch direkt in `szene` stehen (so schreibt sie die Serie). `grund` gibt der Szene einen deckenden Hintergrund.

`uebergang` (der Übergang *in* diese Szene): `schnitt`, `blende`, `schub`, `wisch`, `iris`, `zoom`, mit Richtung als Text (`"schub-links"`, `"wisch-oben"`) oder als Objekt `{"art": "iris", "dauer": 0.7, "richtung": "links", "x": 0.26, "y": 0.47, "faktor": 2.5, "farbe": "#e4572e", "kante": true}` (x, y als Anteil der Bildbreite/-höhe). Das Fenster liegt mittig auf der Szenengrenze. Blende und Zoom mischen die Szenen mit Deckkräften, die sich zu 1 ergänzen (`plus-lighter` in einer eigenen Gruppe): kein Grauloch, kein Überstrahlen; gemessen auf deckendem hellem Grund wird kein Pixel heller als in beiden Szenen (`test_bild_korrektur`). Beim Zoom ist die neue Szene anfangs kleiner als das Bild; Hintergrundflächen darum größer als das Bild anlegen (`.flaeche`, `inset: -10%`), sonst scheint am Rand kurz die Bühne durch. Schub bewegt beide Szenen; Wisch und Iris zeichnen auf Wunsch eine Akzentkante.

## szenen.js und der Motor

```js
Motor.art('formen', (root, inhalt, api) => {
  const titel = api.el('h2', 'titel', inhalt.titel); root.appendChild(titel);
  api.ein(titel, 'sichtbar', 'woerter');               // Wort für Wort ab Sichtbarkeit der Szene
  const kreis = api.svg('circle', { cx: 400, cy: 500, r: 90 }); /* … in ein <svg> hängen … */
  api.ein(kreis, 'kreis+0.4', 'skalier');              // 0,4 s nach der Marke {kreis} im Sprechtext
  api.aus(titel, 'ende-1.0', 'hub');
  api.kamera({ x: [['sichtbar', 0], ['ende', -0.04 * api.breite]] });
});
Motor.korn({ staerke: 0.05 });                          // filmweites Korn als Rahmen-Ebene
```

Zeitanker (überall, wo `bei` steht): Zahl = Sekunden ab Szenenbeginn; `'sichtbar'`, `'start'`, `'ende'`, `'marke'` (Name einer Marke `{marke}` aus einem Sprechtext), `'@segid'` (Segmentbeginn), `'@segid.ende'`, `'#szenenid'`, `'#szenenid.sichtbar'`, `'#szenenid.ende'`, alle mit `±x` (`'ende-0.4'`); `{absolut: 12.3}`. Ohne Angabe: `sichtbar + 0,1`. Das gilt auch für die Schlüssel in `bewege`, `spur` und `kamera`: Eine Zahl zählt ab Szenenbeginn, nicht ab Filmbeginn. In einer Szene, die bei 8 s beginnt, ist `[[2, 0], [3, 300]]` also 10 bis 11 s Film; absolut: `[[{absolut: 10}, 0], [{absolut: 11}, 300]]`.

Kurven nach Rolle (`api.kurve.<name>`, als Text überall, wo `kurve` steht): `ankunft` (expo.out, Standard für Einstiege), `abgang` (power3.in, Ausstiege), `fahrt` (cubic inOut, Bewegung und Kamera), `sanft` (sine, Deckkraft und Farbe), `ueberschwung` (back.out 1.7), `feder` (gedämpfte Feder, bei u = 1 eingeschwungen), `schub` (bezier 0.7, 0, 0.2, 1), `linear`; eigene mit `Motor.kurve.bezier(x1, y1, x2, y2)`, `mitUeberschwung(s)`, `mitFeder(daempfung)`.

Dauern (`Motor.DAUER`): blitz 0,15 · kurz 0,25 · mittel 0,4 · ankunft 0,6 · abgang 0,4 · feder 0,9 · zeichnen 1,0 · zaehler 1,4 · fahrt 1,2 · wort 0,08 · zeile 0,14 · liste 0,09 · staffel_max 0,5 · Übergänge schnitt 0, blende 0,6, schub 0,55, wisch 0,6, iris 0,7, zoom 0,6.

### Szenen-API (`api`)

| Name | Zweck | Beispiel |
|---|---|---|
| `id`, `szene`, `inhalt`, `root` | Segment-id, Szenendefinition, Inhalt, Wurzelelement der Szene | |
| `start`, `sichtbar`, `ende` | Zeiten der Szene (absolut, s) | `api.sichtbar + 0.3` |
| `breite`, `hoehe`, `kurz`, `fps` | Bildmaße; `kurz` = kürzere Seite, Grundlage aller Größen | `0.04 * api.kurz` |
| `zeit(bei, std?)` | Zeitanker auflösen (`std`, wenn `bei` leer ist) | `api.zeit(inhalt.bei, api.sichtbar)` |
| `el(tag, klasse, text)`, `html(…)`, `svg(tag, attrs, kinder)` | Elemente anlegen | `api.el('div', 'text', 'Hallo')` |
| `bild(name, klasse)` | Bild aus `assets\bilder\` | `api.bild('logo.png')` |
| `ein(el, bei, art, opt)` | Einstieg: `hub` (opt `von`, `weg`), `blende`, `wisch` (`von`), `skalier` (`von`), `feder` (`daempfung`), `maske` (das Element schiebt sich hinter seiner eigenen Unterkante hervor; für Text empfohlen), `zeichne` (SVG-Pfade, `staffel`), `woerter`, `zeilen` (`art` = Art je Wort/Zeile, auch `'maske'`; `abstand`, `max`); alle mit `dauer`, `kurve` | `api.ein(t, 'sichtbar', 'zeilen', {art: 'maske'})` |
| `aus(el, bei, art, opt)` | Ausstieg: `hub` (`nach`), `blende`, `wisch` (`nach`), `skalier` (`bis`), `maske` (nach oben hinter die Oberkante), `zeichne` | `api.aus(t, 'ende-0.4')` |
| `bewege(el, spuren, std)` | Keyframes je Eigenschaft `x`, `y`, `skala`, `drehung`, `deckkraft` | `api.bewege(p, {x: [[0, 0], [2, 300, 'ueberschwung']]})` |
| `spur(keys, std)` | Keyframe-Spur → Funktion von t; Werte: Zahl, `#rrggbb`, Array, Objekt | `const f = api.spur([['sichtbar', '#000'], [3, '#e4572e']])` |
| `fortschritt(bei, dauer, kurve)` | 0…1 als Funktion von t | |
| `staffel(els, bei, art, opt)` | gestaffelte Einstiege (überlappend, gesamt ≤ `staffel_max`) | `api.staffel(punkte, 'sichtbar+0.5')` |
| `kamera(spuren)` | Weltkamera: `x`, `y`, `zoom`, `drehung` als Spuren | |
| `ebene(faktor, {vorn})` | Parallaxe-Ebene (0 steht, 1 Welt, > 1 Vordergrund) | `api.ebene(0.35)` |
| `zaehler(el, {von, bis, bei, dauer, kurve, format})` | Zahl hochzählen; die Lesezeit gilt nur für den Endwert | |
| `jeBild(fn)` | eigene Zeichnung je Bild; `fn(t)` hängt nur von t ab und gibt eine Signatur zurück (ohne Rückgabe ist Stillstand dort nicht prüfbar und steht so im Bericht) | |
| `nachLayout(fn)` | nach dem Laden der Schriften messen (z. B. Pfadlängen, Textzeilen) | |
| `ueberlagerung` | filmweite Ebene über allen Szenen für Elemente, die die Szene überleben; sie werden weiter geprüft | |
| `zufall(seed)`, `hash`, `kochen(t, rate)`, `wackel(t, seed, staerke)` | Zufall mit Seed, handgemachter Look („Kochen“ 12×/s) | `const r = api.zufall('punkte')` |
| `staffelZeiten`, `klemme`, `mische` | Hilfen | |

Global: `Motor.art(name, fn)`, `Motor.ebene(lage, fn, {rahmen})` (filmweite Ebene `unter`/`ueber`; `rahmen: true` = gehört nicht zum Inhalt, etwa Kopfzeile oder Logo), `Motor.korn({staerke, rate, frequenz})`, `Motor.info()`, `Motor.szenen()`, sowie `kurve`, `DAUER`, `spur`, `staffel`, `zufall`, `hash`, `kochen`, `wackel`, `klemme`, `mische`, `bezier`.

Regeln, die der Motor durchsetzt: CSS-Animationen und Transitions sind abgeschaltet, auch an `::before`, `::after` und `::marker` (alles läuft über t); `Math.random` und `Date` gehören nicht in Szenen (die Determinismusprüfung findet es). Ein Fehler in `szenen.js` kommt mit Datei, Zeile und Stack an.

Regeln, die er nicht durchsetzen kann:
- Eigene Filme bringen ihre Schrift als Datei mit: `assets\fonts\`, per `@font-face` in `stil.css`; der Motor wartet darauf. Die Vorlage nutzt Instrument Sans aus `kit\schriften` (dort Lizenz, Herkunft und fertige `@font-face`-Blöcke; 10.12.2026), weil eine Datei im Projekt auf jedem Rechner gleich rendert, eine Systemschrift wie „Segoe UI“ nicht.
- Text gehört in HTML oder SVG, nie in ein Canvas: was im Canvas gezeichnet ist, sieht die Prüfung nicht. Ein Canvas zählt nur als Inhalt, wenn er (oder ein Vorfahr) `data-pruefung="canvas-inhalt"` trägt, dann auch bildfüllend (11.12.2026; ob er etwas zeigt, prüft niemand, siehe Warnung `nur_canvas`); jede Szene mit Canvas steht im Bericht unter „von niemandem geprüft“.
- Ein Element, das der Motor bewegt (`ein`, `aus`, `bewege`), gehört ihm: Er setzt CSS-`transform`, `opacity` und `clip-path`. Ein SVG-`transform`-Attribut am selben Element geht dabei verloren; Ausweg: das Attribut an eine äußere `<g>` setzen und das innere Element bewegen lassen.
- `api.kamera` über SVG-Text: Der Motor zeichnet SVG mit Text bei jeder Zoomänderung neu (sonst behielte Chromium die Rasterauflösung des vorigen Bilds). Das kostet bei sehr großen SVGs Zeit, ist aber deterministisch.

### Betriebsart Serie

`python -X utf8 kit\film.py neu <ziel> --serie` legt ein Serienprojekt an: `drehbuch.json` mit `"serie": {"kopfzeile": "…"}` und je einer Szene der acht Arten `titel`, `aussage`, `begriff`, `gegenueberstellung`, `textbeispiel`, `liste`, `faustregel`, `abspann` (Felder wie im Lektions-Baukasten), dazu `stil.css`, kein `szenen.js` (die Szenen der Einzelstück-Vorlage verweisen auf deren Szenen und passen nicht zur Serie). Farben über `--s-*`-Variablen oder die Variablen aus `stil.css`; Layout für 1920×1080.

## Prüfungen

Die Seitenprüfung (`render\pruefung.js`) prüft in `bild` und `pruefen` jedes tatsächliche Bild; `vorschau` tastet schneller im Raster ab (alle 0,1 s, bei weniger als 10 fps jedes Bild, plus 1 Bild, 0,1 s und 0,3 s nach jedem Szenenwechsel), dort zeigt ein Fehler von nur einem Bild Dauer erst `bild`/`pruefen` oder ein Streifen. Jede Meldung nennt Zeit, Szene, Element mit Text, gemessenen Wert und Schwelle. Fehler brechen `bild` ab, Warnungen nicht.

Gewertet wird, was zu sehen ist: Schrifthöhe senkrecht zur transformierten Grundlinie, über alle Transformationen bis zur Bühne, auch die CSS-Einzeleigenschaften `rotate` und `scale` (gedreht bleibt gleich groß, gestaucht oder geschert wird kleiner; auch SVG). Text, der auf Breite oder Höhe null zusammengefallen ist, ist nicht zu sehen und wird nicht als Schrift geprüft, Text nur mit dem Teil, der nach `clip-path` und `overflow` der Vorfahren übrig bleibt (ein Text im Wisch- oder Maskeneinstieg ist erst danach ganz lesbar; weggeschnittener Text zählt nicht als Inhalt). Ausgewertet werden `inset()` und `circle()` (px, Prozent, Schlüsselwörter, ohne Lage die Mitte, ohne Radius `closest-side`; ein Kreis unter Drehung, Skalierung oder Scherung zählt als nicht auswertbar). Bei nicht auswertbarer Form zählt die Prüfung zusätzlich die höchstens mögliche Lesezeit (die Form zeigt alles): reicht auch sie nicht, bleibt es ein Lesezeitfehler, sonst kommt die Warnung `messbar`. Ändert sich der Text eines Blocks, beginnt seine Lesezeit neu (Ausnahmen: Text, der nur weiterwächst, und `api.zaehler`). Während eines Übergangs sind Rand, Schrift und Überlappung nur für die beiden beteiligten Szenen ausgesetzt; filmweite Ebenen und `ueberlagerung` werden durchgehend geprüft. Die Wortzahl zählt nur Text im Bild.

| Prüfung | Stufe | Schwelle (1080p) |
|---|---|---|
| `rand` | Fehler | Text im Sicherheitsrand: 0,05 × K = 54 px; Rahmen-Ebenen dürfen in den Rand, müssen aber ganz im Bild liegen |
| `ueberlappung` | Fehler | Text auf Text: > 4 px breit und > 0,3 × Zeilenhöhe |
| `schrift` | Fehler | gut sichtbarer Text kleiner als 0,026 × K = 28 px |
| `ersatzschrift` | Fehler | Schrift nicht geladen oder einzelne Zeichen fallen auf eine Ersatzschrift (nennt Zeichen und Element) |
| `schriftdatei` | Fehler | `@font-face`-Datei fehlt oder lädt nicht |
| `lesezeit` | Fehler | jeder Textblock mindestens 0,5 + 0,3 s je Wort gut sichtbar (Deckkraft ≥ 0,85, ganz im Bild) |
| `leer_erstes_bild` | Fehler | Bild 0 ist das Vorschaubild und braucht Inhalt |
| `leer` | Fehler | mehr als 1,5 s nichts sichtbar in einer Szene, gezählt in ganzen Bildern (bei 30 fps ab 46 leeren Bildern; jeder zu lange Abschnitt wird gemeldet) (`"leer_erlaubt": true` im Segment nimmt dessen Zeit aus; ein Rest davor oder danach zählt für sich) |
| `rest` | Fehler | Element einer alten Szene nach dem Wechsel noch sichtbar |
| `stand` | Warnung | mehr als 3 s keine Bildänderung (`"stand_erlaubt": true` im Segment) |
| `woerter` | Warnung | mehr als 25 Wörter gleichzeitig im Bild |
| `messbar` | Warnung | Lesezeit nicht messbar, weil eine `clip-path`-Form nicht auswertbar ist; am Streifen von Hand prüfen |
| `nur_canvas` | Warnung | Bilder einer Szene, in denen nur ein markierter Canvas (`canvas-inhalt`) das Bild „nicht leer“ macht: Zeitbereiche und Zahl der Bilder (in `vorschau` aus dem Raster geschätzt); ob der Canvas leer ist, prüft niemand, Bogen ansehen |

Schwellen überschreiben und abschalten im Kopf (Abschalten nur mit Begründung, sie steht im Bericht):

```json
"pruefung": {"rand": 0.04, "lesezeit_je_wort": 0.25, "stand_max": 4,
             "aus": {"woerter": "Abspann listet bewusst alle Quellen"}}
```

Schlüssel: `rand`, `min_schrift`, `lesezeit_basis`, `lesezeit_je_wort`, `sichtbar_ab`, `leer_max`, `stand_max`, `max_woerter`, `raster`, `ueberlappung`, `aus`. Jeder Wert muss eine endliche Zahl in einem sinnvollen Bereich sein (`raster` mindestens ein Bild lang; ohne Angabe gilt max(0,1 s, ein Bild)), sonst bricht `film.py` vor dem Browserstart ab. Einzelne Elemente nimmt `data-pruefung="rand"`, `"lesezeit"`, `"ueberlappung"`, `"frei"` (alle drei) oder `"hintergrund"` (zählt nicht als Inhalt) heraus; `"canvas-inhalt"` lässt einen Canvas als Inhalt zählen.

Zeitleiste: `bild`, `pruefen`, `streifen` und `ausschnitt` nehmen eine vorhandene `timeline.json` (`quelle` `ton` oder `lesetext`) nur, wenn `ton.py <projekt> stand` sie als aktuell meldet; sonst Abbruch mit der Zeile `veraltet: <Grund>` und dem Befehl für `ton.py zusammenbau`. Ob Ton erwartet wird, entscheidet allein ihr Feld `stumm`: bei `false` muss `out\_bau\ton.wav` da sein (sonst Abbruch) und wird gemuxt und gemessen, bei `true` wird stumm gebaut. Ohne `timeline.json` gilt die Vorschau-Schätzung, immer stumm.

Endprüfung am MP4 (`bild`, oder `pruefen` bei vorhandenem MP4, beide schreiben `out\_bau\endpruefung.json`): ffprobe (Codec h264, Maße, fps, yuv420p, Bildzahl, Dauer, Tonspur ja/nein wie erwartet), Lautheit per ebur128 bei Ton (integriert höchstens 1,0 LU neben −16 LUFS, True Peak höchstens −1,0 dBTP, fehlende Messwerte sind ein Fehler; gemessen, nicht gehört), Nähte der parallel gerenderten Abschnitte (je 4 MP4-Bilder gegen frisch gerenderte Referenz; findet verschobene Abschnitte und veraltete MP4s, ein verschobenes Bild aber nur, wo sich etwas bewegt; ohne `out\bau.json` „Nähte nicht geprüft“), Schwarz- und Standbilder (nur Bericht), Determinismus (je Szene das gesetzte Bild, dazu Bewegung, Übergangsmitten und 8 Rasterpunkte über die ganze Laufzeit, doppelte Zeiten fallen weg; höchstens max(16, Szenenzahl + 8) Bilder, kurze Filme mit wenigen Szenen haben weniger, ein 2-s-Film mit einer Szene 9; zweite Seite in umgekehrter Reihenfolge; bei Abweichung Differenzbild und Bereich A | B nach `out\pruefung\`, Zeit und Bereich im Bericht. Exakte Gleichheit steht getrennt: „alle Hashes gleich“ nur, wenn es stimmt. Die Toleranz ist eine Sichtbarkeitsschwelle: höchstens 2 Farbstufen auf höchstens max(0,01 % der Fläche, 64 Pixel) gelten als nicht sichtbar, egal woher sie kommen (1080p: 207 Pixel; Anlass war der `hub`-Einstieg kleiner Schrift mit 1 Pixel um 1 Stufe). Solche Unterschiede werden nur vermerkt; ein echter Fehler, der darunter bleibt, fällt nicht auf. Alles darüber ist ein Fehler), Standbilder aus dem MP4 als Bogen. Ergebnis in `out\bau.json` und `out\pruefung\bericht.md`; der Bericht trennt „gemessen“, „zum Ansehen erzeugt“ und „von niemandem geprüft“ (dort auch Canvas-Inhalt und Szenen, in denen Stillstand nicht prüfbar ist).

Was kein Code prüft: Bewegung im laufenden Film (nur an Streifen und Bögen), Farbkontrast, Inhalt, Wirkung, Rechtliches. Die Bögen gelten erst als geprüft, wenn jemand sie geöffnet hat.

## Bekannte Grenzen (Stand der Gegenprüfung, 07.12.2026)

Nach fünf Prüfrunden offen. Keiner dieser Fälle tritt in einem Film auf, der nach dieser Anleitung gebaut ist; wer in einen hineinläuft, findet hier die Ursache.

- `scale` oder `rotate` als CSS-Einzeleigenschaft an einem Inline-Element zeichnet Chromium nicht, die Schrift- und Kreisprüfung rechnen sie trotzdem ein: falsches Rot oder falsches Grün. Skalierung gehört auf Block- oder Inline-Block-Elemente.
- `neu` hält bei Dateien unter `werkzeug\` an, nicht bei leeren Ordnern: Ein Ordner namens `werkzeug\film.py` ergibt ein unbrauchbares Projekt. Eine Datei auf einem benötigten Ordnerpfad (`assets`, `out\pruefung`, `werkzeug\render`, ein Familienordner unter `assets\fonts`) bricht mitten im Kopieren mit Fehler ab.
- `neu` ergänzt in `assets\fonts` nur fehlende Dateien und vergleicht keine Inhalte: Liegt dort schon eine andere `OFL.txt` oder ein Ordner mit dem Namen einer Schriftdatei, bleibt er stehen, und Schrift und Lizenztext passen dann nicht zusammen (10.12.2026).
- `vorschau` kann unter 10 fps durch Rundung ein Bild verfehlen; `bild` und `pruefen` prüfen jedes Bild.
- Die Schlussmarke eines Segments, auf das ohne Pause das nächste folgt, steht auf dem Bogen der nächsten Szene.
- `woerter` zählt einen angeschnittenen Textknoten ganz.
- Was die Leerprüfung als Inhalt zählt (Text, Rahmen, Hintergrundfarbe, jedes `background-image`, auch ein durchsichtiger Verlauf), prüft niemand auf sichtbare Pixel; ein Element, das nichts Sichtbares malt, kann `leer` und `nur_canvas` verdecken. Das passiert auch, wenn eine registrierte Überlagerung einen Verlauf über `api.jeBild` von Alpha 0 einblendet; weil die Erstbildprüfung registrierte Überlagerungen sieht, kann so ein Element auch Bild 0 freigeben. Einblenden daher über die Deckkraft (`api.ein`, `api.bewege`), die sieht die Prüfung (11.12.2026).
- Ein Element in `api.ueberlagerung`, das nie über `api.ein`, `api.aus` oder `api.bewege` registriert wurde, zählt für `leer_erstes_bild` und `leer` nicht als Inhalt: falsches Rot, bestand schon vorher. Ausweg: das Element registrieren, etwa mit `api.bewege(el, {deckkraft: [[0, 1], [1, 1]]})` (11.12.2026).
- Hat die Filmlänge einen halben Bildrest (2,15 s bei 30 fps = 64,5 Bilder), rendert `film.py` 64 Bilder (Python rundet zur geraden Zahl), die Seitenprüfung prüft 65 (JavaScript rundet auf); `leer` und `nur_canvas` können dann um ein Bild zu hoch zählen. Ausweg: Filmlänge ohne halben Bildrest (11.12.2026).
- Ein markierter Canvas in `api.ueberlagerung`, der nach dem Szenenwechsel sichtbar bleibt und nur leer gezeichnet ist, löst `rest` aus (seit 11.12.2026 auch bildfüllend, kleinere schon vorher): Die Prüfung sieht keine Canvas-Pixel. Ausweg: den Canvas mit `api.aus` oder Deckkraft 0 ausblenden. Ein falsches Rot ist hier gewollt, ein falsches Grün wäre schlimmer.
- Die bezahlten Wege (Stimme, Wortzeiten, Musik, Bilder) liefen bis zu diesem Stand nur gegen Attrappen.

## Vorlage

`vorlage\`: 17,3 s, 1920×1080, drei Szenen, ohne Stimme (`"ohne_stimme": true`). Die Segmente tragen den Lesetext, der im Bild steht, mit sechs Marken (`{unter}`, `{ueberschwung}`, `{feder}`, `{dreieck}`, `{zahl}`, `{satz}`); an Marken hängen sechs Ereignisse in `szenen.js`: Unterzeile (`{unter}`), Kreis (`{ueberschwung}`), Quadrat (`{feder}`), Dreieck (`{dreieck}`), Zähler (`{zahl}`) und Schlusssatz (`{satz}`); davon abgeleitet die Formnamen (Marke + 0,15 s), die Einheit (`'zahl+0.2'`) und die Linie (`{zahl}` + 1,15 s). An Szenengrenzen hängen die Überschrift der Formen (`'sichtbar+0.05'`), die Kamera (`sichtbar` bis `sichtbar+0.6`) und alle Ausstiege (`'ende-…'`); Sekunden ab Szenenbeginn nur für die Ringe vor dem ersten Wort. Die Lesezeit ist über `pause_davor` gestreckt (am Ende über `nachlauf`), nicht über Schwellen. Auf Stimme umstellen: `ohne_stimme` entfernen, `stimme` setzen, dann `film.py ton` (**bezahlt**); die Marken bleiben, ihre Zeiten kommen dann aus der Aufnahme. Auftakt: Titel steht ab Bild 0 (Vorschaubild zeigt das Thema), Unterzeile an `{unter}` aus der Maske; Kicker, Titel und Unterzeile gehen als Ganzes vor dem Schub, den Übergang tragen die Ringe; Ringe drehen sich, keine Kamera, solange gelesen wird. Beschriftungen, die man für den Inhalt lesen muss (Unterzeile, Formnamen, Einheit), haben `--gr-neben` (0,06 × K = 65 px), damit sie im Handybogen ohne Heranzoomen lesbar sind. Formen: Überschrift auf einer stehenden Ebene Wort für Wort aus der Maske, die Kamera kommt an und steht vor der ersten Form; jede Form an ihrer Marke, ihr Name 0,15 s danach. Linie: nacheinander Zähler an `{zahl}`, die Linie 1,15 s danach (sie hat kein eigenes Wort im Text), dann der Schlusssatz an `{satz}` aus der Maske auf dem gesetzten Bild. Übergänge Schub und Iris, ein Akzentpunkt als filmweites Motiv (Pfadpunkte einmal vorberechnet), leichtes Korn. Sie ist für 16:9 gesetzt: Im Hoch- und Quadratformat rendert sie, meldet aber zu Recht Rand- und Überlappungsfehler.

## Messwerte (dieser PC, 06.12.2026)

Vorlage (Marken-Fassung), 520 Bilder, 17,33 s: `bild` 47,2 s gesamt (Seitenprüfung an allen 526 Proben, jedes Bild; `vorschau` 180 Proben im Raster), davon Rendern 19,4 s in 4 Abschnitten (≈ 67 s Rechenzeit je Videominute), 50 Bilder wiederverwendet; `film.mp4` 0,78 MB; Determinismus 16 Bilder, alle Hashes gleich. Frühere Messung an der 402-Bilder-Fassung: die Prüfung jedes Bilds statt des Rasters kostete unter 0,3 s, unter 1 % von `bild`.

## Tests

```
python -X utf8 -m unittest discover -s kit\tests -p "test_bild_*.py" -v
```

Offline, keine bezahlten Aufrufe; arbeiten in `%TEMP%\animation-video-test-bild\` (legen dort mit `neu` ein Projekt an, `npm install` beim ersten Lauf). Jede Prüfung wird einmal grün an der Vorlage und einmal rot an einem eingebauten Schaden gezeigt; `test_bild_korrektur.py` hält je behobenem Befund der Korrekturrunde 1 einen Test. `ANIMATION_KIT=<kit-ordner>` lässt dieselben Tests gegen einen anderen Kit-Stand laufen (so wurde gezeigt, dass sie ohne die Korrekturen rot sind), `ANIMATION_TESTORDNER` legt den Arbeitsordner fest.
