"""Local forced alignment (CTC forced alignment) of a known text with a wav2vec2 model, on the CPU.

align_words(wav16k, words, model) -> [(word, start_s, end_s)]: Viterbi through the CTC trellis, 20 ms frames.
The words arrive already normalised (lower case, no punctuation); characters the model does not know drop out,
a word without any known character gets no time (sound.py interpolates it).

Needs numpy, torch and transformers (documented interpreter: C:\\Python314\\python.exe). The model is downloaded from
Hugging Face on the first run (wav2vec2-large: over 1 GB) and taken from the cache afterwards.
"""
import functools, os, subprocess, sys

FRAME = 0.02
DEFAULT_MODELS = {"de": "jonatasgrosman/wav2vec2-large-xlsr-53-german",
                  "en": "jonatasgrosman/wav2vec2-large-xlsr-53-english"}
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")


def model_for(language, model=None):
    if model:
        return model
    if language not in DEFAULT_MODELS:
        raise SystemExit(f"No alignment model on file for language '{language}': in the script set "
                         "sound.alignment_model to a wav2vec2 CTC model for this language")
    return DEFAULT_MODELS[language]


def check_packages():
    for name in ("numpy", "torch", "transformers"):
        try:
            __import__(name)
        except ImportError:
            raise SystemExit(f"Local alignment is missing the package {name}. Install with: "
                             f"\"{sys.executable}\" -m pip install numpy torch transformers "
                             "(or start sound.py with C:\\Python314\\python.exe)") from None


def _in_cache(model):
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    return os.path.isdir(os.path.join(hub, "models--" + model.replace("/", "--")))


@functools.lru_cache(maxsize=2)
def _model(model_name):
    if not _in_cache(model_name):
        print(f"Alignment: loading model {model_name} from Hugging Face (first run, over 1 GB, then from the cache) ...",
              file=sys.stderr, flush=True)
    else:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")      # in the cache: no request to the hub
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    check_packages()              # only after the environment variables: huggingface_hub reads them on import
    import torch
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
    torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
    proc = Wav2Vec2Processor.from_pretrained(model_name)
    model = Wav2Vec2ForCTC.from_pretrained(model_name).eval()
    return proc, model


def emissions(wav, model_name):
    import numpy as np
    import torch
    proc, model = _model(model_name)
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", wav, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
    x = np.frombuffer(raw, np.float32).copy()
    inp = proc(x, sampling_rate=16000, return_tensors="pt")
    with torch.no_grad():
        logits = model(inp.input_values).logits[0]
    return torch.log_softmax(logits, dim=-1).numpy(), proc.tokenizer.get_vocab()


def align_words(wav, words, model, spell=None):
    """Viterbi alignment of the word list -> [(word, start_s, end_s)].
    spell: optional {word: spelling for the alignment}, e.g. {'ki': 'kai'}."""
    import numpy as np
    lp, voc = emissions(wav, model)
    spell = spell or {}
    separator = voc.get("|", voc.get(" "))
    seq, owner = [], []
    for wi, w in enumerate(words):
        for ch in spell.get(w, w):
            if ch in voc:
                seq.append(voc[ch]); owner.append(wi)
        if wi < len(words) - 1 and separator is not None:
            seq.append(separator); owner.append(-1)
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
    return [(words[i], spans[i][0] * FRAME, (spans[i][1] + 1) * FRAME) for i in sorted(spans)]
