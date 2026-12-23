"""Room 3, Harmony: which colours appear together more than chance would explain?

    ART_DATA=<path to data/> python -I -X utf8 scripts/atlas/harmony/build.py [--checks] [--workers 3]

One command for everything the room shows. Colours: palette.py. The null, the intervals: model.py.

Counted: works.parquet, `medium` painting or unknown, in colour, without
the physical frame, not left out, of the 29 movements.
Every work weighs the same within its artist, every artist the same within the movement; in
prehistory, antiquity and graffiti the 2015 groups (places, cultures) stand for artists, and works
whose artist was lost (works.parquet, `cut_title`) are left out. `all` is
every movement compared with its own chance, then averaged with the number of artists as weight.

A pair is TESTED in a movement when the colours are not shades of each other, the movement has at
least 10 artists, chance alone would give at least 10 works with it, and each colour is in the works
of at least 5 artists. It is a LINK when q < 0.05 (Benjamini-Hochberg over every test of every movement;
`all` is corrected on its own), the ratio is at least 1.2, and at least 10 works by 5 artists hold
it. 1.2 because the same work in another photograph is already 7 % more saturated. A link is
CONFIRMED when the pair is also above chance by 1.1 or more within the open works alone, within WikiArt
alone, and with colours counted from 1 % and from 5 % of the area.

Written, never committed:

    data/atlas/harmony/harmony_shares.npz     share of every work's area per colour
    data/atlas/harmony/harmony_pairs.csv      every pair of every movement, with all its numbers
    data/atlas/harmony/harmony_report.json    palette choice, counts, complementary pairs, checks
    atlas/public/data/harmony.json            colours, movements, method numbers, for the page
    atlas/public/data/harmony_<movement>.json its pairs and example works
    atlas/public/data/harmony_<movement>.webp the images of those works: public domain and CC0 only

--checks also runs the whole analysis on shuffled works (checks.py), about two minutes.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import model  # noqa: E402
import palette  # noqa: E402
from common.movements import ENGLISH, order  # noqa: E402

DATA = Path(os.environ.get("ART_DATA", ROOT / "data"))
ATLAS, KEEP, OUT = DATA / "atlas", DATA / "atlas/harmony", ROOT / "atlas/public/data"
DRAWS, SEED = 1000, 2015
MIN_ARTISTS, MIN_WORKS, MIN_EACH, MIN_EXPECTED = 10, 10, 5, 5
CAUTION = 20  # artists; below, the page warns
Q, RATIO, HOLDS = 0.05, 1.2, 1.1
BIG = 30      # works: enough to compare an artist with their own chance
COMPLEMENTARY = [("blue", "orange"), ("red", "green"), ("yellow", "violet")]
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


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()).strip("-")


# ------------------------------------------------------------------ works and colours
def read_works() -> list[dict]:
    import pyarrow.parquet as pq
    cols = ["id", "source", "title", "artist", "group", "movement", "medium", "year", "link", "show_image", "grey", "framed", "left_out", "cut_title"]
    rows = [r for r in pq.read_table(ATLAS / "works.parquet", columns=cols).to_pylist()
            if r["medium"] in ("painting", "") and not (r["grey"] or r["framed"] or r["left_out"] or r["cut_title"])]
    return rows


def table(rows, of_bin, k) -> np.ndarray:
    """Share of each work's area per colour, in the order of rows."""
    out, where = np.zeros((len(rows), k), np.float32), {}
    for i, r in enumerate(rows):
        where.setdefault(r["source"], []).append(i)
    for s, at in where.items():
        ids, m = palette.shares(ATLAS / f"oklab_{s}.npz", of_bin, k)
        pos = {x: j for j, x in enumerate(ids.tolist())}
        out[at] = m[[pos[rows[i]["id"]] for i in at]]
    return out


def equal_weights(rows) -> np.ndarray:
    """Every movement the same, every artist the same within it, every work the same within the artist."""
    mv, who = [np.unique([f(r) for r in rows], return_inverse=True)[1] for f in
               (lambda r: r["movement"], lambda r: r["movement"] + "|" + r["who"])]
    mv_of = np.zeros(who.max() + 1, int)
    mv_of[who] = mv
    return 1 / (np.bincount(who)[who] * np.bincount(mv_of)[mv] * (mv.max() + 1))


