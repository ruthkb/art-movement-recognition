"""The time model on made-up works. A few seconds, no data needed.

    python -I -X utf8 scripts/atlas/time/test_time.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]
import model  # noqa: E402

rng = np.random.default_rng(1)


def world(artists=300, works=20, drift=0.0):
    """Artists with a taste of their own and a 40-year career; lightness drifts by `drift` a century."""
    start, taste = rng.integers(model.FIRST, model.LAST - 20, artists), rng.normal(0, .08, artists)
    a = np.repeat(np.arange(artists), works)
    year = start[a] + rng.integers(0, 40, len(a))
    v = np.tile([.5, .17, .04, 12, .1, .05], (len(a), 1)) + rng.normal(0, .004, (len(a), 6))
    v[:, 0] += taste[a] + drift * (year - 1700) / 100
    return a, year, v


def test_periods():
    assert model.period_of([1424, 1425, 1449, 1450, 1999, 2000, 2024, 2025]).tolist() == [-1, 0, 0, 1, 22, 23, 23, -1]


def test_far_dates():
    assert model.far_dates(np.array([0, 0, 0, 1]), np.array([1660, 1665, 1975, 1975])).tolist() == [False, False, True, False]


def test_every_artist_weighs_the_same_in_each_period():
    a, p = np.array([0] * 9 + [1, 1]), np.array([0] * 9 + [0, 1])
    v = np.zeros((11, 6))
    v[:, 0] = [1] * 9 + [0, .3]
    m = model.means(model.cells(a, p, v, 2))[0]
    assert np.isclose(m[0, 0], .5) and np.isclose(m[1, 0], .3) and np.isnan(m[2, 0])


def test_hues():
    red, yellow, green, blue, violet, grey = np.array([[.63, .22, .13], [.97, -.07, .2], [.87, -.23, .18], [.45, -.03, -.31], [.5, .12, -.15], [.5, .01, .01]])
    assert model.hue_class(np.array([red, yellow, green, blue, violet, grey])).tolist() == [1, 1, 3, 2, 2, 0]


def test_a_drift_is_found_and_its_size_is_right():
    a, y, v = world(drift=.05)
    k = model.period_of(y)
    x = model.cells(a[k >= 0], k[k >= 0], v[k >= 0], 300)
    m, r = model.means(x)[0], model.means(x, model.resample(300, 400, rng))
    s, sr = model.slope(m, 0, 24), model.slope(r, 0, 24)
    assert abs(s[0] - .05) < 3 * sr[:, 0].std() and model.slope_test(x, 0, 24, rng, 499)[0] < .005


def test_no_drift_no_trend_and_none_after_shuffling():
    p = []
    for _ in range(60):
        a, y, v = world(200, 8, drift=0)
        k = model.period_of(y)
        x = model.moved(model.cells(a[k >= 0], k[k >= 0], v[k >= 0], 200), rng)
        p.append(model.slope_test(x, 7, 15, rng, 99)[0])
    assert (np.array(p) < .05).mean() < .17  # about 5 % expected; 17 % would be 10 of 60


def test_moving_an_artist_keeps_its_works_together():
    x = np.full((3, model.P, 6), np.nan)
    x[0, 2:4], x[1, 10], x[2, 20:23] = .1, .2, .3
    y = model.moved(x, np.random.default_rng(3))
    n = (~np.isnan(y[:, :, 0])).sum(1)
    assert (n <= [2, 1, 3]).all() and n.sum() >= 4
    for i, t in enumerate((.1, .2, .3)):
        assert np.allclose(y[i][~np.isnan(y[i])], t)


def test_two_periods():
    n, bins = 40, 12
    def cloud(tilt): return rng.dirichlet(1 + tilt * np.arange(bins), n).astype(np.float32)  # noqa: E704
    who, first = np.r_[np.arange(n), np.arange(n) + n // 2], np.arange(2 * n) < n  # half the artists are in both
    d, chance, p = model.swap(np.r_[cloud(0), cloud(1)], who, first, rng)
    assert d > 2 * chance and p < .01
    p = [model.swap(np.r_[cloud(0), cloud(0)], who, first, rng, 99)[2] for _ in range(60)]
    assert .3 < np.mean(p) < .7 and np.mean(np.array(p) < .05) < .17
    same = np.tile(cloud(0)[:1], (10, 1))
    assert np.isclose(model.halves(same, rng), 1, atol=1e-5)


def test_q_values():
    assert np.allclose(model.q_values([.01, .04, .03, .5]), [.04, .16 / 3, .16 / 3, .5])


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
