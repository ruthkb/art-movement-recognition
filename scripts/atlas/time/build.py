"""How the colours of painting change with the date of the works -> the Cloud room's time view.

    time.json        periods (works, artists, source mix, yardstick), measures with intervals,
                     every pair of periods compared, trends
    time_bins.bin    float32 L, a, b per colour bin
    time_clouds.bin  float32 share of pixels per bin, one row per period, each adding up to 1

in atlas/public/data/, and the full record in data/atlas/time/time_report.json.

Time is the date of the work, whatever its movement; works outside the 29 movements count too.

Counted: paintings and works of unknown medium, in colour (works.parquet), by a named artist and
dated at least to the decade. Left out, and counted in the report: dates known only to the century
(946 works: works.parquet writes them as its middle, which would pile them up in one period),
dates more than 60 years from the median of the artist's own (a Vermeer of 1975), and works whose
"artist" is a piece of the title, an error of the WikiArt mirror (MIN_WORKS, below).

Periods: fixed steps of 25 years, from 1425. Sliding windows would share works, so two neighbours
would look alike by construction and "one period against another" would mean little. Ten or twenty
years leave periods with 10 to 20 artists around 1430, 1580 and 1690; fifty hide 1850-1925, where
much happens. A decade's uncertainty fits in 25 years. 1425 is the first start with at least 20
artists (1400-1424 has 10), and no later period has fewer than 21.

    python -I -X utf8 scripts/atlas/time/build.py            about 50 s
    python -I -X utf8 scripts/atlas/time/build.py --checks   also shuffled dates (checks.py), about 2 min
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings
from collections import Counter
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import model  # noqa: E402
from common.movements import ENGLISH  # noqa: E402
from common.oklab import BINS, NA, NB, bin_centre  # noqa: E402

DATA = Path(os.environ.get("ART_DATA", ROOT / "data"))
ATLAS, WORK, OUT = DATA / "atlas", DATA / "atlas/time", ROOT / "atlas/public/data"
USED = 1e-7  # as in export_cloud.py: a bin with less than this share of every period is not drawn
ROUNDS = 2000
FEW = 8  # artists: with fewer, a single source says nothing about a period
WHITE = 0.02  # share of near-white pixels from which a photo may show the wall behind a shaped panel
# In the WikiArt mirror, titles with a comma or a dash were cut and a piece of the title sits in
# `artist` ("The Dream", "7th Avenue Style"). With equal weight per artist each would count as much
# as Rembrandt. They show in the number of works: 566 names have one, 35 have two to four, 1,692
# have five or more. So a name known from WikiArt alone needs five works in the whole collection
# (open works carry names checked against Wikidata). These pieces of titles have five or more:
MIN_WORKS = 5
NOT_PEOPLE = {"1", "detail", "The Nightingale", "from The Tempest", "from Beauty and the Beast", "from the Picture Book for the Red Cross",
              "illustration to Fairies I Have Met", "∞ / unknown detail of detail", "Church of the Covenant (Boston)"}
GENRES = {
    "portraits": {"portrait", "self-portrait"},
    "landscapes": {"landscape", "landscape painting", "cityscape", "veduta", "marina", "marine art"},
    "scenes": {"genre painting", "genre art"},
    "religious": {"religious painting", "religious art"},
}


def bin_colours() -> np.ndarray:
    with np.load(ATLAS / "bin_means.npz") as z:
        s = z["sums"]
    centre, seen = bin_centre(np.arange(BINS)), s[:, 3] >= 50
    centre[seen] = s[seen, :3] / s[seen, 3:]
    return centre


def choose():
    """The works that count, as columns, and how many each rule leaves out."""
    import pyarrow.parquet as pq
    cols = ["id", "source", "artist", "movement", "genre", "medium", "year", "year_precision", "grey", "framed", "left_out"]
    t = pq.read_table(ATLAS / "works.parquet", columns=cols).to_pylist()
    r = [x for x in t if x["medium"] in ("painting", "") and not (x["grey"] or x["framed"] or x["left_out"])]
    out = {"paintings": len(r)}
    dated = [x for x in r if x["year"] is not None]
    out["undated"] = len(r) - len(dated)
    total, checked = Counter(x["artist"] for x in t), {x["artist"] for x in t if x["source"] != "wikiart"}
    people = {a for a in total if a and a not in NOT_PEOPLE and (total[a] >= MIN_WORKS or a in checked)}
    out["not people"] = sum(bool(x["artist"]) and x["artist"] not in people for x in dated)
    named = [x for x in dated if x["artist"] in people]
    out["unnamed"] = len(dated) - len(named) - out["not people"]
    fine = [x for x in named if x["year_precision"] != "century"]
    out["century"] = len(named) - len(fine)
    names = sorted({x["artist"] for x in fine})
    at = {a: i for i, a in enumerate(names)}
    artist, year = np.array([at[x["artist"]] for x in fine]), np.array([x["year"] for x in fine])
    far = model.far_dates(artist, year)
    out["far"] = int(far.sum())
    period = model.period_of(year)
    out["outside"] = int(((period < 0) & ~far).sum())
    keep = np.flatnonzero(~far & (period >= 0))
    out["counted"] = len(keep)
    used, artist = np.unique(artist[keep], return_inverse=True)
    col = lambda k: np.array([fine[i][k] or "" for i in keep])  # noqa: E731
    return {"id": col("id"), "source": col("source"), "movement": col("movement"), "genre": col("genre"), "medium": col("medium"),
            "precision": col("year_precision"), "artist": artist, "period": period[keep], "year": year[keep], "names": np.array(names)[used]}, out


def measure(w, lab):
    """Six numbers per work, its share of near-white, and the mean histogram of every artist-period-source cell."""
    n, wiki = len(w["id"]), w["source"] == "wikiart"
    key = (w["artist"] * model.P + w["period"]) * 2 + wiki
    keys, cell = np.unique(key, return_inverse=True)
    size = np.bincount(cell)
    hist, val, white = np.zeros((len(keys), BINS), np.float32), np.zeros((n, 6)), np.zeros(n)
    pale = (lab[:, 0] > 0.95) & (np.hypot(lab[:, 1], lab[:, 2]) < model.NEUTRAL)
    kind = model.hue_class(lab)
    for s in ("base", "open", "wikiart"):
        with np.load(ATLAS / f"oklab_{s}.npz") as z:
            at = {x: k for k, x in enumerate(z["id"].tolist())}
            ptr, stats, ix, cnt = z["indptr"], z["stats"], z["indices"], z["count"]
        for i in np.flatnonzero(w["source"] == s):
            k = at[w["id"][i]]
            j = ix[ptr[k]:ptr[k + 1]]
            p = cnt[ptr[k]:ptr[k + 1]] / cnt[ptr[k]:ptr[k + 1]].sum(dtype=float)
            hist[cell[i], j] += p / size[cell[i]]
            flat = np.bincount(j % (NA * NB), p, NA * NB)
            flat = flat[flat > 0]
            hue = np.bincount(kind[j], p, 4)
            val[i] = stats[k, 0], stats[k, 1], stats[k, 2], np.exp(-(flat * np.log(flat)).sum()), hue[1], hue[2]
            white[i] = p[pale[j]].sum()
        del ix, cnt
    return val, white, hist, keys // 2 // model.P, keys // 2 % model.P, (keys % 2).astype(bool), size


def merge(hist, artist, period, size, rows):
    """Cells of the chosen rows, the two sources of an artist joined by their number of works."""
    key = artist[rows] * model.P + period[rows]
    u, inv = np.unique(key, return_inverse=True)
    if len(u) == len(rows):
        return hist[rows[np.argsort(inv)]], u // model.P, u % model.P
    out, n = np.zeros((len(u), hist.shape[1]), np.float32), np.bincount(inv, size[rows])
    for r, k in zip(rows, inv):
        out[k] += hist[r] * (size[r] / n[k])
    return out, u // model.P, u % model.P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(2015)
    lab = bin_colours()
    w, counts = choose()
    A, P = len(w["names"]), model.P
    print(counts, f"{A} artists", flush=True)
    val, white, hist, ca, cp, cw, size = measure(w, lab)
    seen = np.flatnonzero(hist.any(0))  # two thirds of the grid lies outside what a screen can show
    hist, lab = hist[:, seen], lab[seen]
    print(f"measured, {time.time() - t0:.0f} s", flush=True)

    # ---- measures
    wiki = w["source"] == "wikiart"
    groups = {"all": np.ones(len(val), bool), "wikiart": wiki, "open": ~wiki, "year only": np.isin(w["precision"], ("year", "circa")),
              "painting only": w["medium"] == "painting", "no white": white < WHITE, "not abstract": ~np.isin(w["genre"], ("abstract", "abstract art"))}
    groups |= {g: np.isin(w["genre"], list(s)) for g, s in GENRES.items()}
    boot = model.resample(A, ROUNDS, rng)
    cell, series, trends = {}, {}, {}
    for g, m in groups.items():
        x = cell[g] = model.cells(w["artist"][m], w["period"][m], val[m], A)
        n = (~np.isnan(x[:, :, 0])).sum(0)
        v, r = model.means(x)[0], model.means(x, boot)
        v[n < FEW] = np.nan
        r[:, n < FEW] = np.nan
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # periods left empty on purpose
            series[g] = {"n": n, "v": v, "lo": np.nanpercentile(r, 2.5, 0), "hi": np.nanpercentile(r, 97.5, 0)}
        trends[g] = {}
        for c, (lo, hi) in model.CENTURIES.items():
            if (n[lo:hi] >= FEW).all():
                s, sr = model.slope(v, lo, hi), model.slope(r, lo, hi)
                trends[g][c] = {"slope": s, "p": model.slope_test(x, lo, hi, rng, 999 if g in ("all", "wikiart") else 499), "lo": np.percentile(sr, 2.5, 0), "hi": np.percentile(sr, 97.5, 0)}
        if g == "all":
            step, sr = np.diff(v, axis=0), np.diff(r, axis=1)
            steps = {"d": step, "p": np.ones_like(step), "lo": np.percentile(sr, 2.5, 0), "hi": np.percentile(sr, 97.5, 0)}
    tested = [(c, k) for c in trends["all"] for k in range(5)]
    q = model.q_values([trends["all"][c]["p"][k] for c, k in tested])
    for (c, k), x in zip(tested, q):
        trends["all"][c].setdefault("q", np.zeros(5))[k] = x

    # the same painters: change from one period to the next within the artists of both
    x = cell["all"]
    stay = []
    for k in range(P - 1):
        both = ~np.isnan(x[:, k, 0]) & ~np.isnan(x[:, k + 1, 0])
        d = model.means(x[both])[0]
        stay.append({"artists": int(both.sum()), "d": d[k + 1] - d[k]})

    # ---- clouds
    H, ha, hp = merge(hist, ca, cp, size, np.arange(len(ca)))
    cloud = np.stack([H[hp == k].mean(0) for k in range(P)])
    used = np.flatnonzero(cloud.max(0) >= USED)
    lost = 1 - cloud[:, used].sum(1).min()
    assert lost < 1e-3, f"{lost:.1%} of a period is in bins too rare to draw"
    own = [model.halves(H[hp == k], rng) for k in range(P)]
    near, by_chance, p = np.zeros((P, P)), np.zeros((P, P)), np.ones((P, P))
    pairs = [(i, j) for i in range(P) for j in range(i + 1, P)]
    for i, j in pairs:
        m = (hp == i) | (hp == j)
        near[i, j], by_chance[i, j], p[i, j], each = model.swap(H[m], ha[m], hp[m] == i, rng, 199 if j > i + 1 else 999, x[ha[m], hp[m]])
        if j == i + 1:
            steps["p"][i] = each
    steps["q"] = model.q_values(steps["p"].ravel()).reshape(steps["p"].shape)
    q = np.ones((P, P))
    q[tuple(np.array(pairs).T)] = model.q_values([p[i, j] for i, j in pairs])
    print(f"clouds, {time.time() - t0:.0f} s", flush=True)

    # the same difference within one source
    one = {}
    for name, rows in (("wikiart", np.flatnonzero(cw)), ("open", np.flatnonzero(~cw))):
        h, _, hq = merge(hist, ca, cp, size, rows)
        n = np.bincount(hq, minlength=P)
        c = np.stack([h[hq == k].mean(0) if n[k] >= FEW else np.full(h.shape[1], np.nan) for k in range(P)])
        d, e = cloud[:, None] - cloud[None], c[:, None] - c[None]
        with np.errstate(invalid="ignore", divide="ignore"):
            like = (d * e).sum(-1) / np.sqrt((d * d).sum(-1) * (e * e).sum(-1))
        one[name] = {"n": n, "near": np.abs(e).sum(-1) / 2, "like": like}

    # ---- the page's files
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    lab[used].astype("<f4").tofile(OUT / "time_bins.bin")
    (cloud[:, used] / cloud[:, used].sum(1, keepdims=True)).astype("<f4").tofile(OUT / "time_clouds.bin")
    works = np.bincount(w["period"], minlength=P)
    share = np.bincount(hp, minlength=P)  # cells per period = artists
    mix = np.array([np.nansum(np.where(~np.isnan(x[:, k, 0]), wiki_share(w, wiki, k, A), 0)) for k in range(P)]) / share
    periods = [{"from": int(s), "to": int(s + model.STEP - 1), "works": int(works[k]), "artists": int(share[k]), "wikiart": round(float(mix[k]), 3),
                "wikiartWorks": round(float(wiki[w["period"] == k].mean()), 3), "halves": round(own[k], 3)} for k, s in enumerate(model.STARTS)]
    periods[-1]["to"] = int(w["year"].max())  # the last period is not complete
    for k, d in enumerate(periods):  # where most of its works are filed, for the way to the Galaxy
        m = Counter(x for x in w["movement"][w["period"] == k].tolist() if x).most_common(1)[0][0]
        d["movement"] = ENGLISH[m].lower().replace(" ", "-")
    S, T = series["all"], trends["all"]
    again = [trends[g] for g in ("wikiart", "no white", "painting only", "year only")]
    page = {
        "bins": len(used), "step": model.STEP, "counts": counts, "periods": periods,
        "noWhite": num(series["no white"]["v"][:, 0]),  # lightness without photos that may show the wall
        "measures": {m: {"value": num(S["v"][:, k]), "low": num(S["lo"][:, k]), "high": num(S["hi"][:, k]),
                         "wikiart": num(series["wikiart"]["v"][:, k]), "open": num(series["open"]["v"][:, k])} for k, m in enumerate(model.MEASURES)},
        "pairs": {"apart": [num(r, 4) for r in near + near.T], "chance": [num(r, 4) for r in by_chance + by_chance.T], "q": [num(r, 3) for r in np.minimum(q, q.T)]},
        # holds: the same direction and p < 0.05 with WikiArt alone, without photos that may show
        # the wall, with works known to be paintings, and with dates known to the year
        "trends": {c: {m: {"slope": sig(t["slope"][k]), "low": sig(t["lo"][k]), "high": sig(t["hi"][k]), "q": sig(t["q"][k]),
                           "holds": bool(all(o[c]["p"][k] < 0.05 and o[c]["slope"][k] * t["slope"][k] > 0 for o in again))} for k, m in enumerate(model.MEASURES)}
                   for c, t in T.items()},
    }
    (OUT / "time.json").write_text(json.dumps(page), encoding="utf8")

    # ---- the record
    rep = {"counts": counts, "artists": A, "periods": periods, "not drawn": lost, "series": series, "trends": trends, "steps": steps, "same painters": stay,
           "pairs": {"apart": near, "chance": by_chance, "p": p, "q": q}, "one source": one,
           "movements": {int(s): Counter(w["movement"][w["period"] == k].tolist()).most_common(5) for k, s in enumerate(model.STARTS)}}
    if a.checks:
        import checks
        rep["shuffled"] = checks.run(w, val, cell["all"], H, ha, hp, rng)
        print(f"checks, {time.time() - t0:.0f} s", flush=True)
    (WORK / "time_report.json").write_text(json.dumps(rep, default=plain, indent=1), encoding="utf8")
    tell(rep)
    print(f"{counts['counted']} works, {len(used)} bins, at most {lost:.2%} of a period not drawn, {time.time() - t0:.0f} s")


def wiki_share(w, wiki, k, A):
    m = w["period"] == k
    n = np.bincount(w["artist"][m], minlength=A)
    return np.bincount(w["artist"][m], wiki[m], A) / np.maximum(n, 1)


def num(v, d=4):
    return [None if np.isnan(x) else round(float(x), d) for x in v]


def sig(x):
    return float(f"{x:.3g}")


def plain(o):
    return o.tolist() if isinstance(o, (np.ndarray, np.generic)) else str(o)


def tell(r):
    S = r["series"]["all"]
    print(f"\n{'period':9s} works artists  WikiArt weight  halves  " + "".join(f"{m:>20s}" for m in model.MEASURES))
    for k, p in enumerate(r["periods"]):
        print(f"{p['from']}      {p['works']:5d} {p['artists']:5d}  {p['wikiart']:8.0%}      {p['halves']:.3f}  "
              + "".join(f"   {S['v'][k, j]:6.3f} {S['lo'][k, j]:.3f}-{S['hi'][k, j]:.3f}"[:21] for j in range(5)))
    print("\nstraight-line change per century (* q < 0.05; in the checks, p < 0.05)")
    for c in model.CENTURIES:
        for g, t in r["trends"].items():
            if c in t:
                print(f"  {c:10s} {g:14s}" + "".join(f"{t[c]['slope'][j]:+9.4f}{'*' if t[c].get('q', t[c]['p'])[j] < .05 else ' '}" for j in range(5)))
    print("\nneighbours: apart, by chance, q | like within WikiArt, within open | same painters")
    a, o = r["pairs"], r["one source"]
    for k in range(model.P - 1):
        print(f"  {model.STARTS[k]}->{model.STARTS[k + 1]}  {a['apart'][k, k + 1]:.3f} {a['chance'][k, k + 1]:.3f} {a['q'][k, k + 1]:.3f} | {o['wikiart']['like'][k, k + 1]:.2f} {o['open']['like'][k, k + 1]:.2f} | "
              f"{r['same painters'][k]['artists']:4d} " + " ".join(f"{m[:5]} {r['steps']['d'][k, j]:+.3f}{'*' if r['steps']['q'][k, j] < .05 else ' '}({r['same painters'][k]['d'][j]:+.3f})" for j, m in enumerate(model.MEASURES)))


if __name__ == "__main__":
    main()
