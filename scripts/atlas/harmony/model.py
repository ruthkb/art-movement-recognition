"""What chance would give, and how sure we are that a pair of colours beats it.

THE NULL. Within a movement, each work keeps how many dark, how many mid and how many light
colours it has; which ones they are is drawn, more common colours more often. So a brown that is
everywhere is expected with everything, a colourful work is expected to hold many pairs, a dark
painting is expected to hold several dark colours, and palettes that differ by movement are never
mixed. What is left is which colours go with which.

Given its number of colours in a tone, k, a work draws a set of k colours with probability
proportional to the product of their weights (conditional Bernoulli sampling); the weights are
those that give back exactly how often each colour appears in the movement. Everything is computed,
not simulated.

    observed   share of works that hold both colours: mean over the works of an artist, then over
               artists
    expected   the same share under the null, with the same weights
    ratio      observed / expected

UNCERTAINTY. Artists are re-weighted at random (Bayesian bootstrap: exponential weights), one
weight per person across movements; weights of the null are fitted again each time. The
spread is never taken as smaller than that of as many independent works as the weights are worth, given how
common each colour is: sqrt((1 - p)(1 - q) / (p q n)), the 2 x 2 table with fixed margins. When a pair happens to turn up in a few artists with one work each, the bootstrap alone
is too sure of itself (checks.py: 10 % of p-values under 0.05 on shuffled data without this floor).
p-values and intervals come from the t distribution with artists - 1 degrees of freedom.

A SECOND, LOOSER NULL keeps only how often each colour appears in the movement. The main null
fixes the size of a palette, so when neighbouring shades crowd together the distant pairs are
pushed a little below chance. The loose null errs the other way, because colourful works hold
every pair. A pair is called rarer than chance only if both say so.
"""
from __future__ import annotations

import numpy as np
from scipy import stats

TINY = 1e-300


def esp(y: np.ndarray, top: int) -> np.ndarray:
    """Elementary symmetric polynomials 0..top of each row of y."""
    e = np.zeros((len(y), top + 1))
    e[:, 0] = 1
    for c in range(y.shape[1]):
        e[:, 1:] = e[:, 1:] + y[:, c:c + 1] * e[:, :-1]
    return e


def one(y: np.ndarray, top: int) -> np.ndarray:
    """(rows, colours, k): chance that a set of k colours holds this one."""
    whole = np.maximum(esp(y, top), TINY)
    p = np.zeros((*y.shape, top + 1))
    for c in range(y.shape[1]):
        p[:, c, 1:] = y[:, c:c + 1] * esp(np.delete(y, c, 1), top)[:, :-1] / whole[:, 1:]
    return p


def two(y: np.ndarray, top: int) -> np.ndarray:
    """(rows, colours, colours, k): chance that a set of k colours holds both."""
    n = y.shape[1]
    whole = np.maximum(esp(y, top), TINY)
    p = np.zeros((len(y), n, n, top + 1))
    if top >= 2:
        for c in range(n):
            for d in range(c):
                v = (y[:, c] * y[:, d])[:, None] * esp(np.delete(y, (c, d), 1), top)[:, :-2] / whole[:, 2:]
                p[:, c, d, 2:] = p[:, d, c, 2:] = v
    return p


def fit(x: np.ndarray, h: np.ndarray, rounds: int = 400, tol: float = 1e-6) -> tuple[np.ndarray, float]:
    """Weights that give each colour its frequency x, when a share h[k] of the works has k colours."""
    def odds(p):
        p = np.clip(p, 1e-12, 1 - 1e-9)
        return p / (1 - p)
    want, y, off = odds(x), odds(x), 1.0
    for _ in range(rounds):
        got = (one(y, h.shape[1] - 1) * h[:, None]).sum(2)
        off = float(np.abs(got - x).max())
        if off < tol:
            break
        y = y * want / odds(got)
        y /= np.exp(np.log(np.maximum(y, 1e-12)).mean(1, keepdims=True))  # only ratios matter
    return y, off