def choose_colours(rows, everything, report) -> tuple[list, np.ndarray]:
    allowed = {r["id"] for r in everything}
    pairs = palette.twice_photographed(ATLAS, allowed)
    w = equal_weights(rows)

    def judge(f):
        names, of_bin = palette.grouping(f)
        A, B = [], []
        for s, side, sink in (("base", 0, A), ("wikiart", 1, B)):
            ids, m = palette.shares(ATLAS / f"oklab_{s}.npz", of_bin, len(names))
            pos = {x: j for j, x in enumerate(ids.tolist())}
            sink.append(m[[pos[p[side]] for p in pairs]])
        there = w @ (table(rows, of_bin, len(names)) >= palette.PRESENT)
        by_share = {}
        for share in (0.01, 0.02, 0.03, 0.05, 0.10):
            x, y = A[0] >= share, B[0] >= share
            kap = palette.kappa(x, y)
            by_share[share] = (kap, float(np.median(kap[there >= 0.01])), float((A[0] * x).sum(1).mean()))
        return names, of_bin, there, by_share
    joined = lambda n: "grey" if n[0] == "grey" else n[0]  # noqa: E731
    tries = {"hue only": lambda n, x: joined(n), "hue and tone": lambda n, x: (joined(n), n[1]),
             "hue, tone and strong chroma": lambda n, x: (joined(n), n[1], bool(np.hypot(x[1], x[2]) > 0.11))}
    report["twice_photographed"] = len(pairs)
    report["palette_tries"] = {}
    for label, f in tries.items():
        got = judge(f)
        report["palette_tries"][label] = {
            "names": len(got[0]), "in at least 3 % of works": int((got[2] >= palette.MIN_WORKS).sum()),
            "median kappa by share": {f"{s:.0%}": round(v[1], 2) for s, v in got[3].items()},
            "area named by share": {f"{s:.0%}": round(v[2], 2) for s, v in got[3].items()}}
        if label == "hue and tone":
            names, of_bin, there, by_share = got
    kap = by_share[palette.PRESENT][0]
    return names, of_bin, there, kap


def pixels(rows, fine_weight) -> np.ndarray:
    """How much of all the works each fine bin covers, works weighted by fine_weight."""
    out, w = np.zeros(palette.BINS), dict(zip((r["id"] for r in rows), fine_weight))
    for s in palette.SOURCES:
        ids, ptr, ix, n = palette.histograms(ATLAS / f"oklab_{s}.npz")
        wi = np.array([w.get(i, 0.0) for i in ids.tolist()])
        for lo in range(0, len(wi), 4000):
            hi = min(len(wi), lo + 4000)
            s_ = slice(ptr[lo], ptr[hi])
            out += np.bincount(ix[s_], n[s_] * np.repeat(wi[lo:hi], np.diff(ptr[lo:hi + 1])), palette.BINS) / palette.PIXELS
    return out


# ------------------------------------------------------------------ analysis
def analyse(there, mv, who, tones, draws=DRAWS, seed=SEED) -> dict:
    """{movement or "all": numbers for every pair}. there: (works, colours) boolean."""
    w = model.person_weights(sorted(set(who.tolist())), draws, seed)
    out, total, people, spread = {}, None, 0, 0.0
    person = {a: k for k, a in enumerate(w)}
    holds = np.zeros((len(w), there.shape[1], there.shape[1]), bool)  # does a person have a work with both?
    for m in sorted(set(mv.tolist()), key=order):
        s = mv == m
        W = model.Works(there[s], who[s], tones)
        rows = np.stack([w[a] for a in W.artists.tolist()], 1)
        rows /= rows.sum(1, keepdims=True)
        o, (e, off), loose = W.observed(rows), W.expected(rows), W.loose(rows)
        assert off < 1e-3, f"{m}: the null misses a colour's frequency by {off:.1e}"
        A, P = len(W.artists), there[s].astype(int)
        out[m] = result(o, e, loose, A, int(s.sum()), P.T @ P, (W.both > 0).sum(0), (W.x > 0).sum(0), W.x.mean(0), W, A**2 / (1 / W.n).sum())
        part = [A * v for v in (o, e, loose)]
        total = part if total is None else [a + b for a, b in zip(total, part)]
        people += A
        spread += (1 / W.n).sum()
        holds[[person[a] for a in W.artists.tolist()]] |= W.both > 0
    P = there.astype(int)
    alone = holds.sum(0)
    o, e, loose = (v / people for v in total)
    out["all"] = result(o, e, loose, len(w), len(P), P.T @ P, alone, np.diag(alone), np.diag(o[0]), None, people**2 / spread)
    return out


