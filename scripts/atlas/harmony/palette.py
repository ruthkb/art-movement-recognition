"""The nameable colours of the Harmony room: which there are, which are only shades of each other,
and how much of every work each one covers.

Start: the colour names the site already uses (atlas/src/core/oklab.js `colourName`), with the
four tinted greys joined into grey: a hue and a tone (dark, mid, light), 36 names that occur.
A name is kept when it says something about the work and not about the photograph:

* two photographs of the same work agree on whether it is there: Cohen's kappa >= 0.40 over the
  works that are both in the 2026 comparison set and in WikiArt;
* it is there in at least 3 % of the works (every artist the same within a movement, every
  movement the same).

The others join the kept colour nearest to them in OKLab. The number of colours is the result of
these two rules; build.py prints what 16, 36 and 63 names would give. Finer names do not agree less
on average, but they add colours too rare to test; coarser ones lose dark blue against light blue.

A colour is PRESENT in a work from 2 % of its area. Agreement between two photographs is flat from 1 % to
5 %, so it does not choose; 2 % still names nine tenths of the area of a work. build.py repeats
the analysis at 1 % and 5 %.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from common.oklab import BINS, NA, NB, NL, bin_centre, bin_index, from_srgb

PRESENT = 0.02
MIN_KAPPA, MIN_WORKS = 0.40, 0.03
PIXELS = 128 * 128
SOURCES = ("base", "open", "wikiart")
HUES = [(10, "pink"), (45, "red"), (75, "orange"), (112, "yellow"), (128, "olive"), (165, "green"), (215, "teal"),
        (285, "blue"), (325, "violet"), (361, "pink")]
RING = ["pink", "red", "orange", "yellow", "olive", "green", "teal", "blue", "violet"]  # the hue circle, closed
ON_RING = {"brown": ("orange", "yellow"), "beige": ("orange", "yellow")}  # dark and pale versions of these two
NEUTRAL = {"black", "white", "grey"}


def colour_name(L: float, a: float, b: float) -> tuple[str, str]:
    """(hue, tone) with tone dark, light or "": the same rules as colourName in oklab.js."""
    c, h = np.hypot(a, b), np.degrees(np.arctan2(b, a))
    if L < 0.2 and c < 0.045:
        return "black", ""
    if L > 0.94 and c < 0.03:
        return "white", ""
    tone = "dark" if L < 0.38 else "light" if L > 0.75 else ""
    if c < 0.03:
        return "grey", tone
    hue = next(n for top, n in HUES if h % 360 < top)
    if hue == "yellow" and L < 0.72 and h % 360 > 98:
        hue = "olive"
    if hue in ("orange", "yellow") and L < 0.62 and c < 0.13:
        hue = "brown"
    elif hue in ("orange", "yellow") and c < 0.075:
        hue = "beige"
    return hue, tone


CENTRES = bin_centre(np.arange(BINS))
NAMES = [colour_name(*x) for x in CENTRES]


def grouping(f) -> tuple[list, np.ndarray]:
    """The distinct values of f(name, centre) and, for every fine bin, which one it has."""
    keys = [f(n, x) for n, x in zip(NAMES, CENTRES)]
    u = sorted(set(keys))
    at = {k: i for i, k in enumerate(u)}
    return u, np.array([at[k] for k in keys])


@lru_cache(3)
def histograms(npz) -> tuple[np.ndarray, ...]:
    """ids, indptr, indices, count of one source: 165 MB for the three, read once."""
    with np.load(npz) as z:
        return z["id"], z["indptr"], z["indices"], z["count"]


def shares(npz, of_bin: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    """ids and (images, k) share of each image's area per colour, 4,000 images at a time."""
    ids, ptr, ix, n = histograms(npz)
    out = np.zeros((len(ids), k), np.float32)
    for lo in range(0, len(ids), 4000):
        hi = min(len(ids), lo + 4000)
        s, row = slice(ptr[lo], ptr[hi]), np.repeat(np.arange(hi - lo), np.diff(ptr[lo:hi + 1]))
        out[lo:hi] = np.bincount(row * k + of_bin[ix[s]], n[s], (hi - lo) * k).reshape(-1, k) / PIXELS
    return ids, out


