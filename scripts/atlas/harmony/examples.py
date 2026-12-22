"""The page's files: numbers per movement, example works, and their images.

Example works of a pair are those where the less present of the two colours covers most area, one
per artist; those of one colour have about a quarter of their area in it (the works with most of it are
drawings on toned paper). Up to four with an image (public domain or CC0) come first, then works that can only be named.
WikiArt images are never read here.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageOps

from common.movements import ENGLISH, order

TILE, COLS = 120, 12
SEEN, NAMED_ONLY = 4, 2


def pick(score, rows, who, at, seen=SEEN, named=NAMED_ONLY) -> list[int]:
    """Rows with the highest score: `seen` that may be shown, then up to `named` that may not."""
    out, artists, left = [], set(), {True: seen, False: named}
    for i in at[np.argsort(-score, kind="stable")]:
        r = rows[i]
        kind = bool(r["show_image"])
        if who[i] in artists or not left[kind] or not r["title"]:
            continue
        out.append(int(i))
        artists.add(who[i])
        left[kind] -= 1
        if not any(left.values()):
            break
    return sorted(out, key=lambda i: not rows[i]["show_image"])


def image(r, data) -> Image.Image | None:
    f = data / ("images" if r["source"] == "base" else "atlas/images") / f"{r['id']}.jpg"
    try:
        with Image.open(f) as im:
            im.draft("RGB", (TILE * 2, TILE * 2))
            return ImageOps.contain(im.convert("RGB"), (TILE, TILE), Image.LANCZOS)
    except OSError as e:
        print(f"  no image for {r['id']}: {type(e).__name__}")
        return None


def write_page(res, rows, share, names, lab, near, tones, report, out, data):
    from build import CAUTION, HOLDS, MIN_ARTISTS, NAMED, PORTUGUESE, Q, RATIO, clean, slug
    from palette import PRESENT
    mv, who = np.array([r["movement"] for r in rows]), np.array([r["who"] for r in rows])
    for f in out.glob("harmony*"):
        f.unlink()
    listed = []
    for m in ["all", *sorted((m for m in res if m != "all"), key=order)]:
        r, at = res[m], np.arange(len(rows)) if m == "all" else np.flatnonzero(mv == m)
        en = "All movements" if m == "all" else ENGLISH[m]
        s = "all" if m == "all" else slug(en)
        works, number = [], {}

        def add(i):
            if i not in number:
                x = rows[i]
                works.append({"title": x["title"].replace("\xa0", " "), "artist": x["who"], "year": x["year"], "link": x["link"], "source": "wikiart" if x["source"] == "wikiart" else "open"})
                number[i] = len(works) - 1
            return number[i]

        pairs = []
        for c, d in np.argwhere(np.tril(~near, -1)):
            if r["pair_works"][c, d] == 0 and not r["tested"][c, d]:
                continue
            ag = r["again"]
            p = {"c": [int(d), int(c)], "works": int(r["pair_works"][c, d]), "artists": int(r["pair_artists"][c, d]),
                 "observed": clean(r["observed"][c, d], 5), "expected": clean(r["expected"][c, d], 5), "ratio": clean(np.exp(r["log"][c, d]), 3),
                 "low": clean(r["low"][c, d], 3), "high": clean(r["high"][c, d], 3),
                 "is": "link" if r["link"][c, d] else "rare" if r["rare"][c, d] else "chance" if r["tested"][c, d] else "few"}
            if r["link"][c, d]:
                p["holds"] = "yes" if r["confirmed"][c, d] else "no" if r["failed"][c, d] else "unchecked"
            if r["link"][c, d] or r["rare"][c, d]:
                p["again"] = {k: clean(ag[k][c, d], 2) for k in ("open", "wikiart", "at1", "at5", "artist")}
                v = np.minimum(share[at, c], share[at, d])
                ok = v >= PRESENT
                p["examples"] = [[add(i), clean(share[i, d], 3), clean(share[i, c], 3)] for i in pick(v[ok], rows, who, at[ok], *((SEEN, NAMED_ONLY) if r["link"][c, d] else (3, 1)))]
            pairs.append(p)
        colours = []
        for c in range(len(names)):
            v = share[at, c]
            ok = v >= PRESENT
            colours.append({"share": clean(r["share"][c]), "examples": [[add(i), clean(share[i, c], 3)] for i in pick(-np.abs(v[ok] - 0.25), rows, who, at[ok], 3, 1)]})
        tiles = []
        with ThreadPoolExecutor(4) as ex:
            for w, im in zip(works, ex.map(lambda i: image(rows[i], data) if rows[i]["show_image"] else None, list(number))):
                if im:
                    w["image"] = [len(tiles), *im.size]
                    tiles.append(im)
        name = {"works": r["works"], "artists": r["artists"], "tested": int(r["tested"].sum()), "links": int(r["link"].sum()), "confirmed": int(r["confirmed"].sum()), "failed": int(r["failed"].sum()),
                "rare": int(r["rare"].sum()), "sample": "few" if r["artists"] < MIN_ARTISTS else "small" if r["artists"] < CAUTION else "ok"}
        listed.append({"id": s, "en": NAMED.get(en, en), "pt": "Todos os movimentos" if m == "all" else PORTUGUESE.get(en, en), **name})
        page = {"id": s, "colours": colours, "pairs": pairs, "works": works, "circle": {k: x["ratio"] for k, x in report["circle"][m].items()},
                "opposites": {k: {n: v[m][n] for n in ("observed", "expected", "ratio", "low", "high", "q", "above", "below")} for k, v in report["complementary"].items()}}
        if tiles:
            sheet = Image.new("RGB", (COLS * TILE, -(-len(tiles) // COLS) * TILE))
            for k, im in enumerate(tiles):
                sheet.paste(im, (k % COLS * TILE, k // COLS * TILE))
            sheet.save(out / f"harmony_{s}.webp", quality=80, method=5)
            page["sheet"] = {"file": f"harmony_{s}.webp", "tile": TILE, "cols": COLS, "rows": sheet.height // TILE}
        (out / f"harmony_{s}.json").write_text(json.dumps(page, ensure_ascii=False, separators=(",", ":")), "utf8")
    tone = np.zeros(len(names), int)
    for k, t in enumerate(tones):
        tone[t] = k
    index = {"colours": [{"hue": h, "tone": t or None, "lab": [clean(x, 4) for x in lab[k]], "level": int(tone[k])} for k, (h, t) in enumerate(names)],
             "shades": int((near.sum() - len(names)) / 2), "movements": listed, "grid": report["circle"]["all"],
             "method": {"present": PRESENT, "ratio": RATIO, "q": Q, "holds": HOLDS, "tests": report["tests"]["movements"], "minArtists": MIN_ARTISTS,
                        "open": report["open_weight"]}}
    (out / "harmony.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), "utf8")
