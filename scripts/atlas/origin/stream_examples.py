"""An example work for every colour and movement of the 2015 streamgraph -> a JSON for the portfolio page.

The 2015 images are lost, so the examples come from today's collection: public-domain and CC0 works
only, whose mean colour (OKLab) is the closest to the stream's colour. A cell stays empty when no
such work comes near: most of the 20th-century movements are still in copyright. The page then shows
the closest movement that has one, and says so.

    python -I -X utf8 scripts/atlas/origin/stream_examples.py <out.json>

{ works: [[title, author, year, image, page]], at: { "<colour index>": [work per movement, -1 = none] } }
image and page are in the short form of common/urls.py (compact).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from common.urls import compact  # noqa: E402

NEAR = 0.06  # OKLab; neighbouring palette colours are 0.05 to 0.15 apart


def oklab(rgb: np.ndarray) -> np.ndarray:
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[.4122214708, .2119034982, .0883024619], [.5363325363, .6806995451, .2817188376], [.0514459929, .1073969566, .6299787005]]))
    return lms @ np.array([[.2104542553, 1.9779984951, .0259040371], [.793617785, -2.428592205, .7827717662], [-.0040720468, .4505937099, -.808675766]])


def main(out: str):
    raw = (ROOT / "viz/streamgraph-2015/data.js").read_text(encoding="utf8")
    stream = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    data = ROOT / "atlas/public/data"
    text = json.loads((data / "works_text.json").read_text(encoding="utf8"))
    shown = json.loads((data / "works.json").read_text(encoding="utf8"))["shown"]
    lab = np.fromfile(data / "lab.bin", "<f4").reshape(-1, 3)[:shown]
    works = {r["id"]: r for r in pq.read_table(ROOT / "data/atlas/works.parquet").to_pylist()}
    rows = {}
    for path in (ROOT / "data/atlas/open.csv", ROOT / "data_manifest/images.csv"):
        with open(path, encoding="utf8") as f:
            rows.update({r["id"]: r for r in csv.DictReader(f)})
    # drawings and prints have the colour of their paper
    ok = np.array([i in rows and works[i]["show_image"] and works[i]["medium"] in ("painting", "", "other") for i in text["id"][:shown]])
    movement = np.array([int(works[i]["movement"].split(" - ")[0]) for i in text["id"][:shown]])
    colours = oklab(np.array([[int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)] for c in stream["colours"]]))
    chosen, at, used, cells = [], {}, {}, 0
    for k, colour in enumerate(colours):
        near = np.linalg.norm(lab - colour, axis=1)
        row = []
        for j, m in enumerate(stream["movements"]):
            if stream["values"][k][j] <= 0.001:  # how the 2015 file wrote zero
                row.append(-1)
                continue
            cells += 1
            pool = np.flatnonzero(ok & (movement == m["num"]) & (near < NEAR))
            if not len(pool):
                row.append(-1)
                continue
            i = int(pool[near[pool].argmin()])
            if i not in used:
                r = works[text["id"][i]]
                used[i] = len(chosen)
                chosen.append([r["title"][:90], (r["artist"] or r["group"] or "")[:50] if not r["cut_title"] else "", r["year"] or 0, compact(rows[r["id"]]).split("?")[0], r["link"]])
            row.append(used[i])
        at[k] = row
    for w in chosen:  # the page of a Commons image follows from its address
        if w[3][:2] in ("t:", "o:", "T:"):
            w.pop()
    Path(out).write_text(json.dumps({"works": chosen, "at": at}, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    filled = np.array([[v >= 0 for v in r] for r in at.values()])
    print((~filled.any(1)).sum(), "colours with no example at all")
    print(len(chosen), "works for", filled.sum(), "of", cells, "cells;", Path(out).stat().st_size, "bytes")
    for j, m in enumerate(stream["movements"]):
        n = sum(stream["values"][k][j] > 0.001 for k in range(len(colours)))
        width = sum(stream["values"][k][j] for k in range(len(colours)))
        weight = sum(stream["values"][k][j] for k in range(len(colours)) if filled[k, j]) / width
        print(f"  {m['name']:24} {filled[:, j].sum():3} of {n:3}  {weight:.0%} of its width")


if __name__ == "__main__":
    main(sys.argv[1])
