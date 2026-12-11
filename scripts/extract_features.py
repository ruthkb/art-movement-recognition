"""2015 features for every downloaded image -> data/features/original.npz.

* keeps the movements that have at least --min images (2015 used 160 per bagging subset
  plus 40 for validation, so 200), and lists the others as dropped;
* split, as in 2015: 40 random validation images per movement, the rest for training
  (seeded; written to data_manifest/split.csv so the modern side uses the same split);
* BIC (128 levels 0..9) and Unser (32 bytes, calibrated to the 2015 scale on the
  training images), D_mix = BIC + Unser concatenated (160);
* also the mean colour and the dominant colour of each image, for the visualization.

    python -I scripts/extract_features.py [--workers 3]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from original.descriptors import bic, load_rgb, unser, unser_bytes  # noqa: E402

IMAGES = ROOT / "data/images"
VALID_PER_CLASS = 40
SEED = 2015


def work(path: str):
    t = time.perf_counter()
    try:
        rgb = load_rgb(path)
    except Exception:  # noqa: BLE001  (truncated or not an image)
        return None
    b, u = bic(rgb), unser(rgb)
    q = (rgb >> 5).reshape(-1, 3).astype(np.int32)  # 512-colour palette, as in the 2015 visualization
    dom = np.bincount(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2], minlength=512).argmax()
    return b, u, rgb.reshape(-1, 3).mean(0), int(dom), time.perf_counter() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=200)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--summary-only", action="store_true", help="rewrite results/features.json from the saved npz")
    ap.add_argument("--reuse", action="store_true",
                    help="take the descriptors from the saved npz instead of recomputing them (manifest changed, "
                         "images did not); the filtering, split and Unser scaling are redone")
    a = ap.parse_args()
    if a.summary_only:
        return write_summary()
    rows, seen = [], set()
    for r in csv.DictReader(open(ROOT / "data_manifest/images.csv", encoding="utf8")):
        if r["id"] not in seen and (IMAGES / f"{r['id']}.jpg").exists():  # one image, one class, one split
            seen.add(r["id"])
            rows.append(r)
    t0 = time.time()
    if a.reuse:
        with np.load(ROOT / "data/features/original.npz") as z:
            old = {i: (b, u, c, dm, sec) for i, b, u, c, dm, sec in
                   zip(z["id"], z["bic"], z["unser_raw"], z["mean_rgb"], z["dominant"], z["seconds"])}
        missing = [r["id"] for r in rows if r["id"] not in old]
        assert not missing, f"{len(missing)} images have no saved descriptors; run without --reuse"
        res = [old[r["id"]] for r in rows]
        print(f"{len(rows)} images; descriptors reused from the saved npz", flush=True)
    else:
        print(f"{len(rows)} images on disk; extracting with {a.workers} workers ...", flush=True)
        with Pool(a.workers) as pool:
            res = pool.map(work, [str(IMAGES / f"{r['id']}.jpg") for r in rows], chunksize=16)
    ok = [(r, x) for r, x in zip(rows, res) if x is not None]
    print(f"{len(ok)} readable, {len(rows) - len(ok)} unreadable, {(time.time() - t0) / 60:.1f} min", flush=True)

    counts = Counter(r["movement_2015"] for r, _ in ok)
    keep = {m for m, n in counts.items() if n >= a.min}
    dropped = {m: n for m, n in counts.items() if m not in keep}
    ok = [(r, x) for r, x in ok if r["movement_2015"] in keep]
    label = np.array([r["movement_2015"] for r, _ in ok])

    rng = np.random.default_rng(SEED)
    split = np.full(len(ok), "train", dtype=object)
    for m in sorted(keep):
        idx = np.flatnonzero(label == m)
        split[rng.choice(idx, VALID_PER_CLASS, replace=False)] = "valid"
    split = split.astype(str)

    bic_x = np.stack([x[0] for _, x in ok])
    unser_raw = np.stack([x[1] for _, x in ok])
    unser_x = unser_bytes(unser_raw, split == "train")
    out = ROOT / "data/features"
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        out / "original.npz", bic=bic_x, unser=unser_x, mix=np.concatenate([bic_x, unser_x], 1),
        unser_raw=unser_raw, label=label, split=split,
        id=np.array([r["id"] for r, _ in ok]), group=np.array([r["group"] for r, _ in ok]),
        mean_rgb=np.stack([x[2] for _, x in ok]).astype(np.float32),
        dominant=np.array([x[3] for _, x in ok]), seconds=np.array([x[4] for _, x in ok]))
    with open(ROOT / "data_manifest/split.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["id", "movement_2015", "split"])
        w.writerows(sorted(zip([r["id"] for r, _ in ok], label, split)))
    write_summary(dropped)


def write_summary(dropped: dict | None = None):
    """results/features.json, from the saved npz (re-run alone with --summary-only)."""
    d = np.load(ROOT / "data/features/original.npz")
    label, split, bic_x = d["label"], d["split"], d["bic"]
    x = bic_x[:2000].astype(np.float64)  # median squared distance, via |a|^2 + |b|^2 - 2ab
    sq = (x ** 2).sum(1)
    d2 = sq[:, None] + sq[None, :] - 2 * x @ x.T
    old = {}
    if dropped is None and (ROOT / "results/features.json").exists():
        old = json.loads((ROOT / "results/features.json").read_text(encoding="utf8"))
    counts = Counter(label.tolist())
    summary = {
        "images": len(label), "movements": len(counts), "train": int((split == "train").sum()),
        "valid": int((split == "valid").sum()), "per_movement": dict(sorted(counts.items(), key=lambda t: int(t[0].split()[0]))),
        "dropped_under_min": dropped if dropped is not None else old.get("dropped_under_min", {}),
        "extract_ms_per_image": round(1000 * float(np.mean(d["seconds"])), 1),
        "bic_median_sq_distance": round(float(np.median(d2[np.triu_indices(len(d2), 1)])), 1),
        "bic_median_sq_distance_2015_models": 308.0,
    }
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/features.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
