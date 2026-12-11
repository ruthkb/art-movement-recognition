"""BIC (colour) and Unser (texture) descriptors, as in the 2015 pipeline.

2015 used the C descriptor library from Unicamp (Penatti, Valle and Torres,
"Comparative study of global color and texture descriptors for web image
retrieval", JVCIR 2012). That library is not redistributable here, so both
descriptors are reimplemented from their papers with the same output sizes:
BIC = 128 values, Unser = 32 values.

The value *scale* matters, because the 2015 SVM used a fixed RBF gamma (0.01)
on the raw bytes. Two things fix it, both read from the support vectors of the
surviving 2015 models (`models/bic.xml`, `models/unser.xml`, trained in the
Computer Vision course with the same library):

* BIC: every value is one of the ASCII digits '0'..'9' (bytes 48..57), so the
  library log-compressed each bin to 10 levels, as in Stehling et al. 2002.
  `bic()` does the same (0..9; the +48 offset does not change RBF distances).
* Unser: the library's byte mapping is unknown, but each of the 32 values has
  a typical mean and spread in the 2015 vectors (UNSER_2015_MEAN / _STD).
  `unser()` returns the raw statistics and `unser_bytes()` maps them, with an
  affine map fitted on the training images, to that same mean and spread.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

SIZE = 512  # 2015: every image resized to 512 x 512


def load_rgb(path) -> np.ndarray:
    img = Image.open(path).convert("RGB").resize((SIZE, SIZE), Image.BILINEAR)
    return np.asarray(img, dtype=np.uint8)


def _log_levels(h: np.ndarray, total: int) -> np.ndarray:
    """Stehling's compression: share of pixels scaled to 0..255, then 0 / (0,1) / [1,2) / [2,4) ... [128,255] -> 0..9."""
    x = 255.0 * h / total
    out = np.zeros(h.shape, dtype=np.uint8)
    nz = h > 0
    out[nz] = np.where(x[nz] < 1, 1, np.floor(np.log2(np.maximum(x[nz], 1))) + 2).clip(1, 9)
    return out


def bic(rgb: np.ndarray) -> np.ndarray:
    """Border/Interior pixel Classification (Stehling, Nascimento, Falcao 2002).

    RGB quantized to 4 levels per channel (64 colours). A pixel is *interior*
    when its 4 neighbours have the same quantized colour, *border* otherwise
    (pixels on the image edge count as border). Returns 64 border bins followed
    by 64 interior bins.
    """
    q = (rgb >> 6).astype(np.int32)
    c = q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]
    interior = np.zeros_like(c, dtype=bool)
    core = c[1:-1, 1:-1]
    interior[1:-1, 1:-1] = (
        (core == c[:-2, 1:-1]) & (core == c[2:, 1:-1]) & (core == c[1:-1, :-2]) & (core == c[1:-1, 2:])
    )
    border_h = np.bincount(c[~interior], minlength=64)
    interior_h = np.bincount(c[interior], minlength=64)
    return np.concatenate([_log_levels(border_h, c.size), _log_levels(interior_h, c.size)])


def _stats(sum_h: np.ndarray, diff_h: np.ndarray) -> list[float]:
    """Unser's 8 features from normalized sum (0..510) and difference (-255..255) histograms."""
    i = np.arange(sum_h.size, dtype=np.float64)          # sum index s
    j = np.arange(diff_h.size, dtype=np.float64) - 255   # difference d
    mean = 0.5 * (i * sum_h).sum()
    contrast = (j * j * diff_h).sum()
    correlation = 0.5 * (((i - 2 * mean) ** 2 * sum_h).sum() - contrast)
    energy = (sum_h ** 2).sum() * (diff_h ** 2).sum()
    nz_s, nz_d = sum_h[sum_h > 0], diff_h[diff_h > 0]
    entropy = -(nz_s * np.log(nz_s)).sum() - (nz_d * np.log(nz_d)).sum()
    homogeneity = (diff_h / (1 + j * j)).sum()
    max_prob = float(sum_h.max())
    std = np.sqrt(max(0.0, 0.5 * (((i - 2 * mean) ** 2 * sum_h).sum() + contrast)))
    return [mean, contrast, correlation, energy, entropy, homogeneity, max_prob, std]


def unser(rgb: np.ndarray) -> np.ndarray:
    """Sum and difference histograms (Unser 1986): 8 statistics x 4 directions = 32 raw floats."""
    g = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.int32)
    feats: list[float] = []
    for dy, dx in ((0, 1), (-1, 1), (-1, 0), (-1, -1)):  # 0, 45, 90, 135 degrees
        a = g[max(0, -dy): g.shape[0] - max(0, dy), max(0, -dx): g.shape[1] - max(0, dx)]
        b = g[max(0, dy): g.shape[0] + min(0, dy) or None, max(0, dx): g.shape[1] + min(0, dx) or None]
        a, b = a[: b.shape[0], : b.shape[1]], b[: a.shape[0], : a.shape[1]]
        s = np.bincount((a + b).ravel(), minlength=511).astype(np.float64)
        d = np.bincount((a - b + 255).ravel(), minlength=511).astype(np.float64)
        feats += _stats(s / s.sum(), d / d.sum())
    return np.asarray(feats, dtype=np.float64)


# Mean and standard deviation of each Unser value in the 1,960 support vectors of the
# 2015 model (models/unser.xml in the 2015 material). Layout: 4 directions x 8 values.
UNSER_2015_MEAN = np.array([
    243.4, 3.6, 131.0, 174.2, 26.6, 231.6, 230.2, 62.3, 241.7, 4.7, 129.7, 166.6, 27.5, 228.5, 228.0, 61.4,
    243.7, 3.1, 131.8, 175.9, 26.4, 232.4, 230.8, 62.9, 241.8, 4.6, 129.8, 166.8, 27.4, 228.6, 228.1, 61.4])
UNSER_2015_STD = np.array([
    4.96, 2.29, 2.23, 31.23, 10.87, 10.57, 10.72, 14.07, 5.5, 2.41, 1.37, 32.35, 10.95, 11.25, 11.4, 13.88,
    4.59, 1.72, 2.95, 28.94, 10.52, 9.4, 9.96, 14.99, 5.43, 2.33, 1.42, 32.17, 10.95, 11.15, 11.32, 13.92])


def unser_bytes(raw: np.ndarray, train_mask: np.ndarray) -> np.ndarray:
    """Map raw Unser statistics (N, 32) to bytes with the 2015 per-value mean and spread.

    Open choice: the 2015 library's own mapping is unknown, and its statistics may be
    ordered differently. Matching each position's mean and spread reproduces the scale
    the fixed gamma = 0.01 saw in 2015, which is what drives the SVM's behaviour.
    The affine map is fitted on training images only.
    """
    mu = raw[train_mask].mean(0)
    sd = raw[train_mask].std(0) + 1e-12
    z = (raw - mu) / sd
    return np.round(np.clip(z * UNSER_2015_STD + UNSER_2015_MEAN, 0, 255)).astype(np.uint8)


def extract(path) -> dict[str, np.ndarray]:
    """BIC levels (128, uint8) and raw Unser statistics (32, float); see unser_bytes()."""
    rgb = load_rgb(path)
    return {"bic": bic(rgb), "unser_raw": unser(rgb)}
