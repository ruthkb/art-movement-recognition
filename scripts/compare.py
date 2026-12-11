"""results/original.json + results/modern.json (+ the per-image predictions) -> results/COMPARISON.md

    python -I scripts/compare.py
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.movements import ENGLISH, order  # noqa: E402

REPORTED = {"bic": 0.396, "unser": 0.244, "v1": 0.444, "v2_mix": 0.664}


def pct(x) -> str:
    return f"{100 * x:.1f} %"


def confusions(rows, col, k=6):
    c = Counter((r["true"], r[col]) for r in rows if r["true"] != r[col])
    return [f"{ENGLISH[t]} → {ENGLISH[p]} ({n})" for (t, p), n in c.most_common(k)]


def main():
    o = json.loads((ROOT / "results/original.json").read_text(encoding="utf8"))
    m = json.loads((ROOT / "results/modern.json").read_text(encoding="utf8"))
    f = json.loads((ROOT / "results/features.json").read_text(encoding="utf8"))
    op = list(csv.DictReader(open(ROOT / "results/original_preds.csv", encoding="utf8")))
    mp = list(csv.DictReader(open(ROOT / "results/modern_preds.csv", encoding="utf8")))
    k = o["classes"]
    movs = sorted(o["per_movement_v2"], key=order)
    L = []
    L += ["# Comparison: the 2015 method and SigLIP 2 on the same images", "",
          f"Rebuilt dataset: **{f['images']:,} images, {k} movements** from Wikimedia Commons and the Met "
          f"(see [`data_manifest/SOURCES.md`](../data_manifest/SOURCES.md)). Split as in 2015: "
          f"{f['valid'] // k} random validation images per movement ({f['valid']:,}), the rest ({f['train']:,}) "
          f"for training. Chance level: {pct(1 / k)}.", ""]
    if f["dropped_under_min"]:
        L += ["Movements with fewer than 200 images were left out: " + ", ".join(
            f"{ENGLISH[x]} ({n})" for x, n in sorted(f["dropped_under_min"].items(), key=lambda t: order(t[0]))) + ".",
              ""]
    L += ["## 2015, as reported (lost data, not re-run)", "",
          "25 movements, 25,043 images, 1,000 validation images (40 per movement). Kept here only for context: "
          "the images, the split and some sources (Google Image Search) differ, so these numbers are not "
          "comparable one-to-one with the table below.", "",
          "| BIC alone | Unser alone | V1 (majority) | V2 (with D_mix fallback) |", "|---:|---:|---:|---:|",
          f"| {pct(REPORTED['bic'])} | {pct(REPORTED['unser'])} | {pct(REPORTED['v1'])} | {pct(REPORTED['v2_mix'])} |",
          "", f"## This rebuild, {k} movements, same split for every method", "",
          "| Method | Validation accuracy |", "|---|---:|",
          f"| 2015 method: one BIC SVM (mean of D1–D5) | {pct(o['bic_single_mean'])} |",
          f"| 2015 method: Unser SVM | {pct(o['unser'])} |",
          f"| 2015 method: D_mix SVM (BIC + Unser) | {pct(o['mix'])} |",
          f"| 2015 method: V1, majority of D1–D5 | {pct(o['v1'])} |",
          f"| **2015 method: V2, majority or D_mix** | **{pct(o['v2_mix'])}** |",
          f"| SigLIP 2 zero-shot (prompts only, no training) | {pct(m['zero_shot'])} |",
          f"| SigLIP 2 + linear probe, 160 images per movement (one 2015 subset) | {pct(m['linear_probe_160_per_movement'])} |",
          f"| **SigLIP 2 + linear probe, all training images** | **{pct(m['linear_probe'])}** |", "",
          f"With {f['valid'] // k} validation images per movement ({f['valid']} in all), an accuracy near 40 % has a "
          f"95 % margin of about ±{100 * 1.96 * (0.4 * 0.6 / f['valid']) ** 0.5:.1f} points, and one near 78 % about "
          f"±{100 * 1.96 * (0.78 * 0.22 / f['valid']) ** 0.5:.1f}.", "",
          f"In V2, {pct(o['v2_share_decided_by_bic_majority'])} of the validation images were decided by a "
          "3-of-5 BIC majority; the rest fell back to D_mix.", "",
          "Labels come from the artist (or, for prehistory, antiquity and graffiti, the place or culture), as the "
          "2015 artist list does, not from each work. An artist's early work therefore counts in their later "
          "movement: Mondrian's and van Doesburg's early landscapes and portraits are labelled De Stijl, and "
          "Malevich's early paintings Russian Avant-garde. This caps every method. Of the 23 De Stijl validation "
          "works the linear probe got wrong, 22 are figurative landscapes, portraits and still lifes, the kind both "
          "painted before De Stijl began in 1917, and it sent them mostly to Impressionism, Expressionism or Realism. The one modern Mondrian it missed is "
          "*Composition with Large Yellow Plane*, which it called Russian Avant-garde.", "",
          "## Two very different movements (2015: BIC 98 %, Unser 71 %)", "",
          f"{ENGLISH[o['two_class']['pair'][0]]} vs {ENGLISH[o['two_class']['pair'][1]]}, "
          f"{o['two_class']['images_per_movement']} images each, 5-fold cross-validation: "
          f"BIC {pct(o['two_class']['bic'])}, Unser {pct(o['two_class']['unser'])}. "
          "The 2015 report does not name its pair.", "",
          "## Per movement (validation, 40 images each)", "",
          "| Movement | 2015 method V2 | SigLIP 2 zero-shot | SigLIP 2 linear probe |", "|---|---:|---:|---:|"]
    for x in movs:
        L.append(f"| {ENGLISH[x]} | {pct(o['per_movement_v2'][x])} | {pct(m['per_movement_zero_shot'][x])} | "
                 f"{pct(m['per_movement_linear_probe'][x])} |")
    L += ["", "## Most frequent confusions", "",
          "- 2015 method (V2): " + "; ".join(confusions(op, "V2")),
          "- SigLIP 2 zero-shot: " + "; ".join(confusions(mp, "zero_shot")),
          "- SigLIP 2 linear probe: " + "; ".join(confusions(mp, "linear_probe")), "",
          "## Cost on this laptop (CPU)", "",
          f"- 2015 features (BIC + Unser at 512 × 512): {f['extract_ms_per_image']} ms per image per worker; "
          f"training and voting the seven SVMs: {o['minutes']} min.",
          f"- SigLIP 2 base embedding: {m['embed_ms_per_image']} ms per image; zero-shot and probe: {m['seconds']} s.",
          "- Both measured on a laptop that was short of memory (other programs held most of its 16 GB, so the model "
          "was partly swapped to disk): read them as an upper bound, not a benchmark.", ""]
    (ROOT / "results/COMPARISON.md").write_text("\n".join(L), encoding="utf8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
