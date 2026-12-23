"""The colour clouds of the 29 movements, for the Cloud room -> atlas/public/data/

    clouds.json           per movement: works, artists, and how much two random halves of its own
                          artists overlap (the yardstick for a difference); `list` has the names
    cloud_bins.bin        float32 L, a, b per colour bin
    cloud_<movement>.bin  float32 share of the movement's pixels per colour bin, adding up to 1

Counted: paintings and works whose medium is not known, in colour, of the 29 movements
(works.parquet: `medium`, `grey`, `framed`, `left_out`). Every work weighs the same within its artist and
every artist the same within the movement; in prehistory, antiquity and graffiti the 2015 groups
(places, cultures) stand for artists. Works whose artist was lost (`cut_title`) are left out.

The histograms are on the common/oklab.py grid. A bin is drawn at the mean colour of the pixels
that fall in it, measured once on a sample of images (data/atlas/bin_means.npz).

    python -I scripts/atlas/export_cloud.py [--sample 6000] [--workers 3]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from common.movements import ENGLISH, order  # noqa: E402
from common.oklab import BINS, bin_centre, bin_index, from_srgb  # noqa: E402
from extract_colour import to_srgb  # noqa: E402

ATLAS, OUT = ROOT / "data/atlas", ROOT / "atlas/public/data"
PORTUGUESE = {
    "Prehistory": "Pré-história", "Antiquity": "Antiguidade", "Gothic": "Gótico", "Renaissance": "Renascimento",
    "Chinese Modern": "Pintura chinesa", "Mannerism": "Maneirismo", "Baroque": "Barroco", "Rococo": "Rococó",
    "Neoclassicism": "Neoclassicismo", "Romanticism": "Romantismo", "Realism": "Realismo",
    "Impressionism": "Impressionismo", "Symbolism": "Simbolismo", "Post-Impressionism": "Pós-impressionismo",
    "Neo-Impressionism": "Neoimpressionismo", "Russian Avant-garde": "Vanguarda russa", "Fauvism": "Fauvismo",
    "Expressionism": "Expressionismo", "Cubism": "Cubismo", "Futurism": "Futurismo", "Dada": "Dadaísmo",
    "Surrealism": "Surrealismo", "Abstract Expressionism": "Expressionismo abstrato", "Graffiti": "Grafite",
    "Hyperrealism": "Hiper-realismo",
}
NAMED = {"Chinese Modern": "Chinese painting"}  # the 2015 label; its painters are of the 15th to 17th centuries
USED = 1e-7  # a bin with less than this share of every movement is not drawn


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()).strip("-")


def sums(paths) -> np.ndarray:
    out = np.zeros((BINS, 4))
    for p in paths:
        try:
            with Image.open(p) as im:
                im.draft("RGB", (256, 256))
                lab = from_srgb(np.asarray(to_srgb(im).resize((128, 128), Image.BOX))).reshape(-1, 3)
        except Exception as e:  # noqa: BLE001
            print(f"  skipped {p.name}: {type(e).__name__}", flush=True)
            continue
        k = bin_index(lab)
        out[:, 3] += np.bincount(k, minlength=BINS)
        for c in range(3):
            out[:, c] += np.bincount(k, lab[:, c], BINS)
    return out


def bin_means(sample: int, workers: int) -> np.ndarray:
    f = ATLAS / "bin_means.npz"
    if not f.exists():
        ps = sorted((ROOT / "data/images").glob("*.jpg")) + sorted((ATLAS / "images").glob("*.jpg"))
        ps = [ps[i] for i in np.random.default_rng(2015).permutation(len(ps))[:sample]]
        with ProcessPoolExecutor(workers) as ex:
            np.savez(f, sums=sum(ex.map(sums, [ps[k:k + 200] for k in range(0, len(ps), 200)])))
    with np.load(f) as z:
        s = z["sums"]
    centre, seen = bin_centre(np.arange(BINS)), s[:, 3] >= 50  # rarer bins stay at the middle of their cell
    centre[seen] = s[seen, :3] / s[seen, 3:]
    return centre


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=6000)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    import pyarrow.parquet as pq
    t0 = time.time()
    centre = bin_means(a.sample, a.workers)
    print(f"bin colours {time.time() - t0:.0f} s", flush=True)

    t = pq.read_table(ATLAS / "works.parquet", columns=["id", "source", "artist", "cut_title", "group", "movement", "medium", "grey", "framed", "left_out"])
    names = sorted({m for m in t["movement"].to_pylist() if m}, key=order)
    people = defaultdict(lambda: defaultdict(list))  # movement -> artist -> (source, id)
    for r in t.to_pylist():
        if r["movement"] and r["medium"] in ("painting", "") and not (r["grey"] or r["framed"] or r["left_out"] or r["cut_title"]):
            people[r["movement"]][r["artist"] or r["group"] or "?"].append((r["source"], r["id"]))

    # each artist's mean histogram
    slot = [(m, g) for m in names for g in sorted(people[m])]
    hist = np.zeros((len(slot), BINS), np.float32)
    counted = 0
    for s in ("base", "open", "wikiart"):
        with np.load(ATLAS / f"oklab_{s}.npz") as z:
            ids, ptr, ix, n = z["id"], z["indptr"], z["indices"], z["count"].astype(np.float32)
        at = {x: k for k, x in enumerate(ids.tolist())}
        for k, (m, g) in enumerate(slot):
            for src, i in people[m][g]:
                if src == s:
                    lo, hi = ptr[at[i]], ptr[at[i] + 1]
                    hist[k, ix[lo:hi]] += n[lo:hi] / n[lo:hi].sum()
                    counted += 1
    hist /= np.array([len(people[m][g]) for m, g in slot], np.float32)[:, None]
    assert counted == sum(len(v) for p in people.values() for v in p.values())

    of = np.array([m for m, _ in slot])
    cloud = np.stack([hist[of == m].mean(0) for m in names])
    used = np.flatnonzero(cloud.max(0) >= USED)
    lost = 1 - cloud[:, used].sum(1).min()
    assert lost < 1e-3, f"{lost:.1%} of a movement is in bins too rare to draw"

    OUT.mkdir(parents=True, exist_ok=True)
    centre[used].astype("<f4").tofile(OUT / "cloud_bins.bin")
    rng, info, listed = np.random.default_rng(2015), {}, []
    for k, m in enumerate(names):
        en = ENGLISH[m]
        s, per = slug(en), hist[of == m]
        c = cloud[k, used] / cloud[k, used].sum()
        c.astype("<f4").tofile(OUT / f"cloud_{s}.bin")
        halves = []
        for _ in range(40 if len(per) > 1 else 0):
            p = rng.permutation(len(per))
            halves.append(np.minimum(per[p[:len(p) // 2]].mean(0), per[p[len(p) // 2:]].mean(0)).sum())
        works = sum(map(len, people[m].values()))
        info[s] = {"works": works, "artists": len(per), "halves": round(float(np.mean(halves)), 3) if halves else None}
        listed.append({"id": s, "en": NAMED.get(en, en), "pt": PORTUGUESE.get(en, en), "works": works, "artists": len(per)})
        print(f"{en:24s} {works:6d} works {len(per):4d} artists  halves {info[s]['halves']}")
    (OUT / "clouds.json").write_text(json.dumps({"bins": len(used), "movements": info, "list": listed}, ensure_ascii=False), encoding="utf8")
    print(f"{counted} works, {len(used)} bins, at most {lost:.2%} of a movement not drawn, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
