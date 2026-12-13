# Ton: Stimme, Aussprache, Musik, Mischung

Lies das vor dem ersten bezahlten Aufruf. Befehle und Dateiformate stehen in `kit\ton\LIESMICH-TON.md`; hier steht, was die bisherigen Filme über guten Ton gelehrt haben. Ein Agent kann den Ton nicht hören. Alles hier dient dazu, trotzdem zu wissen, was auf der Spur ist.

## Reihenfolge

1. Sprechtext und Aussprache-Liste festlegen (kostet nichts).
2. Stimme wählen: derselbe Satz mit drei bis fünf Stimmen, Tempo messen, Lukas wählt nach Gehör (wenige Cent).
3. Takes erzeugen; jeder wird transkribiert und Wort für Wort geprüft.
4. Wortzeiten ermitteln, Zeitleiste bauen. Ab hier ist der Ton die Uhr.
5. Musik und Geräusche, Mischung, Messung.

Vor Schritt 3 arbeitet das Bild mit der Vorschau (geschätzte Zeiten). Eine neue Stimme oder ein geänderter Satz bedeutet neue Zeiten; Bildänderungen kosten keinen neuen Take.

## Film ohne Stimme

Viele kurze Clips laufen stumm oder nur mit Musik (Website-Kopf, Feed ohne Ton). Dann ist `text` im Drehbuch Lesetext: Er steht im Bild, die Marken darin steuern das Bild wie sonst, und die Zeitleiste kommt aus der Schätzung statt aus Takes (Kopffeld `ohne_stimme`, siehe `kit\ton\LIESMICH-TON.md`). Die Schätzung rechnet mit Sprechtempo; Lesen im Bild braucht mehr Zeit (0,5 s plus 0,3 s je Wort, das misst die Seitenprüfung). Strecke über die Pause vor dem Segment, nicht über längeren Text. Die Schritte 2 bis 4 oben entfallen, Musik und Mischung bleiben.

## Stimme

- Das Regieprofil steht auf Englisch, auch für deutsche Texte. Warum: Deutsche Tempoangaben wurden ignoriert (155 bis 179 Wörter je Minute), die englische Fassung traf 142.
- Tempo als Zahl und als Haltung beschreiben („calm but fluent, about 145 words per minute“). „Slow“ führt zur Überkorrektur.
- Takes von 30 bis 60 Wörtern haben das gleichmäßigste Tempo. Unter etwa 12 Wörtern spricht das Modell über den Text hinaus oder liest die Regie vor; dann wird nach dem letzten Skriptwort geschnitten.
- Die Stimmungsangabe je Segment steuert das Tempo kaum. Jeden Take messen; liegt einer mehr als 12 % neben dem Ziel, den alten beiseitelegen, höchstens zweimal neu aufnehmen und den nehmen, der dem Ziel am nächsten kommt. Der Rest wird über Pausen gelöst. Warum: Ein Take von 17 Wörtern lief mit 181 Wörtern je Minute; die Neuaufnahmen mit „unhurried“ trafen 156 und 164, im Englischen mit „slow and deliberate“ 190 und 170 (11.12.2026).
- Ein Atmer am Ende eines Takes wird als Wort gehört: Ende kappen.
- Stimmen einer Modellfamilie verhalten sich verschieden; die Wahl gilt für die Stimme, nicht für das Modell.
- Die Stimme bleibt trocken: keine Zeitstreckung (erzeugt Phasing), kein künstlicher Raum, kein De-Esser, kein De-Clicker. Im ersten Film hörte Lukas genau das als „Verzerrung im Hintergrund“. Passt die Länge nicht, werden Pausen gekürzt oder der Text geändert.
- Eine schlechte Aussprache wird nie mit Effekten repariert, sondern neu aufgenommen; ein Take kostet unter einem Cent.

## Aussprache

Die teuerste Fehlerklasse der bisherigen Filme: Ein Name klang in zwei Szenen verschieden, die KI-Hörprüfung übersah es, die Transkription schrieb ihn „richtig“, und es brauchte zwei Runden mit Lukas.

