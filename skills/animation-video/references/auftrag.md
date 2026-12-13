# Auftrag, Budget, Fakten, Recht, Abgabe

Lies das in Phase 0 und noch einmal vor der Abgabe. Hier steht, was vor dem ersten Bild geklärt sein muss und wie ein Auftrag an einen Agenten aussieht, der den Film allein baut.

## Der Brief

Ein Film beginnt mit einer Seite `brief.md` im Projekt. Fehlt eine Angabe und blockiert sie nicht, triff eine Annahme und schreib sie als Annahme hinein; Lukas korrigiert am Schlüsselbild-Bogen billiger als im Gespräch davor.

| Feld | Inhalt |
|---|---|
| Der eine Gedanke | Ein Satz, den der Zuschauer danach wiedergeben kann |
| Publikum und Ort | Wer sieht es wo (Website-Kopf, LinkedIn, Kursplattform, Präsentation), mit oder ohne Ton |
| Betriebsart | Einzelstück oder Serie; bei Serie der geltende Beschluss mit Datum |
| Länge und Format | Sekunden, Seitenverhältnis, Bildrate; Hochformat ist ein eigener Bau |
| Ton | Stimme ja oder nein, Sprache, Musik ja oder nein |
| KI-Hinweis im Bild | Nein, außer Lukas wünscht ihn; dann Wortlaut und Dauer |
| Material | Logos, Screenshots, Fotos, Texte, die Lukas liefert; was fehlt |
| Fakten | Welche Aussagen der Film trifft und woher sie stammen |
| Budget | Bezahlte Aufrufe: Betrag, wofür, von wem freigegeben |
| Abgabe | Was am Ende existiert (siehe unten) und wer abnimmt |

## Budget und Freigabe

Stumme Vorschau, Standbilder, Bögen und der Render kosten nichts. Stimme, Musik und generierte Bilder laufen über OpenRouter und sind bezahlt.

- Bezahlte Aufrufe erst nach Lukas' Go mit Aufgabe und Betrag. Ein Go gilt für das genannte Projekt; ändert sich Umfang oder Betrag, neu fragen. Bis dahin entsteht alles, was ohne geht: Drehbuch, Look, Bewegung mit geschätzten Zeiten.
- Die Budgetschranke des Baukastens bekommt den freigegebenen Betrag als Stoppgrenze: Sie startet keinen Aufruf mehr, dessen erwarteter Preis darüber führt, ist aber kein harter Deckel (Einzelheiten und Richtwerte in `ton.md`, „Kosten“). Im Go deshalb etwas Luft unter dem Betrag lassen, den Lukas höchstens zahlen will.
- Der Schlüssel wird nie gelesen, ausgegeben oder in eine Projektdatei geschrieben; die Werkzeuge lösen ihn selbst auf (Skill `openrouter`). Nach einem Projekt mit eigens ausgegebenem Schlüssel Lukas ans Rotieren erinnern.
- Was an einen bezahlten Dienst geht, verlässt den Rechner: keine Inhalte aus Lokal-only-Projekten in Prompts für Stimme, Musik oder Bilder.

## Fakten und Quellen

Ein Werbefilm behauptet etwas. In jedem der eigenen Werbevideos fand der Faktencheck Aussagen, die weiter gingen als ihre Quelle.

- `quellen.md` im Projekt: je Aussage das wörtliche Zitat der Quelle, die Fundstelle (Datei und Zeile oder Adresse mit Abrufdatum) und der Satz, der im Film daraus wird.
- Geprüft wird der gerenderte Text, nicht der geplante: Bildtexte aus dem Code ziehen, Sprechtext aus dem Transkript der fertigen Mischung.
- Superlative, Garantien, Zahlen und Vergleiche („der schnellste“, „immer“, „spart 40 %“) brauchen eine Quelle oder werden gestrichen. Zahlen aus Kundenprojekten nur mit Freigabe des Kunden.
- Allaussagen sind Behauptungen: „jedes“, „alles“, „nur“, „Bild für Bild“ je einzeln gegen die Ausnahmen prüfen, die die Quelle selbst nennt. Warum: Im Erklärfilm zum Skill hielten vier solche Sätze dem eigenen Faktencheck des bauenden Agenten stand und fielen erst der Gegenprüfung auf („Jedes Bild hängt an einem Wort“, obwohl der Vertrag Ausnahmen nennt; 11.12.2026).
- Was das Bild anzeigt, ist auch eine Aussage. Eine Anzeige (Haken, grüner Wert, Zähler) wechselt erst, wenn das Bild den Zustand zeigt; Zahlen im Bild werden aus dem berechnet, was zu sehen ist, und so, wie die Quelle misst; ein Rechenbeispiel ist als Beispiel beschriftet und geht auf. Warum: Im selben Film stand „Überlappung 0 px“ grün, während die Zeilen noch übereinanderlagen, und ein Aufruf prallte an einer Grenze ab, in die er rechnerisch gepasst hätte.
- Den Faktencheck macht eine andere Modellfamilie als die, die den Text geschrieben hat.
- Eigennamen, Produktnamen und Preise gegen die aktuelle Fassung der Website oder des Angebots prüfen, nicht gegen die Erinnerung.
- Offene Tatsachenfragen bleiben in der Abgabe als offen stehen.

