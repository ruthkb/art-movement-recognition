"""data/images/ -> viz/local/atlas.jpg: every work as a 16 x 16 tile, for viz/scatter.html

Local only (viz/local/ is git-ignored): the atlas is a collage of the downloaded images, whose
licences ask for attribution per work, so it is not published. When the file is there,
scatter.html offers a "Thumbnails" view, drawing each work as its own small image, as the 2015
scatterplot did (10 x 10 px thumbnails). Tiles follow the order of viz/scatter-meta.js; each image
is squashed to a square, as the 2015 pipeline resized every image to 512 x 512.

    python -I scripts/build_scatter_atlas.py      (after build_scatter.py)
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TILE = 16


def main():
    s = (ROOT / "viz/scatter-meta.js").read_text(encoding="utf8")
    meta = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    ids, hidden = meta["id"], [not link for link in meta["link"]]
    cols = math.ceil(math.sqrt(len(ids)))
    atlas = Image.new("RGB", (cols * TILE, math.ceil(len(ids) / cols) * TILE), (200, 196, 188))
    t0, missing = time.time(), 0
    for k, i in enumerate(ids):
        if hidden[k]:
            continue
        try:
            with Image.open(ROOT / "data/images" / f"{i}.jpg") as im:
                im.draft("RGB", (TILE * 4, TILE * 4))  # fast JPEG decode at reduced size
                tile = im.convert("RGB").resize((TILE, TILE), Image.LANCZOS)
        except Exception:  # noqa: BLE001
            missing += 1
            continue
        atlas.paste(tile, ((k % cols) * TILE, (k // cols) * TILE))
        if k % 2000 == 0:
            print(f"  {k}/{len(ids)}  {time.time() - t0:.0f}s", flush=True)
    out = ROOT / "viz/local"
    out.mkdir(parents=True, exist_ok=True)
    atlas.save(out / "atlas.jpg", quality=88)
    (out / "atlas.json").write_text(json.dumps({"tile": TILE, "cols": cols, "n": len(ids)}), encoding="utf8")
    print(f"viz/local/atlas.jpg: {atlas.size[0]} x {atlas.size[1]} px, {(out / 'atlas.jpg').stat().st_size / 1e6:.1f} MB, "
          f"{missing} unreadable, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
