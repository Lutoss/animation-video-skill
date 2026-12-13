# Rendern: Vertrag, Fallen, Encoder

Lies das, wenn ein Bild im MP4 anders aussieht als im Standbild, wenn ein Render flackert oder hängt, oder bevor du eine fremde Bibliothek oder ein anderes Framework in den Film holst. Befehle und Parameter stehen in `kit\LIESMICH.md`.

## Warum der Vertrag so streng ist

Der Film wird in mehreren Abschnitten gleichzeitig gerendert, jeder in einem eigenen Browser, und Standbilder springen direkt zu einem Zeitpunkt. Kein Bild kann sich darauf verlassen, dass das vorige gezeichnet wurde. Daraus folgt alles Weitere:

- Der Zustand jedes Elements wird aus `t` berechnet und vollständig gesetzt (Position, Deckkraft, Sichtbarkeit), auch der Ruhezustand vor dem Auftritt und nach dem Abgang.
- Zufall kommt aus einem Generator mit festem Seed oder aus einem Hash von Element und Zeitraster.
- Keine CSS-Animationen, keine Transitions, keine Animationsklassen eines CSS-Frameworks, kein `setTimeout`, keine Uhrzeit.
- Schriften und Bilder sind geladen und dekodiert, bevor die Seite sich bereit meldet.
- Layout wird einmal nach dem Laden gemessen, nicht in jedem Bild.

## Fehlerbilder und ihre Ursache

| Symptom | Ursache | Abhilfe |
|---|---|---|
| Element im Standbild da, im MP4 nicht (oder umgekehrt) | Zustand hing an einem früheren Bild oder an einem einmaligen Setzbefehl, den der Sprung übersprungen hat | Zustand in jedem Bild aus `t` setzen; in Zeitleisten-Bibliotheken den Zielzustand in die Bewegung legen statt in einen isolierten Setzbefehl |
| Form bleibt beim Anfahren einzelner Bilder hängen | Eine Eigenschaft wurde als Zeichenkette interpoliert (Polygon in `clip-path`) | Zahlen interpolieren und die Zeichenkette daraus bauen |
| Erstes Bild leer oder ohne Schrift | Seite meldete sich bereit, bevor Schriften, Bilder oder ein asynchroner Aufbau fertig waren | Auf alles warten; die Seitenprüfung des Baukastens findet Ersatzschrift und leeres erstes Bild |
| Flackern oder Blitzer an bestimmten Stellen | Naht zwischen zwei parallel gerenderten Abschnitten; helle Kante eines Übergangs; Ebene der alten Szene noch sichtbar | Endprüfung des Baukastens ansehen (Nahtstellen); Streifen über den Übergang |
| Alles flimmert, sobald sich ein Objekt bewegt | Ein gemeinsamer Zufallsstrom für alle Elemente | Eigener Seed je Element |
| Punkt oder Strichrest vor einer Linie, die erst später gezeichnet wird | Der Zeichen-Helfer zeichnet bei Fortschritt 0 schon ein Stück | Nullfall behandeln: bei 0 unsichtbar |
| Übergang dauert im echten Browser ewig, im Render nicht | Zeit wurde im Vorschau-Player aus gekappten Bildabständen addiert | Vorschau und Render lesen dieselbe Funktion von `t` |
| Sonderzeichen kaputt | Zeichensatz der Seite fehlt | `<meta charset="utf-8">` als erste Zeile im Kopf |
| Bewegung ruckelt trotz hoher Bildrate | Eingebettete Aufnahme hat selbst nur wenige Bilder je Sekunde | Quellmaterial prüfen, neu aufnehmen oder als Standbildfolge inszenieren |
| Web-Fassung riesig | Korn und Textur; feste Qualitätsstufe ohne Obergrenze | Obergrenze für die Bitrate oder zwei Durchgänge mit Zielbitrate |
| Determinismusprüfung meldet Abweichung, obwohl kein Zufall im Code ist | Ein großes SVG wird per CSS-Transform skaliert oder gedreht; der Browser übernimmt dabei die Rasterauflösung des vorigen Bilds | Kamera des Motors verwenden und das Differenzbild der Prüfung ansehen; Zoom und Drehung großer SVG-Welten als SVG-Transform |
| Ohne `--disable-gpu` sporadische Abweichungen zwischen den beiden Renderseiten in Verläufen und verkleinerten Canvas, oft nach Kamerafahrten (bis 82 Stufen; in einer Probe 4 von 12 Läufen, mit dem Schalter 0 von 5) | Vermutet, nicht bestätigt: Rastern über den GPU-Prozess ist nicht reproduzierbar | `render.mjs` startet Chromium mit `--disable-gpu`; den Schalter nicht entfernen (`willReadFrequently` und `--disable-accelerated-2d-canvas` reichen nicht; 11.12.2026) |
| Verschiebung eines SVG-Elements verschwindet | Der Motor setzt CSS-`transform` und überschreibt damit das `transform`-Attribut am selben Element | Äußere Gruppe mit dem Attribut, innere für den Motor |
| Überblendung oder Zoom wird auf hellem Grund weiß, beide Szenen wirken doppelt belichtet | Zwei deckende Szenen addieren sich | Streifen über jeden überlagernden Übergang ansehen; bei hellem, deckendem Grund lieber Schub, Wisch oder Schnitt in der Bewegung |
| Text wird von keiner Prüfung gesehen | Er ist in ein Canvas gezeichnet | Text immer als HTML oder SVG setzen; Canvas nur für Zeichnung und Textur |
| Render hängt ohne Fehlermeldung | Seitenfehler, nicht geladene Datei | Der Renderer bricht bei Seitenfehlern ab; Log des Abschnitts lesen |

