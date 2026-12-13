# Bild: Look, Schrift, Komposition, Bildwelt

Lies das in Phase 3, bevor `stil.css` und die Schlüsselbilder entstehen. Der Look wird einmal entschieden, als Variablen in `stil.css` festgehalten und dann nicht mehr von Szene zu Szene neu erfunden.

## Der Look ist eine Entscheidung, die Lukas sieht

Bevor mehr als die Schlüsselbilder existieren, bekommt Lukas den Bogen zu sehen, wenn der Film für Dritte ist oder eine Serie beginnt. Warum: Die erste Fassung der Kurslektion in dunklen Website-Farben fiel nach dem kompletten Bau durch („die Farben beißen sich“); die helle Fassung mit einem Akzent wurde angenommen (29.11.2026). Ein Bogen kostet Minuten, ein Neubau Stunden. Halte sein Urteil mit Begründung im Projekt fest; beim Collage-Prototyp fehlt der Grund der Unzufriedenheit bis heute.

## Farbe

- Zwei bis drei Farbflächen, ein Akzent. Der Akzent markiert, was gerade zählt, und sonst nichts.
- Farbe folgt der Geschichte: Ein Wechsel der Grundfläche markiert einen neuen Akt. Benachbarte Flächen unterscheiden sich in der Helligkeit, nicht nur im Farbton.
- Rot und Grün nur als Bedeutung (falsch, richtig), nie als Schmuck.
- In gemalten und papierartigen Looks kein reines Schwarz oder Weiß; Tinte ist ein warmes Dunkel, Papier ein gebrochenes Hell.
- Kontrast für Text mindestens 4,5 zu 1, für große Schrift 3 zu 1. Eine Markenfarbe, die als Fläche gut aussieht, braucht für Text oft eine dunklere Variante.
- Keine Verläufe, kein Glühen, keine Glasflächen als Standard; wenn, dann als eine bewusste Idee des Films.

## Schrift

