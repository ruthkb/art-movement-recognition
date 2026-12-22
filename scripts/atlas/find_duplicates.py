"""Find photographs of the same work across the sources -> data/atlas/pairs.npz

Compares the 16 x 16 lightness signature of every image with every other (zero mean, unit norm,
so the dot product is a correlation that ignores brightness and contrast). WikiArt's images are
squeezed to a square and so are the signatures, which makes different proportions comparable.

Keeps every pair above --keep; the threshold for "the same work" is chosen from the table this
prints: how often the two images of a pair have the same artist, by correlation. The artist is
not used to find the pairs, so it is an independent check.

    python -I scripts/atlas/find_duplicates.py [--keep 0.85]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
ATLAS = ROOT / "data/atlas"
SOURCES = ("base", "open", "wikiart")


def surname(a: str) -> str:
    a = unicodedata.normalize("NFKD", a).encode("ascii", "ignore").decode().lower()
    a = re.sub(r"\b(the )?(elder|younger|junior|jr|sr)\b|\(.*?\)", " ", a)
    t = re.findall(r"[a-z]+", a)
    return t[-1] if t else ""


def artists() -> dict[str, str]:
    import pyarrow.parquet as pq
    out = {}
    for p in (ROOT / "data_manifest/images.csv", ATLAS / "open.csv"):
        if p.exists():
            with open(p, encoding="utf8") as f:
                out.update({r["id"]: r["group"] for r in csv.DictReader(f)})
    for p in sorted((ROOT / "data/wikiart").glob("*.parquet")):
        t = pq.read_table(p, columns=["filename", "artist"])
        out.update({"w" + n.rsplit(".", 1)[0]: a for n, a in zip(t["filename"].to_pylist(), t["artist"].to_pylist())})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=float, default=0.85)
    a = ap.parse_args()
    ids, sig, src = [], [], []
    for k, s in enumerate(SOURCES):
        p = ATLAS / f"oklab_{s}.npz"
        if p.exists():
            with np.load(p) as z:
                ids.append(z["id"]), sig.append(z["sig"])
                src.append(np.full(len(ids[-1]), k))
    ids, X, src = np.concatenate(ids), np.concatenate(sig), np.concatenate(src)
    print(dict(zip(SOURCES, np.bincount(src, minlength=3).tolist())), flush=True)
    t0, I, J, C = time.time(), [], [], []
    for s in range(0, len(X), 512):  # about 0.25 GB per block
        d = X[s:s + 512] @ X[s:].T
        i, j = np.nonzero(d > a.keep)
        m = j > i
        I.append(i[m] + s), J.append(j[m] + s), C.append(d[i[m], j[m]])
    i, j, c = np.concatenate(I), np.concatenate(J), np.concatenate(C)
    print(f"{len(c)} pairs above {a.keep} in {time.time() - t0:.0f} s", flush=True)
    who = artists()
    name = np.array([surname(who.get(x, "")) for x in ids])
    same = (name[i] == name[j]) & (name[i] != "")
    print("correlation   pairs   same artist   across sources")
    for lo, hi in ((.85, .88), (.88, .90), (.90, .92), (.92, .94), (.94, .96), (.96, .98), (.98, 1.01)):
        m = (c >= lo) & (c < hi)
        if m.any():
            print(f"{lo:.2f}-{min(hi, 1):.2f}  {m.sum():8d}   {same[m].mean():8.1%}   {(src[i] != src[j])[m].mean():8.1%}")
    np.savez_compressed(ATLAS / "pairs.npz", id=ids, source=src, i=i, j=j, corr=c, same_artist=same)


if __name__ == "__main__":
    main()
