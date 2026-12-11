"""2015 classifier: RBF SVMs on BIC / Unser / BIC+Unser, bagging and the V1 / V2 votes.

Input: data/features/original.npz with arrays bic (N,128), unser (N,32), mix (N,160),
label (N,) and split (N,) in {"train", "valid"} (see scripts/extract_features.py).
Writes results/original.json.
"""
from __future__ import annotations

import argparse, csv, json, time
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedKFold
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parents[1]
C, GAMMA = 7.0, 0.01            # surviving 2015 code (CvSVM C_SVC, RBF)
PER_CLASS = 160                 # images per movement in each bagging subset (report)
N_SUBSETS = 6                   # D1..D5 on BIC, plus one subset for D_unser and D_mix


def subsets(y: np.ndarray, rng: np.random.Generator) -> list[np.ndarray]:
    """Six class-balanced subsets of PER_CLASS images per movement with ~50 % overlap.

    2015 (spreadsheet): sliding windows over each class's image list, e.g. 0-50 / 25-75 /
    50-100, so consecutive subsets share half their images. Same idea here, with a
    window step of PER_CLASS // 2. Classes with too few images wrap around, which makes
    their subsets nearly identical, as the report notes.
    """
    out = [[] for _ in range(N_SUBSETS)]
    for c in np.unique(y):
        idx = rng.permutation(np.flatnonzero(y == c))
        for k in range(N_SUBSETS):
            start = k * PER_CLASS // 2
            out[k].append(np.take(idx, range(start, start + PER_CLASS), mode="wrap"))
    return [np.concatenate(s) for s in out]


def fit(X, y):
    return SVC(C=C, gamma=GAMMA, kernel="rbf", max_iter=1_000_000, tol=1e-6).fit(X.astype(np.float32), y)


def vote_v1(preds: np.ndarray) -> np.ndarray:
    return np.array([Counter(col).most_common(1)[0][0] for col in preds.T])


def vote_v2(preds: np.ndarray, errors: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    """Majority of D1..D5; ties go to the lower-error model; <=2 votes -> use D_mix.

    Note: with five voters a tie can only happen when the top answer has 2 votes or
    fewer, and then the D_mix fallback applies anyway, so the tie-break never decides.
    V2 is in effect "3+ of 5 BIC models agree, else ask D_mix".
    """
    order = np.argsort(errors)  # best model first
    out = []
    for i, col in enumerate(preds.T):
        counts = Counter(col)
        top = max(counts.values())
        tied = {c for c, n in counts.items() if n == top}
        winner = next(col[m] for m in order if col[m] in tied)
        out.append(fallback[i] if top <= 2 else winner)
    return np.array(out)


def two_class(d, pair, n=200, seed=0) -> dict:
    """2015 sanity check: two very different movements, n images each, 5-fold CV."""
    rng = np.random.default_rng(seed)
    idx = np.concatenate([rng.choice(np.flatnonzero(d["label"] == m), n, replace=False) for m in pair])
    y = d["label"][idx]
    out = {"pair": list(pair), "images_per_movement": n}
    for k in ("bic", "unser"):
        X = d[k][idx]
        accs = [(fit(X[tr], y[tr]).predict(X[te]) == y[te]).mean()
                for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(X, y)]
        out[k] = float(np.mean(accs))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default=ROOT / "data/features/original.npz")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--pair", nargs=2, default=["7 - Barroco", "12 - Impressionismo"])
    a = ap.parse_args()
    t0 = time.time()
    d = np.load(a.features, allow_pickle=True)
    y, split = d["label"], d["split"]
    tr, va = split == "train", split == "valid"
    rng = np.random.default_rng(a.seed)
    sets = subsets(y[tr], rng)
    Xtr = {k: d[k][tr] for k in ("bic", "unser", "mix")}
    Xva = {k: d[k][va] for k in ("bic", "unser", "mix")}
    ytr, yva = y[tr], y[va]

    bic_models = [fit(Xtr["bic"][s], ytr[s]) for s in sets[:5]]
    m_unser = fit(Xtr["unser"][sets[5]], ytr[sets[5]])
    m_mix = fit(Xtr["mix"][sets[5]], ytr[sets[5]])

    preds = np.stack([m.predict(Xva["bic"]) for m in bic_models])
    # Open choice: the report does not say how each model's error was measured for
    # tie-breaking. Here: error on the training images left out of that model's subset.
    errors = []
    for m, s in zip(bic_models, sets[:5]):
        out = np.setdiff1d(np.arange(len(ytr)), s)
        errors.append(1 - (m.predict(Xtr["bic"][out]) == ytr[out]).mean() if len(out) else 0.0)
    p_unser, p_mix = m_unser.predict(Xva["unser"]), m_mix.predict(Xva["mix"])
    acc = lambda p: float((p == yva).mean())
    v1, v2 = vote_v1(preds), vote_v2(preds, np.array(errors), p_mix)
    agree3 = float(np.mean([Counter(c).most_common(1)[0][1] >= 3 for c in preds.T]))
    res = {
        "n_train": int(tr.sum()), "n_valid": int(va.sum()), "classes": int(len(np.unique(y))),
        "bic_single_mean": float(np.mean([acc(p) for p in preds])),
        "unser": acc(p_unser), "mix": acc(p_mix),
        "v1": acc(v1),
        "v2_mix": acc(v2),
        "v2_share_decided_by_bic_majority": agree3,
        "v2_unser": acc(vote_v2(preds, np.array(errors), p_unser)),
        "reported_2015": {"bic": 0.396, "unser": 0.244, "v1": 0.444, "v2_mix": 0.664},
        "per_movement_v2": {m: float((v2[yva == m] == m).mean()) for m in np.unique(yva)},
        "two_class": two_class(d, a.pair, seed=a.seed),
        "minutes": round((time.time() - t0) / 60, 1),
    }
    with open(ROOT / "results/original_preds.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["id", "true", *[f"D{k + 1}" for k in range(5)], "D_unser", "D_mix", "V1", "V2"])
        for i, row in enumerate(zip(d["id"][va], yva)):
            w.writerow([*row, *preds[:, i], p_unser[i], p_mix[i], v1[i], v2[i]])
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/original.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