## Recht

Das hier ist eine Merkliste und keine Rechtsberatung; was unklar ist, geht als offene Frage an Lukas.

- **KI-Hinweis**: Ins Bild kommt ein Hinweis auf KI-Erzeugung („Stimme und Musik KI-generiert“ und Ähnliches) nur, wenn Lukas oder der Auftrag ihn verlangt; ohne diesen Wunsch bleiben `ki_hinweis` im Drehbuchkopf und `stimme` im Serien-Abspann leer (Lukas, 11.12.2026; ersetzt die Regel vom 07.12., den Hinweis bis zur Klärung immer einzuplanen). Ob ein Film mit KI-Stimme oder generierten Bildern einen Hinweis tragen muss, hängt von Inhalt, Plattform und Rechtslage zum Zeitpunkt der Veröffentlichung ab und ist für die eigenen Filme nicht geklärt: Die Frage steht deshalb bei jedem Film ohne Hinweis als offener Punkt für Lukas in der Abgabe. Die Kennzeichnung beim Hochladen (Schalter der Plattform, Beschreibungstext) ist davon getrennt und Lukas' Sache.
- **Stimme**: keine Nachahmung einer bestimmten Person. Die Nutzungsbedingungen des Stimmmodells für kommerzielle Nutzung vor dem ersten Kundenfilm nachlesen.
- **Musik**: generierte Musik darf keine erkennbare Vorlage nachbilden; im Prompt keine Künstler- oder Titelnamen. Lizenzmusik nur mit Nachweis im Projekt.
- **Bilder**: keine realen Personen, keine fremden Marken und Logos, keine Stilvorgabe „wie Künstler X“. Fotos von Menschen nur mit deren Einwilligung.
- **Schriften und Bibliotheken**: Eine Schriftdatei kommt nur mit ihrer Lizenzdatei ins Projekt. Freie Schriften samt `OFL.txt` bringt das Kit mit (`kit\schriften`, von `neu` nach `assets\fonts` kopiert; 10.12.2026). Braucht der Film eine andere Schrift und liegt für sie keine Lizenzdatei vor, nimm eine aus dem Kit oder eine Systemschrift und melde die Schriftwahl als offenen Punkt, statt eine Datei ohne Lizenz aus einem anderen Projekt zu kopieren (so geschehen im Praxistest, 06.12.2026). Lizenzen von Bibliotheken siehe `render.md`.
- **Fremder Code und fremde Prompts** als Vorbild: Methode übernehmen, Text nicht.

## Was zur Abgabe gehört

- Master-MP4 und Web-Fassung, bei Bedarf eine Fassung ohne Musik und Untertitel als Datei.
- Vorschaubild (das erste Bild oder ein gewähltes).
- Lieferschein nach `pruefung.md` (gemessen, an Bildern angesehen, von niemandem geprüft).
- Kostenprotokoll mit Summe und gekennzeichneten Schätzungen.
- `quellen.md`.
- Die Liste für Lukas: was er hören und im Lauf sehen soll, welche Entscheidungen offen sind.
- Das Projekt selbst bleibt baubar: Ein Befehl erzeugt den Film neu, ohne bezahlte Aufrufe, solange Text und Stimme gleich bleiben.

Veröffentlichen, hochladen und versenden macht Lukas oder gibt es ausdrücklich frei.

## Auftrag an einen Agenten, der den Film allein baut

Der Vorbildfilm entstand aus einem einzigen langen Auftrag an ein Modell, das dann stundenlang allein arbeitete. Was daran trug, war die Form des Auftrags, und die lässt sich übernehmen. Ein solcher Auftrag enthält, in eigenen Worten für den jeweiligen Film:

1. **Ziel und Anspruch**: der eine Gedanke, das Publikum, und der Satz, dass ein gestalteter Film verlangt ist und animierte Folien durchfallen.
2. **Den Skill als Pflichtlektüre**: `animation-video` laden, Phasen und Tore einhalten.
3. **Den Brief** mit allen Feldern oben, Annahmen als Annahmen markiert.
4. **Feste Grenzen**: Projektordner, Budget mit Betrag, was nie geschieht (veröffentlichen, löschen, Schlüssel ausgeben, fremde Ordner ändern).
5. **Entscheidungsfreiheit**: Der Agent entscheidet Gestaltung selbst und begründet sie im Projekt; er fragt nur, wenn ein Tor Lukas verlangt (Look bei Kundenfilmen, bezahlte Aufrufe über dem Budget).
6. **Arbeitsweise**: früh rendern und ansehen; Notizen als Dateien im Projekt, damit ein langer Lauf den Faden nicht verliert; Prüfer ohne Vorwissen vor der Abgabe.
7. **Endzustand**: die Abgabeliste oben, an einem festen Ort.

Parallel arbeiten lohnt bei Material und Prüfung (Bilder erzeugen, Faktencheck, frische Augen) und selten beim Bild selbst: Mehrere Agenten an Szenen desselben Films brauchen einen abgenommenen Look, gemeinsame Bausteine und getrennte Dateien, sonst entstehen fünf Filme in einem. Bezahlte Aufrufe laufen nacheinander.
