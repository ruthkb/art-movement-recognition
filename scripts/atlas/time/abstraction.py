"""How much of painting shows recognisable things, by date -> data/atlas/time/abstraction.json

Three kinds: "things" (a person, a place or an object is seen at once), "partly" (it is broken up,
or only hinted at) and "nothing" (no thing of the visible world; lettering alone counts here).

data_manifest/abstract_sample.csv holds 645 works sorted by eye by Claude Opus 5.6, a language model, on
sheets with no title, date or movement: in each period of 25 years artists were drawn at random,
and then one work of each, 80 from each period since 1875. A linear classifier on the SigLIP 2
embeddings learns from them and reads the other dated paintings (build.choose()).

The sample is also a fair draw, so it says how far off the classifier is: each period's share is
the classifier's mean plus the mean error found in the sample of that period (prediction-powered
inference). Errors come from classifiers that had not seen the artist. Artists weigh the same, as
in build.py, and intervals resample artists and sample together.

    python -I -X utf8 scripts/atlas/time/abstraction.py      about 1 min
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
sys.path[:0] = [str(Path(__file__).resolve().parent)]

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

import build  # noqa: E402
import model  # noqa: E402

KINDS = ("nothing", "at most partly")  # the two cuts; "things" is one minus the second
ROUNDS, FROM = 2000, 1800
DECADES = np.arange(1850, 2011, 10)
FEW = 15  # artists: a decade with fewer is not reported


def unit(x):
    x = np.asarray(x, np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def fit(x, y):
    return LogisticRegression(C=10, max_iter=2000).fit(x, y)


def shares(p, artist, bin_, bins, artists, weight):
    """(rounds, bins, 2): mean over artists of each artist's mean in the bin."""
    ok = bin_ >= 0
    at = artist[ok] * bins + bin_[ok]
    n = np.bincount(at, minlength=artists * bins).reshape(artists, bins)
    out = []
    for q in p[ok].T:
        with np.errstate(invalid="ignore"):
            c = np.nan_to_num(np.bincount(at, q, artists * bins).reshape(artists, bins) / n)
        out.append(weight @ c / np.maximum(weight @ (n > 0), 1e-9))
    return np.stack(out, -1), (n > 0).sum(0), n.sum(0)


