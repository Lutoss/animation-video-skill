# Bewegung

Lies das, bevor du eine Szene animierst, und noch einmal, bevor du den ersten Render ansiehst. Hier lag die größte Lücke der eigenen Filme: ein Einblend-Muster für alles, eine Kurve, Übergänge nur als Deckkraft, kaum Kamera. Standbild für Standbild waren sie ordentlich; im Lauf wirkten sie wie animierte Folien.

Die Namen der Funktionen stehen in `kit\LIESMICH.md`. Hier steht, wann welche Bewegung richtig ist. Zahlen sind Startwerte für 30 Bilder je Sekunde; geprüft wird am Streifen (siehe `pruefung.md`).

## Grundsätze

1. **Bewegung hat eine Ursache.** Etwas kommt, weil es gebraucht wird, von dort, wo es herkommt, ausgelöst von etwas Sichtbarem oder Gesprochenem. Bewegung ohne Ursache ist Dekoration und liest sich als „generiert“.
2. **Ein Fokus je Moment.** Das Auge folgt dem, was sich bewegt. Bewegen sich zwei Dinge gleich stark, sieht man keines.
3. **Schnell bewegen, lange halten.** Tempo entsteht aus dem Wechsel: zügig durch Unwichtiges, Stillstand auf der Bedeutung. Vor einer Auflösung 0,3 bis 0,75 Sekunden Ruhe.
4. **Nichts bewegt sich gleichzeitig und gleich.** Teile starten versetzt, überlappen sich und schwingen nach. Spiegelgleiche Bewegung links und rechts wirkt mechanisch.
5. **Ein gelandeter Titel steht still.** Dauerwackeln ist kein Ersatz für Bewegung. Ausnahme: Figuren und Handgemachtes dürfen atmen oder „kochen“.

## Easing nach Rolle

Eine Kurve für alles war der sichtbarste Fehler. Wähle nach dem, was die Bewegung tut:

| Rolle | Kurve | Wert als Bézier (Beispiel) | Dauer |
|---|---|---|---|
| Ankunft (etwas kommt ins Bild und bleibt) | schnell los, langer Auslauf | `(0.16, 1, 0.3, 1)` | 0,3 bis 0,6 s, höchstens 0,8 s |
| Abgang (etwas verlässt das Bild) | langsam los, beschleunigt | `(0.3, 0, 0.8, 0.15)` | 50 bis 75 % der Ankunft |
| Fahrt (Kamera, Farbwechsel, Verschieben im Bild) | beidseitig weich | `(0.2, 0, 0, 1)` | 0,9 bis 1,3 s für große Fahrten |
| Betonung (Stempel, Zahl springt, Karte landet) | Überschwung | Rückfeder 1,4 bis 1,7 | 0,3 bis 0,45 s |
| Lebendiges (Zettel, Figur, Gegenstand mit Gewicht) | gedämpfte Feder | Dämpfung 0,7 bis 0,85 hochwertig, 0,4 bis 0,6 verspielt | bis sie ruht |
| Drehung, Fortschritt, Zähler | linear | | nach Inhalt |

Position und Größe dürfen überschwingen und federn, Deckkraft und Farbe nie. Überschwung und Feder passen zu Papier, Collage und Figuren; in nüchternen Typo- und UI-Filmen sparsam oder gar nicht (die Quellen widersprechen sich hier, die Auflösung ist der Bildtyp).

An einer Naht spiegeln sich die Kurven: was beschleunigend hinausgeht, kommt verzögernd herein.

## Staffelung

Mehrere gleichartige Elemente kommen nacheinander, und das nächste startet, wenn das vorige zu 30 bis 50 % angekommen ist.

