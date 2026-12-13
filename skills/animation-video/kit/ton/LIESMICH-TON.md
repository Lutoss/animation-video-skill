# Ton-Teil des Baukastens (`kit\ton\`)

Nachschlagewerk für Befehle, Felder und Dateiformate. Wie gute Vertonung aussieht, steht in den Referenzen des Skills.

## Befehle

| Befehl | Kosten | Interpreter | schreibt |
|---|---|---|---|
| `python -X utf8 ton.py <projekt> vorschau` | keine | 3.12 oder 3.14, nur Standardbibliothek | `out\_bau\timeline_vorschau.json` |
| `python -X utf8 ton.py <projekt> takes` | bezahlt | 3.14 (braucht nur Standardbibliothek + ffmpeg) | `takes\<id>.flac`, `takes\<id>.json`, `takes\<id>.abgelehnt-<hash8>-<n>.flac`, `kosten.jsonl` |
| `python -X utf8 ton.py <projekt> zusammenbau` | keine | 3.14 (numpy, torch, transformers) | `timeline.json`, `out\film.vtt`, `out\_bau\stimme.wav`, `out\_bau\ton.wav`, `out\_bau\ton.json`; mit Musik/SFX zusätzlich `out\_bau\bett.wav`, `out\_bau\vormischung.wav`. Bei `ohne_stimme` ohne Takes und ohne `film.vtt`. Film ganz ohne Ton (kein gesprochener Text, keine `musik`, keine `sfx`): keine `ton.wav`, `"stumm": true`; eine alte `out\_bau\ton.wav` wandert nach `out\_bau\_alt\` |
| `python -X utf8 ton.py <projekt> stand` | keine | 3.12 oder 3.14, nur Standardbibliothek | nichts; vergleicht `drehbuch_hash` in `timeline.json` mit dem Drehbuch (siehe „`stand`“) |
| `python -X utf8 orc.py <projekt>` | keine | beliebig | zeigt die Summe aus `kosten.jsonl` |
| `musik.py <projekt> erzeuge <prompt.txt> [--varianten 3] [--modell M]` | bezahlt | beliebig | `assets\musik\<prompt>_v<k>.wav` + `<prompt>_v<k>.json` (Begleitdatei mit Hash) |
| `musik.py <projekt> pruefe <datei> ...` | bezahlt (4 Transkriptionen je Datei) | beliebig | `assets\musik\pruefung.json` |
| `musik.py <projekt> analyse <datei> <von> <bis> <min> <max>` | keine | 3.14 (librosa) | nur Ausgabe: Schnittpaare auf Schlägen |
| `musik.py <projekt> schnitt <datei> <t1> <t2> <ziel.wav> [xfade_ms]` | keine | numpy | gekürzte Datei, 48 kHz |
| `bilder.py <projekt> erzeuge <prompts.json> <name> [--modell M]` | bezahlt | beliebig, mit Pillow | `assets\bilder\gen\<name>_<k>.png` |
| `bilder.py <projekt> freistellen <bild> <ziel.png> [--toleranz 18] [--box x0,y0,x1,y1]` | keine | 3.14 (numpy, scipy, Pillow) | PNG mit Alpha |
| `stimmproben.py <projekt> <Stimme> ... [--text "Satz"]` | bezahlt (2 Aufrufe je Stimme) | beliebig | `stimmproben\<Stimme>.wav`, `stimmproben\messung.json` |

`ton.py`: Exit 0 = in Ordnung (Ausnahme `stand`, siehe dort), sonst eine Zeile Grund auf stderr (`TON_DEBUG=1` zeigt den Traceback). Warnungen gehen als `WARNUNG: …` auf stderr und ins jeweilige JSON; sie brechen nicht ab.
Fehlt ein Paket, kommt eine Meldung mit Installationsbefehl. Das Ausrichtungsmodell wird beim ersten `zusammenbau` von Hugging Face geladen (wav2vec2-large, über 1 GB), danach offline aus dem Cache.

`vorschau` schreibt nie `timeline.json`, `out\film.vtt` oder ein MP4. Ein vorhandener Take mit gleichem Hash wird nie neu bezahlt; Szenen, Marken und Bildfelder gehen nicht in den Hash.

## Felder im Drehbuchkopf, die der Ton-Teil liest

| Feld | Standard | Wirkung |
|---|---|---|
| `titel` | `""` | Platzhalter `{titel}` im Regieprofil |
| `sprache` | `de` | Transkriptionssprache, Ausrichtungsmodell, Wortnormalform; Zahlenvergleich nur bei `de` |
| `fps` | 30 | Feld `fps` der Zeitleisten; muss eine ganze Zahl > 0 sein (29,97 bricht jeden Befehl mit Meldung ab) |
| `stimme` | `Vindemiatrix` | Stimme des TTS-Modells |
| `regie` | `regie_standard.txt` | Regieprofil als Text oder Pfad (relativ zum Projekt). Platzhalter: `{text}` (Pflicht), `{stimmung}`, `{tempo}`, `{sprache}`, `{aussprache}`, `{titel}` |
| `aussprache` | `[]` | Liste von Hinweisen, landet an `{aussprache}` |
| `vorlauf`, `pause`, `nachlauf` | 0,6 / 0,55 / 1,2 s | Stille vor dem ersten Segment, zwischen Segmenten (je Segment `pause_davor`), nach dem letzten |
| `budget_usd` | keiner | Stoppgrenze für alle bezahlten Aufrufe (siehe „Budget“); muss eine endliche Zahl > 0 sein, sonst (auch `"NaN"`, `"Infinity"`, Text) kein bezahlter Aufruf |
| `musik` | keiner | `datei` (relativ zum Projekt), `einsatz` (Sekunden oder Markenname; Filmzeit, an der die Datei beginnt, Standard 0), `abstand_db` (Stimme über Bett während Sprache, Standard 12), `pause_abstand_db` (in Pausen, Standard 5), `ausblende` (Sekunden, Standard 3,5) |
| `sfx` | `[]` | Liste `{datei, marke` oder `zeit, versatz, pegel_db}`; `pegel_db` relativ zur Stimme, Standard −12, höchstens −3; unter Sprache weitere 6 dB tiefer |
| `ton` | siehe unten | Modelle und Schwellen |
| `ohne_stimme` | `false` | `true` = Film ohne Stimme: `text` ist Lesetext im Bild und wird nie gesprochen (siehe „Film ohne Stimme“) |

`ton`: `tts_modell` (`google/gemini-3.8-flash-tts`), `stt_modell` (`openai/whisper-large-v3`), `zieltempo_wpm` (145), `tempo_toleranz` (0,12), `min_woerter` (12), `versuche` (3), `ausrichtung_modell` (`null` = Standard der Sprache; hinterlegt für `de` und `en`), `ausrichtung_schreibweise` (`{wort: Schreibweise}` für die Ausrichtung).

Segmente: `id`, `text` mit Marken `{name}` vor einem Wort, `tts`, `stimmung`, `pause_davor`, `dauer` (Pflicht bei `text: ""`). Doppelte Marken brechen ab. **`dauer` wirkt nur bei leerem Text**; an einem Segment mit Text wird es ignoriert, und `vorschau` und `zusammenbau` warnen mit einer Zeile. Länger stehen lassen: `pause_davor` des Folgesegments erhöhen oder ein stummes Segment mit `dauer` einfügen.

## Film ohne Stimme (`"ohne_stimme": true`)

- `text` ist Lesetext; die Zeiten kommen aus derselben Schätzung wie in der Vorschau (140 WpM, 0,25 s nach Satzzeichen).
- `vorschau`: wie sonst, aber ohne Sprechwarnungen (kurzes Segment, Tempo); alle Segmente `"stumm": true` (nichts wird gesprochen), Wörter und Marken bleiben.
- `takes`: bricht mit einer Zeile ab, bevor ein Schlüssel gelesen oder etwas gesendet wird.
- `zusammenbau`: braucht keine Takes; `timeline.json` mit `"quelle": "lesetext"` und denselben Segmenten, Marken und `total` wie die Vorschau. Musik und Geräusche aus dem Kopf werden gemischt (keine Absenkung, −16 LUFS); ohne beides gilt „Film ganz ohne Ton“: `"stumm": true`, keine `ton.wav`.
- Keine Untertitel: `out\film.vtt` wird nicht geschrieben, eine alte wandert nach `out\_alt\`.
- `ohne_stimme` gehört zum Fingerabdruck (`stand`) und muss `true` oder `false` sein.

## Prüfungen und Schwellen

| Prüfung | wann | Schwelle | Folge |
|---|---|---|---|
| Kurzes Segment | vorschau, takes | < `min_woerter` (12) Wörter | Warnung |
| Doppelte Marke, doppelte ID, stummes Segment ohne `dauer` | alle | – | Abbruch |
| Wortvergleich Take gegen Transkription | takes | wortgleich in der Vergleichsform (Zahlwort = Ziffer, nur Deutsch; Vorzeichen zählt, auch mit Zwischenraum (jeder Unicode-Leerraum, auch Umbruch): „−5“ = „− 5“ = „minus fünf“ ≠ „5“; Minus zwischen zwei Zahlen („3 − 5“) und Bindestriche in Wörtern („X-5“) sind keine Vorzeichen; Wortgrenzen zwischen Wörtern egal, aber Ziffern werden nie aneinandergereiht: „zwölf“ ≠ „eins zwei“; „ein“ = „1“) | sonst neuer Versuch; nach `versuche` Abbruch, abgelehnte Dateien bleiben liegen |
| Überhang | takes | Transkript beginnt mit dem Skript und spricht weiter | Schnitt nach dem letzten Skriptwort (Wortende, höchstens 0,35 s weiter, 20 ms vor dem nächsten Wort), 50 ms Ausblende |
| Tempo je Take | takes, zusammenbau | Abweichung > `tempo_toleranz` (12 %) vom `zieltempo_wpm` | Warnung mit Messwert |
| Take fehlt oder veraltet | zusammenbau | Hash ≠ Drehbuch | Abbruch |
| Budget | jeder Sendeversuch | Protokoll + erwarteter Preis > `budget_usd`, oder `budget_usd` keine endliche Zahl > 0 | Abbruch vor der Anfrage |
| Bildrate | alle | `fps` keine ganze Zahl > 0 | Abbruch |
| `dauer` an Segment mit Text | vorschau, zusammenbau | – | Warnung (wirkt nicht) |
| `takes` bei `ohne_stimme` | takes | – | Abbruch vor jedem Netzaufruf |
| Wörter ohne Ausrichtung | zusammenbau | mindestens ein interpoliertes Wort | Warnung, Anzahl in `ton.json` |
| Lautheit | zusammenbau | \|I + 16\| > 0,5 LUFS oder TP > −1,5 dBTP; loudnorm nicht linear | Warnung |
| Abstand Stimme/Bett | zusammenbau mit Musik | > 1,5 dB neben `abstand_db` | Warnung |
| Musik-Prompt ohne Zeitstruktur `[m:ss` | musik erzeuge | – | Abbruch vor dem Aufruf |
| Bilder-Prompt ohne `stil` | bilder erzeuge | – | Abbruch vor dem Aufruf |

## Budget

`budget_usd` ist eine **Stoppgrenze vor dem nächsten Aufruf, keine harte Grenze**. Vor jedem Sendeversuch muss gelten: Summe aus `kosten.jsonl` + erwarteter Preis ≤ `budget_usd`. **Die Grenze rechnet mit erwarteten Preisen.** Sind alle Versuche abgerechnet, liegt eine Überschreitung höchstens beim Mehrpreis des letzten Aufrufs gegenüber seinem erwarteten Preis (gegen die Attrappe: Budget 0,02, erwartet 0,02, wirklich 0,04 → 0,04 verbucht, der nächste Aufruf wird gestoppt). **Bei unklaren Versuchen ist der tatsächliche Betrag unbekannt**: Sie zählen nur mit ihrer Reservierung, die Rechnung des Anbieters kann darüber liegen, und mehrere unklare Versuche können die Grenze auch um mehr als einen Aufruf überschreiten. `orc.py <projekt>` und die STOPPGRENZE-Meldung weisen solche Versuche ausdrücklich als „tatsächlicher Betrag unbekannt“ aus. **Eine harte Grenze gibt es nur als Limit am Schlüssel beim Anbieter** (bei OpenRouter: Credit-Limit des Schlüssels).

Ablauf je Sendeversuch (unter der Sperrdatei `.kosten.lock`): Grenze prüfen → Zeile mit `status: "reserviert"` und `reserviert_usd` (erwarteter Preis) schreiben → einmal senden → Zeile abschließen: `abgeschlossen` mit belegten Kosten, `http_<code>` mit 0 USD bei einer Fehlerantwort des Servers, oder `unklar` bei Abbruch, Zeitüberschreitung, unlesbarer Antwort oder einem Audio-Stream, der ohne Endsignal `[DONE]` endet. Eine unklare Zeile behält ihre Reservierung und zählt damit in jeder Summe. Wiederholungen (bei 402, 429, 5xx und Netzfehlern; höchstens 3) sind eigene Versuche mit eigener Zeile und eigener Grenzprüfung.

Summe je Zeile: belegte Kosten, sonst der reservierte Betrag, sonst (alte Zeilen ohne Reservierung) das Mittel des Modells (mindestens 0,005) bzw. pauschal TTS 0,02, Transkription 0,005, Chat 0,10, Musik 0,10, Bild 0,25 USD. Erwartete Preise je Aufruf: TTS 0,02, Transkription 0,005, Chat 0,05, Musik 0,15, Bild 0,30 USD.

## Caches

| Was | wiederverwendet, wenn gleich | sonst |
|---|---|---|
| Take `takes\<id>.flac` | `hash` (TTS-Modell, Stimme, vollständiger Prompt) | neuer Take; abgelehnte Versuche bleiben als `.abgelehnt-*` liegen |
| Ausrichtung im Take-JSON | `ausrichtung_hash` = `<take-hash>\|<modell>\|<hash8 der ausrichtung_schreibweise>` | neu ausgerichtet (lokal, kostenlos) |
| Musik `assets\musik\<prompt>_v<k>.wav` | Hash über Prompt, Modell, Seed in `<prompt>_v<k>.json` | neu erzeugt; die alte Datei bleibt als `<prompt>_v<k>.<alter hash8>.wav` (+ `.json`) liegen, ohne Begleitdatei als `.alt.wav` |
| Stimmprobe `stimmproben\<Stimme>.wav` | `hash` im Eintrag von `messung.json` (Text, TTS- und STT-Modell, fertiger Prompt, Stimme) | neu erzeugt; die alte Datei bleibt als `<Stimme>.<alter hash8>.wav`, ihr Eintrag wandert nach `messung.json` → `alt` |

Erzeugte Dateien werden erst nach einer Prüfung unter ihrem fertigen Namen abgelegt (und erst dann gecacht): Musik und Stimmproben brauchen eine dekodierbare Audiospur von mindestens 1 s (gemessen wird die dekodierte Spur, nicht die Containerdauer; eine Stimmprobe wird erst nach dem Kürzen eines Überlaufs geprüft und übernommen), Bilder müssen sich mit Pillow vollständig öffnen lassen, und das erkannte Format muss zur Endung passen (`.png` = PNG, `.jpg` = JPEG). Sonst Abbruch; die Datei bleibt als `….defekt.wav` bzw. `….defekt.png` liegen und ist kein Cachetreffer. Ein vorhandener Musik-Cacheeintrag wird vor der Wiederverwendung genauso geprüft; ist er defekt, wandert er als `….defekt.wav` beiseite und wird neu erzeugt. `bilder.py erzeuge` braucht Pillow und bricht ohne es vor dem bezahlten Aufruf mit dem Installationsbefehl ab.

`messung.json`: Maßgeblich ist `text` je Stimme. Der gemeinsame Kopf `text` steht nur, wenn alle Einträge denselben Text haben.

## `stand` (Schnittstelle zum Bild-Teil)

`python -X utf8 ton.py <projekt> stand` vergleicht den Fingerabdruck des Drehbuchs mit `drehbuch_hash` in `timeline.json`:

| Lage | stdout | stderr | Exit |
|---|---|---|---|
| gleich | `aktuell` | – | 0 |
| keine `timeline.json` | `keine timeline.json` | – | 0 |
| abweichend, oder `drehbuch_hash` fehlt | – | eine Zeile `veraltet: <Grund>` | 1 |
| eine in `musik` oder `sfx` genannte Datei fehlt | – | `veraltet: Datei aus musik/sfx fehlt: <pfad>` | 1 |

Ein ungültiges Drehbuch (z. B. `fps` 29,97) gibt Exit 1 mit der Meldung von `lade`, ohne `veraltet:`.
Fingerabdruck (`drehbuch_hash`, 16 Hex-Zeichen, sha256 über JSON mit sortierten Schlüsseln): je Segment `id`, `text`, `tts`, `dauer`, `pause_davor`, `stimmung`; aus dem Kopf `vorlauf`, `pause`, `nachlauf`, `fps`, `stimme`, `regie`, `aussprache`, `sprache`, `musik`, `sfx`, `ton`, `ohne_stimme`. Rohwerte aus `drehbuch.json` (fehlend = `null`), außer `regie`: geht als aufgelöster Text ein (Pfad → Dateiinhalt, leer → `regie_standard.txt`), damit eine geänderte Regiedatei die Zeitleiste veraltet. Dazu je gesprochenem Segment (nicht bei `ohne_stimme`) der Take-Hash, also der vollständige gesprochene Auftrag (ein `{titel}` im Regieprofil zählt damit genau dann, wenn er gesprochen wird), und der Inhalts-Hash jeder in `musik` und `sfx` genannten Datei (unter gleichem Namen ersetzt → veraltet). Nicht drin: `szene`, Bildfelder, `budget_usd`, `pruefung`.

## Verarbeitung

- Take: TTS liefert PCM 24 kHz mono; Randstille gekappt (−50 dB, 30/60 ms Rest); FLAC 24 kHz.
- Stimmenkette: soxr auf 48 kHz, Hochpass 80 Hz, Kompressor 2:1 ab −22 dB, 8/30 ms Blenden. Kein Hall, keine Zeitstreckung, kein De-Esser.
- Wortzeiten: lokale CTC-Ausrichtung des `tts`-Texts, Zuordnung zu den Anzeigewörtern per difflib. Jede zusammenhängende Lücke nicht ausgerichteter Wörter wird nach Zeichenzahl zwischen den Nachbarn aufgeteilt (am Segmentende bis zur Take-Dauer); diese Wörter tragen `"interpoliert": true`. Wörter ohne Buchstaben (Ziffern) fallen aus der Ausrichtung und werden interpoliert. Marke = Beginn des folgenden Worts.
- Absenkung: feste Verstärkung je Sprechblock und je Pause (kein pegelabhängiges Ducking); Pausen unter 1,4 s überbrückt; Absenken ab 0,35 s vor dem Sprechbeginn über 0,3 s, Halten 0,2 s, Erholen über 0,8 s, Kosinusrampen in dB.
- Lautheit: Vormischung in Stereo; loudnorm zweimal, `linear=true`, −16 LUFS, Ziel −2,0 dBTP; `measured_I` aus ebur128. Würde die lineare Verstärkung die Spitze über −2 dBTP heben, zuerst Verstärkung + Limiter bei −3 dBFS. Ausgabe 48 kHz Stereo, 24 bit. Kontrolle mit ebur128.
- Untertitel: WebVTT, ein Cue je Satz, über 84 Zeichen am Komma geteilt.

## Dateiformate

**Take-JSON** `takes\<id>.json`:
`{hash, ok, stimme, modell, text, tts, dauer, woerter, wpm, tempo_warnung, versuche: [{versuch, transkript, status, diff, gekuerzt_bei?, datei?}], ausrichtung: [[wort, s, e]], ausrichtung_hash}`. `hash` = 16 Hex-Zeichen über TTS-Modell, Stimme und vollständigen Prompt. `ausrichtung_hash` = `<hash>|<modell>|<hash8 der ausrichtung_schreibweise>`. Bei Fehlschlag nur `{hash, ok: false, versuche}`.

**`timeline.json` / `timeline_vorschau.json`**: wie im Vertrag; `quelle` ist `ton` bzw. `vorschau`, bei `ohne_stimme` im Zusammenbau `lesetext`. Dazu auf oberster Ebene `drehbuch_hash` (siehe „`stand`“) und `stumm`: `true` = Film ohne gesprochenen Text (kein Sprechtext oder `ohne_stimme`), ohne Musik und ohne Geräusche, dann gibt es keine `ton.wav`; sonst `false`, und `zusammenbau` bricht ab, wenn keine neue `ton.wav` entstanden ist (`timeline.json` bleibt dann unverändert). Wörter mit interpolierter Zeit tragen zusätzlich `"interpoliert": true`; bei ausgerichteten Wörtern fehlt das Feld.

**`out\_bau\ton.json`**:
`{hinweis: "Ton gemessen (ebur128, RMS), nicht gehört.", total_s, stumm, interpolierte_woerter: {gesamt, <id>: n}, lautheit (null bei stummem Film): {I_LUFS, LRA_LU, TP_dBTP}, normalisierung: {vorbegrenzer, normalization_type, eingang_I, eingang_TP}, tempo_je_take: {<id>: {wpm, ziel_wpm, abweichung, warnung}}, mischung: null | {abstand_eingestellt_db, abstand_sprache_db, abstand_pause_db, pause_gemessen_s, stimme_rms_db, musik: {datei, einsatz_s, abstand_db, pause_abstand_db, ausblende_s, bereiche: [{art, von, bis, verstaerkung_db}]}, sfx: [{datei, start_s, pegel_unter_stimme_db, unter_sprache}]}, kosten_usd: {gesamt, belegt, geschaetzt, aufrufe}, warnungen: []}`.
Abstand = RMS der Stimme über die gesprochenen Segmente minus RMS des Betts über dieselben Stellen (bzw. über die Pausen nach dem Erholen, ohne Ausblende).

**`kosten.jsonl`**: je Sendeversuch eine Zeile `{t, id, model, kind (tts|stt|chat|music|image), status (reserviert|abgeschlossen|unklar|http_<code>), reserviert_usd, gen_id, cost_usd (null = unbekannt), note, fehler?}`. Zeilen älterer Stände ohne `status` werden weiter gelesen.

**`assets\musik\pruefung.json`**: je Datei `{transkripte: {"<modell>|<sprache>": text}, verdacht_stimme, bestaetigt_stimme, hinweis}`. `verdacht_stimme` = irgendein Modell hörte Wörter; `bestaetigt_stimme` = zwei verschiedene Modelle hörten Wörter.

## Schlüssel

Reihenfolge: Umgebungsvariable `OPENROUTER_API_KEY`, Datei aus `OPENROUTER_SECRETS_FILE`, erste `.secrets\.env.txt` oberhalb des Projektordners (Zeile `OPENROUTER_API_KEY=`). Gelesen erst, wenn ein Aufruf das Budget passiert hat; nie ausgegeben. Geschwärzt wird an einer Stelle (`orc.Client._saeubern`): jede Antwort (JSON, Kopfzeilen, Stream-Stücke) und jede Fehlermeldung, bevor etwas davon in `kosten.jsonl`, ein Take-JSON oder auf die Konsole geht. `OPENROUTER_BASE_URL` und `ORC_PAUSE_S` dienen den Tests.

## Tests

`python -X utf8 -m unittest discover -s kit\tests -p "test_ton_*.py"` (offline; der Zusammenbau-Test braucht `C:\Python314\python.exe` und die Kurs-Takes, sonst überspringt er sich; `TON_TEST_TAKES`, `TON_TEST_PY312`, `TON_TEST_PY314`, `TON_TEST_TMP` überschreiben die Pfade; `TON_TEST_TON_DIR` lenkt die Tests auf einen anderen Stand von `kit\ton`, um sie gegen einen alten Stand rot zu zeigen).

## Live gelaufen (erster echter Film, 11.12.2026, deutsch und englisch)

`ton.py takes` (TTS und Transkription, 17 Aufnahmen), `musik.py erzeuge` (3 Varianten), `musik.py pruefe` (Whisper und Deepgram Nova-3), `zusammenbau` mit Musikbett, das Ausrichtungsmodell für `de` und für `en`. 52 Versuche in zwei Projekten, 0,30 USD, kein unklarer Versuch, kein HTTP-Fehler; der Zuwachs am Schlüssel stimmte auf unter 0,001 USD mit den Protokollen überein. Beobachtet:

- Das Musikmodell liefert MP3 (44,1 kHz, 192 kbit/s) unter dem Namen `.wav`. `zusammenbau` liest es trotzdem; Endung und Inhalt passen nicht zusammen.
- Musik kostete 0,08 USD je Variante (reserviert 0,15), Länge 60 bis 65 s bei angefragten 60 s. Deepgram kostet 0,0043 bis 0,0047 USD je Aufruf, knapp unter der Reservierung von 0,005; Whisper 0,00005 bis 0,0005.
- Zwei von drei Musikvarianten enthielten Stimmen, die beide Modelle hörten; bei der dritten hörte nur Whisper Wörter (Verdacht, nicht bestätigt).
- Die Stimmungsangabe steuert das Tempo nicht verlässlich (133 bis 190 Wörter je Minute bei Ziel 145); eine Tempo-Steuerung hat der Baukasten nicht (siehe `references\ton.md`, „Stimme“).
- Im Musikbett lag der Pegel in Sprechpausen 2 bis 4 dB unter der Stimme statt der eingestellten 5 (`pause_abstand_db`), ohne Warnung.
- Das englische Ausrichtungsmodell lud offline aus dem Cache (nur Konfiguration und `model.safetensors` nötig) und richtete 121 Wörter ohne Interpolation aus.
- `orc._bezahlt` wiederholt nach einem unklaren Versuch von selbst (bis 3 Versuche, jeder mit eigener Zeile und Grenzprüfung). Wer nach dem ersten unklaren Versuch anhalten will, setzt `ton.versuche` nicht dafür ein; das regelt nur das Budget. Kam im Lauf nicht vor.
- Für die Transkription der fertigen Mischung gibt es keinen Befehl; im Projekt war es ein Skript von 40 Zeilen um `orc.Client.stt`.

## Nicht live gelaufen (nur gegen eine HTTP-Attrappe geprüft)

- `orc.Client.chat` gegen den echten OpenRouter-Dienst.
- Der Überhang-Schnitt in `ton.py takes` (kein Take sprach über den Text hinaus).
- `bilder.py erzeuge` (Bildmodell, Antwortform `images[0].image_url`).
- `stimmproben.py`.
- `musik.py analyse` und `musik.py schnitt` an echter Musik; `bilder.py freistellen` nur an einem synthetischen Motiv.