- Eine Familie, höchstens zwei Schnitte; eine zweite Familie nur als klar anderer Charakter (Handschrift für Notizen, Serife für ein Zitat).
- Fünf Größen je Film reichen. Für 1080 Pixel Höhe als Startwerte: Schaugröße 200 bis 260, große Zahl 112 bis 132, Titel 64 bis 84, Beschriftung 44, Notiz 28 bis 36.
- Untergrenze: 2,6 % der kurzen Bildseite (28 Pixel bei 1080). Für Filme, die klein eingebettet oder auf dem Handy gesehen werden, 40 Pixel; die Schrift in Video B musste nachträglich um 20 bis 40 % wachsen.
- Titel höchstens zwei Zeilen und sechs Wörter je Zeile, von Hand umbrochen. Alle Titel an derselben linken Kante.
- Höchstens rund 25 Wörter gleichzeitig im Bild.
- Schriften liegen als Dateien im Projekt (`assets\fonts`, mit den Zeichen für Umlaute und ß) und werden vor dem ersten Bild geladen. Systemschrift nur, wenn der Film nie auf einem anderen Rechner gebaut wird. Erste Wahl sind die freien Schriften aus `kit\schriften` (Instrument Sans für Text, Instrument Serif als Kontrast, JetBrains Mono für Code; `neu` legt sie samt Lizenz an), weil Typografie der billigste Hebel für ein professionelles Bild ist (10.12.2026).
- Keine Gedankenstriche in Bildtexten, lieber Doppelpunkt oder Komma (Lukas' Textstil).

## Komposition

- Ränder: Text und wichtige Elemente bleiben in 90 % der Fläche, Titel in 80 %. Bei 1080 Pixel Höhe sind das mindestens 60 bis 80 Pixel Abstand; in Video A klebte eine Karte 15 Pixel am Rand.
- Jedes Bild hat einen Schwerpunkt. Leere Fläche ist gewollt oder ein Fehler: In den eigenen Filmen stand oft ein Element in einer Ecke und zwei Drittel waren leer.
- Das untere Fünftel bleibt für Untertitel frei, wenn der Film welche bekommt. Das gilt auch für den Dauerhinweis (KI-Hinweis, Quelle): Unten links verdeckten ihn die Untertitel bei langen Zeilen (11.12.2026). Der Baukasten prüft das nicht; ein Prüfbild mit eingebrannter Untertiteldatei zeigt es.
- Elemente überdecken einander nur mit Absicht. Nach jedem Verschieben eines Elements die Nachbarn im Standbild prüfen (ein verdeckter Chip in Video A fiel erst dem Faktencheck auf).
- Halb verdeckter Text bleibt als halbes Wort lesbar und stört; lieber ganz zeigen oder ganz verdecken.
- Elemente, die schrumpfen, werden unlesbar: Text, der nach einer Verkleinerung noch im Bild steht, muss die Untergrenze halten oder weichen.
- Das erste Bild ist das Vorschaubild in jedem Feed: scharf, nicht leer, nicht nur Logo.

## Bildwelt

Die Kritik am Vorbildfilm lautete: gute Illustrationen, zu wenig eigentliche Animation. Plane deshalb, was sich an einem Bild verändern kann, bevor du es erzeugst.

- **Gezeichnet im Code** (SVG, Canvas): alles, was sich verformen, zeichnen oder verwandeln soll. Einfache Vektorformen als Ersatz für Illustrationen sehen schlicht aus (Collage-Prototyp); im Code zeichnen, was Bewegung braucht, und den Rest als Bild holen.
- **Generierte Bilder**: Texturen, Illustrationen, Gegenstände. Regeln aus den Werbevideos:
  - Mehrere Motive auf einem Sammelbogen je Aufruf, auf weißem Grund, ohne Schatten; danach freistellen. Je Film genügten drei Aufrufe.
  - Ein fester Stilblock am Ende jedes Prompts (Technik, Palette als Hex-Werte, Strichstärke), optional ein Referenzbild. Für strenge Zweifarbigkeit zusätzlich ein Palette-Remapping im Skript.
  - Kein Text im Bild: Jeder Text wird im Code gesetzt. Der Prompt schließt Buchstaben, Zahlen, Logos und Wasserzeichen aus.
  - Motive in Teilen bestellen, wenn sich Teile bewegen sollen (Figur und Arm, Gegenstand und Deckel).
  - Ein Foto in einem illustrierten Film bricht den Stil; wenn es sein muss, als Gegenstand im Bild (Abzug, Karte) und im Farbraum des Films.
  - Modelle und Preise ändern sich: vor dem ersten Aufruf im Katalog nachsehen (Skill `openrouter`). Stand 10/2026: ein Bild rund 0,14 USD; ein Modell hielt die Zweifarbigkeit strenger, ein anderes lieferte natives 16:9.
- **Echtes Material**: Bildschirmaufnahmen der echten Oberfläche statt nachgebauter. Zeigt ein animierter Zeiger auf ein Bedienelement, wird dessen Position am Screenshot vermessen. Eingebettetes Material mit niedriger Bildrate ruckelt auch im 60-Bilder-Master.
- **Symbole mit Geschichte**: Bei historischen oder folkloristischen Bildwelten die Symbolgrenzen vor dem Erzeugen festlegen und die fertigen Standbilder gezielt darauf ansehen, auch auf Ornamente, die zufällig wie ein belastetes Zeichen aussehen (Video C: eine Figur musste retuschiert werden).
- **Logos**: nur als Originaldatei des Rechteinhabers, unverändert; sonst die Wortmarke als Text. Logos Dritter gar nicht.

## Textur

Papierkorn, Vignette und Körnung liegen als eigene Ebene über dem Bild und sind geseedet. Korn vervielfacht die Dateigröße: Die Web-Fassung braucht dann eine Obergrenze für die Bitrate. Niederfrequentes Rauschen mit zu viel Kontrast ergibt wolkige Flecken auf großen Flächen (so in einem eigenen Film).

## Formate

Breite, Höhe und Bildrate stehen im Drehbuchkopf. Querformat 1920 × 1080 ist der Standard; für Hochformat (1080 × 1920) wird die Komposition neu gebaut, nicht beschnitten, und oben, unten und rechts bleibt Platz für die Bedienelemente der Plattform. Entscheide das Format in Phase 0.

## KI-Hinweis

Ein Hinweis auf KI-Erzeugung kommt nur auf Wunsch ins Bild (`auftrag.md`, „Recht“). Wenn er kommt, ist er ein Element der Komposition ab dem ersten Bild und wird mit geplant; nachträglich eingebrannt kollidierte er mit einem Etikett und kostete eine zweite Kodierung.