def result(o, e, loose, artists, works, pair_works, pair_artists, colour_artists, share, W, effective) -> dict:
    r = model.summary(o, e, share, artists, effective)
    return r | {"loose": model.summary(o, loose, share, artists, effective), "artists": artists, "works": works, "pair_works": pair_works,
                "pair_artists": pair_artists, "colour_artists": colour_artists, "share": share, "W": W, "effective": effective}


def decide(res: dict, near: np.ndarray) -> None:
    """Marks tested pairs, links and pairs rarer than chance, corrected for all the tests."""
    upper = np.tril(~near, -1)
    for family in ([m for m in res if m != "all"], ["all"]):
        at = []
        for m in family:
            r = res[m]
            r["q"] = np.full(near.shape, np.nan)
            many = r["colour_artists"] >= MIN_EACH
            r["tested"] = upper & (r["expected"] * r["effective"] >= MIN_EXPECTED) & many[:, None] & many & (r["artists"] >= MIN_ARTISTS)
            at += [(m, *cd) for cd in np.argwhere(r["tested"])]
        q = model.false_discovery(np.array([res[m]["p"][c, d] for m, c, d in at])) if at else []
        for (m, c, d), v in zip(at, q):
            res[m]["q"][c, d] = v
        for m in family:
            r = res[m]
            sure = np.nan_to_num(r["q"], nan=1.0) < Q
            r["link"] = sure & (r["log"] >= np.log(RATIO)) & (r["loose"]["log"] > 0) & (r["pair_works"] >= MIN_WORKS) & (r["pair_artists"] >= MIN_EACH)
            r["rare"] = sure & (r["log"] <= -np.log(RATIO)) & (r["loose"]["high"] < 1)


def own_chance(W, near) -> tuple[np.ndarray, int]:
    """Observed / expected inside artists: each with enough works is compared with their own frequencies."""
    big = np.flatnonzero(W.n >= BIG)
    if len(big) < MIN_EACH:
        return np.full(near.shape, np.nan), len(big)
    w = np.eye(len(W.n))[big]
    e, _ = W.expected(w)
    return W.observed(w).mean(0) / np.maximum(e.mean(0), 1e-9), len(big)