- Buchstaben: 1 Bild Abstand. Wörter: 60 bis 120 ms. Listenpunkte und Karten: 40 bis 80 ms, bei gewichtigen Elementen bis 150 ms.
- Die ganze Staffel dauert höchstens 0,5 Sekunden; bei vielen Elementen wird der Abstand kleiner, nicht die Staffel länger.
- Staffle in der Leserichtung oder vom Auslöser weg.
- Gesprochene Aufzählungen staffeln nicht: Dort kommt jeder Punkt an seiner Marke.
- Eine Folge mit festen Abständen (Kamerastopps, Kachel für Kachel) und eine Wortmarke teilen sich keine Strecke: Die Folge endet vor der Marke oder beginnt nach ihr, und ihre Abstände rechnen sich aus dem Platz bis dorthin. Warum: Nach einem neuen Take fiel die Marke zwischen die festen Stopps, und der Prüfwinkel sprang im Kontaktbogen vor und zurück; die Seitenprüfung sieht das nicht, nur der Streifen in Einzelbildern (11.12.2026). Nach jedem neuen Take die Streifen solcher Strecken neu ansehen.

## Ein- und Ausstiege

Wechsle die Art nach Inhalt, und halte sie je Elementtyp über den Film gleich (alle Überschriften gleich, alle Karten gleich):

- **Text** erscheint zeilen- oder wortweise aus einer Maske (die Zeile schiebt sich hinter einer Kante hervor) oder wird geschrieben. Einblenden mit Hub von unten auf jedem Element gilt als Erkennungszeichen generierter Filme.
- **Flächen und Karten** landen (Skalierung von 0,9 mit leichtem Überschwung, oder Fall mit Feder) oder werden aufgezogen.
- **Linien, Pfeile, Unterstreichungen** werden gezeichnet, in Leserichtung, mit Ankunftskurve.
- **Zahlen** zählen 1,2 bis 1,6 Sekunden und halten dann; Tabellenziffern, damit nichts zittert.
- **Bilder und Fotos** nie nur per Deckkraft (wirkt geisterhaft, Video A): aufdecken, hereinschieben, auf einer Karte ablegen.
- **Ausstiege** sind kürzer und unauffälliger als Einstiege. Was nicht mehr gebraucht wird, geht, bevor das Nächste kommt. Reste der alten Szene waren in drei der eigenen Filme ein Fehler.

Jeder Helfer, der etwas aufdeckt oder zeichnet, braucht den Nullfall: Bei Fortschritt 0 ist nichts zu sehen, auch kein Punkt am Linienanfang (Collage-Prototyp und Video A).

## Übergänge

Jede Naht zwischen zwei Einstellungen bekommt eine Art mit Ursache im Bild. Zwei bis fünf Arten je Film, bewusst verteilt; die Überblendung zwischen zwei verschiedenen Welten ist die Verlegenheitslösung.

| Art | Wann | Maß |
|---|---|---|
| Harter Schnitt | Gleiche Welt, neuer Gedanke; auf dem Takt oder einem betonten Wort | 0 Bilder; davor optional 3 Bilder um 40 % abdunkeln |
| Schnitt in der Bewegung | Beide Seiten bewegen sich in dieselbe Richtung mit gleicher Geschwindigkeit | Schnitt in der Mitte der Bewegung |
| Schub | Die Welt ist größer als das Bild: der nächste Ort liegt daneben | 0,5 bis 0,8 s, Fahrtkurve |
| Wisch mit Gegenstand | Ein Element der Szene (Papierbogen, Band, Hand) zieht die neue Szene auf | 0,5 bis 0,7 s |
| Zoom durch | Ein Detail der alten Szene wird zur neuen Welt | hinein 0,35 s beschleunigend, heraus 0,65 s |
| Farbflut | Wechsel des Akts; eine Fläche füllt das Bild | rund 0,4 s |
| Motiv trägt | Ein Element bleibt stehen oder fliegt weiter, während alles andere wechselt | so lang wie die Bewegung des Motivs |
| Überblendung | Zeit vergeht, gleicher Ort | 0,4 bis 0,5 s |

Eine Hauptrichtung je Film (zum Beispiel immer nach rechts weiter); ein Richtungswechsel braucht einen Grund. Zwischen zwei Ansichten derselben Oberfläche wirkt schon eine kurze helle Blende wie ein Flackern.

## Kamera

Die Kamera ist ein Transform der Welt. Sie macht aus Folien einen Ort.

