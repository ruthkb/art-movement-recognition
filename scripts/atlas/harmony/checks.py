"""Does the analysis find links where there are none? The whole of it, on works whose colours were drawn.

* shuffled       every work keeps its number of dark, mid and light colours; which ones they are
                 is drawn as the null says. No pair goes together: any link is false.
* own palettes   harder: every artist also has likes and dislikes of their own, as strong as those
                 measured, but the liking for one colour says nothing about another. Each artist
                 takes, colour by colour, the frequency of an artist of the movement drawn at random.

Runs from build.py --checks, or alone on the colours build.py kept:

    ART_DATA=<path to data/> python -I -X utf8 scripts/atlas/harmony/checks.py
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model  # noqa: E402

ROUNDS, DRAWS = 6, 300


def shuffled(there, mv, who, tones, rng, own: bool) -> np.ndarray:
    out = np.zeros_like(there)
    for m in np.unique(mv):
        s = np.flatnonzero(mv == m)
        W = model.Works(there[s], who[s], tones)
        A = len(W.artists)
        ys, _, _ = W.weights(np.full((1, A), 1 / A))
        artist = np.searchsorted(W.artists, who[s])
        for t, y in zip(tones, ys):
            per = np.repeat(y, A, 0)
            if own:
                hits = W.x[:, t] * W.n[:, None]
                odds = (hits + 0.5) / (W.n[:, None] - hits + 0.5)
                mean = np.exp(np.log(odds).mean(0))
                borrowed = rng.integers(A, size=(A, len(t)))
                per = per * odds[borrowed, np.arange(len(t))] / mean
            out[np.ix_(s, t)] = model.draw(per[artist], there[np.ix_(s, t)].sum(1), rng)
    return out


def one_round(job):
    from build import analyse, decide
    there, mv, who, tones, near, seed, own = job
    fake = shuffled(there, mv, who, tones, np.random.default_rng(seed), own)
    res = analyse(fake, mv, who, tones, DRAWS, seed)
    decide(res, near)
    p = np.concatenate([r["p"][r["tested"]] for m, r in res.items() if m != "all"])
    mvs = [r for m, r in res.items() if m != "all"]
    return [int(sum(r["link"].sum() for r in mvs)), int(sum(r["rare"].sum() for r in mvs)), int(res["all"]["link"].sum()), int(res["all"]["rare"].sum()),
            len(p), float((p < 0.05).mean())]


def run(there, mv, who, tones, near, workers, say) -> dict:
    out, kinds = {}, (("shuffled", False), ("own palettes", True))
    with ProcessPoolExecutor(workers) as ex:
        every = np.array(list(ex.map(one_round, [(there, mv, who, tones, near, 100 + k, own) for _, own in kinds for k in range(ROUNDS)])), float)
    for (label, _), got in zip(kinds, every.reshape(len(kinds), ROUNDS, -1)):
        out[label] = {"rounds": ROUNDS, "tests_per_round": round(float(got[:, 4].mean())), "false_links_per_round": round(float(got[:, 0].mean()), 2),
                      "worst_round": int(got[:, 0].max()), "false_rare_per_round": round(float(got[:, 1].mean()), 2),
                      "false_links_all": round(float(got[:, 2].mean()), 2), "false_rare_all": round(float(got[:, 3].mean()), 2),
                      "p_below_0.05": round(float(got[:, 5].mean()), 3)}
        say(f"check, {label}: {out[label]}")
    return out


if __name__ == "__main__":
    from build import KEEP
    from palette import PRESENT
    with np.load(KEEP / "harmony_shares.npz") as z:
        there, mv, who, near, tone = z["share"] >= PRESENT, z["movement"], z["artist"], z["near"], z["tone"]
    found = run(there, mv, who, [np.flatnonzero(tone == t) for t in range(3)], near, 3, print)
    path = KEEP / "harmony_report.json"
    path.write_text(json.dumps(json.loads(path.read_text("utf8")) | {"checks": found}, ensure_ascii=False, indent=1), "utf8")
