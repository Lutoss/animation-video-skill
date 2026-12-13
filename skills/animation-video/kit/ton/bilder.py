"""Bilder für das Einzelstück: erzeugen mit festem Stilblock (bezahlt) und freistellen per Flood-Fill vom Rand (lokal).

  python -X utf8 bilder.py <projekt> erzeuge <prompts.json> <name> [--modell M]
        -> assets\\bilder\\gen\\<name>_<k>.png (überschreibt nie)
  python -X utf8 bilder.py <projekt> freistellen <bild> <ziel.png> [--toleranz 18] [--box x0,y0,x1,y1]
        -> PNG mit Alpha: alles, was vom Rand aus in Hintergrundfarbe erreichbar ist, wird transparent

prompts.json: {"stil": "<fester Stilblock>", "bilder": {"<name>": "<Motiv>"}, "modell": optional,
               "seitenverhaeltnis": "16:9", "groesse": "2K", "text_erlaubt": false}
Ohne text_erlaubt hängt erzeuge den Satz KEIN_TEXT an: Text gehört ins HTML, nicht ins Bild.
Freistellen verlangt einen gleichmäßigen Hintergrund und Motive ohne Schatten (im Prompt verlangen).
"""
import base64, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orc  # noqa: E402

BILD_MODELL = "google/gemini-3-pro-image"
KEIN_TEXT = ("Absolutely no text, no letters, no numbers, no words, no logos, no watermarks, no signatures. "
             "Plain uniform background, objects do not cast any shadow.")


def bild_lesbar(daten, endung):
    """Pillow öffnet das Bild vollständig, und das erkannte Format passt zur Endung (png -> PNG, jpg -> JPEG)."""
    import io
    from PIL import Image
    try:
        with Image.open(io.BytesIO(daten)) as im:
            im.load()
            return im.width > 0 and im.height > 0 and im.format == {"png": "PNG", "jpg": "JPEG"}[endung]
    except Exception:
        return False


def erzeuge(projekt, prompt_datei, name, modell=None):
    with open(prompt_datei, encoding="utf-8") as f:
        pd = json.load(f)
    if not pd.get("stil"):
        raise SystemExit(f"{prompt_datei}: 'stil' fehlt (fester Stilblock für alle Bilder des Films)")
    if name not in (pd.get("bilder") or {}):
        raise SystemExit(f"{prompt_datei}: kein Bild '{name}' unter 'bilder'")
    modell = modell or pd.get("modell") or BILD_MODELL
    prompt = pd["bilder"][name].strip() + "\n\n" + pd["stil"].strip()
    if not pd.get("text_erlaubt"):
        prompt += "\n" + KEIN_TEXT
    cfg = {"aspect_ratio": pd.get("seitenverhaeltnis", "16:9")}
    if modell.startswith("google/"):
        cfg["image_size"] = pd.get("groesse", "2K")
    try:                                # die Prüfung des Ergebnisses braucht Pillow: vor dem bezahlten Aufruf klären
        import PIL  # noqa: F401
    except ImportError:
        raise SystemExit(f"erzeuge braucht Pillow zur Prüfung des Bildes: \"{sys.executable}\" -m pip install pillow") from None
    with open(os.path.join(projekt, "drehbuch.json"), encoding="utf-8") as f:
        budget = json.load(f).get("budget_usd")
    c = orc.Client(projekt, budget)
    d = c.chat(modell, [{"role": "user", "content": prompt}], kind="image", note=f"bild {name}",
               modalities=["image", "text"], image_config=cfg)
    msg = d["choices"][0]["message"]
    bilder = msg.get("images") or []
    if not bilder:
        raise SystemExit(f"Kein Bild in der Antwort; Text: {(msg.get('content') or '')[:300]!r}")
    url = bilder[0]["image_url"]["url"]
    endung = "png" if "png" in url[:30] else "jpg"
    ziel = os.path.join(projekt, "assets", "bilder", "gen")
    os.makedirs(ziel, exist_ok=True)
    k = 0
    while os.path.exists(os.path.join(ziel, f"{name}_{k}.{endung}")):
        k += 1
    out = os.path.join(ziel, f"{name}_{k}.{endung}")
    daten = base64.b64decode(url.split(",", 1)[1])
    if not bild_lesbar(daten, endung):          # erst nach der Prüfung als fertiges Bild übernehmen
        defekt, n = out[:-len(endung) - 1] + f".defekt.{endung}", 1
        while os.path.exists(defekt):
            defekt, n = out[:-len(endung) - 1] + f".defekt-{n}.{endung}", n + 1
        with open(defekt, "wb") as f:
            f.write(daten)
        raise SystemExit(f"Bild nicht lesbar oder kein {endung.upper()} ({len(daten)} Bytes); liegt als {defekt}")
    with open(out, "wb") as f:
        f.write(daten)
    print(f"{out}; Protokoll: {orc.kostentext(c.kosten())}")
    return out