- Baue Einstellungen als Ausschnitte einer größeren Fläche und fahre hindurch, statt Folien zu wechseln („Sets statt Karten“). Video C (ein langer Stein, die Kamera wandert) war der eigenständigste der eigenen Filme.
- In ruhigen Passagen driftet die Kamera leicht: Zoom von 1,0 auf rund 1,05 über die Einstellung oder etwa 2 % je Sekunde. Auf einem Titel, der gelesen wird, steht sie.
- Tiefe entsteht durch Ebenen mit verschiedener Geschwindigkeit: Vordergrund schneller, Hintergrund langsamer, Ferne kleiner und blasser. Text, der gelesen werden soll, bekommt kaum Parallaxe (in Video B drifteten Texte bei der Fahrt weg).
- Große Fahrten 0,9 bis 1,3 Sekunden mit Fahrtkurve; beim Lesen steht das Bild.
- Schnelle Bewegung bei 30 Bildern je Sekunde wirkt hart. Abhilfe: kürzer und entschiedener bewegen, Bewegungsunschärfe nur in Bewegungsrichtung und nur am schnellsten Bild, oder 60 Bilder je Sekunde rendern.

## Sekundäres

Was den Unterschied zwischen korrekt und lebendig macht, sind kleine Reaktionen: Ein Zettel landet und der Nachbar rückt ein Stück; eine Linie erreicht ein Symbol und es antwortet mit einem kurzen Puls; ein Stapel schwankt unter seinem Gewicht. Am Vorbildfilm wurde genau so ein Detail gelobt (ein schwankender Bücherturm). Plane je Einstellung eine solche Reaktion ein, nicht mehr.

Handgemachtes darf „kochen“: Linien und Kanten werden 8 bis 12 Mal je Sekunde neu gewürfelt, Positionen laufen glatt. Jedes Element hat seinen eigenen Seed, sonst verschiebt ein bewegtes Objekt den Zufall aller danach gezeichneten und alles flimmert.

## Rhythmus zur Musik

Bei Filmen mit Stimme folgt das Bild der Stimme, und die Musik wird an ein bis drei Stellen angelegt (Einsatz, Wendung, Schluss). Bei Filmen ohne Stimme mit Lesetext (`ohne_stimme`) ist der Lesetext die Uhr, und die Musik wird genauso angelegt. Nur wenn die Musik den Film trägt und kein Text zu lesen ist, ist der Takt die Uhr: Bilder je Schlag = Bildrate × 60 / BPM, jeder Schlag wird aus seinem Index berechnet und nicht aufaddiert (gerundete Schlaglängen laufen sonst auseinander), Schnitte liegen auf dem Schlag, Layoutwechsel auf dem Takt.

## Woran man Generiertes erkennt

Geh diese Liste nach dem ersten vollständigen Render durch und notiere jeden Treffer als Befund:

- Jedes Element kommt auf dieselbe Art.
- Eine Kurve und eine Dauer im ganzen Film.
- Übergänge nur als Überblendung oder Abblende über den Hintergrund.
- Einstellungen, in denen nach dem Aufbau sekundenlang nichts passiert, oder in denen alles gleichzeitig passiert.
- Die Kamera steht den ganzen Film.
- Text erscheint lange vor oder nach seinem gesprochenen Wort.
- Große leere Flächen ohne Absicht; alles in derselben Spalte.
- Illustrationen, die nur verschoben, nie verändert werden.
- Ein Geräusch je Element; überall derselbe Wisch-Ton.
- Dauerwackeln ohne Inhalt.
- Fortschrittsleiste, Kopfzeile, Seitenzähler in einem Film, der kein Lernvideo ist.

## Bewegung beurteilen, ohne sie zu sehen

Ein Agent sieht keine Bewegung, nur Bilder. Deshalb:

- Für jede Schlüsselbewegung und jede Naht einen Streifen in Einzelbildern rendern und zählen: Wie viele Bilder dauert die Bewegung, wie viele Bilder steht das Ergebnis, bevor das Nächste beginnt?
- Mitten in der Bewegung muss das Bild noch geordnet aussehen. Ein Bild, in dem sich zwei Elemente kreuzen oder Text angeschnitten ist, sieht der Zuschauer.
- Der erste und der letzte Zustand jeder Einstellung brauchen je ein Bild im Bogen.
- Was nur im Lauf auffällt (Ruckeln, ein Bewegungsstoß, Tempo-Gefühl), geht als benannter Punkt an Lukas.
