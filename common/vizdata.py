"""The images and colours the visualizations draw."""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def left_out() -> set[str]:
    """Photos whose colour is not the work's (wall, room, people, a real place, a sign):
    data_manifest/viz_exclude.csv, from scripts/screen_viz.py and screen_viz_fit.py."""
    with open(ROOT / "data_manifest/viz_exclude.csv", encoding="utf8") as f:
        return {r["id"] for r in csv.DictReader(f)}


def load(method: str):
    """-> (label, ids, rgb) for the images kept, with rgb in 0..255.
    method: "mean" (mean RGB, as in 2015) or "hsv" (mean taken in HSV), both after converting
    each image to sRGB (scripts/extract_colour.py)."""
    with np.load(ROOT / "data/features/original.npz") as z:  # read each array once
        label, ids = z["label"], z["id"]
    with np.load(ROOT / "data/features/colour.npz") as c:
        assert (c["id"] == ids).all(), "rerun scripts/extract_colour.py"
        rgb = c["mean_rgb" if method == "mean" else "hsv_rgb"].astype(np.float64)
    keep = ~np.isin(ids, list(left_out()))
    return label[keep], ids[keep], rgb[keep]