- **Vor dem ersten Take** eine Aussprache-Liste schreiben: jeder Eigenname, jede Abkürzung, jedes Fremdwort mit der gewollten Lautung. Mit Lukas klären, wenn es zwei übliche Varianten gibt (deutsch oder englisch buchstabiert).
- **An die Sprachausgabe geht die Lautschrift**, nicht die Schreibweise („Kwahsir“ plus Vergleichswort für die Betonung). Die Schreibweise im Bild bleibt richtig.
- **Der Satzbau entscheidet mit.** Ein Name direkt vor dem nächsten Hauptwort wurde verschliffen; am Satzende vor einer Pause klappte er. Lieber den Satz umbauen als die Messung verbiegen.
- **Regiehinweise färben ab.** Ein Hinweis zu einem Wort veränderte ein ähnlich geschriebenes anderes. Hinweise so eng wie möglich fassen und die Nachbarwörter mitprüfen.
- **Was im Film mehrfach vorkommt und wichtig ist, wird gemessen** (Formanten, Dauer, Tonhöhe an der Wortstelle), geeicht an Referenzaufnahmen der richtigen und der falschen Variante, und der Bau bricht ab, wenn ein Take abweicht. Falsche Referenzen entstehen aus echten Wörtern derselben Stimme oder durch Montage, weil das Modell absichtliche Falschschreibungen glättet. Im kleinsten eigenen Fall war das ein Skript von 43 Zeilen. Die Schwellen gelten je Stimme und Wort und sind nicht übertragbar; übertragbar ist das Verfahren.
- **Was nicht messbar ist** (einmalige Namen, manche Wörter), hört Lukas. Diese Stellen stehen mit Zeitstempel in der Abgabe. In der Serie stehen unsichere Eigennamen nur im Bild und nicht im Sprechtext.
- **Eine Transkription beweist Wörter, keine Aussprache.** Sie schrieb falsch Gesprochenes richtig und richtig Gesprochenes falsch.

## Wortzeiten

Rangfolge nach Verlässlichkeit in den eigenen Projekten:

1. Lokale Zwangsausrichtung gegen den bekannten Text (kostenlos, im Baukasten): der Text steht fest, gesucht werden nur die Zeiten.
2. Ein Transkriptionsmodell mit stabilen Wortzeiten (10/2026: `google/gemini-3.5-transcribe`).
3. Whisper: Zeiten schwankten zwischen zwei Läufen um bis zu 0,8 Sekunden, kurze Wörter fehlten, in langen Mischungen fehlten ganze Passagen. Für die Wortprüfung der Takes reicht es, als Uhr nicht.

Zahlen im Sprechtext ausschreiben; die Prüfung vergleicht über eine Normalform, weil Transkriptionen Ziffern schreiben.

## Musik

- Der Prompt nennt die Zeitstruktur (leises Intro bis Sekunde x, Einsatz bei y, Ausklang), Tonart, Tempo, Besetzung, und lässt die Mitten frei, in denen die Stimme liegt. Instrumental ausdrücklich verlangen.
- Zwei bis drei Varianten erzeugen und jede mit zwei verschiedenen Transkriptionsmodellen auf Stimmen prüfen. Zwei gelieferte Varianten enthielten gesprochene Werbefetzen. Ein Modell allein halluziniert auf Instrumentalmusik ganze Sätze; erst die Übereinstimmung zweier zählt.
- Den Einsatz in der Datei messen und in eine Sprechpause legen, etwa eine halbe Sekunde vor dem nächsten Satz.
- Passt die Länge nicht: taktgenau schneiden statt strecken oder früh ausblenden. Schluss mit natürlichem Ausklang oder langer weicher Blende (rund 3 Sekunden).
- Ein synthetischer Platzhalter ist kein Ergebnis; wer keine Musik hat, liefert ohne und sagt es.
- Bei musikgetragenen Filmen zuerst den Track wählen, dann das Beat Sheet, dann das Bild.
- Musik im Code zu komponieren, die niemand hören kann, ist ein Risiko; ein Rechenfehler machte in einem fremden Projekt die ganze Spur stumm. Wenn doch: Werte begrenzen, auf ungültige Zahlen prüfen, Pegel messen.

## Geräusche

- Jedes Geräusch hat eine sichtbare Ursache im Bild und liegt auf deren Bild oder ein Bild danach.
- Wenige, verschieden; ein Wisch-Ton je Element wird als Schablone gehört. Lieber ein Auftakt für eine Gruppe.
- Unter Sprache leise und glatt. Knistern und Körnung unter der Stimme klingen wie Verzerrung.
- Geräusche liegen 3 bis 6 dB über dem Musikbett und unter der Stimme.

## Mischung

| Größe | Ziel der Mischung | Abnahme am fertigen MP4 |
|---|---|---|
| Lautheit integriert | −16 LUFS; die Mischung warnt bei mehr als 0,5 LU Abweichung | −17 bis −15 LUFS, sonst Fehler |
| True Peak | −2,0 dBTP vor der AAC-Kodierung (sie hebt um rund 0,1 dB); die Mischung warnt über −1,5 | höchstens −1,0 dBTP, sonst Fehler |
| Stimme über Musikbett während Sprache | 11 bis 13 dB | keine; der Wert steht im Bericht der Mischung |
| Format | 48 kHz, Stereo; so schreibt die Mischung die Tonspur | keine; Abtastrate und Kanalzahl prüft die Endprüfung nicht |

Der Baukasten mischt immer auf −16 LUFS. Verlangt eine Plattform einen anderen Wert, ist das eine eigene Fassung nach dem Bau und kein Drehbuchfeld.

