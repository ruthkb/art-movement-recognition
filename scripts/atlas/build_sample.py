"""Sample data for the Atlas cromático, from the works already on disk -> atlas/public/data/

Draft projections and colour bins from the 16,252 works kept for the visualizations
(data_manifest/viz_exclude.csv left out), in the format the real data will follow. The output
folder is git-ignored: it holds a mosaic of small images.

    works.json            columnar: id, title, artist (index), movement (index), year (or null),
                          yearPrecision, source ("open" | "wikiart"), link, showImage; plus the
                          artists and movements lists. Every .bin file follows this order of works.
    lab.bin               float32 L, a, b per work: mean lightness, mean chroma, and the hue
                          averaged with each pixel's chroma as its weight (OKLab)
    pos_color.bin         float32 x, y per work in -1..1: UMAP of the work's colour histogram
    pos_siglip.bin        float32 x, y per work in -1..1: UMAP of the SigLIP 2 embedding
    nn_color.bin          uint32 per work: its 20 nearest works by colour histogram (Hellinger)
    nn_siglip.bin         uint32 per work: its 20 nearest works by SigLIP 2 (cosine)
    clouds.json           bin size, and per movement: works, artists, and how much two halves of
                          its own artists overlap (the yardstick for a difference)
    cloud_bins.bin        float32 L, a, b per colour bin (mean of the pixels that fall in it)
    cloud_<movement>.bin  float32 share of the movement's pixels per colour bin, adding up to 1
    thumbs_<n>.webp       mosaic of 128 x 128 tiles of 32 px, in works order, public-domain and
                          CC0 works only (optional: works.json "thumbs" describes it)

Neighbours are measured in the original space, never in the drawing. In a cloud every work weighs
the same within its artist and every artist the same within the movement.

    ART_DATA=<path to data/> python -I scripts/atlas/build_sample.py [--workers 3] [--limit N]

Nothing is written to ART_DATA. Pixel statistics are cached in atlas/.cache/.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import time
import unicodedata
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from common.movements import ENGLISH, order  # noqa: E402

DATA = Path(os.environ.get("ART_DATA", ROOT / "data"))
OUT, CACHE = ROOT / "atlas/public/data", ROOT / "atlas/.cache"

PORTUGUESE = {
    "Prehistory": "Pré-história", "Antiquity": "Antiguidade", "Gothic": "Gótico", "Renaissance": "Renascimento",
    "Mannerism": "Maneirismo", "Baroque": "Barroco", "Rococo": "Rococó", "Romanticism": "Romantismo",
    "Realism": "Realismo", "Impressionism": "Impressionismo", "Post-Impressionism": "Pós-impressionismo",
    "Neo-Impressionism": "Neoimpressionismo", "Russian Avant-garde": "Vanguarda russa", "Fauvism": "Fauvismo",
    "Expressionism": "Expressionismo", "Cubism": "Cubismo", "De Stijl": "De Stijl", "Graffiti": "Grafite",
}
PLACES = {  # the 2015 folders of prehistory and graffiti are places, not people
    "africa_do_sul": "África do Sul", "Afica do Sul": "África do Sul", "franca": "França", "india": "Índia",
    "Maximilien Luce foi": "Maximilien Luce", "Ivan Konstantinovich": "Ivan Aivazovsky",
    "Jean-Baptiste-Siméon": "Jean Siméon Chardin",
}
FREE = {"Public domain", "CC0", "CC0 (Met Open Access)", "No restrictions", "PDM-owner"}

SIZE, TILE, COLS = 96, 32, 128
STEP = 0.03                       # OKLab bin edge
LO = np.array([0.0, -0.27, -0.33])
DIM = np.array([36, 21, 21])      # L 0..1.08, a -0.27..0.36, b -0.33..0.30: all of sRGB
COARSE = 3                        # the colour descriptor of a work uses bins this many times wider
NBIN = int(DIM.prod())
M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566],
               [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099],
               [0.0259040371, 0.7827717662, -0.8086757660]])
_SRGB = None


def oklab(rgb: np.ndarray) -> np.ndarray:
    """rgb (n, 3) in 0..1 -> OKLab"""
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return np.cbrt(lin @ M1.T) @ M2.T


def to_srgb(im: Image.Image) -> Image.Image:
    global _SRGB
    icc, im = im.info.get("icc_profile"), im.convert("RGB")
    if not icc:
        return im
    try:
        _SRGB = _SRGB or ImageCms.createProfile("sRGB")
        return ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), _SRGB, outputMode="RGB")
    except Exception:  # noqa: BLE001  (broken profile: keep the pixels as they are)
        return im


def work(i: str):
    with Image.open(DATA / "images" / f"{i}.jpg") as im:
        im.draft("RGB", (SIZE * 2, SIZE * 2))
        im = to_srgb(im)
        lab = oklab(np.asarray(im.resize((SIZE, SIZE), Image.BILINEAR), np.float64).reshape(-1, 3) / 255)
        tile = np.asarray(ImageOps.fit(im, (TILE, TILE), Image.LANCZOS), np.uint8)
    k = np.clip(np.floor((lab - LO) / STEP).astype(int), 0, DIM - 1)
    flat = k[:, 0] * DIM[1] * DIM[2] + k[:, 1] * DIM[2] + k[:, 2]
    bins, inv, n = np.unique(flat, return_inverse=True, return_counts=True)
    sums = np.stack([np.bincount(inv, lab[:, c]) for c in range(3)], 1)
    c = np.hypot(lab[:, 1], lab[:, 2])
    h = np.arctan2(lab[:, 2].sum(), lab[:, 1].sum())  # sum of (a, b) = hue weighted by chroma
    mean = [lab[:, 0].mean(), c.mean() * np.cos(h), c.mean() * np.sin(h)]
    return bins.astype(np.uint16), (n / len(lab)).astype(np.float32), sums.astype(np.float32), mean, tile


def pixels(ids: list[str], workers: int):
    f = CACHE / f"pixels_{len(ids)}_{STEP}_{zlib.crc32(M2):08x}.npz"
    if f.exists():
        with np.load(f) as z:
            if (z["id"] == ids).all():
                return {k: z[k] for k in ("indptr", "bins", "share", "sums", "mean", "tiles")}
    t0, rows = time.time(), []
    with ProcessPoolExecutor(workers) as ex:
        for n, r in enumerate(ex.map(work, ids, chunksize=64), 1):
            rows.append(r)
            if n % 4000 == 0:
                print(f"  {n}/{len(ids)} images, {time.time() - t0:.0f}s", flush=True)
    out = dict(indptr=np.cumsum([0] + [len(r[0]) for r in rows]), bins=np.concatenate([r[0] for r in rows]),
               share=np.concatenate([r[1] for r in rows]), sums=np.concatenate([r[2] for r in rows]),
               mean=np.array([r[3] for r in rows], np.float32), tiles=np.stack([r[4] for r in rows]))
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(f, id=np.array(ids), **out)
    return out


def neighbours(x: np.ndarray, k: int = 20) -> np.ndarray:
    """Exact k nearest rows by dot product (x: unit-length rows), without the row itself."""
    out = np.empty((len(x), k), np.uint32)
    for s in range(0, len(x), 1024):
        d = x[s:s + 1024] @ x.T
        d[np.arange(len(d)), np.arange(s, s + len(d))] = -np.inf
        top = np.argpartition(-d, k, 1)[:, :k]
        out[s:s + 1024] = np.take_along_axis(top, np.argsort(-np.take_along_axis(d, top, 1), 1), 1)
    return out


def project(x: np.ndarray, name: str) -> np.ndarray:
    """x: unit-length rows -> UMAP x, y in -1..1 (outliers are pulled in)"""
    f = CACHE / f"umap_{name}_{zlib.crc32(np.ascontiguousarray(x)):08x}.npy"
    if f.exists():
        return fill(np.load(f))
    from sklearn.decomposition import PCA
    import umap
    t0 = time.time()
    p = PCA(min(50, x.shape[1]), random_state=2015).fit_transform(x)
    y = umap.UMAP(n_neighbors=20, min_dist=0.12, random_state=2015, n_jobs=1,
                  compatibility_layout=True).fit_transform(p)
    np.save(f, y)
    print(f"  {name}: {time.time() - t0:.0f}s")
    return fill(y)


def fill(y: np.ndarray) -> np.ndarray:
    """Each axis scaled on its own to -1..1: a UMAP has no fixed proportions or orientation."""
    lo, hi = np.quantile(y, 0.0025, 0), np.quantile(y, 0.9975, 0)
    return np.clip((y - (lo + hi) / 2) / ((hi - lo) / 2), -1.04, 1.04).astype(np.float32)


def dump(name: str, a: np.ndarray, kind: str):
    (OUT / name).write_bytes(np.ascontiguousarray(a, np.dtype(kind)).tobytes())


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()).strip("-")


def person(g: str) -> str:
    if g in PLACES:
        return PLACES[g]
    g = g.replace("_", " ")
    return g if g != g.lower() else " ".join(w if w in ("van", "von", "da", "de", "el") and i else w.capitalize()
                                             for i, w in enumerate(g.split()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--limit", type=int, help="only a random N works, for a quick test")
    a = ap.parse_args()
    blue = oklab(np.array([[0.0, 0.0, 1.0]]))[0]
    assert np.allclose(blue, [0.45201, -0.03246, -0.31153], atol=2e-4), "OKLab is off: check M1 and M2"
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)

    meta = {r["id"]: r for r in csv.DictReader(open(ROOT / "data_manifest/images.csv", encoding="utf8"))}
    drop = {r["id"] for r in csv.DictReader(open(ROOT / "data_manifest/viz_exclude.csv", encoding="utf8"))}
    hide = {x.split("#")[0].strip() for x in open(ROOT / "viz/exclude_examples.txt", encoding="utf8")} - {""}
    with np.load(DATA / "features/original.npz") as z:
        ids, label, group = z["id"], z["label"], z["group"]
    # a fixed shuffled order, so that no movement is always drawn on top
    keep = np.random.default_rng(2015).permutation(np.flatnonzero(~np.isin(ids, list(drop))))[: a.limit]
    ids, label, group = ids[keep], label[keep], group[keep]
    n = len(ids)

    names = sorted(set(label.tolist()), key=order)
    movement = np.array([names.index(x) for x in label])
    who = np.array([person(g) for g in group.tolist()])
    artists = sorted(set(who.tolist()))
    artist = np.searchsorted(artists, who)
    rows = [meta[i] for i in ids.tolist()]
    show = np.array([r["licence"] in FREE and r["id"] not in hide for r in rows])

    px = pixels(ids.tolist(), a.workers)
    print(f"pixels {time.time() - t0:.0f}s", flush=True)
    owner = np.repeat(np.arange(n), np.diff(px["indptr"]))
    bins, share = px["bins"].astype(int), px["share"]

    # clouds: each artist's mean histogram, then the mean over the movement's artists
    total = np.bincount(bins, share * SIZE * SIZE, NBIN)
    used = np.flatnonzero(total >= 50)
    centre = np.stack([np.bincount(bins, px["sums"][:, c], NBIN)[used] / total[used] for c in range(3)], 1)
    dump("cloud_bins.bin", centre, "<f4")
    rng, info = np.random.default_rng(2015), {}
    movements = []
    for k, m in enumerate(names):
        s = slug(ENGLISH[m])
        per = []
        for g in np.unique(artist[movement == k]):
            mine = (movement == k) & (artist == g)
            e = mine[owner]
            per.append(np.bincount(bins[e], share[e], NBIN)[used] / mine.sum())
        per = np.array(per)
        cloud = per.mean(0) / per.mean(0).sum()
        dump(f"cloud_{s}.bin", cloud, "<f4")
        halves = []
        for _ in range(40 if len(per) > 1 else 0):
            p = rng.permutation(len(per))
            halves.append(np.minimum(per[p[: len(p) // 2]].mean(0), per[p[len(p) // 2:]].mean(0)).sum())
        info[s] = {"works": int((movement == k).sum()), "artists": len(per),
                   "halves": round(float(np.mean(halves)), 3) if halves else None}
        movements.append({"id": s, "en": ENGLISH[m], "pt": PORTUGUESE.get(ENGLISH[m], ENGLISH[m]),
                          "works": info[s]["works"], "artists": len(per)})
    (OUT / "clouds.json").write_text(json.dumps({"step": STEP, "bins": len(used), "movements": info}), encoding="utf8")
    print(f"clouds: {len(used)} bins, {time.time() - t0:.0f}s", flush=True)

    # colour descriptor: the histogram on a coarser grid, square root (Hellinger distance)
    l, r = np.divmod(bins, DIM[1] * DIM[2])
    aa, bb = np.divmod(r, DIM[2])
    nl, na, nb = DIM // COARSE
    coarse = (l // COARSE) * na * nb + (aa // COARSE) * nb + bb // COARSE
    hist = np.zeros((n, nl * na * nb), np.float32)
    np.add.at(hist, (owner, coarse), share)
    hist = np.sqrt(hist[:, hist.any(0)])
    hist /= np.linalg.norm(hist, axis=1, keepdims=True)
    with np.load(DATA / "features/siglip2.npz") as z:
        at = {i: j for j, i in enumerate(z["id"].tolist())}
        emb = z["emb"].astype(np.float32)[[at[i] for i in ids.tolist()]]
    emb /= np.linalg.norm(emb, axis=1, keepdims=True)
    both = {"color": hist, "siglip": emb}
    with ProcessPoolExecutor(2) as ex:  # one thread each: UMAP with a fixed seed runs on one
        maps = {name: ex.submit(project, x, name) for name, x in both.items()}
        for name, x in both.items():
            dump(f"nn_{name}.bin", neighbours(x), "<u4")
        for name, f in maps.items():
            dump(f"pos_{name}.bin", f.result(), "<f4")
    print(f"neighbours and projections {time.time() - t0:.0f}s", flush=True)
    dump("lab.bin", px["mean"], "<f4")

    files = []
    for p in range(0, n, COLS * COLS):
        sheet = np.zeros((COLS * TILE, COLS * TILE, 3), np.uint8)
        for j in range(p, min(n, p + COLS * COLS)):
            if show[j]:
                y, x = divmod(j - p, COLS)
                sheet[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE] = px["tiles"][j]
        files.append(f"thumbs_{len(files)}.webp")
        Image.fromarray(sheet).save(OUT / files[-1], quality=78, method=4)

    (OUT / "works.json").write_text(json.dumps({
        "n": n, "artists": artists, "movements": movements,
        "id": ids.tolist(), "title": ["" if r["id"] in hide else " ".join(r["title"].split())[:140] for r in rows],
        "artist": artist.tolist(), "movement": movement.tolist(),
        "year": [None] * n, "yearPrecision": [None] * n, "source": ["open"] * n,
        "link": ["" if r["id"] in hide else r["page_url"] for r in rows], "showImage": show.tolist(),
        "thumbs": {"tile": TILE, "cols": COLS, "files": files},
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    mb = sum(f.stat().st_size for f in OUT.iterdir()) / 1e6
    print(f"{n} works, {len(movements)} movements, {int(show.sum())} with image, {mb:.1f} MB, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