def main():
    rng = np.random.default_rng(2015)
    w, _ = build.choose()
    ids = pq.read_table(build.ATLAS / "works.parquet", columns=["id"])["id"].to_pylist()
    row = {x: i for i, x in enumerate(ids)}
    X = unit(np.load(build.ATLAS / "siglip.npy", mmap_mode="r")[[row[i] for i in w["id"]]])
    at = {x: i for i, x in enumerate(w["id"].tolist())}
    s = list(csv.DictReader(open(build.ROOT / "data_manifest/abstract_sample.csv", encoding="utf8")))
    k = np.array([at[r["id"]] for r in s])
    seen = np.array([("things", "partly", "nothing").index(r["shows"]) for r in s])
    truth = np.stack([seen == 2, seen >= 1], 1).astype(float)

    # ---- how good it is, on artists it has not seen
    fold = rng.integers(0, 10, len(w["names"]))[w["artist"][k]]
    out = np.zeros_like(truth)
    for f in range(10):
        for c in range(2):
            out[fold == f, c] = fit(X[k][fold != f], truth[fold != f, c]).predict_proba(X[k][fold == f])[:, 1]
    late = w["year"][k] >= 1900
    test = {n: {"auc": roc_auc_score(truth[late, c], out[late, c]), "right": float(((out[late, c] > .5) == truth[late, c]).mean())} for c, n in enumerate(KINDS)}
    print("works from 1900 on, artists not seen:", test)
    p = np.stack([fit(X[k], truth[:, c]).predict_proba(X)[:, 1] for c in range(2)], 1)

    # ---- by period and by decade
    A = len(w["names"])
    boot = np.concatenate([np.ones((1, A), np.float32), model.resample(A, ROUNDS, rng)])
    err = truth - out
    sp = w["period"][k]

    def series(m, bin_, starts, near):
        """near(b): rows of the sample that say how far off the classifier is in bin b."""
        v, artists, works = shares(p[m], w["artist"][m], bin_[m], len(starts), A, boot)
        for b in range(len(starts)):
            e = err[near(b)]
            draw = np.concatenate([np.arange(len(e))[None], rng.integers(0, len(e), (ROUNDS, len(e)))])
            v[:, b] += e[draw].mean(1)
        v = np.clip(v, 0, 1)
        lo, hi = np.percentile(v[1:], [2.5, 97.5], 0)
        return [{"from": int(x), "works": int(works[b]), "artists": int(artists[b]), **{n: [round(float(q[b, c]), 3) for q in (v[0], lo, hi)] for c, n in enumerate(KINDS)}}
                for b, x in enumerate(starts) if artists[b] >= FEW], v

    every = np.ones(len(p), bool)
    first = int((FROM - model.FIRST) // model.STEP)
    per = np.where(w["period"] >= first, w["period"] - first, -1)
    periods, vp = series(every, per, model.STARTS[first:], lambda b: sp == b + first)
    dec = np.where(w["year"] >= DECADES[0], (w["year"] - DECADES[0]) // 10, -1)
    dec[dec >= len(DECADES)] = -1
    exact = np.isin(w["precision"], ("year", "circa", "decade"))
    decades, vd = series(exact, dec, DECADES, lambda b: sp == model.period_of(np.array([DECADES[b]]))[0])
    # one after another, with the chance that the sign is wrong
    steps = [{"from": periods[b]["from"], "to": periods[b + 1]["from"], **{n: [round(float(q), 3) for q in (d[0, c], *np.percentile(d[1:, c], [2.5, 97.5]))] for c, n in enumerate(KINDS)}}
             for b in range(len(periods) - 1) for d in [vp[:, b + 1] - vp[:, b]]]

    # ---- does it hold
    checks = {}
    for name, m in {"wikiart": w["source"] == "wikiart", "open": w["source"] != "wikiart", "painting only": w["medium"] == "painting"}.items():
        checks[name] = series(m, per, model.STARTS[first:], lambda b: sp == b + first)[0]
    said = np.isin(w["genre"], ("abstract", "abstract art"))  # WikiArt's own word, by other people
    has = w["genre"] != ""
    c, n, _ = shares(said[has, None].astype(float), w["artist"][has], per[has], len(model.STARTS) - first, A, boot[:1])
    checks["genre in the source"] = {int(x): round(float(c[0, b, 0]), 3) for b, x in enumerate(model.STARTS[first:])}
    direct = {int(x): [round(float(q), 3) for q in truth[sp == b + first].mean(0)] for b, x in enumerate(model.STARTS[first:])}
    # painters with works on both sides of a line
    stay = {}
    for b in range(len(model.STARTS) - first - 1):
        a, z = per == b, per == b + 1
        both = np.intersect1d(w["artist"][a], w["artist"][z])
        one = [np.mean([p[m & (w["artist"] == i)].mean(0) for i in both], 0) for m in (a, z)]
        stay[int(model.STARTS[first + b + 1])] = {"artists": len(both), "change": [round(float(q), 3) for q in one[1] - one[0]]}

    moves = {}
    for m in sorted(set(w["movement"].tolist()) - {""}):
        r = w["movement"] == m
        v, a, n = shares(p[r], w["artist"][r], np.zeros(r.sum(), int), 1, A, boot[:1])
        moves[m] = {"works": int(n[0]), "artists": int(a[0]), "nothing": round(float(v[0, 0, 0]), 3), "at most partly": round(float(v[0, 0, 1]), 3), "median year": int(np.median(w["year"][r]))}

    rep = {"test": test, "sample": len(s), "works": len(p), "periods": periods, "decades": decades, "steps": steps, "by eye alone": direct, "checks": checks, "same painters": stay, "movements": moves}
    (build.WORK / "abstraction.json").write_text(json.dumps(rep, indent=1), encoding="utf8")
    np.savez_compressed(build.WORK / "abstraction_works.npz", id=w["id"], p=p.astype(np.float32))
    for name, t in (("periods", periods), ("decades", decades), *((n, x) for n, x in checks.items() if isinstance(x, list))):
        print(f"\n{name}\nfrom  works artists   nothing              at most partly")
        for r in t:
            print(r["from"], f"{r['works']:6d} {r['artists']:6d}  ", *(f"{r[n][0]:.3f} ({r[n][1]:.3f}-{r[n][2]:.3f}) " for n in KINDS))
    print("\nsteps", *steps, sep="\n")
    print("\nby eye alone", direct, "\ngenre in the source", checks["genre in the source"], "\nsame painters", stay)
    print("\nmovements", *(f"{m:32s} {r}" for m, r in sorted(moves.items(), key=lambda x: x[1]["nothing"])), sep="\n")


if __name__ == "__main__":
    main()
