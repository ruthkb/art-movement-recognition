"""Colour by period: which works count, equal weight per artist, and how sure a change is.

The unit is a cell: one artist in one period. Its colour is the mean of that artist's works of
that period, and a period is the mean of its cells, so every artist weighs the same in it. An
artist active in several periods has a cell in each, with the works of each. Nothing is shared
out: a painter who worked from 1880 to 1920 speaks for 1875-1899 with the works of those years
only. The cells of one artist are not independent, so every interval resamples artists with all
their cells together.
"""
from __future__ import annotations

import numpy as np

STEP, FIRST, LAST = 25, 1425, 2000
STARTS = np.arange(FIRST, LAST + 1, STEP)
P = len(STARTS)
FAR = 60  # years between a date and its artist's median date: beyond this the date is taken as wrong
NEUTRAL = 0.03  # chroma below which a colour is almost grey, as in the page's colour names
WARM, COOL = (-20, 112), (165, 325)  # OKLab hue: pink to yellow, blue-green to violet; green is neither
MEASURES = ("lightness", "contrast", "chroma", "variety", "cool")
CENTURIES = {"1425-1499": (0, 3), "1500-1599": (3, 7), "1600-1699": (7, 11), "1700-1799": (11, 15),
             "1800-1899": (15, 19), "1900-2024": (19, 24), "all": (0, 24)}


def period_of(year: np.ndarray) -> np.ndarray:
    """Index of the 25-year period, -1 outside."""
    k = (np.asarray(year) - FIRST) // STEP
    return np.where((k >= 0) & (k < P), k, -1).astype(int)


def far_dates(artist: np.ndarray, year: np.ndarray) -> np.ndarray:
    """True for a date more than FAR years from the median date of its artist."""
    out = np.zeros(len(year), bool)
    for a in range(artist.max() + 1):
        m = artist == a
        out[m] = np.abs(year[m] - np.median(year[m])) > FAR
    return out


def hue_class(lab: np.ndarray) -> np.ndarray:
    """Per colour: 0 almost grey, 1 warm, 2 cool, 3 green."""
    h = np.degrees(np.arctan2(lab[:, 2], lab[:, 1]))
    c = np.hypot(lab[:, 1], lab[:, 2])
    out = np.full(len(lab), 3)
    out[(h >= WARM[0]) & (h < WARM[1])] = 1
    out[(h % 360 >= COOL[0]) & (h % 360 < COOL[1])] = 2
    out[c < NEUTRAL] = 0
    return out