# ------------------------------------------------------------------ output
def clean(x, n=4):
    x = float(x)
    return None if not np.isfinite(x) else round(x, n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    t0 = time.time()
    say = lambda s: print(f"[{time.time() - t0:4.0f} s] {s}", flush=True)  # noqa: E731
    KEEP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}

    everything = read_works()
    rows = [r | {"who": r["artist"] or r["group"] or "?"} for r in everything if r["movement"]]
    mv, who, source = (np.array([r[k] for r in rows]) for k in ("movement", "who", "source"))
    report["works"], report["counted_outside_the_29"] = len(rows), len(everything) - len(rows)
    # `all` gives every artist of every movement the same weight: how much of it do the open works carry?
    slot = np.unique(np.char.add(np.char.add(mv, "|"), who), return_inverse=True)[1]
    report["open_weight"] = round(float((np.bincount(slot, source != "wikiart") / np.bincount(slot)).mean()), 4)
    say(f"{len(everything)} works to count, {len(rows)} in the {len(set(mv.tolist()))} movements")

    # ---- colours
    start, start_bin, start_there, start_kappa = choose_colours(rows, everything, report)
    used = pixels(rows, equal_weights(rows))
    area = np.array([[used[start_bin == k].sum(), *(np.average(palette.CENTRES[start_bin == k], 0, used[start_bin == k] + 1e-12))]
                     for k in range(len(start))])
    names, to = palette.join(start, area, start_kappa, start_there)
    of_bin, K = to[start_bin], len(names)
    report["joined"] = {" ".join(start[k][::-1]).strip(): " ".join(names[to[k]][::-1]).strip() for k in range(len(start)) if start[k] != names[to[k]]}
    report["colours"] = K
    lab = np.array([np.average(palette.CENTRES[of_bin == k], 0, used[of_bin == k]) for k in range(K)])
    near = palette.shades(of_bin, palette.in_gamut() & (used > 0), K)
    tone = np.array([0 if t == "dark" or h == "black" else 2 if t == "light" or h == "white" else 1 for h, t in names])
    tones = [np.flatnonzero(tone == t) for t in range(3)]
    share = table(rows, of_bin, K)
    np.savez_compressed(KEEP / "harmony_shares.npz", id=[r["id"] for r in rows], share=share.astype(np.float16), movement=mv, artist=who,
                        source=source, colours=[" ".join(n) for n in names], near=near, tone=tone, lab=lab)
    say(f"{K} colours ({len(start)} names, joined: {report['joined']}); {int((~near).sum() / 2)} of {K * (K - 1) // 2} pairs are not shades")

    # ---- the analysis, and again on parts of the data
    there = share >= palette.PRESENT
    report["colours_per_work"] = round(float(equal_weights(rows) @ there.sum(1)), 1)
    wa = source == "wikiart"
    with ProcessPoolExecutor(a.workers) as ex:  # each job is its own analysis; the long ones first
        jobs = {"main": ex.submit(analyse, there, mv, who, tones), "hues": ex.submit(complementary, share, names, mv, who),
                "wikiart": ex.submit(analyse, there[wa], mv[wa], who[wa], tones, 300),
                "open": ex.submit(analyse, there[~wa], mv[~wa], who[~wa], tones, 300),
                "at1": ex.submit(analyse, share >= 0.01, mv, who, tones, 2), "at5": ex.submit(analyse, share >= 0.05, mv, who, tones, 2)}
        again = {k: j.result() for k, j in jobs.items()}
    res, report["complementary"] = again.pop("main"), again.pop("hues")
    decide(res, near)
    for k in ("open", "wikiart"):
        decide(again[k], near)
    say("the analysis, and again within each source and at 1 % and 5 %")
    for m, r in res.items():
        r["again"] = {}
        for k, v in again.items():
            x = np.full(near.shape, np.nan)
            if m in v:
                ok = v[m]["tested"] if k in ("open", "wikiart") else v[m]["pair_works"] >= 0
                x = np.where(ok | ok.T, np.exp(v[m]["log"]), np.nan)
            r["again"][k] = x
        r["again"]["artist"], r["own_artists"] = own_chance(r["W"], near) if r["W"] else (np.full(near.shape, np.nan), 0)
        with np.errstate(invalid="ignore"):
            r["confirmed"] = r["link"] & np.all([r["again"][k] >= HOLDS for k in again], 0)
            r["failed"] = r["link"] & np.any([r["again"][k] < HOLDS for k in again], 0)  # the rest: too few works to check
    big = [(m, r) for m, r in res.items() if r["W"] and r["own_artists"] >= MIN_EACH]  # `all`: artists of every movement together
    res["all"]["again"]["artist"] = np.nansum([r["again"]["artist"] * r["own_artists"] for _, r in big], 0) / sum(r["own_artists"] for _, r in big)

    report["tests"] = {"movements": int(sum(r["tested"].sum() for m, r in res.items() if m != "all")), "all": int(res["all"]["tested"].sum())}
    strict = {m: int((r["link"] & (np.nan_to_num(r["q"], nan=1) < 0.01)).sum()) for m, r in res.items()}
    report["links_at_q_0.01"] = {"movements": sum(v for m, v in strict.items() if m != "all"), "all": strict["all"]}
    report["links"] = {"movements": int(sum(r["link"].sum() for m, r in res.items() if m != "all")), "all": int(res["all"]["link"].sum())}
    report["movements"] = {m: {"works": r["works"], "effective_works": round(r["effective"]), "artists": r["artists"], "tested": int(r["tested"].sum()), "links": int(r["link"].sum()),
                               "confirmed": int(r["confirmed"].sum()), "failed": int(r["failed"].sum()), "rare": int(r["rare"].sum())} for m, r in res.items()}
    report["circle"] = {m: circle(r, names, near) for m, r in res.items()}

    write_table(res, names, near)
    from examples import write_page
    write_page(res, rows, share, names, lab, near, tones, report, OUT, DATA)
    say("page data")
    if a.checks:
        import checks
        report["checks"] = checks.run(there, mv, who, tones, near, a.workers, say)
    elif (KEEP / "harmony_report.json").exists():
        old = json.loads((KEEP / "harmony_report.json").read_text("utf8"))
        report["checks"] = old.get("checks")
    (KEEP / "harmony_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf8")
    print_findings(res, names, report)


