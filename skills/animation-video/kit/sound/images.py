"""Images for the one-off: generate with a fixed style block (paid) and cut out by flood fill from the edge (local).

  python -X utf8 images.py <project> generate <prompts.json> <name> [--model M]
        -> assets\\images\\gen\\<name>_<k>.png (never overwrites)
  python -X utf8 images.py <project> cutout <image> <target.png> [--tolerance 18] [--box x0,y0,x1,y1]
        -> PNG with alpha: everything reachable from the edge in the background colour becomes transparent

prompts.json: {"style": "<fixed style block>", "images": {"<name>": "<motif>"}, "model": optional,
               "aspect_ratio": "16:9", "size": "2K", "text_allowed": false}
Without text_allowed, generate appends the sentence NO_TEXT: text belongs in the HTML, not in the image.
Cutout needs an even background and motifs without shadows (ask for that in the prompt).
"""
import base64, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import orc  # noqa: E402

IMAGE_MODEL = "google/gemini-3-pro-image"
NO_TEXT = ("Absolutely no text, no letters, no numbers, no words, no logos, no watermarks, no signatures. "
           "Plain uniform background, objects do not cast any shadow.")


def image_readable(data, ext):
    """Pillow opens the image completely, and the detected format matches the extension (png -> PNG, jpg -> JPEG)."""
    import io
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            return im.width > 0 and im.height > 0 and im.format == {"png": "PNG", "jpg": "JPEG"}[ext]
    except Exception:
        return False


def generate(project, prompt_file, name, model=None):
    with open(prompt_file, encoding="utf-8") as f:
        pd = json.load(f)
    if not pd.get("style"):
        raise SystemExit(f"{prompt_file}: 'style' missing (fixed style block for all images of the film)")
    if name not in (pd.get("images") or {}):
        raise SystemExit(f"{prompt_file}: no image '{name}' under 'images'")
    model = model or pd.get("model") or IMAGE_MODEL
    prompt = pd["images"][name].strip() + "\n\n" + pd["style"].strip()
    if not pd.get("text_allowed"):
        prompt += "\n" + NO_TEXT
    cfg = {"aspect_ratio": pd.get("aspect_ratio", "16:9")}
    if model.startswith("google/"):
        cfg["image_size"] = pd.get("size", "2K")
    try:                                # checking the result needs Pillow: settle that before the paid call
        import PIL  # noqa: F401
    except ImportError:
        raise SystemExit(f"generate needs Pillow to check the image: \"{sys.executable}\" -m pip install pillow") from None
    with open(os.path.join(project, "script.json"), encoding="utf-8") as f:
        budget = json.load(f).get("budget_usd")
    c = orc.Client(project, budget)
    d = c.chat(model, [{"role": "user", "content": prompt}], kind="image", note=f"image {name}",
               modalities=["image", "text"], image_config=cfg)
    msg = d["choices"][0]["message"]
    images = msg.get("images") or []
    if not images:
        raise SystemExit(f"No image in the response; text: {(msg.get('content') or '')[:300]!r}")
    url = images[0]["image_url"]["url"]
    ext = "png" if "png" in url[:30] else "jpg"
    target = os.path.join(project, "assets", "images", "gen")
    os.makedirs(target, exist_ok=True)
    k = 0
    while os.path.exists(os.path.join(target, f"{name}_{k}.{ext}")):
        k += 1
    out = os.path.join(target, f"{name}_{k}.{ext}")
    data = base64.b64decode(url.split(",", 1)[1])
    if not image_readable(data, ext):           # take it as a finished image only after the check
        broken, n = out[:-len(ext) - 1] + f".broken.{ext}", 1
        while os.path.exists(broken):
            broken, n = out[:-len(ext) - 1] + f".broken-{n}.{ext}", n + 1
        with open(broken, "wb") as f:
            f.write(data)
        raise SystemExit(f"Image not readable or not a {ext.upper()} ({len(data)} bytes); kept as {broken}")
    with open(out, "wb") as f:
        f.write(data)
    print(f"{out}; ledger: {orc.costs_text(c.costs())}")
    return out


def cutout(image, target, tolerance=18, box=None, margin=20, min_area=1500):
    """Background = median of the edge pixels; whatever is reachable from the edge within the tolerance becomes transparent.
    Holes in the motif are filled, crumbs under min_area pixels removed, the edge slightly softened."""
    try:
        import numpy as np
        from PIL import Image, ImageFilter
        from scipy import ndimage
    except ImportError as e:
        raise SystemExit(f"cutout needs numpy, Pillow and scipy ({e.name} missing): "
                         f"\"{sys.executable}\" -m pip install numpy pillow scipy") from None
    img = Image.open(image)
    if box:
        img = img.crop(box)
    im = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w, _ = im.shape
    r = max(1, min(4, h // 4, w // 4))
    edge_px = np.concatenate([im[:r].reshape(-1, 3), im[-r:].reshape(-1, 3), im[:, :r].reshape(-1, 3), im[:, -r:].reshape(-1, 3)])
    bg = np.median(edge_px, axis=0)
    candidate = np.sqrt(((im - bg) ** 2).sum(-1)) < tolerance
    lab, _ = ndimage.label(candidate)
    at_edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    fg = ~np.isin(lab, list(at_edge))
    lab2, n2 = ndimage.label(fg)
    if n2:
        size = ndimage.sum(fg, lab2, range(1, n2 + 1))
        keep = np.zeros(n2 + 1, bool)
        keep[1:] = size >= min(min_area, max(size))
        fg = keep[lab2]
    fg = ndimage.binary_fill_holes(fg)
    alpha = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))
    rgba = img.convert("RGBA")
    rgba.putalpha(alpha)
    bb = rgba.getbbox()
    if bb:
        rgba = rgba.crop((max(0, bb[0] - margin), max(0, bb[1] - margin), min(w, bb[2] + margin), min(h, bb[3] + margin)))
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    rgba.save(target)
    print(f"{target}: {rgba.size[0]}x{rgba.size[1]}")
    return target


def main(a):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(a) < 3:
        raise SystemExit(__doc__)
    project, command, rest = a[0], a[1], a[2:]
    opt, pos, it = {}, [], iter(rest)
    for x in it:
        if x.startswith("--"):
            opt[x] = next(it)
        else:
            pos.append(x)
    if command == "generate":
        generate(project, pos[0], pos[1], opt.get("--model"))
    elif command == "cutout":
        box = tuple(int(v) for v in opt["--box"].split(",")) if "--box" in opt else None
        cutout(pos[0], pos[1], float(opt.get("--tolerance", 18)), box)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
