"""Creates a "bad phone photo" copy of a labelled set (labels and split unchanged).

python tools/degrade.py data/cord data/cord_hard
"""
import hashlib, json, random, sys
from pathlib import Path
import numpy as np
from lock import lock_test
from PIL import Image, ImageEnhance, ImageFilter


def degrade(rng, im):
    """Grayscale image -> tilt, uneven light, noise, downscale, blur, lower contrast."""
    im = im.rotate(rng.uniform(-6, 6), expand=True, fillcolor=rng.randint(90, 160), resample=Image.BICUBIC)
    arr = np.asarray(im).astype(np.float32)
    h, w = arr.shape
    grad = np.linspace(rng.uniform(0.6, 1), rng.uniform(0.9, 1.05), w)[None, :]
    arr = arr * grad + np.random.default_rng(rng.randint(0, 1 << 30)).normal(0, 10, arr.shape)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    s = rng.uniform(0.55, 0.8)
    im = im.resize((int(w * s), int(h * s)), Image.BILINEAR)
    im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0.4, 1.1)))
    im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.5, 0.9))
    return im.convert("RGB")


src, dst = Path(sys.argv[1]), Path(sys.argv[2])
(dst / "img").mkdir(parents=True, exist_ok=True)
man = json.loads((src / "manifest.json").read_text(encoding="utf-8"))
for m in man:
    rng = random.Random(m["id"])
    im = Image.open(src / m["img"]).convert("L")
    s = rng.uniform(560, 760) / max(im.size)  # as small as a photo sent through a chat app
    im = im.resize((int(im.width * s), int(im.height * s)), Image.BILINEAR)
    degrade(rng, im).save(dst / m["img"], quality=rng.randint(30, 50))
    m["hard"] = True
lock_test(dst, [m for m in man if m["split"] == "test"])
(dst / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(man), "ảnh ->", dst)