def twice_photographed(atlas, allowed: set[str]) -> list[tuple[str, str]]:
    """Works in both sets, chosen without looking at colour, as in photo_noise.py."""
    with np.load(atlas / "repeats.npz") as z:
        i, j, d = z["i"], z["j"], z["detail"]
        m = (z["source"][i] == 0) & (z["source"][j] == 2) & z["same_artist"] & (d >= 0.6)
        i, j, d = z["id"][i[m]], z["id"][j[m]], d[m]
    out, seen = [], set()
    for k in np.argsort(-d, kind="stable"):
        a, b = str(i[k]), str(j[k])
        if a in allowed and a not in seen and b not in seen:
            out.append((a, b))
            seen |= {a, b}
    return out


def kappa(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Agreement beyond chance, per column of two boolean tables."""
    p, q = x.mean(0), y.mean(0)
    by_chance = p * q + (1 - p) * (1 - q)
    return ((x == y).mean(0) - by_chance) / np.maximum(1 - by_chance, 1e-9)


def join(names, area, kap, there) -> tuple[list, np.ndarray]:
    """Kept names, and for every start name the kept one it becomes. area: (names, 4) pixels, L, a, b."""
    keep = (kap >= MIN_KAPPA) & (there >= MIN_WORKS)
    kept = np.flatnonzero(keep)
    to = np.empty(len(names), int)
    for k, (hue, _) in enumerate(names):
        pool = [j for j in kept if (names[j][0] in NEUTRAL) == (hue in NEUTRAL)]
        to[k] = k if keep[k] else min(pool, key=lambda j: np.linalg.norm(area[k, 1:] - area[j, 1:]))
    return [names[j] for j in kept], np.searchsorted(kept, to)


def shades(of_bin: np.ndarray, used: np.ndarray, k: int) -> np.ndarray:
    """(k, k) True where two colours are neighbours, so that appearing together says little:
    * the same or adjoining hues on the circle, in any tone, or two neutrals;
    * a common border in OKLab, where one surface with a little shading falls on both sides;
    * grey and a hue that fades into it (every hue but strong orange and yellow), in any tone. In
      works with blue, the cool part of the grey is 26 %, against 7 % in works without: much of it is the same
      blue, losing strength."""
    near = np.eye(k, dtype=bool)
    g, u = of_bin.reshape(NL, NA, NB), used.reshape(NL, NA, NB)
    for ax in range(3):
        a, b = np.moveaxis(g, ax, 0), np.moveaxis(u, ax, 0)
        m = b[1:] & b[:-1]
        near[a[1:][m], a[:-1][m]] = True
    near |= near.T
    grey = np.array([n[0] == "grey" for n in NAMES])
    hues = [set() for _ in range(k)]
    for i in np.flatnonzero(used):
        h = NAMES[i][0]
        hues[of_bin[i]].update(["neutral"] if h in NEUTRAL else ON_RING.get(h, (h,)))
    greys = np.unique(of_bin[grey])
    fades = {h for c in range(k) for h in hues[c] if near[c, greys].any()} - {"neutral"}
    for c in range(k):
        if hues[c] & fades:
            near[c, greys] = near[greys, c] = True
        for d in range(c):
            gap = [abs(RING.index(x) - RING.index(y)) if x in RING and y in RING else 99 * (x != y)
                   for x in hues[c] for y in hues[d]]
            near[c, d] |= min(min(v, len(RING) - v) if v < 99 else v for v in gap or [99]) <= 1
    return near | near.T


def in_gamut() -> np.ndarray:
    v = np.arange(0, 256, 3)
    out = np.zeros(BINS, bool)
    for r in v:
        out[bin_index(from_srgb(np.stack(np.meshgrid([r], v, v, indexing="ij"), -1).reshape(-1, 3)))] = True
    return out
