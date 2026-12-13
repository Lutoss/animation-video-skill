"""Lokale Zwangsausrichtung (CTC forced alignment) eines bekannten Texts mit einem wav2vec2-Modell, auf der CPU.

align_words(wav16k, woerter, modell) -> [(wort, start_s, ende_s)]: Viterbi durch das CTC-Gitter, 20-ms-Rahmen.
Die Wörter kommen schon normalisiert (klein, ohne Satzzeichen); Zeichen, die das Modell nicht kennt, fallen aus,
ein Wort ganz ohne bekannte Zeichen bekommt keine Zeit (ton.py interpoliert es).

Braucht numpy, torch und transformers (dokumentierter Interpreter: C:\\Python314\\python.exe). Das Modell wird beim
ersten Lauf von Hugging Face geladen (wav2vec2-large: über 1 GB) und danach aus dem Cache genommen.
"""
import functools, os, subprocess, sys

FRAME = 0.02
STANDARD_MODELLE = {"de": "jonatasgrosman/wav2vec2-large-xlsr-53-german",
                    "en": "jonatasgrosman/wav2vec2-large-xlsr-53-english"}
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def modell_fuer(sprache, modell=None):
    if modell:
        return modell
    if sprache not in STANDARD_MODELLE:
        raise SystemExit(f"Kein Ausrichtungsmodell für sprache '{sprache}' hinterlegt: im Drehbuch "
                         "ton.ausrichtung_modell auf ein wav2vec2-CTC-Modell dieser Sprache setzen")
    return STANDARD_MODELLE[sprache]


def pruefe_pakete():
    for name in ("numpy", "torch", "transformers"):
        try:
            __import__(name)
        except ImportError:
            raise SystemExit(f"Für die lokale Ausrichtung fehlt das Paket {name}. Installieren mit: "
                             f"\"{sys.executable}\" -m pip install numpy torch transformers "
                             "(oder ton.py mit C:\\Python314\\python.exe starten)") from None


def _im_cache(modell):
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    return os.path.isdir(os.path.join(hub, "models--" + modell.replace("/", "--")))


@functools.lru_cache(maxsize=2)
def _model(modell):
    if not _im_cache(modell):
        print(f"Ausrichtung: lade Modell {modell} von Hugging Face (erster Lauf, über 1 GB, danach aus dem Cache) ...",
              file=sys.stderr, flush=True)
    else:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")      # im Cache: keine Nachfrage beim Hub
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    pruefe_pakete()               # erst nach den Umgebungsvariablen: huggingface_hub liest sie beim Import
    import torch
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
    torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
    proc = Wav2Vec2Processor.from_pretrained(modell)
    model = Wav2Vec2ForCTC.from_pretrained(modell).eval()
    return proc, model


def emissions(wav, modell):
    import numpy as np
    import torch
    proc, model = _model(modell)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
    x = np.frombuffer(raw, np.float32).copy()
    inp = proc(x, sampling_rate=16000, return_tensors="pt")
    with torch.no_grad():
        logits = model(inp.input_values).logits[0]
    return torch.log_softmax(logits, dim=-1).numpy(), proc.tokenizer.get_vocab()


def align_words(wav, woerter, modell, spell=None):
    """Viterbi-Ausrichtung der Wortliste -> [(wort, start_s, ende_s)].
    spell: optional {wort: Schreibweise für die Ausrichtung}, z. B. {'ki': 'kai'}."""
    import numpy as np
    lp, voc = emissions(wav, modell)
    spell = spell or {}
    trenner = voc.get("|", voc.get(" "))
    seq, owner = [], []
    for wi, w in enumerate(woerter):
        for ch in spell.get(w, w):
            if ch in voc:
                seq.append(voc[ch]); owner.append(wi)
        if wi < len(woerter) - 1 and trenner is not None:
            seq.append(trenner); owner.append(-1)
    if not seq:
        return []
    T, L = lp.shape[0], len(seq)
    S = 2 * L + 1
    ext = [0] * S
    for i, c in enumerate(seq):
        ext[2 * i + 1] = c
    NEG = -1e9
    dp = np.full((T, S), NEG)
    bp = np.zeros((T, S), np.int32)
    dp[0, 0] = lp[0, ext[0]]
    if S > 1:
        dp[0, 1] = lp[0, ext[1]]
    for t in range(1, T):
        prev = dp[t - 1]
        for s in range(S):
            best, arg = prev[s], s
            if s >= 1 and prev[s - 1] > best:
                best, arg = prev[s - 1], s - 1
            if s >= 2 and ext[s] != 0 and ext[s] != ext[s - 2] and prev[s - 2] > best:
                best, arg = prev[s - 2], s - 2
            dp[t, s] = best + lp[t, ext[s]]
            bp[t, s] = arg
    s = S - 1 if dp[T - 1, S - 1] >= dp[T - 1, S - 2] else S - 2
    path = [s]
    for t in range(T - 1, 0, -1):
        s = bp[t, s]
        path.append(s)
    path = path[::-1]
    spans = {}
    for t, s in enumerate(path):
        if s % 2 == 1:
            wi = owner[(s - 1) // 2]
            if wi >= 0:
                a, b = spans.get(wi, (t, t))
                spans[wi] = (min(a, t), max(b, t))
    return [(woerter[i], spans[i][0] * FRAME, (spans[i][1] + 1) * FRAME) for i in sorted(spans)]
