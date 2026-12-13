# Idee, Dramaturgie, Drehbuch

Lies das, bevor du eine Szene planst. Die häufigste Kritik an agentengebauten Filmen betrifft nicht die Technik: Der Film sieht fertig aus und sagt wenig, wirkt wie ein Schulungsvideo aus der Konserve, und alles läuft in einem einzigen zügigen Tempo, sodass Momente vorbei sind, bevor man sie versteht (Reddit-Thread zum Vorbildfilm 09/2026; ClaudeAnimationBase, Animation Guide).

## Ein Gedanke

Schreib in einem Satz auf, was der Zuschauer nach dem Film denken oder tun soll. Alles, was diesem Satz nicht dient, kommt nicht hinein. Ein Film von 60 Sekunden trägt einen Gedanken, eine Lektion von vier Minuten ein bis drei Begriffe und eine Faustregel.

## Drei Storylines, bevor eine gebaut wird

Schreib drei wirklich verschiedene Wege zum selben Gedanken in je drei bis fünf Sätzen auf (anderer Einstieg, andere Bildwelt, anderer Schluss), wähle einen und halte fest, warum. Warum: Der erste Einfall eines Modells ist der Durchschnitt aller ähnlichen Filme; erst der Vergleich macht sichtbar, was daran austauschbar ist.

Benenne dabei die Standardlösungen, die dieser Film nicht benutzt, zum Beispiel: Aufzählung mit drei Kacheln, Glühbirne für die Idee, Zahnräder für den Prozess, Titel fliegt von unten herein, Abschluss mit Logo auf weißem Grund. Nach dem ersten Render prüfst du, welche davon trotzdem im Film stehen.

## Bausteine eines kurzen Films

Richtwerte für 30 bis 60 Sekunden (HyperFrames, `story.md`):

| Teil | Anteil | Aufgabe |
|---|---|---|
| Einstieg | rund 8 % | Eine Frage, eine Behauptung oder ein Bild, das sofort etwas will. Das erste Bild ist das Vorschaubild: nie leer, nie nur Logo. |
| Spannung | rund 12 % | Das Problem so konkret, dass der Zuschauer es wiedererkennt. |
| Wendung | rund 8 % | Der eine Gedanke. |
| Beleg | rund 40 % | Wie es geht, in zwei bis vier Schritten. |
| Auflösung | rund 20 % | Das Ergebnis; liegt bei 60 bis 80 % der Laufzeit. |
| Schluss | rund 8 % | Eine Zeile, die bleibt, und die Endkarte mit zwei bis drei Sekunden Stand. |

Das Ende reimt sich auf den Anfang (dasselbe Bild verwandelt, dieselbe Frage beantwortet). Ein Motiv trägt durch den ganzen Film: ein Gegenstand, eine Linie, eine Figur, die sich entwickelt. In den eigenen Filmen waren der Fragezettel (Video A) und das Flechtband (Video C) die Stellen, an denen der Film wie ein Stück wirkte und nicht wie Folien.

Plane die Länge mit Luft: 50 bis 55 Sekunden, wenn 60 die Grenze ist.

## Reads

Ein **Read** ist eine Sache, die der Zuschauer verstehen muss: ein Wort lesen, einen Gegenstand erkennen, eine Veränderung bemerken, eine Ursache mit ihrer Wirkung verbinden. Reads sind die Einheit, in der ein Film geplant wird.

- Schreib je Einstellung die Reads in der Reihenfolge auf, in der sie passieren, jeden mit Beginn und Ende.
- Zwei wichtige Reads laufen nie gleichzeitig. Erst die Ursache, dann die Reaktion.
- Bewegung darf schnell sein, Bedeutung wird gehalten: Nach jedem Read bleibt das Bild so lange ruhig, wie man zum Verstehen braucht. Für Text gilt die Lesezeit `0,5 s + 0,3 s je Wort`; die letzte Zeile eines Films steht mindestens 2 Sekunden.
- Zähle nach: Ein Beispiel aus dem Animation Guide packte sieben Reads in 1,3 Sekunden; verständlich wurde die Stelle erst mit rund 4 Sekunden.

