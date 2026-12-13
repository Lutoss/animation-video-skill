"""Number comparison (number_words.py, German only) and word comparison against the transcription (sound.compare). Offline.
The German sentences are test data for the number word rules.
Run: python -X utf8 -m unittest discover -s kit\\tests -p "test_sound_*.py" """
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_sound_helper  # noqa: F401  (sets the path to kit\sound)
import sound, number_words

CASES = [  # (narration, transcript, expected status): regression cases from the lesson kit (2026-11-29)
    ("Das spart fünfzig Prozent.", "Das spart 50 %.", "equal"),
    ("Das spart fünfzig Prozent.", "Das spart 60 %.", "mismatch"),
    ("Das dauert zweieinhalb Stunden.", "Das dauert 2,5 Stunden.", "equal"),
    ("Das dauert zwei Komma fünf Stunden.", "Das dauert 2,5 Stunden.", "equal"),
    ("Er kostet neunundsiebzig Euro.", "Er kostet 79 €.", "equal"),
    ("Er kostet neunundsiebzig Euro.", "Er kostet 69 Euro.", "mismatch"),
    ("Etwa hundertzwanzig Kunden und dreihundert Gramm.", "Etwa 120 Kunden und 300 Gramm.", "equal"),
    ("Gut tausend Leute.", "Gut 1.000 Leute.", "equal"),
    ("Neuntausendneunhundertneunundneunzig Mal.", "9999 Mal.", "equal"),
    ("Zweitausendsechsundzwanzig war das.", "2026 war das.", "equal"),
    ("Das ist ein Test.", "Das ist 1 Test.", "equal"),
    ("Das ist ein Test.", "Das ist 2 Test.", "mismatch"),
    ("Eins, zwei, drei.", "1, 2, 3.", "equal"),
    ("Im Jahrhundert danach.", "Im Jahrhundert danach.", "equal"),
    ("Das ist eine Demo des Video-Baukastens.", "Das ist eine Demo des Videobaukastens.", "equal"),
    ("Erst der Nutzen, dann die Technik.", "Erst der Preis, dann die Technik.", "mismatch"),
    ("Erst der Nutzen, dann die Technik.", "Erst der Nutzen, dann die Technik. Danke fürs Zuhören.", "overrun"),
    # fix round 1: the sign stays, digits are not joined across word boundaries
    ("Die Kosten sind −5 Euro.", "Die Kosten sind 5 Euro.", "mismatch"),
    ("Die Kosten sind -5 Euro.", "Die Kosten sind 5 Euro.", "mismatch"),
    ("Die Kosten sind minus fünf Euro.", "Die Kosten sind -5 €.", "equal"),
    ("Seite drei-fünf.", "Seite 3-5.", "equal"),
    ("Die Zahl ist zwölf.", "Die Zahl ist eins zwei.", "mismatch"),
    ("Die Zahl ist zwölf.", "Die Zahl ist 1 2.", "mismatch"),
    ("Er wird den Stau umfahren.", "Er wird den Stau um fahren.", "equal"),
    # fix round 2, T2: minus with whitespace is a sign; hyphens and ranges stay untouched
    ("Temperatur − 5 Grad.", "Temperatur 5 Grad.", "mismatch"),
    ("Temperatur minus fünf Grad.", "Temperatur − 5 Grad.", "equal"),
    ("Saldo: - 5 Euro.", "Saldo: fünf Euro.", "mismatch"),
    ("Saldo: minus fünf Euro.", "Saldo: - 5 Euro.", "equal"),
    ("Lies Seite drei bis fünf.", "Lies Seite 3 - 5.", "mismatch"),   # a range is not a sign ...
    ("Lies Seite drei fünf.", "Lies Seite 3 − 5.", "equal"),      # ... but stays a word boundary
    ("Das Modell X-5 kommt.", "Das Modell X 5 kommt.", "equal"),       # hyphen in a word
    # fix round 3, T1: any Unicode whitespace between minus and digit (U+2002, line break) like a space
    ("Temperatur − 5 Grad.", "Temperatur 5 Grad.", "mismatch"),
    ("Temperatur −\n5 Grad.", "Temperatur 5 Grad.", "mismatch"),
    ("Temperatur minus fünf Grad.", "Temperatur −\n5 Grad.", "equal"),
    ("Lies Seite drei fünf.", "Lies Seite 3 − 5.", "equal"),
]


class TestNumberWords(unittest.TestCase):
    def test_comparison_form_values(self):
        self.assertEqual(number_words.comparison_form("fünfzig Prozent"), ["50", "prozent"])
        self.assertEqual(number_words.comparison_form("2,5 Stunden"), ["2.5", "stunden"])
        self.assertEqual(number_words.comparison_form("anderthalb"), ["1.5"])
        self.assertEqual(number_words.comparison_form("eine Idee"), ["eine", "idee"])   # the article stays a word

    def test_cases(self):
        for target, heard, expected in CASES:
            with self.subTest(target=target, heard=heard):
                self.assertEqual(sound.compare([target], heard, "de")[0], expected)

    def test_other_language_falls_back_to_simple_form(self):
        self.assertEqual(number_words.comparison_form("Fifty-five percent!", "en"), ["fifty", "five", "percent"])
        self.assertEqual(sound.compare(["Fifty percent."], "fifty percent", "en")[0], "equal")
        # the German number word rules do not apply there: "fünfzig" against "50" is a mismatch
        self.assertEqual(sound.compare(["fünfzig Prozent"], "50 %", "en")[0], "mismatch")
        self.assertEqual(sound.compare(["It costs -5 dollars."], "It costs 5 dollars.", "en")[0], "mismatch")


if __name__ == "__main__":
    unittest.main()
