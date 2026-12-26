"""Every work of the Atlas on two maps, by colour and by SigLIP 2, for the Galaxy room -> atlas/public/data/

    works.json         columnar: movement and artist (indexes; artist -1: not known) and `kept`, the
                       share of works with any of their 20 nearest by colour also among the 20 by SigLIP 2; the
                       artists and movements lists; `shown`: the first so many works may be shown as
                       images, free of conditions; `credited`: the rows of the works that may be shown
                       next to a credit; `thumbs`: the mosaic, the first ones and then the credited
    works_text.json    id, title, year (or null), yearPrecision; `link` for the works that have a page
                       (they come first); `credit`, one per credited row: who, 1 if that is only who sent the
                       photo, its source, licence (index of `licences`: name, address). Read after the
                       map is on screen
    credits.html       the same credits as a page, one line per photo
    lab.bin            float32 L, a, b per work: mean lightness, mean chroma, and the hue averaged
                       with each pixel's chroma as its weight (OKLab)
    pos_color.bin      float32 x, y per work in -1..1: UMAP of the work's colour histogram
    pos_siglip.bin     float32 x, y per work in -1..1: UMAP of the SigLIP 2 embedding
    nn_color.bin       uint32 per work: its 20 nearest works by colour histogram (Hellinger)
    nn_siglip.bin      uint32 per work: its 20 nearest works by SigLIP 2 (cosine)
    thumbs_0.webp      one mosaic of 24 px tiles, public-domain and CC0 works, then those with a credit

Every .bin file follows the order of works.json: works that may be shown, then the others with a
page, then WikiArt's, each part shuffled once. The works are the ones the Cloud counts (paintings and
unknown media, in colour, of the 29 movements, without frames and walls), plus the few whose artist
was lost: here a work stands for itself, so nothing is averaged per artist.

SigLIP 2 also sees where a photo comes from: untouched, all the neighbours of a WikiArt photo are
WikiArt photos. The works we have from both sources (embed_works.py --twins 1000) show how: the difference
between the two photos of a work lies mostly along a few directions, the same for every work. Those
SOURCE directions are taken out of all embeddings. Tested on pairs left out of the fit, the other
photo of a work becomes its nearest among all works in 96 % of the cases, against 15 % before; with
one direction it is 91 %, with 16, 97 %, and more of them start to erase the movements. Some of the
source is still there. Colour does not have the problem.

Neighbours are exact and measured in the original space, never in the drawing. The maps start from
those same neighbours. A UMAP has no axes: only who is close to whom can be read, and only roughly.

    python -I -X utf8 scripts/atlas/build_galaxy.py             about 7 minutes
    python -I -X utf8 scripts/atlas/build_galaxy.py --images    only the images and their credits: the
                                                                maps and neighbours stay as they are
"""
from __future__ import annotations

import csv
import html
import json
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/atlas"))
from common.movements import ENGLISH, order  # noqa: E402
from common.oklab import NA, NB, NL  # noqa: E402
from export_cloud import NAMED, PORTUGUESE, slug  # noqa: E402
from extract_colour import to_srgb  # noqa: E402

DATA, ATLAS = ROOT / "data", ROOT / "data/atlas"
OUT, CACHE = ROOT / "atlas/public/data", ATLAS / "galaxy"
K, TILE, SOURCE = 20, 24, 4
EDGE = {"color": (0.0025, 0.12), "siglip": (0.03, 0.4)}  # see fill()
PLACES = {  # the 2015 folders of prehistory and graffiti are places, not people
    "africa_do_sul": "África do Sul", "Afica do Sul": "África do Sul", "franca": "França", "india": "Índia",
}


def place(g: str) -> str:
    g = PLACES.get(g, g.replace("_", " "))
    return g if g != g.lower() else g.title()


def works() -> list[dict]:
    import pyarrow.parquet as pq
    t = [r for r in pq.read_table(ATLAS / "works.parquet").to_pylist() if r["movement"] and r["medium"] in ("painting", "")
         and not (r["grey"] or r["framed"] or r["left_out"])]
    t = [t[i] for i in np.random.default_rng(2015).permutation(len(t))]
    return sorted(t, key=lambda r: 0 if r["show_image"] else 1 if r["link"] else 2)


