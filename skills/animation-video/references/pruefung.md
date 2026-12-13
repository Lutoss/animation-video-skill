# Prüfen

Lies das vor dem ersten vollständigen Render und vor jeder Abgabe. Die Prüfschleife ist der Ort, an dem aus einem korrekten Film ein guter wird: Die eigenen Werbevideos brauchten 5 bis 11 Runden, fast alle wegen Bildmängeln, und einzelne Fehler überlebten trotzdem.

## Drei Arten zu prüfen finden drei Arten von Fehlern

| Prüfung | Findet | Findet nicht |
|---|---|---|
| Maschinell (Seitenprüfung, Endprüfung) | Text außerhalb, Überlappung, zu kleine oder falsche Schrift, zu kurze Lesezeit, Leerlauf, falsche Länge, Lautheit, Nahtstellen | Ob das Bild gut aussieht |
| Bilder ansehen (Bögen, Streifen, Ausschnitte) | Komposition, Reste, Verdeckungen, Kontrast, Stilbrüche, Form einer Bewegung | Tempo-Gefühl, Ruckeln, Klang |
| Der laufende Film (nur ein Mensch) | Ruckeln, Bewegungsstöße, Rhythmus, Stimme, Mischung, Gesamtwirkung | |

In fremden Projekten war ein Element im Browser und im Standbild sichtbar und fehlte im MP4; ein Ruckler überstand alle Standbilder und Messungen und fiel erst beim Abspielen auf. Deshalb: Bilder für die Endabnahme kommen aus dem fertigen MP4, und der laufende Film geht immer an Lukas.

## Drei Zoomstufen beim Ansehen

1. **Bogen** (viele kleine Bilder): die Form des Ganzen. Je Einstellung der Beginn, die Mitte der Bewegung, der gesetzte Zustand, das Ende. Fragen: Hat jedes Bild einen Schwerpunkt? Wechseln die Kompositionen? Trägt das Motiv durch?
2. **Streifen** (jedes Bild eines Moments): jede Naht von etwa 0,2 Sekunden davor bis 0,2 Sekunden danach, und jede Schlüsselbewegung. Fragen: Wie viele Bilder dauert die Bewegung? Ist jedes Zwischenbild geordnet? Bleibt etwas von der alten Szene stehen? Blitzt eine Kante?
3. **Ausschnitt** (volle Auflösung): Schriftkanten, Bildränder, Texturen, alles, was im Bogen verdächtig aussah.

Dazu der Bogen in Handybreite: Was dort nicht lesbar ist, ist zu klein.

Lies jede Kachel gegen den Read ihrer Einstellung aus dem Storyboard: Zeigt das Bild, was der Zuschauer hier verstehen soll? Im Praxistest lag ein Ball, der springen sollte, in jedem Bild am Boden; die Seitenprüfung war grün, aufgefallen ist es nur beim Vergleich mit dem Read (06.12.2026).

Was die Seitenprüfung nicht sieht (Inhalt in einem Canvas, Fehler von einem Bild Dauer je nach Abtastung, Farbkontrast), steht in `kit\LIESMICH.md` unter „Prüfungen“ und im Bericht unter „von niemandem geprüft“. Grün heißt: Die genannten Fehlerklassen kamen an den geprüften Zeitpunkten nicht vor.

Bilder einzeln oder in kleinen Gruppen lesen. Eine Sammelanfrage mit vielen verkleinerten Bildern führte zu erfundenen Befunden.

## Wonach du suchst

Die Fehler, die in den eigenen Filmen wirklich auftraten:

