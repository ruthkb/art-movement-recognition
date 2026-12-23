"""Shuffled time: does the analysis find trends where there are none? Called by build.py --checks.

    works     every work gets the date and the artist label of another one at random. (Shuffling the
              dates alone is not neutral: a period with few works then keeps mostly prolific
              artists, a large one everybody, and since periods grow with time that is a trend.)
    artists   every artist, with all works together, gets the place in time of another one. This is
              the harder test: it keeps what makes neighbouring periods alike, the shared artists.
    clouds    the comparison of neighbouring periods, with the artists' places shuffled

A sound test calls about 5 % of them p < 0.05 and, after correcting for the number of tests, none.
"""
from __future__ import annotations

import numpy as np

import model


def run(w, val, x, H, ha, hp, rng, rounds=40, clouds=12):
    A, out = len(x), {}
    for name in ("works", "artists"):
        p = []
        for _ in range(rounds):
            y = model.cells(w["artist"], w["period"], val[rng.permutation(len(val))], A) if name == "works" else model.moved(x, rng)
            p.append([model.slope_test(y, lo, hi, rng, 199) for lo, hi in model.CENTURIES.values()])
        p = np.array(p)
        q = np.stack([model.q_values(r.ravel()) for r in p])
        out[name] = {"rounds": rounds, "tests": int(p.size), "p<0.05": float((p < 0.05).mean()), "q<0.05 per round": float((q < 0.05).sum(1).mean()),
                     "p<0.05 by century": (p < 0.05).mean((0, 2)), "p<0.05 by measure": (p < 0.05).mean((0, 1))}
    p = []
    for _ in range(clouds):
        mark = np.full((A, model.P, 1), np.nan)
        mark[ha, hp, 0] = np.arange(len(ha))
        y = model.moved(mark, rng)[..., 0]
        a, k = np.nonzero(~np.isnan(y))
        row = y[a, k].astype(int)
        for i in range(model.P - 1):
            m = (k == i) | (k == i + 1)
            p.append(model.swap(H[row[m]], a[m], k[m] == i, rng, 99)[2])
    p = np.array(p).reshape(clouds, -1)
    out["clouds"] = {"rounds": clouds, "tests": p.size, "p<0.05": float((p < 0.05).mean()), "q<0.05 per round": float(np.mean([(model.q_values(r) < 0.05).sum() for r in p]))}
    for n, r in out.items():
        print(f"shuffled {n:8s} {r['tests']} tests, p < 0.05 in {r['p<0.05']:.1%}, q < 0.05: {r['q<0.05 per round']:.2f} per round", flush=True)
    return out