def complementary(share, names, mv, who) -> dict:
    """Blue with orange, red with green, yellow with violet, as whole hues: every tone counts, and
    a work keeps how many hues it has. Brown and beige are hues of their own here."""
    hues = sorted({h for h, _ in names} - palette.NEUTRAL)
    s = np.stack([share[:, [i for i, (h, _) in enumerate(names) if h == x]].sum(1) for x in hues], 1)
    res = analyse(s >= palette.PRESENT, mv, who, [np.arange(len(hues))])
    pairs = np.zeros((len(hues),) * 2, bool)
    for x, y in COMPLEMENTARY:
        i, j = sorted((hues.index(x), hues.index(y)))
        pairs[j, i] = True
    decide(res, ~pairs)
    out = {}
    for x, y in COMPLEMENTARY:
        i, j = sorted((hues.index(x), hues.index(y)))
        out[f"{x} + {y}"] = {m: {"observed": clean(r["observed"][j, i]), "expected": clean(r["expected"][j, i]), "ratio": clean(np.exp(r["log"][j, i]), 2),
                                 "low": clean(r["low"][j, i], 2), "high": clean(r["high"][j, i], 2), "q": clean(r["q"][j, i]),
                                 "loose_ratio": clean(np.exp(r["loose"]["log"][j, i]), 2), "above": bool(r["link"][j, i]), "below": bool(r["rare"][j, i])}
                             for m, r in res.items()}
    return out


def circle(r, names, near) -> dict:
    """Observed / expected by distance on the hue circle, in steps of a ninth: 2 is near, 4 is opposite."""
    out, ring = {}, palette.RING
    for steps in (2, 3, 4):
        at = [(c, d) for c in range(len(names)) for d in range(c) if not near[c, d] and names[c][0] in ring and names[d][0] in ring
              and min((v := abs(ring.index(names[c][0]) - ring.index(names[d][0]))), len(ring) - v) == steps]
        i, j = np.array(at).T
        o = r["observed"][i, j].sum()
        out[steps] = {"ratio": clean(o / r["expected"][i, j].sum(), 2), "loose_ratio": clean(o / r["loose"]["expected"][i, j].sum(), 2),
                      "tested": int(r["tested"][i, j].sum()), "links": int(r["link"][i, j].sum()), "rare": int(r["rare"][i, j].sum())}
    return out


def write_table(res, names, near):
    full = [" ".join(n[::-1]).strip() for n in names]
    with open(KEEP / "harmony_pairs.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        w.writerow(["movement", "colour_1", "colour_2", "shades", "tested", "link", "confirmed", "failed", "rare", "works", "artists", "observed", "expected", "ratio",
                    "low", "high", "q", "loose_ratio", "ratio_open", "ratio_wikiart", "ratio_at_1pct", "ratio_at_5pct", "ratio_within_artist"])
        for m, r in res.items():
            for c in range(len(names)):
                for d in range(c):
                    w.writerow([m, full[c], full[d], *(int(x[c, d]) for x in (near, r["tested"], r["link"], r["confirmed"], r["failed"], r["rare"], r["pair_works"], r["pair_artists"])),
                                f"{r['observed'][c, d]:.5f}", f"{r['expected'][c, d]:.5f}", *(f"{v:.3f}" for v in (np.exp(r["log"][c, d]), r["low"][c, d], r["high"][c, d])),
                                f"{r['q'][c, d]:.2g}", f"{np.exp(r['loose']['log'][c, d]):.3f}", *(f"{r['again'][k][c, d]:.3f}" for k in ("open", "wikiart", "at1", "at5", "artist"))])


def print_findings(res, names, report):
    full = [" ".join(n[::-1]).strip() for n in names]
    print(json.dumps({k: v for k, v in report.items() if k not in ("complementary", "movements", "circle")}, ensure_ascii=False, indent=1))
    for m, r in res.items():
        top = sorted(np.argwhere(r["link"]).tolist(), key=lambda p: -r["log"][tuple(p)])
        low = sorted(np.argwhere(r["rare"]).tolist(), key=lambda p: r["log"][tuple(p)])
        f = lambda p: f"{full[p[0]]} + {full[p[1]]} {np.exp(r['log'][tuple(p)]):.2f}{'' if r['confirmed'][tuple(p)] else '!' if r['failed'][tuple(p)] else '?'}"  # noqa: E731
        print(f"\n{ENGLISH.get(m, m)}: {r['works']} works, {r['artists']} artists, {r['effective']:.0f} effective works, {int(r['tested'].sum())} tested, {len(top)} links, {int(r['confirmed'].sum())} confirmed, {len(low)} rare")
        print("   +", "; ".join(map(f, top[:12])), "\n   -", "; ".join(map(f, low[:6])))
    print("\nby steps on the hue circle:", report["circle"]["all"])
    for k, v in report["complementary"].items():
        up, down = ([ENGLISH.get(m, m) for m, x in v.items() if x[s]] for s in ("above", "below"))
        print(k, "| all:", v["all"], "\n    above:", up, "\n    below:", down)


if __name__ == "__main__":
    main()