def freistellen(bild, ziel, toleranz=18, box=None, rand=20, min_flaeche=1500):
    """Hintergrund = Median der Randpixel; transparent wird, was vom Rand aus innerhalb der Toleranz erreichbar ist.
    Löcher im Motiv werden gefüllt, Krümel unter min_flaeche Pixeln entfernt, Kante leicht weichgezeichnet."""
    try:
        import numpy as np
        from PIL import Image, ImageFilter
        from scipy import ndimage
    except ImportError as e:
        raise SystemExit(f"freistellen braucht numpy, Pillow und scipy ({e.name} fehlt): "
                         f"\"{sys.executable}\" -m pip install numpy pillow scipy") from None
    img = Image.open(bild)
    if box:
        img = img.crop(box)
    im = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w, _ = im.shape
    r = max(1, min(4, h // 4, w // 4))
    randpx = np.concatenate([im[:r].reshape(-1, 3), im[-r:].reshape(-1, 3), im[:, :r].reshape(-1, 3), im[:, -r:].reshape(-1, 3)])
    bg = np.median(randpx, axis=0)
    kandidat = np.sqrt(((im - bg) ** 2).sum(-1)) < toleranz
    lab, _ = ndimage.label(kandidat)
    am_rand = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    vg = ~np.isin(lab, list(am_rand))
    lab2, n2 = ndimage.label(vg)
    if n2:
        groesse = ndimage.sum(vg, lab2, range(1, n2 + 1))
        behalten = np.zeros(n2 + 1, bool)
        behalten[1:] = groesse >= min(min_flaeche, max(groesse))
        vg = behalten[lab2]
    vg = ndimage.binary_fill_holes(vg)
    alpha = Image.fromarray((vg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))
    rgba = img.convert("RGBA")
    rgba.putalpha(alpha)
    bb = rgba.getbbox()
    if bb:
        rgba = rgba.crop((max(0, bb[0] - rand), max(0, bb[1] - rand), min(w, bb[2] + rand), min(h, bb[3] + rand)))
    os.makedirs(os.path.dirname(os.path.abspath(ziel)), exist_ok=True)
    rgba.save(ziel)
    print(f"{ziel}: {rgba.size[0]}x{rgba.size[1]}")
    return ziel


def main(a):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(a) < 3:
        raise SystemExit(__doc__)
    projekt, befehl, rest = a[0], a[1], a[2:]
    opt, pos, it = {}, [], iter(rest)
    for x in it:
        if x.startswith("--"):
            opt[x] = next(it)
        else:
            pos.append(x)
    if befehl == "erzeuge":
        erzeuge(projekt, pos[0], pos[1], opt.get("--modell"))
    elif befehl == "freistellen":
        box = tuple(int(v) for v in opt["--box"].split(",")) if "--box" in opt else None
        freistellen(pos[0], pos[1], float(opt.get("--toleranz", 18)), box)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
