"""Colour of every work in OKLab, for one source at a time -> data/atlas/oklab_<source>.npz

    python -I scripts/atlas/extract_oklab.py base      data/images (the 2026 comparison set)
    python -I scripts/atlas/extract_oklab.py open      data/atlas/images (the wider open set)
    python -I scripts/atlas/extract_oklab.py wikiart   data/wikiart (256 x 256 mirror)

Each image is converted to sRGB with its own ICC profile and reduced to 128 x 128 by area
averaging, ignoring its proportions: every pixel still counts for the same share of the work.

    id                      one per image
    indptr, indices, count  the histogram on the common/oklab.py grid, as sparse rows
    stats                   L mean, L sd, chroma mean, chroma 90th percentile, a mean, b mean
    sig                     16 x 16 lightness, zero mean and unit norm, to find duplicates
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # the workers are the parallelism

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from common.oklab import BINS, bin_index, from_srgb  # noqa: E402
from extract_colour import to_srgb  # noqa: E402

SIZE = 128
WIKIART = ROOT / "data/wikiart"


def one(src) -> tuple:
    with Image.open(src) as im:
        im.draft("RGB", (SIZE * 2, SIZE * 2))
        rgb = np.asarray(to_srgb(im).resize((SIZE, SIZE), Image.BOX))
    lab = from_srgb(rgb)
    h = np.bincount(bin_index(lab).ravel(), minlength=BINS)
    ix = np.flatnonzero(h)
    c = np.hypot(lab[..., 1], lab[..., 2])
    s = lab[..., 0].reshape(16, 8, 16, 8).mean((1, 3)).ravel()
    s = s - s.mean()
    return (ix.astype(np.uint16), h[ix].astype(np.uint16),
            np.array([lab[..., 0].mean(), lab[..., 0].std(), c.mean(), np.percentile(c, 90),
                      lab[..., 1].mean(), lab[..., 2].mean()], np.float32),
            (s / max(np.linalg.norm(s), 1e-9)).astype(np.float32))


def files(paths) -> list:
    out = []
    for p in paths:
        try:
            out.append((Path(p).stem, *one(p)))
        except Exception as e:  # noqa: BLE001
            print(f"  skipped {Path(p).name}: {type(e).__name__}", flush=True)
    return out


def row_group(job) -> list:
    import pyarrow.parquet as pq
    path, g = job
    t = pq.ParquetFile(path).read_row_group(g, columns=["filename", "image"])
    out = []
    for name, im in zip(t["filename"].to_pylist(), t["image"].to_pylist()):
        try:
            out.append(("w" + name.rsplit(".", 1)[0], *one(io.BytesIO(im["bytes"]))))
        except Exception as e:  # noqa: BLE001
            print(f"  skipped {name}: {type(e).__name__}", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", choices=["base", "open", "wikiart"])
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.source == "wikiart":
        import pyarrow.parquet as pq
        jobs = [(str(p), g) for p in sorted(WIKIART.glob("*.parquet")) for g in range(pq.ParquetFile(p).num_row_groups)]
        fn = row_group
    else:
        ps = sorted((ROOT / ("data/images" if a.source == "base" else "data/atlas/images")).glob("*.jpg"))
        jobs, fn = [ps[k:k + 256] for k in range(0, len(ps), 256)], files
    t0, rows = time.time(), []
    with ProcessPoolExecutor(a.workers) as ex:
        for k, r in enumerate(ex.map(fn, jobs)):
            rows += r
            if k % 20 == 19:
                print(f"  {len(rows)} images, {time.time() - t0:.0f} s", flush=True)
    ids = [r[0] for r in rows]
    assert len(set(ids)) == len(ids), "repeated ids"
    np.savez_compressed(ROOT / f"data/atlas/oklab_{a.source}.npz", id=np.array(ids),
                        indptr=np.cumsum([0] + [len(r[1]) for r in rows]),
                        indices=np.concatenate([r[1] for r in rows]), count=np.concatenate([r[2] for r in rows]),
                        stats=np.array([r[3] for r in rows]), sig=np.array([r[4] for r in rows]))
    print(f"{a.source}: {len(rows)} images in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
