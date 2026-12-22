"""How much does colour change just because the same work was photographed twice?

Takes the works found both in the 2026 comparison set (Commons, the Met) and in WikiArt
(verify_duplicates.py: same fine lightness structure, correlation >= 0.6, and same artist; its
colour test is not used, or the answer would be built in) and compares the two photographs. It sets the floor below which a colour difference in the Atlas means nothing, and
the bias between sources, which matters because most of the 20th century comes from WikiArt.

Pairs whose lightness pattern was photographed very differently are missed: the real noise is
somewhat larger than printed here.

    python -I scripts/atlas/photo_noise.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import scipy.sparse as sp

ROOT = Path(__file__).resolve().parents[2]
ATLAS = ROOT / "data/atlas"


def main():
    with np.load(ATLAS / "repeats.npz") as z:
        ids, src, i, j, c, same = (z[k] for k in ("id", "source", "i", "j", "detail", "same_artist"))
    at = {x: k for k, x in enumerate(ids)}
    stats, H = np.zeros((len(ids), 6), np.float32), [None] * 2
    rows = [None] * 2
    for k, s in enumerate(("base", "wikiart")):
        with np.load(ATLAS / f"oklab_{s}.npz") as f:
            rows[k] = np.array([at[x] for x in f["id"]])
            stats[rows[k]] = f["stats"]
            H[k] = sp.csr_matrix((f["count"].astype(np.float32) / 128**2, f["indices"].astype(np.int32), f["indptr"]),
                                 shape=(len(rows[k]), 20480))
    b = np.arange(20480)  # overlap on a grid twice as coarse, so a tiny shift is not a miss
    G = sp.csr_matrix((np.ones(20480, np.float32), (b, (b // 1024 // 2) * 256 + (b // 32 % 32 // 2) * 16 + b % 32 // 2)))
    H = [h @ G for h in H]
    m = (src[i] == 0) & (src[j] == 2) & same & (c >= .6)
    i, j, c = i[m], j[m], c[m]
    order = np.argsort(-c)  # best match first, each work used once
    i, j = i[order], j[order]
    for a in (0, 1):
        u = np.sort(np.unique((i, j)[a], return_index=True)[1])
        i, j = i[u], j[u]
    pos = np.zeros(len(ids), int)
    for r in rows:
        pos[r] = np.arange(len(r))
    with np.load(ROOT / "data/features/original.npz") as z:
        lab = dict(zip(z["id"], z["label"]))
    L = np.array([lab[x] for x in ids[i]])
    rng, p = np.random.default_rng(0), np.arange(len(i))
    for m in np.unique(L):
        t = np.flatnonzero(L == m)
        p[t] = rng.permutation(t)
    q = p != np.arange(len(i))

    def overlap(a, b):
        return np.median(np.asarray(H[0][pos[a]].minimum(H[1][pos[b]]).sum(1)))

    print(f"{len(i)} works in both sources")
    print(f"colour overlap, median: same work {overlap(i, j):.2f}, another work of the movement {overlap(i[q], j[p][q]):.2f}")
    print("                 Commons  WikiArt   bias (95 %)          |difference| median   sd between works")
    for k, n in enumerate(("lightness", "contrast", "chroma", "chroma p90", "a", "b")):
        d = stats[j, k] - stats[i, k]
        print(f"{n:15s} {stats[i, k].mean():8.3f} {stats[j, k].mean():8.3f}   {d.mean():+.4f} +/- {1.96 * d.std() / len(d) ** .5:.4f}"
              f"   {np.median(abs(d)):12.3f} {stats[i, k].std():18.3f}")
    e = np.linalg.norm(stats[i][:, [0, 4, 5]] - stats[j][:, [0, 4, 5]], axis=1)
    print(f"distance between mean colours: median {np.median(e):.3f}, worst tenth above {np.quantile(e, .9):.3f}")


if __name__ == "__main__":
    main()
