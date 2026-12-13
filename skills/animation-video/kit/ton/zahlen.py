"""Vergleichsform für Sprechtext und Transkript. NUR DEUTSCH: die Zahlwortregeln gelten für sprache "de".

Transkriptionsmodelle schreiben Zahlen als Ziffern ("50 %", "2,5", "1.000"), der Sprechtext schreibt sie aus
("fünfzig Prozent", "zweieinhalb", "tausend"). vergleichsform() bringt beides auf dieselbe Tokenfolge, z. B.
["50", "prozent"], ["2.5"], ["1000"]. Deutsche Zahlwörter bis 999999 (zusammengeschrieben), "eins" (nicht
"ein"/"eine": Artikel bleiben Wörter), "Xeinhalb", "anderthalb", "X Komma Y".

Für jede andere Sprache fällt vergleichsform() auf die einfache Normalform zurück: klein, Bindestrich als
Wortgrenze, nur Buchstaben und Ziffern. Nur Standardbibliothek.
"""
import re

EINER = {"null": 0, "eins": 1, "ein": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8,
         "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "sechzehn": 16,
         "siebzehn": 17, "achtzehn": 18, "neunzehn": 19}
ZEHNER = {"zwanzig": 20, "dreißig": 30, "dreissig": 30, "vierzig": 40, "fünfzig": 50, "sechzig": 60, "siebzig": 70,
          "achtzig": 80, "neunzig": 90}
ARTIKEL = {"ein", "eine", "einen", "einem", "einer", "eines"}   # dürfen im Vergleich für "1" stehen


def _bis99(s):
    if s in EINER:
        return EINER[s]
    if s in ZEHNER:
        return ZEHNER[s]
    if "und" in s:
        e, z = s.split("und", 1)
        if e in EINER and 1 <= EINER[e] <= 9 and z in ZEHNER:
            return EINER[e] + ZEHNER[z]
    return None


def _bis999(s):
    if "hundert" in s:
        vor, nach = s.split("hundert", 1)
        m = 1 if vor in ("", "ein") else _bis99(vor)
        r = 0 if nach == "" else _bis99(nach)
        if m is None or r is None or not 1 <= m <= 99:
            return None
        return m * 100 + r
    return _bis99(s)


def _ganz(s):
    if s == "ein":
        return 1
    if "tausend" in s:
        vor, nach = s.split("tausend", 1)
        m = 1 if vor in ("", "ein") else _bis999(vor)
        r = 0 if nach == "" else _bis999(nach.removeprefix("und"))
        if m is None or r is None:
            return None
        return m * 1000 + r
    return _bis999(s)


def zahlwort(w):
    """Zahlwert eines deutschen Zahlworts (int oder float) oder None. Einzelnes "ein" ist kein Zahlwort (Artikel)."""
    if w in ARTIKEL or not w:
        return None
    if w == "anderthalb":
        return 1.5
    if w.endswith("einhalb") and w != "einhalb":
        b = _ganz(w[:-len("einhalb")] or "")
        return None if b is None else b + 0.5
    return _ganz(w)


def _fmt(x):
    if isinstance(x, float) and not x.is_integer():
        return repr(round(x, 6)).rstrip("0").rstrip(".")
    return str(int(x))


ZIFFER = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?")


VORZEICHEN = re.compile(r"(?<![\w])[-\u2212]\s*(?=\d)")   # \s: jeder Unicode-Leerraum, auch U+2002 und Umbruch


def vorzeichen(t):
    """Vorangestelltes Minus (ASCII oder U+2212, auch mit Zwischenraum) vor einer Zahl -> " minus ".
    Unber\u00fchrt bleiben Bindestriche in W\u00f6rtern und Bereichen ("Euro-5", "3-5": Zeichen direkt nach Wort/Ziffer) und
    Minus zwischen zwei Zahlen ("3 - 5": Bereich oder Rechnung)."""
    def ersetze(m):
        davor = t[:m.start()].rstrip()
        return m.group() if davor and davor[-1].isdigit() else " minus "
    return VORZEICHEN.sub(ersetze, t)


def einfache_form(text):
    """Sprachneutrale Normalform: klein, Bindestrich als Grenze, nur Buchstaben und Ziffern."""
    t = vorzeichen(text.lower()).replace("-", " ")   # Vorzeichen bleibt
    return re.sub(r"[^\w]|_", " ", t).split()


def vergleichsform(text, sprache="de"):
    if sprache != "de":
        return einfache_form(text)
    t = text.lower().replace("%", " prozent ").replace("€", " euro ").replace("\u2212", "-")
    t = vorzeichen(t)                                         # Vorzeichen bleibt: "-5", "− 5" -> "minus 5"
    t = ZIFFER.sub(lambda m: " " + _fmt(float(m.group().replace(".", "").replace(",", ".")) if "," in m.group()
                                         else int(m.group().replace(".", ""))) + " ", t)
    t = t.replace("-", " ")
    t = re.sub(r"[^a-zäöüß0-9.\s]", " ", t)
    t = re.sub(r"(?<![0-9])\.|\.(?![0-9])", " ", t)          # Satzpunkte weg, Dezimalpunkt bleibt
    out = []
    for w in t.split():
        z = zahlwort(w)
        out.append(_fmt(z) if z is not None else w)
    res, i = [], 0                                            # "zwei komma fünf" -> "2.5"
    while i < len(out):
        if i + 2 < len(out) and out[i + 1] == "komma" and re.fullmatch(r"\d+", out[i]) and re.fullmatch(r"\d+", out[i + 2]):
            res.append(f"{out[i]}.{out[i + 2]}"); i += 3
        else:
            res.append(out[i]); i += 1
    return res


def wortgruppen(tokens):
    """Für 'gleich bis auf Wortgrenzen': benachbarte Wörter zusammengezogen, Zahlen bleiben eigene Einträge.
    So sind "um fahren"/"umfahren" und "Video-Baukasten"/"Videobaukasten" gleich, "eins zwei" (1, 2) und "zwölf" (12)
    aber nicht."""
    out, wort = [], ""
    for x in tokens:
        if re.fullmatch(r"[\d.]+", x):
            if wort:
                out.append(wort); wort = ""
            out.append(x)
        else:
            wort += x
    if wort:
        out.append(wort)
    return out


def gleichwertig(a, b, sprache="de"):
    """Toleranz nach dem Vergleich: Artikel "ein/eine/..." gegen "1" gilt als gleich (nur Deutsch)."""
    if sprache != "de":
        return False
    return (a in ARTIKEL and b == "1") or (b in ARTIKEL and a == "1")
