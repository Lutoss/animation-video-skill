# Schriften im Kit

Freie Schriften für Filme, jede mit ihrer Lizenzdatei `OFL.txt` im selben Ordner. `film.py neu` kopiert die Ordner
nach `<projekt>\assets\fonts\<familie>\` und überschreibt dort nichts, was schon liegt. Eine Schriftdatei verlässt
ihren Ordner nur zusammen mit `OFL.txt` (Lukas, 10.12.2026; Anlass: im Praxistest kopierte ein Agent Schriftdateien
ohne Lizenztext aus einem fremden Projekt).

Quelle aller Dateien: `https://github.com/google/fonts`, Zweig `main`, Ordner `ofl/<familie>/`, abgerufen am
10.12.2026. Lizenz: SIL Open Font License 1.1 (frei für Filme und kommerzielle Nutzung; die Schrift selbst nicht
allein verkaufen, beim Weitergeben der Dateien `OFL.txt` beilegen). Geprüft an den Dateien (fontTools 4.66.1): Achsen
wie unten, und jede Datei enthält ä ö ü ß Ä Ö Ü „ “ –.

## Instrument Sans (`instrumentsans\`)

Sachliche, moderne Grotesk mit klaren Formen: Standard für Titel, Text und Beschriftung, die Vorlage nutzt
sie. Variabel: `wght` 400–700, `wdth` 75–100 (`font-stretch` 75 % bis 100 %); kein Schnitt unter 400.

| Datei | im Repo | sha256 |
|---|---|---|
| `InstrumentSans-Variable.ttf` | `InstrumentSans[wdth,wght].ttf` | `b24f1812584816958afcf22e22d08e44318c5e51651e25d2438efdde389b33b1` |
| `InstrumentSans-Italic-Variable.ttf` | `InstrumentSans-Italic[wdth,wght].ttf` | `a74203cc5066a3b2f8de1a7b0887ef897773c2319dc86c911f8e85350cde0d07` |

```css
@font-face { font-family: "Instrument Sans"; src: url("assets/fonts/instrumentsans/InstrumentSans-Variable.ttf") format("truetype");
  font-weight: 400 700; font-stretch: 75% 100%; font-style: normal; font-display: block; }
@font-face { font-family: "Instrument Sans"; src: url("assets/fonts/instrumentsans/InstrumentSans-Italic-Variable.ttf") format("truetype");
  font-weight: 400 700; font-stretch: 75% 100%; font-style: italic; font-display: block; }
```

## Instrument Serif (`instrumentserif\`)

Schmale, elegante Display-Serife: für ein Zitat, eine Schauzeile oder einen ruhigen Kontrast zu Instrument Sans, nicht
für Fließtext oder kleine Beschriftung. Statisch, nur 400 (fett würde der Browser künstlich erzeugen).

| Datei | im Repo | sha256 |
|---|---|---|
| `InstrumentSerif-Regular.ttf` | `InstrumentSerif-Regular.ttf` | `498efd461f6ddfcb7a111bf9a565709d2085d48201d501ead960d93e84ffbb88` |
| `InstrumentSerif-Italic.ttf` | `InstrumentSerif-Italic.ttf` | `08939b8bdf534afec24ae0ef5e03f948940cd9a8fe08e7fecbad040e62327385` |

```css
@font-face { font-family: "Instrument Serif"; src: url("assets/fonts/instrumentserif/InstrumentSerif-Regular.ttf") format("truetype");
  font-weight: 400; font-style: normal; font-display: block; }
@font-face { font-family: "Instrument Serif"; src: url("assets/fonts/instrumentserif/InstrumentSerif-Italic.ttf") format("truetype");
  font-weight: 400; font-style: italic; font-display: block; }
```

## JetBrains Mono (`jetbrainsmono\`)

Gut lesbare Monospace-Schrift für Code, Befehle, Dateinamen und Zahlenspalten. Variabel: `wght` 100–800; keine
Kursive im Kit.

| Datei | im Repo | sha256 |
|---|---|---|
| `JetBrainsMono-Variable.ttf` | `JetBrainsMono[wght].ttf` | `48715a42ec242c21e9f02692891e147d022299a52e48d5e413e1a942193ffeda` |

```css
@font-face { font-family: "JetBrains Mono"; src: url("assets/fonts/jetbrainsmono/JetBrainsMono-Variable.ttf") format("truetype");
  font-weight: 100 800; font-style: normal; font-display: block; }
```

Einbinden: Block in `stil.css` kopieren, dann z. B. `--schrift: "Instrument Sans";`. Keine generische Familie wie
`sans-serif` dahinter, die ließe sich nicht auf Ersatz prüfen.
