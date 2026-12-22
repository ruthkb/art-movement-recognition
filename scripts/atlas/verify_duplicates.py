"""Second look at the pairs of find_duplicates.py -> data/atlas/repeats.npz (i, j, detail, colour, shift, same)

The 16 x 16 lightness signature finds the same work, but also works of a series that share a
layout and differ in colour (Gene Davis' stripes, Max Bill's squares, Rothko): dropping those
would delete exactly what a colour atlas is about. So each candidate pair is compared again at
64 x 64 in OKLab, on the middle three quarters only, since a frame or a white margin alone makes
two pictures look alike:

* detail  correlation of the fine lightness structure (what is left after a blur);
* colour  correlation of the a and b maps, each centred on its own mean. A yellowed varnish or a
          colour cast shifts the mean and is forgiven; a different palette is not;
* shift   distance between those means.

Same work: detail >= 0.5, colour >= 0.6 and shift <= 0.05, or both correlations >= 0.9. When
either image has hardly any colour (a black-and-white photograph, a drawing), detail >= 0.8
alone. Images with almost no fine structure (monochromes) are never called the same.
Checked by eye on contact sheets of the borderline pairs.

    python -I scripts/atlas/verify_duplicates.py
"""
from __future__ import annotations

import io
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from common.oklab import from_srgb  # noqa: E402
from extract_colour import to_srgb  # noqa: E402

ATLAS, N = ROOT / "data/atlas", 64
DETAIL, COLOUR, SHIFT, STRONG, DETAIL_GREY, GREY, FLAT = 0.5, 0.6, 0.05, 0.9, 0.8, 0.012, 0.008
CUT = N // 8
K = N - 2 * CUT


def maps(src) -> np.ndarray:
    """fine lightness (K*K), centred a and b (2*K*K), chroma's 90th percentile, a mean, b mean, detail sd."""
    with Image.open(src) as im:
        im.draft("RGB", (N * 4, N * 4))
        im = to_srgb(im).resize((N, N), Image.BOX)
        lab, soft = from_srgb(np.asarray(im)), from_srgb(np.asarray(im.filter(ImageFilter.GaussianBlur(3))))
    lab, soft = lab[CUT:-CUT, CUT:-CUT], soft[CUT:-CUT, CUT:-CUT]
    mean, fine = lab[..., 1:].mean((0, 1)), lab[..., 0] - soft[..., 0]
    return np.concatenate([fine.ravel(), (lab[..., 1:] - mean).ravel(),
                           [np.percentile(np.hypot(lab[..., 1], lab[..., 2]), 90), *mean, fine.std()]]).astype(np.float32)


def files(ps):
    return [(p.stem, maps(p)) for p in ps]


def group(job):
    import pyarrow.parquet as pq
    path, g, want = job
    c = pq.ParquetFile(path).read_row_group(g, columns=["image"])["image"]
    return [(i, maps(io.BytesIO(c[k].as_py()["bytes"]))) for k, i in want]


def main():
    import pyarrow.parquet as pq
    with np.load(ATLAS / "pairs.npz") as z:
        ids, src, i, j, c, same = (z[k] for k in ("id", "source", "i", "j", "corr", "same_artist"))
    m = (c >= .96) | (same & (c >= .88))
    i, j, c = i[m], j[m], c[m]
    use = np.unique(np.concatenate([i, j]))
    print(f"{len(i)} pairs, {len(use)} images", flush=True)
    names = [ids[k] for k in use]
    slot = {x: k for k, x in enumerate(names)}
    ps = [ROOT / ("data/images" if src[k] == 0 else "data/atlas/images") / f"{ids[k]}.jpg" for k in use if src[k] < 2]
    jobs = []
    for p in sorted((ROOT / "data/wikiart").glob("*.parquet")):
        f = pq.ParquetFile(p)
        nm, b = ["w" + x.rsplit(".", 1)[0] for x in f.read(columns=["filename"])["filename"].to_pylist()], 0
        for g in range(f.num_row_groups):
            n = f.metadata.row_group(g).num_rows
            w = [(k, nm[b + k]) for k in range(n) if nm[b + k] in slot]
            b += n
            if w:
                jobs.append((str(p), g, w))
    X, t0 = np.zeros((len(use), 3 * K * K + 4), np.float32), time.time()
    with ProcessPoolExecutor(4) as ex:
        for part in (ex.map(files, [ps[k:k + 200] for k in range(0, len(ps), 200)]), ex.map(group, jobs)):
            for r in part:
                for x, v in r:
                    X[slot[x]] = v
    print(f"read in {time.time() - t0:.0f} s", flush=True)
    a, b = np.searchsorted(use, i), np.searchsorted(use, j)

    def corr(A):
        A = A / np.maximum(np.linalg.norm(A, axis=1, keepdims=True), 1e-9)
        return np.concatenate([np.einsum("ij,ij->i", A[a[k:k + 4096]], A[b[k:k + 4096]]) for k in range(0, len(a), 4096)])
    detail, colour = corr(X[:, :K * K]), corr(X[:, K * K:-4])
    grey = np.minimum(X[a, -4], X[b, -4]) < GREY
    shift = np.linalg.norm(X[a, -3:-1] - X[b, -3:-1], axis=1)
    ok = (detail >= DETAIL) & (colour >= COLOUR) & (shift <= SHIFT) | (detail >= STRONG) & (colour >= STRONG)
    ok = np.where(grey, detail >= DETAIL_GREY, ok) & (np.minimum(X[a, -1], X[b, -1]) >= FLAT)
    np.savez_compressed(ATLAS / "repeats.npz", id=ids, source=src, same_artist=same[m], i=i, j=j, corr=c, detail=detail, colour=colour, shift=shift, grey=grey, same=ok)
    s = same[m]
    print("signature    same artist: pairs, confirmed     other artist: pairs, confirmed")
    for lo, hi in ((.88, .90), (.90, .92), (.92, .94), (.94, .96), (.96, .98), (.98, 1.01)):
        q = (c >= lo) & (c < hi)
        print(f"{lo:.2f}-{min(hi, 1):.2f}   {(q & s).sum():8d} {ok[q & s].mean() if (q & s).any() else 0:8.0%}"
              f"             {(q & ~s).sum():8d} {ok[q & ~s].mean() if (q & ~s).any() else 0:8.0%}")
    print("confirmed pairs:", int(ok.sum()))


if __name__ == "__main__":
    main()