## Fremde Bibliotheken im Film

Eine Animationsbibliothek ist erlaubt, wenn sie sich wie eine Funktion der Zeit ansteuern lässt: Zeitleiste pausiert anlegen, mit absoluten Positionen und benannten Marken statt verketteter Verzögerungen, und in jedem Bild auf `t` setzen. Vor dem Einsatz Lizenz und Stand nachsehen; Angaben vom 06.12.2026:

- **GSAP**: kostenlos auch für kommerzielle Arbeit, aber proprietär und kein Open Source; der Anbieter kann die Lizenz ändern.
- **anime.js**, **p5.js** mit Pinsel-Erweiterung, **rough.js** (in Video A für handgezeichnete Linien): MIT.
- Was nur die JavaScript-Uhr ersetzt (ältere Aufnahme-Werkzeuge), rendert CSS-Animationen und eingebettete Videos falsch und ist keine Grundlage.

## Andere Wege und wann sie passen

Der Baukasten ist der Standard, weil er auf diesem Rechner erprobt ist, keine Lizenzfragen aufwirft und jede Zeile sichtbar ist. Die Alternativen, falls ein Auftrag sie nahelegt (alle Angaben Stand 06.12.2026, vor einer Entscheidung neu prüfen):

- **Remotion** (React): großes Ökosystem, Studio mit Vorschau. Firmenlizenz nötig für gewinnorientierte Organisationen ab vier Beschäftigten (25 USD je Platz und Monat oder 0,01 USD je Render mit Mindestbetrag); für Einzelpersonen und bis drei Beschäftigte frei.
- **HyperFrames** (HTML mit Zeitattributen, Apache-2.0): eigener Renderer mit sehr strenger Bildsteuerung. Der zugehörige Skill meldet Nutzung an den Hersteller und fragt Konto und Plan ab; nur nach Rücksprache mit Lukas installieren.
- **Manim** (Python, MIT): stark für Mathematik und Diagramme, schwach für Typografie und Collage.
- **Motion Canvas** (MIT): guter Editor, aber kein offizieller Weg ohne Oberfläche.

## Encoder

Die Einstellungen des Baukastens sind die erprobten: Abschnitte als H.264 mit Farbangaben für BT.709, zusammengefügt ohne zweite Kodierung des Bilds, Ton als AAC mit 48 kHz, Startinformationen am Dateianfang. Abweichen nur mit Grund:

- Zwischenbilder verlustfrei (PNG über eine Pipe). Verlustbehaftete Einzelbilder plus Videokodierung kosten bei Texturen sichtbar Qualität.
- Bilder, die sich nicht ändern, werden wiederverwendet. Ein Element, das sich in jedem Bild minimal ändert (Fortschrittsleiste, Korn), verhindert das und verdoppelt die Renderzeit.
- Master in hoher Qualität, daneben eine Web-Fassung mit Obergrenze für Größe oder Bitrate.

## Umgebung auf Lukas' PC

- Node 22, FFmpeg im Pfad, Playwright je Projekt fest auf eine Version gepinnt (zu der Chromium schon installiert ist).
- WebGL (also auch three.js) geht trotz `--disable-gpu` über den Software-Renderer SwiftShader: WebGL2-Dreieck über `bild` gerendert, Innenpixel im MP4 rot wie gezeichnet, Determinismus gleich; ohne den Schalter derselbe Renderer (11.12.2026).
- Python: Die Bildseite läuft mit jedem Interpreter. Ausrichtung und Mischung brauchen `C:\Python314\python.exe` (numpy, scipy, torch, transformers); dem Python 3.12 fehlen diese Pakete.
- Keine Bash-Skripte; die älteren Projekte mit `build.sh` liefen nur in einer Linux-Sandbox. Pfade zur Seite über eine Datei-URL bilden lassen, nicht per Zeichenkette zusammensetzen.
- Renderzeiten als Anhalt: 55 Sekunden Film in 3 bis 10 Minuten bei vier bis sechs parallelen Abschnitten, je nach Aufwand je Bild; die Lektion von 4,5 Minuten in 95 Sekunden, weil zwei Drittel der Bilder Wiederholungen waren.

## Determinismus prüfen

Dasselbe Bild zweimal und in anderer Reihenfolge zu rendern und die Hashes zu vergleichen, gehört zur Endprüfung. Gleichheit gilt auf diesem Rechner; zwischen Rechnern können Schrift, Browser-Version und Grafiktreiber einzelne Pixel ändern. Wer bitgleiche Ergebnisse über Rechner braucht, pinnt Browser und Schriften und rendert in einem Container.
