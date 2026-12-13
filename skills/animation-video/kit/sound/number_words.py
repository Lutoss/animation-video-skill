"""Comparison form for narration and transcript. GERMAN ONLY: the number word rules apply to language "de".

Transcription models write numbers as digits ("50 %", "2,5", "1.000"), the narration spells them out
("fünfzig Prozent", "zweieinhalb", "tausend"). comparison_form() brings both to the same token sequence, e.g.
["50", "prozent"], ["2.5"], ["1000"]. German number words up to 999999 (written as one word), "eins" (not
"ein"/"eine": articles stay words), "Xeinhalb", "anderthalb", "X Komma Y".

For any other language comparison_form() falls back to the simple normal form: lower case, hyphen as word
boundary, only letters and digits. Standard library only.
"""
import re

ONES = {"null": 0, "eins": 1, "ein": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8,
        "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "sechzehn": 16,
        "siebzehn": 17, "achtzehn": 18, "neunzehn": 19}
TENS = {"zwanzig": 20, "dreißig": 30, "dreissig": 30, "vierzig": 40, "fünfzig": 50, "sechzig": 60, "siebzig": 70,
        "achtzig": 80, "neunzig": 90}
ARTICLES = {"ein", "eine", "einen", "einem", "einer", "eines"}   # may stand for "1" in the comparison


def _upto99(s):
    if s in ONES:
        return ONES[s]
    if s in TENS:
        return TENS[s]
    if "und" in s:
        e, z = s.split("und", 1)
        if e in ONES and 1 <= ONES[e] <= 9 and z in TENS:
            return ONES[e] + TENS[z]
    return None


def _upto999(s):
    if "hundert" in s:
        before, after = s.split("hundert", 1)
        m = 1 if before in ("", "ein") else _upto99(before)
        r = 0 if after == "" else _upto99(after)
        if m is None or r is None or not 1 <= m <= 99:
            return None
        return m * 100 + r
    return _upto99(s)


def _whole(s):
    if s == "ein":
        return 1
    if "tausend" in s:
        before, after = s.split("tausend", 1)
        m = 1 if before in ("", "ein") else _upto999(before)
        r = 0 if after == "" else _upto999(after.removeprefix("und"))
        if m is None or r is None:
            return None
        return m * 1000 + r
    return _upto999(s)


def number_word(w):
    """Value of a German number word (int or float) or None. A lone "ein" is not a number word (article)."""
    if w in ARTICLES or not w:
        return None
    if w == "anderthalb":
        return 1.5
    if w.endswith("einhalb") and w != "einhalb":
        b = _whole(w[:-len("einhalb")] or "")
        return None if b is None else b + 0.5
    return _whole(w)


def _fmt(x):
    if isinstance(x, float) and not x.is_integer():
        return repr(round(x, 6)).rstrip("0").rstrip(".")
    return str(int(x))


DIGITS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?")


SIGN = re.compile(r"(?<![\w])[-−]\s*(?=\d)")   # \s: any Unicode whitespace, including U+2002 and line breaks


def sign_to_word(t):
    """Leading minus (ASCII or U+2212, also with whitespace) before a number -> " minus ".
    Left alone: hyphens in words and ranges ("Euro-5", "3-5": sign directly after a word/digit) and
    minus between two numbers ("3 - 5": range or arithmetic)."""
    def replace(m):
        before = t[:m.start()].rstrip()
        return m.group() if before and before[-1].isdigit() else " minus "
    return SIGN.sub(replace, t)


def simple_form(text):
    """Language-neutral normal form: lower case, hyphen as boundary, only letters and digits."""
    t = sign_to_word(text.lower()).replace("-", " ")   # the sign stays
    return re.sub(r"[^\w]|_", " ", t).split()


def comparison_form(text, language="de"):
    if language != "de":
        return simple_form(text)
    t = text.lower().replace("%", " prozent ").replace("€", " euro ").replace("−", "-")
    t = sign_to_word(t)                                       # the sign stays: "-5", "− 5" -> "minus 5"
    t = DIGITS.sub(lambda m: " " + _fmt(float(m.group().replace(".", "").replace(",", ".")) if "," in m.group()
                                        else int(m.group().replace(".", ""))) + " ", t)
    t = t.replace("-", " ")
    t = re.sub(r"[^a-zäöüß0-9.\s]", " ", t)
    t = re.sub(r"(?<![0-9])\.|\.(?![0-9])", " ", t)          # sentence periods go, the decimal point stays
    out = []
    for w in t.split():
        z = number_word(w)
        out.append(_fmt(z) if z is not None else w)
    res, i = [], 0                                            # "zwei komma fünf" -> "2.5"
    while i < len(out):
        if i + 2 < len(out) and out[i + 1] == "komma" and re.fullmatch(r"\d+", out[i]) and re.fullmatch(r"\d+", out[i + 2]):
            res.append(f"{out[i]}.{out[i + 2]}"); i += 3
        else:
            res.append(out[i]); i += 1
    return res


def word_groups(tokens):
    """For 'equal except for word boundaries': neighbouring words joined, numbers stay separate entries.
    So "um fahren"/"umfahren" and "Video-Baukasten"/"Videobaukasten" are equal, but "eins zwei" (1, 2) and "zwölf" (12)
    are not."""
    out, word = [], ""
    for x in tokens:
        if re.fullmatch(r"[\d.]+", x):
            if word:
                out.append(word); word = ""
            out.append(x)
        else:
            word += x
    if word:
        out.append(word)
    return out


def equivalent(a, b, language="de"):
    """Tolerance after the comparison: the article "ein/eine/..." against "1" counts as equal (German only)."""
    if language != "de":
        return False
    return (a in ARTICLES and b == "1") or (b in ARTICLES and a == "1")
