---
name: animation-video
description: "Load before building a video or animation as code (HTML/JS scenes rendered frame by frame in headless Chromium, FFmpeg, AI voice, music): promo film, explainer, course lesson, short motion clip. Also before revising or reviewing one."
---

# Video und Animation als Code

Ein Film entsteht hier als Programm: Szenen in HTML, CSS, SVG und Canvas, Bild für Bild in Headless-Chromium gerendert, FFmpeg kodiert und mischt, dazu KI-Stimme und nach Bedarf Musik und generierte Bilder. Kein Videomodell, kein Schnittprogramm. Der Skill bringt den Baukasten (`kit\`), das Handwerk (`references\`) und die Lehren aus sechs eigenen Filmen und der Auswertung fremder Projekte (Stand 06.12.2026).

Die Technik war in den eigenen Filmen nie das Problem. Schwach waren sie dort, wo niemand gemessen und niemand hingesehen hat: Bewegung, Rhythmus, Komposition. Deshalb gilt für jeden Film: erst die Idee und die **Reads**, dann Schlüsselbilder, dann Bewegung, und nach jedem Schritt ansehen.

## Erst prüfen, ob es das richtige Werkzeug ist

- Gefilmtes Material, Fotorealismus oder ein Videomodell: Skill `agent-orchestration`, dort die Referenz zu Bild- und Videoerzeugung.
- Räumliche 3D-Szenen: Skill `threejs-3d`; der Render-Vertrag unten gilt dort genauso.
- Eine interaktive Seite, die im Browser bleibt und nie MP4 wird: normales Frontend, dieser Skill nur für `references\bewegung.md`.

## Zwei Betriebsarten

- **Einzelstück** (Werbefilm, Erklärfilm, Clip von 10 bis 90 s): freie Szenen als Code, eigene Bildwelt, Musikbett, Kamera, Übergänge mit Idee. Der Aufwand steckt in Gestaltung und Prüfschleife.
- **Serie** (Kurslektionen, 2 bis 5 min, viele Stück): Drehbuch-JSON mit festen Szenenarten, nur Stimme. Der Aufwand steckt in der ersten Folge; ihr Look wird von Lukas abgenommen, bevor die zweite entsteht (die erste, dunkle Kursfassung fiel durch, 29.11.2026).

## Der Vertrag

Diese sieben Punkte gelten in jedem Film. Die meisten prüft der Baukasten; wo er es nicht kann, steht es dabei.

1. **Jedes Bild ist eine reine Funktion der Zeit.** `renderFrame(t)` setzt den ganzen Zustand; kein Zustand zwischen Bildern, keine CSS-Animationen oder -Transitions, kein ungeseedeter Zufall, keine Echtzeit-Uhr. Warum: Die Abschnitte werden parallel und Bilder außer der Reihe gerendert; was vom Vorbild abhängt, fehlt im MP4, obwohl es im Standbild da war.
2. **Der Ton ist die Uhr.** Erst die fertige Stimme, daraus Wortzeiten, dann hängt jedes Bildereignis an einer **Marke** im Sprechtext. Bei Filmen ohne Stimme ist der Lesetext die Uhr (Kopffeld `ohne_stimme`, die Zeitleiste kommt aus der Schätzung, Pausen strecken die Lesezeit), bei reinen Musikfilmen das Beat Sheet. Sekundenzahlen im Szenencode sind die Ausnahme. Warum: Eine neue Aufnahme verschiebt alles; mit Marken wandert das Bild mit.
3. **Die Filmlänge wird an genau einer Stelle berechnet** (die Zeitleiste). Bild, Ton und Untertitel lesen sie.
4. **Gestaltung vor Menge.** Kein Szenencode vor Storyboard mit Reads, kein Vollrender vor geprüften Schlüsselbildern, keine zweite Folge vor abgenommener erster.
5. **Ansehen ist Pflicht, und zwar das Richtige.** Bögen für Komposition, Streifen für Bewegung, das fertige MP4 für alles, was nur im Lauf auffällt. Was nur ein Mensch beurteilen kann (Klang, Aussprache einmaliger Namen, Tempo-Gefühl, Ruckeln), steht als offener Punkt in der Abgabe und wird nicht als geprüft gemeldet.
6. **Messen schlägt Urteilen.** Lautheit, Wortlaut der Takes, Lesezeit, Überlappung und Ränder misst der Baukasten; die Aussprache von Namen, die mehrfach vorkommen, misst ein eigenes Skript im Projekt (`references\ton.md`). KI-Hör- und Sichtprüfer liefern Hinweise, nie die Freigabe (dieselbe Mischung bekam 6,5 und 9,8 von 10; ein Prüfer meldete behobene Mängel, die es nicht gab).
7. **Bezahltes nur im freigegebenen Budget.** Stimme, Transkription, Musik und Bilder laufen über OpenRouter und sind Tier 1 nach `agent-orchestration`: Go von Lukas mit Betrag, Stoppgrenze im Drehbuch, eigenes Kostenprotokoll je Projekt.

## Ablauf

Jede Phase endet an einem Tor. Erst wenn es erfüllt ist, beginnt die nächste; die Phasen danach sind bis dahin uninteressant.

| Phase | Was entsteht | Tor | Lesen |
|---|---|---|---|
| 0 Auftrag | Brief: Zweck, Publikum, Länge, Format, Sprache, Quellen, Grenzen, Budget, Abgabe | Jede Zeile des Briefs ist gefüllt oder als offene Frage an Lukas benannt | `references\auftrag.md` |
| 1 Werkbank | Projektordner aus dem Baukasten; der Beispielfilm der Vorlage ist gebaut | `film.py bild` läuft auf diesem Rechner durch, das MP4 liegt da | `kit\LIESMICH.md` |
| 2 Idee und Drehbuch | Ein Gedanke, drei Storylines in Worten, eine gewählt; Storyboard mit Reads je Einstellung; Sprechtext | Jede Einstellung hat ihre Reads mit Dauer; kein Read überlappt einen anderen; jede Sachaussage hat ihre Quelle | `references\story.md` |
| 3 Look und Schlüsselbilder | `stil.css`, Bildwelt, je Marke der gesetzte Zustand als statisches Bild (die Bögen von `vorschau` zeigen ein Bild je Marke) | Bögen angesehen; Seitenprüfung grün; in Handybreite lesbar. Bei Serie und bei jedem Film für Dritte: Lukas hat den Look gesehen | `references\bild.md` |
| 4 Ton | Vorschau mit geschätzten Zeiten, dann Takes, Zeitleiste, Mischung | Jeder Take Wort für Wort gleich dem Skript; Namen, die mehrfach vorkommen, gemessen oder als Hörpunkt für Lukas notiert; Musik ohne Stimmen; Lautheit im Ziel. Film ohne Stimme: Zeitleiste aus dem Lesetext steht | `references\ton.md` |
| 5 Bewegung | Szenen an Marken, Ein- und Ausstiege, Übergänge, Kamera | Jede Einstellung hat ihren Streifen; jeder Übergang hat eine sichtbare Ursache; die Liste „Woran man Generiertes erkennt“ ist abgehakt | `references\bewegung.md` |
| 6 Prüfschleife | Befundliste, Korrekturen, Gegenprüfung | Keine offenen P0 und P1; frische Augen und eine andere Modellfamilie haben geprüft; Lieferschein geschrieben | `references\pruefung.md` |
| 7 Abgabe | Master, Web-Fassung, Untertitel, Skript, Quellen, Kosten, Bericht | Endprüfung am fertigen MP4 grün; offene Hör- und Sehpunkte für Lukas als Liste mit Zeitstempel | `references\auftrag.md` |

Vor Phase 4 kostet nichts Geld. Die Vorschau mit geschätzten Zeiten reicht, um Drehbuch, Look und die meiste Bewegung zu bauen; die Stimme kommt, wenn das Drehbuch steht.

Für das Lernen eines neuen Looks oder einer neuen Machart gilt der Zehn-Sekunden-Test: ein Satz, drei Schlüsselbilder, fertig gerendert und angesehen, bevor der ganze Film geplant wird.

## Was wann zu lesen ist

| Aufgabe | Datei |
|---|---|
| Befehle, Drehbuchformat, Funktionen des Motors, Prüfungen und Schwellen | `kit\LIESMICH.md`, `kit\ton\LIESMICH-TON.md` |
| Auftrag klären, Budget, Fakten und Quellen, Recht und KI-Hinweis, Abgabe, Auftrag an einen autonomen Lauf | `references\auftrag.md` |
| Idee, Dramaturgie, Reads, Storyboard, Sprechtext | `references\story.md` |
| Farbe, Schrift, Komposition, Ränder, generierte Bilder, Formate | `references\bild.md` |
| Easing, Dauern, Staffelung, Übergänge, Kamera, Text in Bewegung, typische Schwächen | `references\bewegung.md` |
| Stimme, Aussprache, Wortzeiten, Musik, Geräusche, Mischung | `references\ton.md` |
| Fallen beim Rendern, Determinismus, Encoder, fremde Frameworks | `references\render.md` |
| Bögen, Streifen, Befundliste, Gegenprüfung, was nur ein Mensch prüfen kann | `references\pruefung.md` |

## Fertig heißt

- Die Endprüfung des Baukastens ist am fertigen MP4 grün, und ihr Bericht liegt bei.
- Der Lieferschein trennt drei Dinge: gemessen, an Bildern angesehen, von niemandem geprüft.
- Bei Lukas liegt eine Liste der Stellen, die er hören oder im Lauf sehen muss, mit Zeitstempel. Ohne sie ist der Film gebaut, aber nicht abgenommen.
- Nichts ist veröffentlicht oder verschickt; das entscheidet Lukas.
