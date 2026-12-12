"""Stage 2 of the screen for the colour visualizations (stage 1: scripts/screen_viz.py).

Zero-shot prompts alone get the clear cases right but only about 73 % of the borderline ones. So
a logistic regression is trained on the SigLIP 2 image embeddings with:
  * data_manifest/viz_screen_labels.csv: 240 borderline images labelled by eye (98 polluted);
  * the clear cases from the zero-shot scores: polluted when a kind scores >= 0.65, clean when
    every kind scores < 0.08 (1,500 drawn at random).
On the hand-labelled images, in 5-fold cross-validation, it gets 90 % right (precision 0.94,
recall 0.80 for "polluted"). Hand-labelled images keep their label.

"Polluted" means the photo shows more than the work: the wall or room around it, architecture,
real people, a real place, a sign or a letter. For prehistory, antiquity and graffiti a wall, a
rock face or lettering is the work, so stage 1 counts only people there. Frames alone are kept.
Prehistory and antiquity use a stricter cut (0.65 instead of 0.5): their isolated objects on a
plain background (jewellery, coins, statues, petroglyph tracings) scored 0.50 to 0.64 and are the
works themselves.

Writes data_manifest/viz_exclude.csv (id, movement_2015, reason, p).

    python -I scripts/screen_viz_fit.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.movements import ENGLISH, order  # noqa: E402

KINDS = ["wall_or_room", "people", "photo_of_a_place", "text"]
STRICT = {"1 - Pre_historia": 0.65, "2 - Antiga": 0.65}
C, SEED = 3.0, 2015


def model():
    return LogisticRegression(alpha=1 / C, max_iter=3000)


def main():
    z = np.load(ROOT / "data/screen/scores.npz")
    ids, mov = z["id"], z["movement"]
    kinds = np.stack([z[k] for k in KINDS], 1)
    score, reason = kinds.max(1), np.array([k.replace("_", " ") for k in KINDS])[kinds.argmax(1)]
    with np.load(ROOT / "data/features/siglip2.npz") as e:
        assert (e["id"] == ids).all()
        E = e["emb"] / np.linalg.norm(e["emb"], axis=1, keepdims=True)
    labels = {r["id"]: int(r["polluted"]) for r in csv.DictReader(open(ROOT / "data_manifest/viz_screen_labels.csv"))}
    at = {i: k for k, i in enumerate(ids)}
    H = np.array([at[i] for i in labels])
    y = np.array(list(labels.values()))
    rng = np.random.default_rng(SEED)
    auto_bad = np.setdiff1d(np.where(score >= 0.65)[0], H)
    auto_good = np.setdiff1d(rng.choice(np.where(score < 0.08)[0], 1500, replace=False), H)

    def fit(h):
        X = np.concatenate([E[H[h]], E[auto_bad], E[auto_good]])
        Y = np.concatenate([y[h], np.ones(len(auto_bad)), np.zeros(len(auto_good))])
        w = np.concatenate([np.full(len(h), 3.0), np.ones(len(auto_bad) + len(auto_good))])
        return model().fit(X, Y, sample_weight=w)

    cv = np.zeros(len(H))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(H, y):
        cv[te] = fit(tr).predict_proba(E[H[te]])[:, 1]
    tp, fp, fn = ((cv >= .5) & (y == 1)).sum(), ((cv >= .5) & (y == 0)).sum(), ((cv < .5) & (y == 1)).sum()
    print(f"cross-validated on the {len(H)} hand-labelled images: accuracy {((cv >= .5) == y).mean():.3f}, "
          f"precision {tp / (tp + fp):.2f}, recall {tp / (tp + fn):.2f}")

    p = fit(np.arange(len(H))).predict_proba(E)[:, 1]
    p[H] = y
    cut = np.array([STRICT.get(m, 0.5) for m in mov])
    out = p >= cut
    # the reason is the zero-shot kind that scored highest (hand labels: the same)
    order_ = np.where(out)[0][np.argsort(-p[out])]
    with open(ROOT / "data_manifest/viz_exclude.csv", "w", newline="", encoding="utf8") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "movement_2015", "reason", "p"])
        for k in order_:
            wr.writerow([ids[k], mov[k], reason[k], f"{p[k]:.2f}"])
    np.save(ROOT / "data/screen/p_polluted.npy", p)
    print(f"{out.sum()} of {len(ids)} images left out of the colour visualizations")
    for m in sorted(set(mov), key=order):
        k = mov == m
        print(f"  {ENGLISH[m]:22s} {out[k].sum():4d} of {k.sum():5d}")


if __name__ == "__main__":
    main()
