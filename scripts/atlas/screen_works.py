"""Photos of the Atlas that show more than the work: walls, rooms, altars, people, or the frame.

    python -I -X utf8 scripts/atlas/screen_works.py [--sheet suspects.jpg]

What is left out is decided by eye, never by the score: data_manifest/atlas_screen.csv has every
photo that was looked at (December 2026, in contact sheets), with 1 = leave out, 0 = fine, empty = not
judged for that column.

    more_than_the_work   room, wall, altar, window, person or sign in the photo; also stained glass,
                         sculpture and objects catalogued as paintings. A fresco that fills the picture stays
    frame                a picture frame, or a mount or wall around the work. The carved frame of an
                         altarpiece is part of the work and stays

This script says where to look next. It fits two logistic regressions on the SigLIP 2 embeddings
(data/atlas/siglip_parts and data/features) with those labels, those of the base set
(viz_screen_labels.csv) and the framed photos already known (framed.csv), prints how they do in
5-fold validation, and lists the works not seen yet by score. The base set was screened for walls in
2026 (scripts of viz_exclude.csv), so here only the other works are listed for that. The remaining
errors are mostly thin frames, and altarpieces that a score cannot tell from a frame.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/atlas"))
from build_galaxy import siglip  # noqa: E402

ATLAS, LISTS = ROOT / "data/atlas", ROOT / "data_manifest"


def rows(p: Path) -> list[dict]:
    with open(p, encoding="utf8") as f:
        return list(csv.DictReader(f))


def pictures(works: list[dict], side: int) -> dict:
    """Small copies of the images. WikiArt's are read from the local mirror and only ever looked at here."""
    import io
    import pyarrow.parquet as pq
    from PIL import Image
    out, need = {}, {r["id"][1:] for r in works if r["source"] == "wikiart"}

    def small(src):
        with Image.open(src) as im:
            im.draft("RGB", (side * 2, side * 2))
            im = im.convert("RGB")
            im.thumbnail((side, side))
            return im

    for r in works:
        if r["source"] != "wikiart":
            out[r["id"]] = small((ROOT / "data/images" if r["source"] == "base" else ATLAS / "images") / f"{r['id']}.jpg")
    for p in sorted((ROOT / "data/wikiart").glob("*.parquet")) if need else []:
        f = pq.ParquetFile(p)
        names, at = [x.rsplit(".", 1)[0] for x in f.read(columns=["filename"])["filename"].to_pylist()], 0
        for g in range(f.num_row_groups):
            n = f.metadata.row_group(g).num_rows
            hit = [k for k in range(n) if names[at + k] in need]
            if hit:
                col = f.read_row_group(g, columns=["image"])["image"]
                for k in hit:
                    v = col[k].as_py()
                    out["w" + names[at + k]] = small(io.BytesIO(v["bytes"] if isinstance(v, dict) else v))
            at += n
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", type=Path, help="save a contact sheet of the 140 highest scores of each kind")
    a = ap.parse_args()
    import pyarrow.parquet as pq
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_predict

    works = [r for r in pq.read_table(ATLAS / "works.parquet").to_pylist()
             if r["movement"] and r["medium"] in ("painting", "") and not r["grey"]]
    at, x = {r["id"]: k for k, r in enumerate(works)}, siglip(works)
    seen, old = rows(LISTS / "atlas_screen.csv"), {r["id"] for r in rows(LISTS / "framed.csv")}
    labels = {
        "more_than_the_work": {r["id"]: int(r["polluted"]) for r in rows(LISTS / "viz_screen_labels.csv")},
        "frame": dict.fromkeys(old, 1),
    }
    # most works are fine: a random sample of those nobody marked stands for them
    marked = old | {r["id"] for r in seen}
    calm = np.random.default_rng(3).permutation([k for r, k in ((r, at[r["id"]]) for r in works) if r["id"] not in marked and not r["left_out"]])[:3000]
    for kind, y in labels.items():
        y |= {r["id"]: int(r[kind]) for r in seen if r[kind]}
        i = np.array([at[w] for w in y if w in at])
        t = np.array([v for w, v in y.items() if w in at])
        c = np.setdiff1d(calm, i)
        k, v, w = np.r_[i, c], np.r_[t, np.zeros(len(c), int)], np.r_[np.full(len(i), 3.0), np.ones(len(c))]
        m = LogisticRegression(alpha=1 / 3, max_iter=3000)
        p = cross_val_predict(m, x[k], v, cv=5, method="predict_proba", params={"sample_weight": w})[: len(i), 1] >= 0.5
        print(f"{kind}: {len(i)} seen, {t.sum()} left out; validation on them: precision {t[p].mean():.2f}, recall {p[t == 1].mean():.2f}")
        s = m.fit(x[k], v, sample_weight=w).predict_proba(x)[:, 1]
        new = [j for j in np.argsort(-s) if works[j]["id"] not in y and not works[j]["left_out"] and not works[j]["framed"]
               and (kind == "frame" or works[j]["source"] != "base")]
        print("  not seen yet, by score:", {c: int((s[new] >= c).sum()) for c in (0.7, 0.5, 0.3, 0.2)})
        for j in new[:10]:
            print(f"    {s[j]:.2f} {works[j]['id']} {works[j]['title'][:70]}")
        if a.sheet:
            from PIL import Image, ImageDraw
            top = [works[j] for j in new[:140]]
            ims, page = pictures(top, 120), Image.new("RGB", (14 * 126, 10 * 140), "white")
            for n, r in enumerate(top):
                xy = (n % 14 * 126 + 3, n // 14 * 140)
                page.paste(ims[r["id"]], (xy[0], xy[1] + 15))
                ImageDraw.Draw(page).text(xy, r["id"], fill="black")
            page.save(a.sheet.with_stem(f"{a.sheet.stem}_{kind}"), quality=82)


if __name__ == "__main__":
    main()