- Ebenen der vorigen Szene bleiben nach dem Übergang sichtbar; ein Streifen der alten Seite am Rand.
- Ein Element verdeckt Text oder ein anderes Element; ein halb verdecktes Wort.
- Überschriften und Karten überlappen; Beschriftung am falschen Objekt.
- Text klebt am Rand oder ist angeschnitten, besonders nach einer Kamerafahrt.
- Dreizeiliger Umbruch, wo zwei Zeilen geplant waren.
- Helle Kante oder Blitzer an einem dunklen Element.
- Text mitten im Einblenden unscharf oder halb, genau im Moment, in dem er gelesen werden soll.
- Kleine, kontrastarme Beschriftungen in Ecken; Lichtpunkte oder Linien hinter Schrift.
- Mehrere Bilder lang ein einzelnes Element in einer sonst leeren Fläche.
- Ein Foto, das wie aus einem anderen Film aussieht.
- Eine Linie, die stumpf endet oder durch eine Beschriftung läuft.
- Ein Zeichen, das ungewollt wie ein belastetes Symbol aussieht.

Danach die Liste „Woran man Generiertes erkennt“ aus `bewegung.md`.

## Befunde festhalten

Ein Befund ist eine Zeile:

`t=12,4 · rechte Karte · Titel überdeckt Chip „Vertrieb“ → Karte 40 px nach unten`

Rang: **P0** falsch oder kaputt (falsche Aussage, fehlendes Element, unlesbarer Text), **P1** stört jeden Zuschauer (Überlappung, Rest, Leerlauf, Aussprache), **P2** Feinschliff. P0 und P1 werden behoben, P2 nach Aufwand. Keine Schulnoten: Eine Zahl sagt nicht, was zu ändern ist.

Nach jeder Korrektur die Nachbarn der geänderten Stelle neu ansehen: Was verschoben wurde, kann jetzt etwas anderes verdecken.

## Frische Augen

Wer gebaut hat, sieht, was er gemeint hat. Deshalb, bevor der Film zu Lukas geht:

1. **Ein Prüfer ohne Vorwissen**: ein Subagent, der nur Storyboard, Sprechtext und die Bögen und Streifen bekommt, nicht den Code und nicht die Liste dessen, was schon behoben ist. Auftrag: Befunde im Format oben, plus die Antwort auf die Frage, was der Film sagt. Stimmt die Antwort nicht mit dem einen Gedanken überein, ist das der wichtigste Befund. Dem Prüfer keine vermuteten Mängel vorgeben; ein Prüfer, dem eine Schnittstelle genannt wurde, „fand“ dort einen Knackser.
2. **Faktencheck getrennt davon**: Bildtexte aus dem Code und das Transkript der fertigen Mischung gegen die Quellenliste. In jedem der Werbevideos fand dieser Check Aussagen, die weiter gingen als die Quelle.
3. **Eine andere Modellfamilie**: nach `agent-orchestration` prüft Codex, was Claude gebaut hat, und umgekehrt. Sie prüft Code und Vertrag (reine Funktion der Zeit, Marken statt Sekunden, Budgetschranke) und liest die Bögen selbst.

Selbstberichte von Agenten sind kein Beleg. Jede Behauptung eines Prüfers wird am Bild oder an der Messung nachvollzogen, bevor umgebaut wird.

## Was Lukas prüft

Der laufende Film mit Ton geht an Lukas zusammen mit einer kurzen Liste: was er hören soll (Namen mit Zeitstempel, Stimme, Musik, Mischung), was er im Lauf sehen soll (Stellen, an denen die Bewegung nur an Streifen beurteilt wurde), und welche Entscheidungen offen sind. Sind es drei oder mehr Punkte oder gehören Bilder dazu, kommt alles in ein Antwort-Artefakt mit eingebetteten Standbildern und Antwortfeldern.

Seine Antworten kommen mit Begründung ins Projekt. Was er an Bewegung oder Look bemängelt, wird als Regel mit einem Satz Warum in diesen Skill eingetragen.

## Lieferschein

Zu jeder Abgabe gehört ein Abschnitt mit drei Listen:

- **Gemessen**: mit Werten (Länge, Format, Lautheit, Spitzenpegel, Wortlaut der Mischung gegen das Skript, geeichte Aussprache, Quellen, Seitenprüfung).
- **An Bildern angesehen**: welche Bögen und Streifen, von wem, mit welchem Ergebnis.
- **Von niemandem geprüft**: Klang, Bewegung im Lauf, alles, was offen blieb.