def colour(rows: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """Square root of each work's histogram on a coarser grid (rows of unit length), and its mean colour."""
    # 0.1 in L and 0.08 in a and b, with grey in the middle of a cell and not on an edge
    l, ab = np.divmod(np.arange(NL * NA * NB), NA * NB)
    a, b = np.divmod(ab, NB)
    side = (NA + 1) // 4 + 1
    coarse = (l // 2) * side * side + (a + 2) // 4 * side + (b + 2) // 4
    hist, mean = np.zeros((len(rows), NL // 2 * side * side), np.float32), np.zeros((len(rows), 3), np.float32)
    for s in ("base", "open", "wikiart"):
        with np.load(ATLAS / f"oklab_{s}.npz") as z:
            at = {x: k for k, x in enumerate(z["id"].tolist())}
            ptr, ix, n, stats = z["indptr"], z["indices"], z["count"].astype(np.float32), z["stats"]
        for k, r in enumerate(rows):
            if r["source"] == s:
                j = at[r["id"]]
                lo, hi = ptr[j], ptr[j + 1]
                hist[k] = np.bincount(coarse[ix[lo:hi]], n[lo:hi], hist.shape[1])
                h = np.arctan2(stats[j, 5], stats[j, 4])  # the mean of (a, b) is the hue weighted by chroma
                mean[k] = stats[j, 0], stats[j, 2] * np.cos(h), stats[j, 2] * np.sin(h)
    hist = np.sqrt(hist[:, hist.any(0)])
    return hist / np.linalg.norm(hist, axis=1, keepdims=True), mean


def siglip(rows: list[dict]) -> np.ndarray:
    at = {r["id"]: k for k, r in enumerate(rows)}
    x, seen = np.zeros((len(rows), 768), np.float32), np.zeros(len(rows), bool)
    for f in [DATA / "features/siglip2.npz", *sorted((ATLAS / "siglip_parts").glob("*.npz"))]:
        with np.load(f) as z:
            hit = [(at[i], j) for j, i in enumerate(z["id"].tolist()) if i in at]
            if hit:
                to, of = np.array(hit).T
                x[to] = z["emb"][of]
                seen[to] = True
    assert seen.all(), f"{(~seen).sum()} works without an embedding: run embed_works.py"
    return x / np.linalg.norm(x, axis=1, keepdims=True)


def one_eye(x: np.ndarray, rows: list[dict]) -> tuple[np.ndarray, dict]:
    """x without the directions that tell the source of the photo, and the test of it on twins."""
    at = {r["id"]: k for k, r in enumerate(rows)}
    with np.load(ATLAS / "siglip_twins.npz") as z:
        has = np.array([i in at for i in z["open"].tolist()])
        mine, twin = np.array([at[i] for i in z["open"][has].tolist()]), z["emb"][has].astype(np.float32)

    def without(v, d):
        v = v - (v @ d.T) @ d
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def first(a, t, i):  # is the open photo the nearest of all works to its twin?
        return (t @ a.T).argmax(1) == i

    diff = twin - x[mine]
    half = np.random.default_rng(2015).permutation(len(mine)) % 2
    before, after = first(x, twin, mine), np.zeros(len(mine), bool)
    for h in (0, 1):
        d = np.linalg.svd(diff[half != h], full_matrices=False)[2][:SOURCE]
        after[half == h] = first(without(x, d), without(twin[half == h], d), mine[half == h])
    test = {"twins": len(mine), "before": round(float(before.mean()), 3), "after": round(float(after.mean()), 3)}
    return without(x, np.linalg.svd(diff, full_matrices=False)[2][:SOURCE]), test


def neighbours(x: np.ndarray, k: int = K) -> tuple[np.ndarray, np.ndarray]:
    """The k nearest rows by dot product (x: unit-length rows) without the row itself, and their cosines."""
    who, cos = np.empty((len(x), k), np.uint32), np.empty((len(x), k), np.float32)
    for s in range(0, len(x), 512):
        d = x[s:s + 512] @ x.T
        d[np.arange(len(d)), np.arange(s, s + len(d))] = -np.inf
        top = np.argpartition(d, -k, 1)[:, -k:]
        top = np.take_along_axis(top, np.argsort(-np.take_along_axis(d, top, 1), 1), 1)
        who[s:s + 512], cos[s:s + 512] = top, np.take_along_axis(d, top, 1)
    return who, cos


def project(x: np.ndarray, who: np.ndarray, cos: np.ndarray) -> np.ndarray:
    """UMAP of the exact neighbours -> x, y."""
    import umap
    from sklearn.decomposition import PCA
    me = np.arange(len(x))[:, None]
    knn = (np.hstack([me, who]).astype(np.int32),
           np.hstack([np.zeros((len(x), 1)), np.sqrt(np.maximum(0, 2 - 2 * cos))]).astype(np.float32))
    p = PCA(50, svd_solver="covariance_eigh").fit_transform(x)  # only where the drawing starts from, if at all
    return umap.UMAP(n_neighbors=K + 1, min_dist=0.12, random_state=2015, n_jobs=1, precomputed_knn=knn,
                     compatibility_layout=True).fit_transform(p)


def fill(y: np.ndarray, out: float, room: float) -> np.ndarray:
    """Each axis scaled on its own to -1..1: a UMAP has no fixed proportions or orientation. The share
    `out` at each end is pulled in, the further the more, to a margin of `room`: far islands would
    otherwise leave the rest in a corner, and how far they are means nothing in a UMAP."""
    lo, hi = np.quantile(y, out, 0), np.quantile(y, 1 - out, 0)
    y = (y - (lo + hi) / 2) / ((hi - lo) / 2)
    over = np.maximum(np.abs(y) - 1, 0)
    y = np.sign(y) * (np.minimum(np.abs(y), 1) + over / (1 + over / room))
    lo, hi = y.min(0), y.max(0)
    return ((y - (lo + hi) / 2) / ((hi - lo) / 2)).astype(np.float32)


def layout(name: str, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    f, t0 = CACHE / f"{name}_{zlib.crc32(np.ascontiguousarray(x)):08x}.npz", time.time()
    if not f.exists():
        who, cos = neighbours(x)
        print(f"  {name}: neighbours {time.time() - t0:.0f} s", flush=True)
        y = project(x, who, cos)
        print(f"  {name}: map {time.time() - t0:.0f} s", flush=True)
        CACHE.mkdir(parents=True, exist_ok=True)
        np.savez(f, who=who, y=y)
    with np.load(f) as z:
        return z["who"], fill(z["y"], *EDGE[name])


def mosaic(rows: list[dict]) -> dict:
    cols = int(np.ceil(np.sqrt(len(rows))))
    assert cols * TILE <= 4096, "more than one 4096 px page: use smaller tiles"

    def tile(r: dict) -> Image.Image:
        folder = DATA / "images" if r["source"] == "base" else ATLAS / "images"
        with Image.open(folder / f"{r['id']}.jpg") as im:
            im.draft("RGB", (TILE * 4, TILE * 4))
            return ImageOps.fit(to_srgb(im), (TILE, TILE), Image.LANCZOS)

    sheet = Image.new("RGB", (cols * TILE, cols * TILE))
    with ThreadPoolExecutor(6) as pool:
        for k, im in enumerate(pool.map(tile, rows)):
            sheet.paste(im, (k % cols * TILE, k // cols * TILE))
    sheet.save(OUT / "thumbs_0.webp", quality=78, method=4)
    return {"tile": TILE, "cols": cols, "files": ["thumbs_0.webp"]}


def credits(rows: list[dict], shown: int, hidden: set[str]) -> tuple[list[int], list[list], list[list[str]]]:
    """Rows that may be shown with a credit (credits.py), their credits, and the licences these point to."""
    from credits import OUT as LIST, asks
    given = {r["id"]: r for r in csv.DictReader(open(LIST, encoding="utf8"))}
    at = [k for k, r in enumerate(rows) if k >= shown and r["id"] in given and r["id"] not in hidden]
    assert all(asks(rows[k]) and rows[k]["source"] != "wikiart" for k in at)
    kinds = sorted({(given[rows[k]["id"]]["licence"], given[rows[k]["id"]]["licence_url"]) for k in at})
    where = {v: n for n, v in enumerate(kinds)}
    said = [given[rows[k]["id"]] for k in at]
    return at, [[c["credit"], int(c["role"] == "upload"), c["source"], where[c["licence"], c["licence_url"]]] for c in said], [list(v) for v in kinds]


def credits_page(rows: list[dict], said: list[list], kinds: list[list[str]]):
    e = html.escape
    line = [f'<li><a href="{e(r["link"])}">{e(" ".join(r["title"].split())[:140] or "Untitled")}</a>, {e(r["artist"] or place(r["group"]))}. '
            f'{"Sent by / Enviada por" if up else "Photo / Foto"}: {e(who)}{f" ({e(source)})" if source else ""}. '
            + (f'<a href="{e(kinds[k][1])}">{e(kinds[k][0])}</a>' if kinds[k][1] else e(kinds[k][0])) + "</li>"
            for r, (who, up, source, k) in sorted(zip(rows, said), key=lambda x: (x[0]["artist"] or "~", x[0]["title"]))]
    (OUT / "credits.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>Atlas cromático: photo credits / créditos das fotos</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1a1a1a;background:#fff}}a{{color:inherit}}li{{margin:.35rem 0;overflow-wrap:anywhere}}</style></head><body>
<h1>Photo credits</h1>
<p>These {len(said):,} photographs come from Wikimedia Commons under licences that ask for a credit. In the Atlas they were made smaller, and the thumbnails are cropped to a square; each keeps its own licence. The other images are in the public domain or CC0.</p>
<p lang="pt">Estas {f"{len(said):,}".replace(",", ".")} fotos vêm do Wikimedia Commons, com licenças que pedem crédito. No Atlas elas foram reduzidas, e as miniaturas são recortes quadrados; cada uma mantém a própria licença. As outras imagens são de domínio público ou CC0.</p>
<ul>
{chr(10).join(line)}
</ul></body></html>
""", encoding="utf8", newline="\n")


def dump(name: str, d: dict):
    (OUT / name).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf8")


def images(info: dict, text: dict, rows: list[dict], shown: int, hidden: set[str]):
    """Writes the mosaic, the credits and the two files that point to them."""
    at, said, kinds = credits(rows, shown, hidden)
    some = [rows[k] for k in at]
    dump("works.json", info | {"shown": shown, "credited": at, "thumbs": mosaic(rows[:shown] + some)})
    dump("works_text.json", text | {"credit": said, "licences": kinds})
    credits_page(some, said, kinds)
    print(f"{shown} works with image, {len(at)} more with credit")


def main():
    t0 = time.time()
    rows = works()
    hidden = {x.split("#")[0].strip() for x in open(ROOT / "viz/exclude_examples.txt", encoding="utf8")} - {""}
    shown = sum(r["show_image"] for r in rows)
    assert all(r["show_image"] and r["source"] != "wikiart" and r["id"] not in hidden for r in rows[:shown])
    if "--images" in sys.argv:
        info, text = (json.loads((OUT / f).read_text(encoding="utf8")) for f in ("works.json", "works_text.json"))
        assert text["id"] == [r["id"] for r in rows], "the works changed: run it without --images"
        return images(info, text, rows, shown, hidden)
    OUT.mkdir(parents=True, exist_ok=True)

    x, mean = colour(rows)
    print(f"{len(rows)} works, {shown} with image, {x.shape[1]} colour bins, {time.time() - t0:.0f} s", flush=True)
    near_c, xy_c = layout("color", x)
    x, test = one_eye(siglip(rows), rows)
    print(f"  the twin is the nearest: {test}", flush=True)
    near_s, xy_s = layout("siglip", x)
    del x
    common = (near_c[:, :, None] == near_s[:, None, :]).any(2).sum(1)
    for name, v, kind in (("lab", mean, "<f4"), ("pos_color", xy_c, "<f4"), ("pos_siglip", xy_s, "<f4"),
                          ("nn_color", near_c, "<u4"), ("nn_siglip", near_s, "<u4")):
        (OUT / f"{name}.bin").write_bytes(np.ascontiguousarray(v, np.dtype(kind)).tobytes())

    wiki, of = np.array([r["source"] == "wikiart" for r in rows]), np.array([r["movement"] for r in rows])
    due = {m: wiki[of == m].mean() for m in set(of.tolist())}
    for name, near in (("color", near_c), ("siglip", near_s)):
        print(f"  {name}: neighbours from the same source, WikiArt {(wiki[near] == wiki[:, None])[wiki].mean():.2f}, open "
              f"{(wiki[near] == wiki[:, None])[~wiki].mean():.2f}; by their movements alone it would be "
              f"{np.mean([due[m] for m in of[wiki]]):.2f} and {np.mean([1 - due[m] for m in of[~wiki]]):.2f}")
    names = sorted({r["movement"] for r in rows}, key=order)
    listed = [{"id": slug(e), "en": NAMED.get(e, e), "pt": PORTUGUESE.get(e, e), "works": sum(r["movement"] == m for r in rows)}
              for m, e in ((m, ENGLISH[m]) for m in names)]
    who = ["" if r["cut_title"] else r["artist"] or place(r["group"]) for r in rows]
    artists = sorted(set(who) - {""})
    index = {a: k for k, a in enumerate(artists)} | {"": -1}
    position = {m: k for k, m in enumerate(names)}

    info = {"n": len(rows), "kept": round(float((common > 0).mean()), 3), "source": test, "movements": listed, "artists": artists,
            "artist": [index[a] for a in who], "movement": [position[r["movement"]] for r in rows]}
    text = {
        "id": [r["id"] for r in rows],
        "title": ["" if r["id"] in hidden or r["title"] == "None" else " ".join(r["title"].split())[:140] for r in rows],
        "year": [r["year"] or None for r in rows], "yearPrecision": [r["year_precision"] or None for r in rows],
        "link": ["" if r["id"] in hidden else r["link"] for r in rows if r["link"]]}
    images(info, text, rows, shown, hidden)
    for f in ("works.json", "works_text.json", "lab.bin", "pos_color.bin", "pos_siglip.bin", "nn_color.bin", "nn_siglip.bin", "thumbs_0.webp", "credits.html"):
        print(f"  {f:16s} {(OUT / f).stat().st_size / 1e6:5.1f} MB")
    print(f"{len(rows)} works, {len(names)} movements, {len(artists)} artists and places, {common.mean():.2f} of {K} in common, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
