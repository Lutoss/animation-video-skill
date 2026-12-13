"""Zahlen-Vergleich (zahlen.py, nur Deutsch) und Wortvergleich gegen die Transkription (ton.vergleiche). Offline.
Aufruf: python -X utf8 -m unittest discover -s kit\\tests -p "test_ton_*.py" """
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_ton_hilfe  # noqa: F401  (setzt den Pfad zu kit\ton)
import ton, zahlen

FAELLE = [  # (Sprechtext, Transkript, erwarteter Status) – Regressionsfälle aus dem Lektions-Baukasten (29.11.2026)
    ("Das spart fünfzig Prozent.", "Das spart 50 %.", "gleich"),
    ("Das spart fünfzig Prozent.", "Das spart 60 %.", "abweichung"),
    ("Das dauert zweieinhalb Stunden.", "Das dauert 2,5 Stunden.", "gleich"),
    ("Das dauert zwei Komma fünf Stunden.", "Das dauert 2,5 Stunden.", "gleich"),
    ("Er kostet neunundsiebzig Euro.", "Er kostet 79 €.", "gleich"),
    ("Er kostet neunundsiebzig Euro.", "Er kostet 69 Euro.", "abweichung"),
    ("Etwa hundertzwanzig Kunden und dreihundert Gramm.", "Etwa 120 Kunden und 300 Gramm.", "gleich"),
    ("Gut tausend Leute.", "Gut 1.000 Leute.", "gleich"),
    ("Neuntausendneunhundertneunundneunzig Mal.", "9999 Mal.", "gleich"),
    ("Zweitausendsechsundzwanzig war das.", "2026 war das.", "gleich"),
    ("Das ist ein Test.", "Das ist 1 Test.", "gleich"),
    ("Das ist ein Test.", "Das ist 2 Test.", "abweichung"),
    ("Eins, zwei, drei.", "1, 2, 3.", "gleich"),
    ("Im Jahrhundert danach.", "Im Jahrhundert danach.", "gleich"),
    ("Das ist eine Demo des Video-Baukastens.", "Das ist eine Demo des Videobaukastens.", "gleich"),
    ("Erst der Nutzen, dann die Technik.", "Erst der Preis, dann die Technik.", "abweichung"),
    ("Erst der Nutzen, dann die Technik.", "Erst der Nutzen, dann die Technik. Danke fürs Zuhören.", "ueberlauf"),
    # Korrekturrunde 1: Vorzeichen bleibt, Ziffern werden nicht über Wortgrenzen aneinandergereiht
    ("Die Kosten sind \u22125 Euro.", "Die Kosten sind 5 Euro.", "abweichung"),
    ("Die Kosten sind -5 Euro.", "Die Kosten sind 5 Euro.", "abweichung"),
    ("Die Kosten sind minus fünf Euro.", "Die Kosten sind -5 €.", "gleich"),
    ("Seite drei-fünf.", "Seite 3-5.", "gleich"),
    ("Die Zahl ist zwölf.", "Die Zahl ist eins zwei.", "abweichung"),
    ("Die Zahl ist zwölf.", "Die Zahl ist 1 2.", "abweichung"),
    ("Er wird den Stau umfahren.", "Er wird den Stau um fahren.", "gleich"),
    # Korrekturrunde 2, T2: Minus mit Zwischenraum ist ein Vorzeichen; Bindestriche und Bereiche bleiben unberührt
    ("Temperatur − 5 Grad.", "Temperatur 5 Grad.", "abweichung"),
    ("Temperatur minus fünf Grad.", "Temperatur − 5 Grad.", "gleich"),
    ("Saldo: - 5 Euro.", "Saldo: fünf Euro.", "abweichung"),
    ("Saldo: minus fünf Euro.", "Saldo: - 5 Euro.", "gleich"),
    ("Lies Seite drei bis fünf.", "Lies Seite 3 - 5.", "abweichung"),   # Bereich ist kein Vorzeichen ...
    ("Lies Seite drei fünf.", "Lies Seite 3 − 5.", "gleich"),      # ... sondern bleibt Wortgrenze
    ("Das Modell X-5 kommt.", "Das Modell X 5 kommt.", "gleich"),       # Bindestrich im Wort
    # Korrekturrunde 3, T1: jeder Unicode-Leerraum zwischen Minus und Ziffer (U+2002, Zeilenumbruch) wie ein Leerzeichen
    ("Temperatur − 5 Grad.", "Temperatur 5 Grad.", "abweichung"),
    ("Temperatur −\n5 Grad.", "Temperatur 5 Grad.", "abweichung"),
    ("Temperatur minus fünf Grad.", "Temperatur −\n5 Grad.", "gleich"),
    ("Lies Seite drei fünf.", "Lies Seite 3 − 5.", "gleich"),
]


class TestZahlen(unittest.TestCase):
    def test_vergleichsform_werte(self):
        self.assertEqual(zahlen.vergleichsform("fünfzig Prozent"), ["50", "prozent"])
        self.assertEqual(zahlen.vergleichsform("2,5 Stunden"), ["2.5", "stunden"])
        self.assertEqual(zahlen.vergleichsform("anderthalb"), ["1.5"])
        self.assertEqual(zahlen.vergleichsform("eine Idee"), ["eine", "idee"])   # Artikel bleibt Wort

    def test_faelle(self):
        for soll, ist, erwartet in FAELLE:
            with self.subTest(soll=soll, ist=ist):
                self.assertEqual(ton.vergleiche([soll], ist, "de")[0], erwartet)

    def test_andere_sprache_faellt_auf_einfache_form_zurueck(self):
        self.assertEqual(zahlen.vergleichsform("Fifty-five percent!", "en"), ["fifty", "five", "percent"])
        self.assertEqual(ton.vergleiche(["Fifty percent."], "fifty percent", "en")[0], "gleich")
        # deutsche Zahlwortregeln greifen dort nicht: "fünfzig" gegen "50" ist eine Abweichung
        self.assertEqual(ton.vergleiche(["fünfzig Prozent"], "50 %", "en")[0], "abweichung")
        self.assertEqual(ton.vergleiche(["It costs -5 dollars."], "It costs 5 dollars.", "en")[0], "abweichung")


if __name__ == "__main__":
    unittest.main()
