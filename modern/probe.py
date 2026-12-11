"""SigLIP 2 on the 2015 split: zero-shot (prompts only) and a linear probe on the embeddings.

Reads data/features/siglip2.npz (modern/embed.py) and data_manifest/split.csv; writes
results/modern.json and results/modern_preds.csv. Needs only numpy and scikit-learn.

    python -I modern/probe.py
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.movements import order  # noqa: E402

PER_CLASS = 160  # the 2015 bagging subset size, for a like-for-like training budget


def main():
    t0 = time.time()
    d = np.load(ROOT / "data/features/siglip2.npz")
    split = {r["id"]: (r["movement_2015"], r["split"])
             for r in csv.DictReader(open(ROOT / "data_manifest/split.csv", encoding="utf8"))}
    all_ids = d["id"]
    # one row per image of the current split (embeddings made before a manifest de-duplication
    # may hold an id twice)
    first = {}
    for n, i in enumerate(all_ids):
        if i in split and i not in first:
            first[i] = n
    rows_ = np.array(sorted(first.values()))
    ids = all_ids[rows_]
    y = np.array([split[i][0] for i in ids])
    s = np.array([split[i][1] for i in ids])
    X = d["emb"][rows_]
    tr, va = s == "train", s == "valid"
    movements = sorted(set(y), key=order)

    # zero-shot: mean cosine similarity to each movement's prompts
    sim = X[va] @ d["text_emb"].T
    owner = d["text_owner"]
    score = np.stack([sim[:, owner == m].mean(1) for m in movements], 1)
    zs = np.array(movements)[score.argmax(1)]

    # linear probe on all training images, and on 160 per movement (one 2015 bagging subset)
    # C chosen by 3-fold cross-validation on the training images only
    grid = GridSearchCV(LogisticRegression(max_iter=3000), {"C": [1.0, 10.0, 100.0]}, cv=3,
                        scoring="accuracy", n_jobs=1).fit(X[tr], y[tr])
    C = float(grid.best_params_["C"])
    lp = grid.predict(X[va])
    rng = np.random.default_rng(0)
    sub = np.concatenate([rng.choice(np.flatnonzero(tr & (y == m)), min(PER_CLASS, (tr & (y == m)).sum()),
                                     replace=False) for m in movements])
    lp160 = LogisticRegression(C=C, max_iter=3000).fit(X[sub], y[sub]).predict(X[va])

    yva = y[va]
    acc = lambda p: float((p == yva).mean())
    res = {"n_train": int(tr.sum()), "n_valid": int(va.sum()), "classes": len(movements),
           "zero_shot": acc(zs), "linear_probe": acc(lp), "linear_probe_160_per_movement": acc(lp160), "linear_probe_C": C,
           "embed_ms_per_image": round(1000 * float(d["seconds_per_image"]), 1),
           "per_movement_zero_shot": {m: float((zs[yva == m] == m).mean()) for m in movements},
           "per_movement_linear_probe": {m: float((lp[yva == m] == m).mean()) for m in movements},
           "seconds": round(time.time() - t0, 1)}
    (ROOT / "results/modern.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf8")
    with open(ROOT / "results/modern_preds.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["id", "true", "zero_shot", "linear_probe", "linear_probe_160"])
        w.writerows(zip(ids[va], yva, zs, lp, lp160))
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("per_")}, indent=2))


if __name__ == "__main__":
    main()
