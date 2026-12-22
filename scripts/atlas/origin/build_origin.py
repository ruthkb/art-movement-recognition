"""viz/ -> atlas/src/rooms/origin/{streams.json,points.bin}: the numbers the Origin room draws.

streams.json   the 29 movements of 2015 in historical order (2015 number, id, names, whether the
               2026 rebuild has it and with how many works), then
               y2015: palette colours in file order, and values[colour][movement] exactly as
                      written in viz/streamgraph-2015/data.csv (the blank key left out);
               y2026: palette colours, and counts[colour][movement] of works, null where the
                      movement is not in the rebuild (viz/data-mean.js: mean RGB, the 2015 method).
points.bin     uint8 r, g, b, movement (index into the 29) per work of the 2026 scatterplot, in the
               drawing order of viz/scatter-points.js.

Only numbers and movement names: no titles, links or images. Nothing in viz/ is changed.

    python -I scripts/atlas/origin/build_origin.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from common.movements import ENGLISH, order  # noqa: E402

VIZ, OUT = ROOT / "viz", ROOT / "atlas/src/rooms/origin"

PORTUGUESE = {
    "Prehistory": "Pré-história", "Antiquity": "Antiguidade", "Gothic": "Gótico", "Renaissance": "Renascimento",
    "Chinese Modern": "Chinesa moderna", "Mannerism": "Maneirismo", "Baroque": "Barroco", "Rococo": "Rococó",
    "Neoclassicism": "Neoclassicismo", "Romanticism": "Romantismo", "Realism": "Realismo",
    "Impressionism": "Impressionismo", "Symbolism": "Simbolismo", "Post-Impressionism": "Pós-impressionismo",
    "Neo-Impressionism": "Neoimpressionismo", "Art Nouveau": "Art nouveau", "Russian Avant-garde": "Vanguarda russa",
    "Fauvism": "Fauvismo", "Expressionism": "Expressionismo", "Cubism": "Cubismo", "Futurism": "Futurismo",
    "Dada": "Dadaísmo", "De Stijl": "De Stijl", "Surrealism": "Surrealismo",
    "Abstract Expressionism": "Expressionismo abstrato", "Pop Art": "Pop art", "Op Art": "Op art",
    "Graffiti": "Grafite", "Hyperrealism": "Hiper-realismo",
}


def js_data(name: str) -> dict:
    """The object assigned in a generated viz/*.js file."""
    text = (VIZ / name).read_text(encoding="utf8")
    return json.loads(text[text.index("= ") + 2:].rstrip().rstrip(";"))


def main():
    names = sorted(ENGLISH, key=order)
    with open(VIZ / "streamgraph-2015/data.csv", encoding="utf8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if re.fullmatch(r"[0-9a-fA-F]{6}", r["key"] or "")]
    colours = list(dict.fromkeys(r["key"].lower() for r in rows))  # file order = 2015 layer order
    value = {(r["key"].lower(), int(r["date"])): float(r["value"]) for r in rows}
    assert len(value) == len(rows) == len(colours) * len(names), "a colour is missing in a movement, or repeated"

    new = js_data("data-mean.js")
    at = {m["id"]: j for j, m in enumerate(new["movements"])}
    streams = {
        "movements": [{
            "num": order(m), "id": re.sub(r"[^a-z]+", "-", ENGLISH[m].lower()), "pt": PORTUGUESE[ENGLISH[m]], "en": ENGLISH[m],
            "works2026": new["movements"][at[m]]["n"] if m in at else None,
        } for m in names],
        "y2015": {"colours": ["#" + c for c in colours], "values": [[value[c, order(m)] for m in names] for c in colours]},
        "y2026": {"colours": new["colours"], "counts": [[row[at[m]] if m in at else None for m in names] for row in new["counts"]]},
    }
    (OUT / "streams.json").write_text(json.dumps(streams, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8", newline="\n")

    p = js_data("scatter-points.js")
    where = [names.index(m["id"]) for m in p["movements"]]
    points = bytes(x for r, g, b, m in zip(p["r"], p["g"], p["b"], p["m"], strict=True) for x in (r, g, b, where[m]))
    (OUT / "points.bin").write_bytes(points)
    print(f"streams.json: 2015 {len(colours)} colours x {len(names)}, 2026 {len(new['colours'])} x {len(at)}; points.bin: {len(points) // 4} works")


if __name__ == "__main__":
    main()