## Storyboard

Eine Textdatei oder Tabelle, eine Zeile je Einstellung:

| Feld | Inhalt |
|---|---|
| Marke | Das gesprochene Wort (oder der Takt), an dem die Einstellung beginnt |
| Bild | Was zu sehen ist, als Beschreibung des gesetzten Zustands |
| Reads | Nummeriert, mit Dauer |
| Bewegung | Was sich bewegt und warum; was ruhig bleibt |
| Übergang hinein | Art und sichtbare Ursache (siehe `bewegung.md`) |
| Ton | Sprechtext der Einstellung, Musik, Geräusch mit Ursache im Bild |

In jeder Einstellung passiert etwas. Eine Einstellung dauert im Mittel 1,8 bis 4 Sekunden; eine einzelne Behandlung trägt nach etwa 6 Sekunden nicht mehr, dann braucht das Bild eine neue Information oder einen neuen Ausschnitt.

Bei der Serie ersetzt das Drehbuch-JSON das Storyboard; die Reads stehen dort als Marken im Sprechtext.

## Sprechtext

- Tempo für die Planung: rund 145 Wörter je Minute, also etwa 2,4 Wörter je Sekunde. 55 Sekunden tragen 95 bis 115 Wörter.
- Jede Zeile besteht den Löschtest: Fehlt sie, fehlt etwas.
- Der Bildtext wiederholt den gesprochenen Satz nicht wörtlich; er zeigt das eine Wort, die Zahl oder das Bild, das der Satz meint. Zahl und Pointe erscheinen mit ihrem gesprochenen Wort, nie am Satzanfang davor (in der Probelektion stand die Pointe bis zu 6,5 Sekunden zu früh im Bild).
- Eigennamen mit unsicherer Aussprache stehen am Satzende vor einer Pause, oder nur im Bild (Begründung in `ton.md`).
- Sätze so bauen, dass Takes von 30 bis 60 Wörtern entstehen; kein Segment unter etwa 12 Wörtern.
- Zahlen im Sprechtext ausschreiben.
- Eine KI-Stimme spricht nicht in der Ich-Form einer echten Person und gibt sich nicht als sie aus.

## Film ohne Stimme

Ohne Stimme muss das Bild die Erklärung tragen; der Text benennt nur, was man gerade gesehen hat.

- **Abdecktest**: Denk dir im Bogen alle Sätze weg. Ist noch zu erkennen, was passiert und was sich ändert? Wenn nein, ist es ein Foliensatz mit Dekoration. Im Praxistest (06.12.2026) trug der Teil, in dem eine geänderte Codezeile den Ball umfärbt, ohne Text; der Teil mit Satz oben, Bild links, Code unten tat es nicht.
- Ein Satz ist ein Read und konkurriert mit dem Bild. Erst passiert etwas, dann steht der Satz dazu, oder umgekehrt; nie liest der Zuschauer, während sich das Wichtige bewegt.
- Sätze kommen aus der Handlung (an dem Gegenstand, den sie meinen), statt immer an derselben Stelle über dem Bild zu erscheinen.
- Höchstens sechs bis acht Wörter je Satz und ein Satz zur Zeit. Die Zeit zum Lesen entsteht durch Pausen, nicht durch mehr Text.
- Der Schluss verwandelt das Anfangsbild (es zeigt die Folge dessen, was der Film gezeigt hat). Anfangsbild plus Titel ist eine Endkarte und keine Pointe.

## Wahrheit

Sobald der Film etwas über eine echte Firma, ein Produkt oder einen Sachverhalt behauptet, gilt `auftrag.md`, Abschnitt „Fakten und Quellen“: Jede Aussage in Bild und Ton hat eine Quelle mit wörtlichem Zitat, und sie reicht nicht weiter als die Quelle. In einem Vergleich von vier Video-Skills fügten drei eine Behauptung hinzu, die in der Vorlage nicht stand.
