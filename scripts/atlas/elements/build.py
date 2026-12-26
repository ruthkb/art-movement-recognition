"""The colours of painted skies and trees by period, from measure.py -> the Elements room.

    elements.json     periods, the shares of each colour family with intervals, tests, examples
    elements.bin      uint8: per element and period, STRIPES x HEIGHTS colours (sRGB), see below
    elements.webp     examples, whole and with the element alone: public domain and CC0 only

in atlas/public/data/, and the full record in data/atlas/elements/report.json.

A region: the squares above one half for the element, smoothed with their neighbours, in patches of at
least 2% of the picture; a sky must begin in the upper third. A work counts with at least 8% of the
picture. Left out: works where nothing is recognisable (time/abstraction.py), where a "sky" is a
background, those of a single hue, such as sepia prints, and those dated only to the century.

Every artist has the same weight in a period. The families are read square by square: "blue" is a hue
of 200 to 290 degrees in OKLab with a chroma of at least 0.02, "warm" from -20 to 105, "green" from 105
to 200, and "grey" any hue below that chroma. A period's share is the mean over its artists of the part
of the region in the family, so a sky half blue counts as a half.

The picture of a period is every sky side by side, each as wide as its weight, from the yellowest to
the bluest; each stripe is the sky from top to bottom.

    python -I -X utf8 scripts/atlas/elements/build.py        about 1 min
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent), str(ROOT / "scripts/atlas")]

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402
from scipy import ndimage  # noqa: E402

from common.oklab import to_srgb  # noqa: E402

ATLAS, OUT = ROOT / "data/atlas", ROOT / "atlas/public/data"
EDGES = [1450, 1500, 1550, 1600, 1650, 1700, 1750, 1800, 1825, 1850, 1875, 1900, 1925, 1950, 1975, 2000]
P, STRIPES, HEIGHTS, FEW, ROUNDS = len(EDGES) - 1, 60, 16, 10, 4000
FAMILIES = ("blue", "green", "warm", "grey")
KINDS = {"sky": "sky", "tree": "vegetation"}
WRONG = {"c8a7e211abca8", "c7f2098660260", "c9074764e344d", "ccc7f3e9285ec"}  # examples seen to be badly outlined: measured, not shown
TILE, COLS, SHOWN, SINCE = 116, 6, 3, EDGES.index(1800)


def clean(m, sky):
    """The mask without its stray squares."""
    m = ndimage.uniform_filter(m.astype(np.float32), 3, mode="nearest") > 0.5
    lab, n = ndimage.label(m)
    for k in range(1, n + 1):
        r = lab == k
        if r.sum() < 0.02 * m.size or (sky and np.flatnonzero(r.any(1))[0] > m.shape[0] / 3):
            m[r] = False
    return m


def families(c):
    h, s = np.degrees(np.arctan2(c[..., 2], c[..., 1])) % 360, np.hypot(c[..., 1], c[..., 2])
    out = np.full(h.shape, 2)
    out[(h >= 105) & (h < 200)] = 1
    out[(h >= 200) & (h < 290)] = 0
    out[s < 0.02] = 3
    return out


def strip(lab, m):
    """The region from top to bottom: the mean colour of each of HEIGHTS bands of equal area."""
    r, c = np.nonzero(m)
    return np.stack([lab[r[i], c[i]].mean(0) for i in np.array_split(np.arange(len(r)), HEIGHTS)])


def trend(x, f, lo, rng, rounds=4999):
    """Change per century of column f over periods lo.., and its p: each artist, with all their periods,
    is given the place in time of another one."""
    part = x[:, lo:, f]
    a, k = np.nonzero(~np.isnan(part))
    v, w = part[a, k], part.shape[1]
    mid = np.array([np.median(k[a == i]) if (a == i).any() else -1 for i in range(len(part))])
    who, a = np.unique(a, return_inverse=True)
    mid = mid[who].astype(int)
    t = np.array(EDGES[lo:-1]) / 100
    t = t - t.mean()

    def slope(at):
        ok = (at >= 0) & (at < w)
        n = np.bincount(at[ok], minlength=w)
        return np.nan if (n == 0).any() else (np.bincount(at[ok], v[ok], w) / n) @ t / (t @ t)

    real = slope(k)
    chance = np.array([slope(k + (rng.permutation(mid) - mid)[a]) for _ in range(rounds)])
    chance = chance[~np.isnan(chance)]
    return float(real), float((1 + (np.abs(chance) >= abs(real)).sum()) / (1 + len(chance)))


def picture(r, m):
    """The work and, beside it, the element alone."""
    f = ROOT / ("data/images" if r["source"] == "base" else "data/atlas/images") / f"{r['id']}.jpg"
    im = ImageOps.contain(Image.open(f).convert("RGB"), (TILE, TILE), Image.LANCZOS)
    a = Image.fromarray((m * 255).astype(np.uint8)).resize(im.size, Image.BICUBIC).point(lambda v: 255 if v > 127 else 0)
    alone = im.copy()
    alone.putalpha(a)
    out = Image.new("RGBA", (TILE * 2, TILE))
    out.paste(im, (0, 0))
    out.paste(alone, (TILE, 0))
    return out, im.size


def main():
    rng = np.random.default_rng(2015)
    T = {r["id"]: r for r in pq.read_table(ATLAS / "works.parquet").to_pylist()}
    parts = [np.load(f) for f in sorted((ATLAS / "elements/measure").glob("part_*.npz"))]
    ids = np.concatenate([z["id"] for z in parts])
    lab = np.concatenate([z["lab"] for z in parts]).astype(np.float32)
    year, artist = np.array([T[i]["year"] for i in ids]), np.unique([T[i]["artist"] for i in ids], return_inverse=True)[1]
    wiki, period = np.array([T[i]["source"] == "wikiart" for i in ids]), np.searchsorted(EDGES, year, "right") - 1
    with np.load(ATLAS / "time/abstraction_works.npz") as z:
        p = dict(zip(z["id"].tolist(), z["p"][:, 0]))
    abstract = np.array([p.get(i, 0) > 0.5 for i in ids])
    single = lab[..., 1:].std((1, 2)).max(1) < 0.0075
    vague = np.array([T[i]["year_precision"] == "century" for i in ids])  # it does not say which 25 years
    ok = ~abstract & ~single & ~vague & (period >= 0) & (period < P)
    print(len(ids), "works;", int(abstract.sum()), "abstract,", int(single.sum()), "of a single hue,", int(vague.sum()), "dated only to the century,", int(ok.sum()), "stay")

    boot = rng.multinomial(artist.max() + 1, np.full(artist.max() + 1, 1 / (artist.max() + 1)), ROUNDS).astype(np.float32)

    def cells(v, rows):
        """(artists, periods, k): the mean of each artist's works in each period."""
        at, size = artist[rows] * P + period[rows], (artist.max() + 1) * P
        n = np.bincount(at, minlength=size)
        with np.errstate(invalid="ignore"):
            return (np.stack([np.bincount(at, x, size) for x in v.T], -1) / n[:, None]).reshape(-1, P, v.shape[1])

    def means(x, w=None):
        w = np.ones((1, len(x)), np.float32) if w is None else w
        there = ~np.isnan(x[..., 0])
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.stack([w @ np.where(there, x[..., k], 0) for k in range(x.shape[2])], -1) / (w @ there)[..., None]

    info, report, strips = {"edges": EDGES, "families": FAMILIES, "stripes": STRIPES, "heights": HEIGHTS, "kinds": {}}, {}, []
    sheet = []
    for kind, key in KINDS.items():
        raw = np.concatenate([z[key] for z in parts]) >= 128
        M = np.stack([clean(m, kind == "sky") for m in raw])
        has = M.mean((1, 2)) >= 0.08
        rows = np.flatnonzero(ok & has)
        F = np.stack([np.bincount(families(lab[i][M[i]]), minlength=4) / M[i].sum() for i in rows])
        C = np.stack([lab[i][M[i]].mean(0) for i in rows])
        rest = np.stack([lab[i][~M[i]].mean(0) for i in rows])
        chroma = np.array([np.hypot(*lab[i][M[i]][:, 1:].T).mean() for i in rows])
        away = np.array([np.hypot(*lab[i][~M[i]][:, 1:].T).mean() for i in rows])
        V = np.column_stack([F, chroma, away, C, C[:, 2] - rest[:, 2]])
        x, there = cells(V, rows), cells(has[ok][:, None].astype(float), np.flatnonzero(ok))
        n = (~np.isnan(x[..., 0])).sum(0)
        v, r, sv, sr = means(x)[0], means(x, boot), means(there)[0, :, 0], means(there, boot)[..., 0]
        lo, hi = np.nanpercentile(r, [2.5, 97.5], 0)
        slo, shi = np.nanpercentile(sr, [2.5, 97.5], 0)
        wk, wo = (means(cells(V[wiki[rows] == s], rows[wiki[rows] == s]))[0] for s in (True, False))
        nw = [(~np.isnan(cells(V[wiki[rows] == s], rows[wiki[rows] == s])[..., 0])).sum(0) for s in (True, False)]
        print(f"\n{kind}: {len(rows)} works\nperiod  works artists | has | blue green warm grey | chroma rest | L a b | b minus rest | wikiart blue/green (artists) other")
        for k in range(P):
            print(EDGES[k], (period[rows] == k).sum(), n[k], f"| {sv[k]:.2f} ({slo[k]:.2f}-{shi[k]:.2f}) |", *(f"{a:.2f}({b:.2f}-{c:.2f})" for a, b, c in zip(v[k, :4], lo[k, :4], hi[k, :4])),
                  f"| {v[k, 4]:.3f}({lo[k, 4]:.3f}-{hi[k, 4]:.3f}) {v[k, 5]:.3f} |", *(f"{a:.3f}" for a in v[k, 6:9]), f"| {v[k, 9]:.3f}({lo[k, 9]:.3f}-{hi[k, 9]:.3f}) |",
                  f"{wk[k, 0]:.2f}/{wk[k, 1]:.2f} ({nw[0][k]}) {wo[k, 0]:.2f}/{wo[k, 1]:.2f} ({nw[1][k]})")
        tests = {name: trend(x, f, SINCE, np.random.default_rng(2015)) for name, f in (("blue", 0), ("green", 1), ("warm", 2), ("grey", 3), ("chroma", 4), ("chroma of the rest", 5), ("yellow minus the rest", 9))}
        print("since 1800, per century:", {a: f"{b:+.3f} p {c:.4f}" for a, (b, c) in tests.items()})
        for cut in (95, 115):
            h = [np.degrees(np.arctan2(lab[i][M[i]][:, 2], lab[i][M[i]][:, 1])) % 360 for i in rows]
            g = np.array([((q >= cut) & (q < 200) & (np.hypot(*lab[i][M[i]][:, 1:].T) >= 0.02)).mean() for q, i in zip(h, rows)])[:, None]
            print(f"green from {cut}:", np.round(means(cells(g, rows))[0, :, 0], 2))
        report[kind] = {"trends since 1800": tests, "values": v.tolist(), "low": lo.tolist(), "high": hi.tolist(), "has": sv.tolist()}
        info["kinds"][kind] = {
            "works": [int((period[rows] == k).sum()) for k in range(P)], "artists": n.tolist(),
            "has": [[round(float(a), 4) for a in t] for t in zip(sv, slo, shi)],
            "share": [[[round(float(q), 4) for q in (v[k, f], lo[k, f], hi[k, f])] for f in range(4)] for k in range(P)],
        }
        # ---- every region of a period side by side, as wide as its weight, from the yellowest to the bluest
        for k in range(P):
            mine = rows[period[rows] == k]
            if n[k] < FEW:
                strips.append(np.zeros((STRIPES, HEIGHTS, 3), np.uint8))
                continue
            count = np.bincount(artist[mine])
            w = 1 / count[artist[mine]]
            tone = C[np.searchsorted(rows, mine)]
            o = np.argsort(-tone[:, 2])
            at = np.searchsorted(np.cumsum(w[o]) / w.sum(), (np.arange(STRIPES) + 0.5) / STRIPES)
            strips.append(np.stack([to_srgb(strip(lab[mine[o[a]]], M[mine[o[a]]])) for a in at]))
        # ---- examples: what may be shown, from the yellowest to the bluest
        listed = []
        for k in range(P):
            can = [j for j in np.flatnonzero(period[rows] == k) if T[ids[rows[j]]]["show_image"] and ids[rows[j]] not in WRONG and not wiki[rows[j]] and T[ids[rows[j]]]["title"]] if n[k] >= FEW else []
            can.sort(key=lambda j: -C[j, 2])
            take, seen = [], set()
            for q in (0.1, 0.9, 0.5):
                for j in sorted(can, key=lambda j: abs(can.index(j) - q * (len(can) - 1))):
                    if artist[rows[j]] not in seen and len(take) < SHOWN:
                        take.append(j)
                        seen.add(artist[rows[j]])
                        break
            page = []
            for j in sorted(take, key=lambda j: -C[j, 2]):
                r_ = T[ids[rows[j]]]
                im, (iw, ih) = picture(r_, M[rows[j]])
                page.append([len(sheet), iw, ih, " ".join(r_["title"].split()).strip("\"'. ")[:90], r_["artist"], r_["year"], r_["link"] or "", r_["year_precision"]])
                sheet.append(im)
            listed.append(page)
        info["kinds"][kind]["examples"] = listed
    whole = Image.new("RGBA", (COLS * TILE * 2, -(-len(sheet) // COLS) * TILE))
    for k, im in enumerate(sheet):
        whole.paste(im, (k % COLS * TILE * 2, k // COLS * TILE))
    whole.save(OUT / "elements.webp", quality=80, method=6)
    info |= {"tile": TILE, "cols": COLS, "few": FEW, "measured": len(ids)}
    (OUT / "elements.json").write_text(json.dumps(info, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    np.concatenate([a.ravel() for a in strips]).astype(np.uint8).tofile(OUT / "elements.bin")
    (ATLAS / "elements/report.json").write_text(json.dumps(report), encoding="utf8")
    print(len(sheet), "examples,", [f"{(OUT / f'elements.{e}').stat().st_size / 1e3:.0f} kB {e}" for e in ("json", "bin", "webp")])


if __name__ == "__main__":
    main()