- Absenkung des Betts über eine Sprachmaske mit überbrückten kurzen Pausen: kurz vor dem Satz hinunter, halten, weich zurück. Pegelabhängiges Ducking pumpte in zwei Filmen.
- Normalisierung in zwei Durchgängen mit den gemessenen Werten und linearer Verstärkung; einstufig pumpt sie bei kurzen Filmen.
- Beim Zusammenmischen die automatische Pegelanpassung des Mischers ausschalten und selbst pegeln.
- Ein Bett, das nur unter 150 Hz Energie hat, ist auf dem Handy nicht zu hören.
- Bild und Ton: Ton lieber ein Bild nach dem Bildereignis als davor; ab etwa 45 ms zu früh fällt es auf.

## Was gemessen wird und was nicht

Der Baukasten misst: Wortlaut jedes Takes, Tempo je Take, Lautheit und Spitzenpegel (in der Mischung und im fertigen MP4), Abstand Stimme zu Bett, Stimmen in der Musik.

Zwei Messungen macht der Baukasten nicht; sie sind ein eigener Schritt im Projekt, und ohne ihr Ergebnis steht der Punkt im Lieferschein unter „von niemandem geprüft“:

- **Geeichte Aussprache**: ein kleines Skript im Projekt nach den Mustern oben (`check_pron.py`, `check_it.py`), das die Wortstelle aus der Zeitleiste schneidet und gegen die Referenzaufnahmen misst. Lohnt sich für Namen, die mehrfach vorkommen.
- **Wortlaut der fertigen Mischung**: die fertige Tonspur einmal transkribieren (ein bezahlter Aufruf von rund einem halben Cent über `orc.py`, im Budget) und gegen den Sprechtext vergleichen. Das Transkript braucht auch der Faktencheck. Erst nach der letzten Änderung an Text und Pausen transkribieren und den Hash der transkribierten `ton.wav` notieren: Jede spätere Pausenänderung erzeugt eine andere Mischung, und kein Werkzeug warnt davor (11.12.2026).

Nicht messbar und deshalb bei Lukas: Klangfarbe und Sympathie der Stimme, Betonung und Satzmelodie, einmalige Namen, ob die Musik zum Film passt, ob die Mischung angenehm ist.

KI-Hörprüfer waren in zwei Filmen der teuerste Posten (bis zu 0,78 USD von 1,64) und der unzuverlässigste: stark streuende Noten, erfundene Mängel, verwechselte Dateien bei Sammelanfragen. Wenn überhaupt, dann eine Datei je Anfrage, als Hinweis, und jede Behauptung wird nachgemessen, bevor umgebaut wird. Blindvergleiche zweier Kandidaten sind belastbarer als Noten.

## Kosten

Richtwerte aus den eigenen Projekten (10 bis 11/2026): ein Take 0,002 bis 0,04 USD, eine Musikvariante rund 0,08 USD, ein Bild rund 0,14 USD; ein Werbefilm von 55 Sekunden insgesamt 1,06 bis 3,08 USD, eine Lektion von 4,5 Minuten 0,33 USD. Der erste Film mit diesem Baukasten (59 Sekunden, sechs Takes, drei Musikvarianten samt Prüfung, 12/2026) kostete 0,29 USD, die englische Fassung mit derselben Musik weitere 0,02 USD. Das Budget ist Spielraum für Qualität und kein Ziel.

- Die Budgetschranke des Baukastens ist eine Stoppgrenze vor dem nächsten Aufruf und kein harter Deckel: Sie rechnet mit erwarteten Preisen, der wirkliche Preis steht erst nach der Antwort fest. Sind alle Versuche abgerechnet, liegt eine Überschreitung höchstens beim Mehrpreis des letzten Aufrufs. Ein Aufruf mit unklarem Ausgang (Abbruch, Zeitüberschreitung) bleibt als offene Reservierung stehen und zählt mit dem erwarteten Preis; was er wirklich gekostet hat, ist unbekannt und wird so ausgewiesen. Eine harte Grenze gibt es nur als Limit am Schlüssel beim Anbieter; das setzt Lukas.
- Das eigene Kostenprotokoll des Projekts zählt, nicht der Zähler des Schlüssels: Andere Läufe nutzen denselben Schlüssel. Als Gegenprobe taugt der Zähler trotzdem (Stand vor dem ersten Aufruf notieren, Zuwachs nach jedem Block gegen das Protokoll halten). Er verbucht mit Verzögerung: Direkt nach einer Musikprüfung lag er 0,03 USD zurück, zwei Minuten später stimmte er (11.12.2026).
- Parallele Aufrufe auf einem Schlüssel wurden mit Fehler 402 abgewiesen: nacheinander aufrufen, warten und wiederholen.
- Manche Aufrufe melden keine Kosten; solche Zeilen sind in jeder Summe als Schätzung zu kennzeichnen.
- Am Ende des Projekts Lukas daran erinnern, den Schlüssel zu rotieren, wenn er für das Projekt neu ausgegeben wurde.