def cells(artist: np.ndarray, period: np.ndarray, values: np.ndarray, artists: int) -> np.ndarray:
    """(artists, periods, k) mean of each artist's works per period, nan where there are none."""
    at = artist * P + period
    n = np.bincount(at, minlength=artists * P)
    s = np.stack([np.bincount(at, v, artists * P) for v in values.T], -1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (s / n[:, None]).reshape(artists, P, -1)


def means(x: np.ndarray, w: np.ndarray | None = None) -> np.ndarray:
    """Cells (artists, periods, 6) -> (rounds, periods, measures). w: weight of each artist per round.

    The columns are lightness, contrast, chroma, variety, warm share, cool share. The last measure
    is cool / (warm + cool), taken on the period's totals: single works with next to no colour
    would make a mean of ratios meaningless."""
    there = ~np.isnan(x[:, :, 0])
    if w is None:
        w = np.ones((1, len(x)))
    n = w @ there
    full = np.where(there[..., None], x, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.stack([w @ full[..., k] for k in range(x.shape[2])], -1) / n[..., None]
        return np.concatenate([m[..., :4], (m[..., 5] / (m[..., 4] + m[..., 5]))[..., None]], -1)


def resample(artists: int, rounds: int, rng) -> np.ndarray:
    return rng.multinomial(artists, np.full(artists, 1 / artists), rounds).astype(np.float32)


def slope(m: np.ndarray, lo: int, hi: int) -> np.ndarray:
    """Straight-line change per century over periods lo..hi-1; every period weighs the same."""
    t = np.arange(hi - lo) * STEP / 100
    t = t - t.mean()
    return np.tensordot(m[..., lo:hi, :], t, ([-2], [0])) / (t @ t)


def five(s: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Sums over cells (..., 6) and their number (...) -> the five measures."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.concatenate([s[..., :4] / n[..., None], (s[..., 5] / (s[..., 4] + s[..., 5]))[..., None]], -1)


def slope_test(x: np.ndarray, lo: int, hi: int, rng, rounds: int = 999) -> np.ndarray:
    """p of the slopes over periods lo..hi-1, against chance: within that span, each artist gets
    the place in time of another one, all cells together (cells pushed out of the span drop out).

    Comparing with other artists of the same span keeps the test honest when the spread between
    painters itself changes, as it does: the share of cool colours varies ten times more in 1950
    than in 1550. An interval from resampling is too narrow with 25 artists to serve as a test."""
    part = x[:, lo:hi]
    a, k = np.nonzero(~np.isnan(part[:, :, 0]))
    v, w = part[a, k], hi - lo
    who, a = np.unique(a, return_inverse=True)
    mid = np.array([int(np.median(k[a == i])) for i in range(len(who))])
    real = np.abs(slope(five(*totals(v, k, w)), 0, w))
    beyond, done = np.zeros(5), 0
    while done < rounds:
        r = min(100, rounds - done)
        d = mid[rng.permuted(np.tile(np.arange(len(who)), (r, 1)), axis=1)] - mid
        to = k + d[:, a]
        ok = (to >= 0) & (to < w)
        at = (np.arange(r)[:, None] * w + to)[ok]
        s, n = totals(np.broadcast_to(v, (r, *v.shape))[ok], at, r * w)
        beyond += (np.nan_to_num(np.abs(slope(five(s, n).reshape(r, w, 5), 0, w)), nan=np.inf) >= real).sum(0)
        done += r
    return (1 + beyond) / (rounds + 1)


def totals(v: np.ndarray, at: np.ndarray, size: int):
    return np.stack([np.bincount(at, c, size) for c in v.T], -1), np.bincount(at, minlength=size)


def q_values(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg."""
    p = np.asarray(p, float)
    o = np.argsort(p)
    q = p[o] * len(p) / np.arange(1, len(p) + 1)
    out = np.empty(len(p))
    out[o] = np.minimum(1, np.minimum.accumulate(q[::-1])[::-1])
    return out


# ------------------------------------------------------------------ clouds
def apart(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Share of the pixels that would have to change bin for one cloud to become the other."""
    return np.abs(a - b).sum(-1) / 2


def halves(h: np.ndarray, rng, rounds: int = 100) -> float:
    """Mean overlap between two random halves of a period's own artists."""
    n = len(h)
    w = np.zeros((rounds, n), np.float32)
    for r in w:
        r[rng.permutation(n)[: n // 2]] = 1
    one, all_ = w @ h, h.sum(0)
    k = n // 2
    return float(1 - apart(one / k, (all_ - one) / (n - k)).mean())


def swap(h: np.ndarray, artist: np.ndarray, in_a: np.ndarray, rng, rounds: int = 199, x: np.ndarray | None = None):
    """How far apart two periods would be if it were chance which artist fell in which.

    h: the cells of both periods; artist: whose; in_a: True for the first period. An artist with
    a cell in both trades the two at random; the others are dealt out again, as many to each.
    Returns the measured distance, the mean by chance, and the share of rounds at least as far.
    With x, the six numbers of the same cells, also that share for each of the five measures."""
    n, na = len(h), int(in_a.sum())
    first = {a: i for i, a in enumerate(artist.tolist()) if in_a[i]}
    both = np.array([(first[a], i) for i, a in enumerate(artist.tolist()) if not in_a[i] and a in first], int).reshape(-1, 2)
    alone = np.setdiff1d(np.arange(n), both.ravel())
    k = int(in_a[alone].sum())
    w = np.zeros((rounds + 1, n), np.float32)
    w[0, in_a] = 1
    for r in w[1:]:
        r[rng.permutation(alone)[:k]] = 1
        r[both[np.arange(len(both)), rng.integers(0, 2, len(both))]] = 1
    one, all_ = w @ h, h.sum(0)
    d = apart(one / na, (all_ - one) / (n - na))
    out = float(d[0]), float(d[1:].mean()), float((1 + (d[1:] >= d[0]).sum()) / (rounds + 1))
    if x is None:
        return out
    s = w @ x
    m = np.abs(five(x.sum(0) - s, np.full(len(w), n - na)) - five(s, np.full(len(w), na)))
    return *out, (1 + (m[1:] >= m[0]).sum(0)) / (rounds + 1)


# ------------------------------------------------------------------ shuffled time
def moved(x: np.ndarray, rng) -> np.ndarray:
    """Gives each artist the place in time of another one drawn at random, all cells together."""
    there = ~np.isnan(x[:, :, 0])
    mid = np.array([int(np.median(np.flatnonzero(t))) if t.any() else 0 for t in there])
    d = mid[rng.permutation(len(x))] - mid
    out = np.full_like(x, np.nan)
    for a, s in enumerate(d):
        lo, hi = max(0, s), min(P, P + s)
        out[a, lo:hi] = x[a, lo - s:hi - s]
    return out