class Works:
    """A movement's works, summed up per artist: all the null and the bootstrap need."""

    def __init__(self, there: np.ndarray, artist: np.ndarray, tones: list[np.ndarray]):
        self.tones, P = tones, there.astype(float)
        self.artists, who = np.unique(artist, return_inverse=True)
        A, K = len(self.artists), P.shape[1]
        self.n = np.bincount(who)
        self.x = np.stack([np.bincount(who, P[:, c], A) for c in range(K)], 1) / self.n[:, None]
        order, edge = np.argsort(who, kind="stable"), np.r_[0, np.cumsum(self.n)]
        self.both = np.stack([P[order[edge[a]:edge[a + 1]]].T @ P[order[edge[a]:edge[a + 1]]] for a in range(A)]) / self.n[:, None, None]
        k = [P[:, t].sum(1).astype(int) for t in tones]
        self.counts = {}  # per pair of tones: how the works of each artist spread over (k, k')
        for i, t in enumerate(tones):
            for j in range(i + 1):
                s, u = len(t) + 1, len(tones[j]) + 1
                self.counts[i, j] = np.bincount(who * s * u + k[i] * u + k[j], minlength=A * s * u).reshape(A, s, u) / self.n[:, None, None]

    def observed(self, w: np.ndarray) -> np.ndarray:
        return np.tensordot(w, self.both, 1)

    def weights(self, w: np.ndarray) -> tuple[list, list, float]:
        """Per tone: the null's weights, and how the works spread over k. w: (rows, artists), rows add to 1."""
        ys, hs, worst = [], [], 0.0
        for i, t in enumerate(self.tones):
            h = np.einsum("ba,akk->bk", w, self.counts[i, i])
            y, off = fit(w @ self.x[:, t], h[:, :max(1, np.flatnonzero(h.max(0) > 0)[-1]) + 1])
            ys.append(y), hs.append(h)
            worst = max(worst, off)
        return ys, hs, worst

    def expected(self, w: np.ndarray) -> tuple[np.ndarray, float]:
        B, K = len(w), self.x.shape[1]
        ys, hs, worst = self.weights(w)
        out, singles = np.zeros((B, K, K)), []
        for i, (t, y, h) in enumerate(zip(self.tones, ys, hs)):
            top = len(t)
            singles.append(one(y, top))
            out[np.ix_(range(B), t, t)] = (two(y, top) * h[:, None, None]).sum(3)
            for j in range(i):
                u = self.tones[j]
                v = np.einsum("bck,bkl,bdl->bcd", singles[i], np.tensordot(w, self.counts[i, j], 1), singles[j], optimize=True)
                out[np.ix_(range(B), t, u)] = v
                out[np.ix_(range(B), u, t)] = v.transpose(0, 2, 1)
        return out, worst

    def loose(self, w: np.ndarray) -> np.ndarray:
        x = w @ self.x
        return x[:, :, None] * x[:, None]


def log_ratio(o: np.ndarray, e: np.ndarray) -> np.ndarray:
    return np.log(np.maximum(o, 1e-7) / np.maximum(e, 1e-7))


def person_weights(people: list[str], draws: int, seed: int) -> dict[str, np.ndarray]:
    """Row 0 is the plain estimate; the rest are bootstrap draws. The same person, the same weights."""
    w = np.random.default_rng(seed).exponential(size=(len(people), draws + 1))
    w[:, 0] = 1
    return dict(zip(people, w))


def summary(o, e, share, artists: int, effective: float) -> dict[str, np.ndarray]:
    """Row 0 against the spread of the other rows, or of `effective` independent works if that is wider. share: how common each colour is."""
    r, p = log_ratio(o, e), np.clip(share, 1e-3, 1 - 1e-3)
    odds = (1 - p) / p
    sd = np.maximum(r[1:].std(0), np.sqrt(np.outer(odds, odds) / effective))
    t = stats.t(max(artists - 1, 1))
    wide = np.minimum(t.ppf(0.975) * sd, 20)  # a ratio known to a factor of e^20 is not known
    return {"observed": o[0], "expected": e[0], "log": r[0], "sd": sd, "low": np.exp(r[0] - wide), "high": np.exp(r[0] + wide),
            "p": 2 * t.sf(np.abs(r[0]) / sd)}


def false_discovery(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg q-values."""
    o = np.argsort(p)
    q = np.minimum.accumulate((p[o] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    out = np.empty(len(p))
    out[o] = np.minimum(q, 1)
    return out


def draw(y: np.ndarray, k: np.ndarray, rng) -> np.ndarray:
    """One random set per row: k[i] colours with weights y[i] (rows, colours)."""
    m, n = y.shape
    top = int(k.max())
    tail = np.zeros((n + 1, m, top + 1))  # polynomials of the colours still to be decided
    tail[n, :, 0] = 1
    for c in range(n - 1, -1, -1):
        tail[c] = tail[c + 1]
        tail[c][:, 1:] += y[:, c:c + 1] * tail[c + 1][:, :-1]
    left, out, row = k.copy(), np.zeros((m, n), bool), np.arange(m)
    for c in range(n):
        p = np.where(left > 0, y[:, c] * tail[c + 1][row, np.maximum(left - 1, 0)] / np.maximum(tail[c][row, left], TINY), 0)
        out[:, c] = rng.random(m) < p
        left -= out[:, c]
    assert not left.any()
    return out
