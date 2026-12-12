"""Per image, the colour summaries for the visualizations -> data/features/colour.npz

* mean_rgb: the mean RGB colour, as in 2015, after converting the image to sRGB with its
  embedded ICC profile (about 10 % of the Commons files are Adobe RGB or eciRGB; read as sRGB
  they look duller).
* hsv_rgb: the mean taken in HSV instead: mean saturation, mean value (brightness), and the
  circular mean of hue weighted by each pixel's chroma (S x V), so grey pixels don't vote. Back
  to RGB. Averaging RGB lets complementary colours cancel into grey (a yellow, blue and red
  Kandinsky averages to nearly grey); averaging in HSV keeps the saturation the eye sees.

Images are read at about 128 x 128 (the mean barely changes with size). The classification
features (data/features/original.npz) are not touched.

    python -I scripts/extract_colour.py [--workers 4]
"""
from __future__ import annotations

import argparse
import io
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms

ROOT = Path(__file__).resolve().parents[1]
SIZE = 128
_SRGB = None


def to_srgb(im: Image.Image) -> Image.Image:
    global _SRGB
    icc = im.info.get("icc_profile")
    im = im.convert("RGB")
    if not icc:
        return im
    try:
        if _SRGB is None:
            _SRGB = ImageCms.createProfile("sRGB")
        return ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), _SRGB, outputMode="RGB")
    except Exception:  # noqa: BLE001  (broken or unsupported profile: keep the pixels as they are)
        return im


def hsv_mean(rgb: np.ndarray) -> np.ndarray:
    """rgb: (n, 3) floats in 0..1 -> one RGB colour from the HSV means."""
    mx, mn = rgb.max(1), rgb.min(1)
    c = mx - mn
    v = mx
    s = np.where(mx > 0, c / np.maximum(mx, 1e-9), 0.0)
    r, g, b = rgb.T
    safe = np.maximum(c, 1e-9)
    h = np.where(mx == r, ((g - b) / safe) % 6, np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) / 6
    w = c  # chroma = S x V
    if w.sum() > 1e-6:
        ang = 2 * np.pi * h
        H = (np.arctan2((w * np.sin(ang)).sum(), (w * np.cos(ang)).sum()) / (2 * np.pi)) % 1
    else:
        H = 0.0
    S, V = s.mean(), v.mean()
    k = (np.array([5, 3, 1]) + H * 6) % 6
    return V - V * S * np.clip(np.minimum(k, 4 - k), 0, 1)


def work(i: str):
    with Image.open(ROOT / "data/images" / f"{i}.jpg") as im:
        im.draft("RGB", (SIZE * 2, SIZE * 2))
        icc = bool(im.info.get("icc_profile"))
        px = np.asarray(to_srgb(im).resize((SIZE, SIZE), Image.BILINEAR), np.float64).reshape(-1, 3) / 255
    return i, px.mean(0) * 255, hsv_mean(px) * 255, icc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    with np.load(ROOT / "data/features/original.npz") as z:
        ids = z["id"].tolist()
    t0, out = time.time(), {}
    with ProcessPoolExecutor(a.workers) as ex:
        for n, (i, m, h, icc) in enumerate(ex.map(work, ids, chunksize=64), 1):
            out[i] = (m, h, icc)
            if n % 2000 == 0:
                print(f"  {n}/{len(ids)}  {time.time() - t0:.0f}s", flush=True)
    np.savez(ROOT / "data/features/colour.npz", id=np.array(ids),
             mean_rgb=np.array([out[i][0] for i in ids], np.float32),
             hsv_rgb=np.array([out[i][1] for i in ids], np.float32),
             icc=np.array([out[i][2] for i in ids]))
    print(f"data/features/colour.npz: {len(ids)} images, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
