"""What the "try a painting" page needs, from the SigLIP 2 embeddings -> data/atlas/photo/

    model.bin     float16: the network of learn.py (768 x 768, 768, 29 x 768, 29), weights (2 x 768)
                  and intercepts (2) of "nothing recognisable" and "at most partly" (time/abstraction.py),
                  then the mean (768) and the axes (256 x 768) that shorten an embedding
    near.bin      int8 (works x 256): the works that can be named, shortened, of length 127
    photo.json    movements; works: title, artist, year (or [year, "c"entury, "d"ecade or "a"bout] when
                  that is all the source knows), movement, page; then, for a work without a
                  picture, its mean colour in the place of the page
    im/<n>.webp   the works with a page, at most 200 px: public domain and CC0 only

The page gives, for each movement it proposes, the nearest works of that movement. Movements with fewer
than ENOUGH pictures in the public domain, most of them of the last century, are completed with works
that are only named, with a circle in their mean colour.

    python -I -X utf8 -W ignore scripts/atlas/photo/build.py        after learn.py; about 1 min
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
from common.oklab import to_srgb  # noqa: E402
from export_cloud import NAMED, PORTUGUESE  # noqa: E402

ATLAS, OUT = ROOT / "data/atlas", ROOT / "data/atlas/photo"
ENOUGH, NAMES, AXES = 15, 120, 256  # shown works from which a movement needs no others; how many it gets
NO_ARTIST = ("Prehistory", "Antiquity", "Graffiti")  # elsewhere a work to show needs a name and a date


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


def when(r):
    how = {"century": "c", "decade": "d", "circa": "a"}.get(r["year_precision"])
    return [r["year"], how] if r["year"] and how else r["year"]


def main():
    rng = np.random.default_rng(2015)
    T = pq.read_table(ATLAS / "works.parquet").to_pylist()
    E = np.load(ATLAS / "siglip.npy", mmap_mode="r")
    who, mov = lambda r: r["artist"] or r["group"] or r["id"], lambda r: r["movement"]
    fine = [i for i, r in enumerate(T) if r["movement"] and not (r["left_out"] or r["grey"] or r["framed"])]
    names = sorted({T[i]["movement"] for i in fine}, key=lambda m: int(m.split(" ")[0]))

    text = json.loads((ROOT / "atlas/public/data/works_text.json").read_text(encoding="utf8"))["id"]  # the order of lab.bin
    lab = dict(zip(text, np.fromfile(ROOT / "atlas/public/data/lab.bin", "<f4").reshape(-1, 3)))
    colour = lambda r: "#" + to_srgb(lab[r["id"]]).tobytes().hex()  # noqa: E731
    # ---- the works to show: public domain, a wide range of artists
    can = [i for i in fine if T[i]["show_image"] and T[i]["source"] != "wikiart" and T[i]["link"] and T[i]["title"] and T[i]["medium"] in ("painting", "")
           and ((T[i]["artist"] and T[i]["year"]) or ENGLISH[T[i]["movement"]] in NO_ARTIST)]
    pictures = np.sort(deal(T, [can[j] for j in rng.permutation(len(can))], who, mov, 10, 110))
    few = {m for m in names if sum(T[i]["movement"] == m for i in pictures) < ENOUGH}
    rest = [i for i in fine if T[i]["movement"] in few and not T[i]["show_image"] and T[i]["artist"] and T[i]["title"] and not T[i]["cut_title"] and T[i]["id"] in lab]
    named = np.sort(deal(T, [rest[j] for j in rng.permutation(len(rest))], who, mov, 8, NAMES))
    shown = np.concatenate([pictures, named])  # the first len(pictures) have a file
    seen = {int(i) for i in shown}
    print("pictures:", {ENGLISH[m]: sum(T[i]["movement"] == m for i in pictures) for m in names})
    print("completed with names only:", [ENGLISH[m] for m in names if m in few])
    mean = E[can].astype(np.float32).mean(0)
    V = unit(E[shown]) - mean
    axes = np.linalg.svd(unit(E[can]) - mean, full_matrices=False)[2][:AXES]
    short = unit(V @ axes.T)
    # does shortening change who is near? asked with works that are neither
    ask = rng.permutation([i for i in can if i not in seen])[:500]
    q = unit(E[ask])
    full, small = np.argsort(-(q @ unit(E[shown]).T), 1)[:, :6], np.argsort(-(unit((q - mean) @ axes.T) @ short.T), 1)[:, :6]
    print(f"{len(shown)} works to show; of the 6 nearest, {np.mean([len(set(a) & set(b)) / 6 for a, b in zip(full, small)]):.0%} stay the same with {AXES} numbers")

    with np.load(OUT / "head.npz") as z:
        head = [z[k] for k in ("w", "b", "w2", "b2")]
    s = list(csv.DictReader(open(ROOT / "data_manifest/abstract_sample.csv", encoding="utf8")))
    row = {r["id"]: i for i, r in enumerate(T)}
    Z, kind = unit(np.stack([E[row[r["id"]]] for r in s])), np.array([r["shows"] for r in s])
    two = [LogisticRegression(C=10, max_iter=2000).fit(Z, t) for t in (kind == "nothing", kind != "things")]

    (OUT / "im").mkdir(parents=True, exist_ok=True)
    np.concatenate([a.ravel() for a in (*head, np.concatenate([t.coef_ for t in two]), np.concatenate([t.intercept_ for t in two]), mean, axes)]).astype("<f2").tofile(OUT / "model.bin")
    np.round(short * 127).astype(np.int8).tofile(OUT / "near.bin")
    file = lambda i: (ROOT / "data/images" if T[i]["source"] == "base" else ATLAS / "images") / f"{T[i]['id']}.jpg"  # noqa: E731
    for f in (OUT / "im").glob("*.webp"):
        f.unlink()
    for n, i in enumerate(pictures):
        im = Image.open(file(i)).convert("RGB")
        im.thumbnail((200, 200), Image.LANCZOS)
        im.save(OUT / f"im/{n}.webp", quality=70, method=5)
    spare = [i for i in can if i not in seen]
    json.dump({
        "movements": [{"en": NAMED.get(ENGLISH[x], ENGLISH[x]), "pt": PORTUGUESE.get(ENGLISH[x], ENGLISH[x])} for x in names],
        "works": [[" ".join(T[i]["title"].split()).strip("\"'. ")[:80], T[i]["artist"] or "", when(T[i]), names.index(T[i]["movement"]), *([T[i]["link"]] if n < len(pictures) else [None, colour(T[i])])] for n, i in enumerate(shown)],
    }, open(OUT / "photo.json", "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    json.dump([T[i]["id"] for i in spare], open(OUT / "spare.json", "w"))
    print(f"{len(pictures)} with a picture, {len(named)} named only; {sum(f.stat().st_size for f in (OUT / 'im').iterdir()) / 1e6:.1f} MB of pictures")


if __name__ == "__main__":
    main()
