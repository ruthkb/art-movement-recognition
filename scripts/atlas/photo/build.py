"""What the "try a painting" page needs, from the SigLIP 2 embeddings -> data/atlas/photo/

    model.bin     float16: weights (29 x 768) and intercepts (29) of the movements, weights (2 x 768)
                  and intercepts (2) of "nothing recognisable" and "at most partly" (time/abstraction.py),
                  then the mean (768) and the axes (256 x 768) that shorten an embedding
    near.bin      int8 (works x 256): the works that can be shown, shortened, of length 127
    photo.json    movements, and per work: title, artist, year, movement, page
    im/<n>.webp   the same works, at most 200 px: public domain and CC0 only

The movements are learned from at most 12 works per artist and 900 per movement, every movement
with the same weight. --test splits by artist: nobody's work is used to judge their own.

    python -I -X utf8 -W ignore scripts/atlas/photo/build.py [--test]        about 1 min each
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts/atlas")]

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from PIL import Image  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402

from common.movements import ENGLISH  # noqa: E402
from export_cloud import NAMED, PORTUGUESE  # noqa: E402

ATLAS, OUT = ROOT / "data/atlas", ROOT / "data/atlas/photo"
PER_ARTIST, PER_MOVEMENT, SHOWN, AXES = 12, 900, 1500, 256
NO_ARTIST = ("Prehistory", "Antiquity")  # elsewhere a work to show needs a name and a date


def unit(x):
    x = np.asarray(x, np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def deal(rows, order, artist, movement, a_most, m_most):
    """Rows in the given order, at most so many per artist (within a movement) and per movement."""
    na, nm, out = {}, {}, []
    for i in order:
        r = rows[i]
        a, m = (movement(r), artist(r)), movement(r)
        if na.get(a, 0) < a_most and nm.get(m, 0) < m_most:
            na[a], nm[m] = na.get(a, 0) + 1, nm.get(m, 0) + 1
            out.append(i)
    return np.array(sorted(out))


def main():
    rng = np.random.default_rng(2015)
    T = pq.read_table(ATLAS / "works.parquet").to_pylist()
    E = np.load(ATLAS / "siglip.npy", mmap_mode="r")
    who, mov = lambda r: r["artist"] or r["group"] or r["id"], lambda r: r["movement"]
    fine = [i for i, r in enumerate(T) if r["movement"] and not (r["left_out"] or r["grey"] or r["framed"])]
    pick = deal(T, [fine[j] for j in rng.permutation(len(fine))], who, mov, PER_ARTIST, PER_MOVEMENT)
    names = sorted({T[i]["movement"] for i in pick}, key=lambda m: int(m.split(" ")[0]))
    y = np.array([names.index(T[i]["movement"]) for i in pick])
    X = unit(E[pick])

    def learn(x, t):
        return LogisticRegression(C=10, max_iter=250, class_weight="balanced").fit(x, t)

    if "--test" in sys.argv:
        g = np.unique([who(T[i]) for i in pick], return_inverse=True)[1]
        fold = rng.permutation(g.max() + 1)[g] % 5
        rank = np.zeros(len(y), int)
        for k in range(5):
            m, s = learn(X[fold != k], y[fold != k]), np.full((int((fold == k).sum()), len(names)), -np.inf)
            s[:, m.classes_] = m.decision_function(X[fold == k])
            rank[fold == k] = (s > s[np.arange(len(s)), y[fold == k]][:, None]).sum(1)
        for n in (1, 3):
            print(f"among the first {n}: {np.mean([(rank[y == c] < n).mean() for c in range(len(names))]):.3f}, every movement the same weight")
        return

    # ---- the works to show: public domain, a wide range of artists
    can = [i for i in fine if T[i]["show_image"] and T[i]["source"] != "wikiart" and T[i]["link"] and T[i]["title"] and T[i]["medium"] in ("painting", "")
           and ((T[i]["artist"] and T[i]["year"]) or ENGLISH[T[i]["movement"]] in NO_ARTIST)]
    learned = {int(i) for i in pick}
    shown = deal(T, [can[j] for j in rng.permutation(len(can))], who, mov, 10, 110)
    shown = np.sort(rng.permutation(shown)[:SHOWN])
    seen = {int(i) for i in shown}
    mean = E[can].astype(np.float32).mean(0)
    V = unit(E[shown]) - mean
    axes = np.linalg.svd(unit(E[can]) - mean, full_matrices=False)[2][:AXES]
    short = unit(V @ axes.T)
    # does shortening change who is near? asked with works that are neither
    ask = rng.permutation([i for i in can if i not in seen])[:500]
    q = unit(E[ask])
    full, small = np.argsort(-(q @ unit(E[shown]).T), 1)[:, :6], np.argsort(-(unit((q - mean) @ axes.T) @ short.T), 1)[:, :6]
    print(f"{len(shown)} works to show; of the 6 nearest, {np.mean([len(set(a) & set(b)) / 6 for a, b in zip(full, small)]):.0%} stay the same with {AXES} numbers")

    m = learn(X, y)
    s = list(csv.DictReader(open(ROOT / "data_manifest/abstract_sample.csv", encoding="utf8")))
    row = {r["id"]: i for i, r in enumerate(T)}
    Z, kind = unit(np.stack([E[row[r["id"]]] for r in s])), np.array([r["shows"] for r in s])
    two = [LogisticRegression(C=10, max_iter=2000).fit(Z, t) for t in (kind == "nothing", kind != "things")]

    (OUT / "im").mkdir(parents=True, exist_ok=True)
    np.concatenate([a.ravel() for a in (m.coef_, m.intercept_, np.concatenate([t.coef_ for t in two]), np.concatenate([t.intercept_ for t in two]), mean, axes)]).astype("<f2").tofile(OUT / "model.bin")
    np.round(short * 127).astype(np.int8).tofile(OUT / "near.bin")
    file = lambda i: (ROOT / "data/images" if T[i]["source"] == "base" else ATLAS / "images") / f"{T[i]['id']}.jpg"  # noqa: E731
    for n, i in enumerate(shown):
        im = Image.open(file(i)).convert("RGB")
        im.thumbnail((200, 200), Image.LANCZOS)
        im.save(OUT / f"im/{n}.webp", quality=70, method=5)
    spare = [i for i in can if i not in seen and i not in learned]  # to try the page with: neither learned from nor shown
    json.dump({
        "movements": [{"en": NAMED.get(ENGLISH[x], ENGLISH[x]), "pt": PORTUGUESE.get(ENGLISH[x], ENGLISH[x])} for x in names],
        "works": [[" ".join(T[i]["title"].split()).strip("\"'. ")[:80], T[i]["artist"] or "", T[i]["year"], names.index(T[i]["movement"]), T[i]["link"]] for i in shown],
    }, open(OUT / "photo.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    json.dump([T[i]["id"] for i in spare], open(OUT / "spare.json", "w"))
    print(f"{len(pick)} works learned from; {sum(f.stat().st_size for f in (OUT / 'im').iterdir()) / 1e6:.1f} MB of pictures; {len(spare)} works free to use as samples")


if __name__ == "__main__":
    main()
