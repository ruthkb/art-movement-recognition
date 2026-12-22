"""The null against brute force, and the colour rules. A few seconds, no data needed.

    python -I -X utf8 scripts/atlas/harmony/test_harmony.py
"""
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
import model  # noqa: E402
import palette  # noqa: E402

rng = np.random.default_rng(1)


def test_sets_against_listing_them_all():
    y = rng.exponential(size=(1, 6))
    for k in range(1, 6):
        sets = list(combinations(range(6), k))
        p = np.array([np.prod(y[0, list(s)]) for s in sets])
        p /= p.sum()
        for c in range(6):
            assert np.isclose(model.one(y, 6)[0, c, k], sum(q for s, q in zip(sets, p) if c in s))
            for d in range(c):
                assert np.isclose(model.two(y, 6)[0, c, d, k], sum(q for s, q in zip(sets, p) if c in s and d in s))


def test_expected_equals_the_mean_of_many_draws():
    tones, n = [np.arange(4), np.arange(4, 9)], 60000
    who = np.repeat(["a", "b", "c"], [n // 2, n // 3, n - n // 2 - n // 3])
    k = [rng.integers(0, 4, n), rng.integers(1, 5, n)]
    y = [rng.exponential(size=(1, 4)) + .1, rng.exponential(size=(1, 5)) + .1]
    there = np.hstack([model.draw(np.repeat(a, n, 0), b, rng) for a, b in zip(y, k)])
    W, w = model.Works(there, who, tones), np.full((1, 3), 1 / 3)
    e, off = W.expected(w)
    far = ~np.eye(9, dtype=bool)
    assert off < 1e-5 and np.abs(W.observed(w)[0] - e[0])[far].max() < 0.006


def test_every_artist_weighs_the_same():
    there = np.array([[1, 1]] * 9 + [[0, 1]], bool)
    W = model.Works(there, np.array(["a"] * 9 + ["b"]), [np.arange(2)])
    assert np.isclose(W.observed(np.full((1, 2), .5))[0, 0, 1], .5)


def test_shades():
    names, of_bin = palette.grouping(lambda n, x: n)
    near, at = palette.shades(of_bin, palette.in_gamut(), len(names)), {n: i for i, n in enumerate(names)}
    say = lambda a, b: near[at[a], at[b]]  # noqa: E731
    assert (near == near.T).all()
    for a, b in ((("blue", ""), ("blue", "dark")), (("blue", ""), ("grey", "light")), (("grey", "dark"), ("violet", "")), (("orange", ""), ("brown", "")),
                 (("pink", ""), ("violet", "dark")), (("black", ""), ("white", "")), (("red", ""), ("orange", "light"))):
        assert say(a, b) and say(b, a), (a, b)
    for a, b in ((("blue", ""), ("orange", "")), (("red", ""), ("green", "")), (("blue", ""), ("pink", "")), (("blue", ""), ("white", ""))):
        assert not say(a, b), (a, b)


def test_false_discovery():
    assert np.allclose(model.false_discovery(np.array([.01, .04, .03, .5])), [.04, .16 / 3, .16 / 3, .5])


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
