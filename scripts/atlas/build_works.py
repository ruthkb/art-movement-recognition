"""One row per work of the Atlas -> data/atlas/works.parquet. Its row order is the order of every
other Atlas file: rebuild those if this is rebuilt.

Joins the three sets (base: the 2026 comparison; open: the wider set; wikiart: the local-only
mirror), and settles for each work:

* repeats   the same work photographed twice (find_duplicates.py, then verify_duplicates.py) is
            kept once: base before open before WikiArt, so the kept image is the open one;
* artist    one name per person. WikiArt names are joined to the 2015 artists by the name itself
            or, when the spelling differs, because at least 3 works of the two are the same.
            Empty, with `cut_title` set, when the mirror holds a piece of the title there (below):
            such works count one by one, never in an average per artist;
* movement  WikiArt's style of that very work when it is one of the 29 (common/wikiart_styles.py),
            otherwise the artist's 2015 movement. `movement_by` says which; "" is outside the 29;
* year      Wikidata, the Met, Commons or WikiArt, with `year_precision`: year, circa, decade,
            century. Decades and centuries are given by their middle. Contradictory dates (over
            30 years apart) and impossible ones are left empty;
* medium    painting (with watercolour, pastel and fresco), drawing, print or other, from Wikidata's
            type of the work or WikiArt's genre; "" when neither says. The colour of a drawing or
            a print is mostly its paper: measure colour on `painting` and "" only;
* flags     `left_out` photos of walls, rooms, people, signs, stained glass and sculpture
            (data_manifest/viz_exclude.csv for the base set, atlas_screen.csv for all),
            `framed` photos that include the physical frame (framed.csv and atlas_screen.csv: at
            least those; its gold and wood are not the painting's colour; the carved frame of an
            altarpiece is part of the work and stays), `grey` for images without colour, which may be
            black-and-white photographs of paintings: leave the three out of colour measurements.

    python -I scripts/atlas/build_works.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from common.wikiart_styles import movement as style_movement  # noqa: E402

ATLAS = ROOT / "data/atlas"
FREE = {"Public domain", "CC0", "CC0 (Met Open Access)", "No restrictions", "PDM-owner"}
GREY = 0.012  # 90th percentile of OKLab chroma
PLACES = ("1 - ", "2 - ", "28 - ")  # grouped by country or culture in 2015, not by artist
YEAR = re.compile(r"(?<!\d)(1[0-9]{3}|20[0-2][0-9])(?!\d)")
# Wikidata types, in the order they are tried: a "painting + drawing" counts as a painting
MEDIUM = (
    ("painting", {"Q3305213", "Q18761202", "Q12043905", "Q22669139", "Q15727816", "Q1964917"}),
    ("print", {"Q11060274", "Q18218093", "Q18219090", "Q15123870", "Q18396864", "Q18887969", "Q23657385",
               "Q23657281", "Q21647744", "Q21648161", "Q429785"}),
    ("drawing", {"Q93184", "Q19828370", "Q2647254", "Q1363377", "Q482919"}),
)
UNSAID = {"Q838948", "Q18835733"}  # "work of art" and the like say nothing about the medium
WA_MEDIUM = {"sketch and study": "drawing", "caricature": "drawing", "illustration": "other", "design": "other",
             "poster": "print", "advertisement": "print", "calligraphy": "other", "tessellation": "print",
             "yakusha-e": "print", "bijinga": "print", "None": "", "": ""}
# The mirror cut some titles and left a piece in `artist` ("Vase with Fourteen Sunflowers"). With equal
# weight per artist, each would count as much as Rembrandt. They show in the number of works: 591 names
# have one, 17 two, 5 three, and then 130 have four to nine. Every name was read (December 2026): those
# with up to three works, none of which has an open work, are pieces of titles or a sitter's name; among
# the rest, only these are not people. Works are counted by the name as the mirror spells it, because
# key() drops digits: "no. 209", "no. 301", "no. 396" and "no. 507" would pass as one artist of four works.
MIN_WORKS = 4
NOT_PEOPLE = {"1", "detail", "∞ / unknown detail of detail", "The Nightingale", "from The Tempest", "from Beauty and the Beast",
              "from the Picture Book for the Red Cross", "illustration to Fairies I Have Met", "Hana Kurabe", "Hadis-i Şerîf",
              "Church of the Covenant (Boston)"}
RANK = {"year": 0, "circa": 1, "decade": 2, "century": 3}


def rows(path):
    with open(path, encoding="utf8") as f:
        return list(csv.DictReader(f))


def key(name: str) -> str:
    """Name without accents, order or punctuation."""
    a = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.findall(r"[a-z]+", a)))


def title_pieces(spelt, artist, src) -> set[str]:
    """The names in `artist` that are pieces of titles. spelt: the same names before spellings were joined."""
    works = {}
    for (a, _), c in Counter((a, w) for w, a, s in zip(spelt, artist, src) if s == "wikiart" and a).items():
        works[a] = max(works.get(a, 0), c)
    sure = {a for a, s in zip(artist, src) if s != "wikiart"}
    return {a for a, c in works.items() if a not in sure and (c < MIN_WORKS or a in NOT_PEOPLE)}


# ------------------------------------------------------------------ dates
def settle(cands: list[tuple[int, str]]) -> tuple[int | None, str]:
    """The most precise date; none if the best ones disagree by more than 30 years."""
    if not cands:
        return None, ""
    best = min(RANK[p] for _, p in cands)
    ys = sorted(y for y, p in cands if RANK[p] == best)
    return (None, "conflict") if ys[-1] - ys[0] > 30 else (ys[0], next(p for _, p in cands if RANK[p] == best))


def from_wikidata(dates) -> list[tuple[int, str]]:
    out = []
    for v, p in dates:
        m = re.match(r"(-?\d+)-", v)
        if not m:
            continue
        y = int(m.group(1))
        if not 1000 <= y <= 2026:
            continue
        if p >= 9:
            out.append((y, "year"))
        elif p == 8:
            out.append((y // 10 * 10 + 5, "decade"))
        elif p == 7:
            out.append(((y + 99) // 100 * 100 - 50, "century"))
    return out


def from_text(t: str) -> list[tuple[int, str]]:
    """Commons' free text. A camera timestamp is not the work's date."""
    if re.search(r"\d\d:\d\d|\b(19[8-9]\d|20\d\d)\b", t):
        return []
    ys = [int(y) for y in YEAR.findall(re.sub(r"QS:.*", "", t))]
    if ys and max(ys) - min(ys) <= 30:
        exact = len(set(ys)) == 1 and not re.search(r"circa|\bc\.|about|before|after|between|decade|\d0s", t, re.I)
        return [((min(ys) + max(ys)) // 2, "year" if exact else "circa")]
    m = re.search(r"\b(1\d|20)(?:st|nd|rd|th) century", t)
    return [(int(m.group(1)) * 100 - 50, "century")] if m else []


def from_met(b: str, e: str) -> list[tuple[int, str]]:
    if not b or not e:
        return []
    b, e = int(b), int(e)
    if e < b or e - b > 400 or (b, e) == (0, 0):
        return []
    span = e - b
    return [((b + e) // 2, "year" if span == 0 else "circa" if span <= 15 else "decade" if span <= 40 else "century")]


def from_wikiart(t: str) -> list[tuple[int, str]]:
    y = YEAR.findall(t or "")
    return [(int(y[0]), "circa" if t.startswith("c.") else "year")] if y else []


def medium(types: set[str], genre: str | None) -> str:
    for name, qs in MEDIUM:
        if types & qs:
            return name
    if types - UNSAID:
        return "other"
    return "" if genre is None else WA_MEDIUM.get(genre, "painting")


# ------------------------------------------------------------------ main
def main():
    sys.stdout.reconfigure(encoding="utf8")
    # colour statistics say which images could be read, in a fixed order
    ids, stats, src = [], [], []
    for s in ("base", "open", "wikiart"):
        with np.load(ATLAS / f"oklab_{s}.npz") as z:
            o = np.argsort(z["id"])
            ids.append(z["id"][o]), stats.append(z["stats"][o]), src.append(np.full(len(o), s))
    ids, stats, src = np.concatenate(ids), np.concatenate(stats), np.concatenate(src)
    info = {r["id"]: r for r in rows(ROOT / "data_manifest/images.csv")} | {r["id"]: r for r in rows(ATLAS / "open.csv")}
    wa = {}
    for p in sorted((ROOT / "data/wikiart").glob("*.parquet")):
        for r in pq.read_table(p, columns=["filename", "title", "artist", "date", "genre", "style"]).to_pylist():
            wa["w" + r["filename"].rsplit(".", 1)[0]] = r
    known = np.array([i in wa or i in info for i in ids])
    print("without metadata, dropped:", dict(Counter(src[~known].tolist())))
    ids, stats, src = ids[known], stats[known], src[known]
    at = {x: k for k, x in enumerate(ids.tolist())}
    n = len(ids)

    # ---- artists
    cov = {r["artist_or_group"]: r for r in rows(ROOT / "data_manifest/commons_coverage.csv")}
    artist = []
    for i, s in zip(ids.tolist(), src):
        if s == "wikiart":
            artist.append(wa[i]["artist"].strip())
        else:
            g = info[i]["group"]
            place = info[i]["movement_2015"].startswith(PLACES)
            artist.append("" if place else (cov.get(g, {}).get("wikidata_label") or g).strip())
    first = {}  # the 2015 artists' names come first and win
    for a in artist:
        if a:
            first.setdefault(key(a), a)
    spelt, artist = artist, [first[key(a)] if a and key(a) else a for a in artist]
    pieces = title_pieces(spelt, artist, src)
    cut = np.array([a in pieces for a in artist])
    artist = ["" if c else a for a, c in zip(artist, cut)]
    print(f"{len(pieces)} WikiArt names are pieces of titles, on {cut.sum()} images")
    with np.load(ATLAS / "repeats.npz") as z:
        s = z["same"]
        pid, pi, pj = z["id"], z["i"][s], z["j"][s]
    to = np.array([at.get(x, -1) for x in pid.tolist()])
    pi, pj = to[pi], to[pj]
    m = (pi >= 0) & (pj >= 0)
    pi, pj = pi[m], pj[m]
    votes = Counter()
    for a, b in zip(pi.tolist(), pj.tolist()):
        if (src[a] == "wikiart") != (src[b] == "wikiart") and artist[a] and artist[b] and artist[a] != artist[b]:
            a, b = (a, b) if src[b] == "wikiart" else (b, a)
            votes[artist[b], artist[a]] += 1
    alias = {}
    for (w, o), k in votes.most_common():
        same_surname = set(key(w).split()) & set(key(o).split())  # a workshop or copyist is another person
        if k >= 3 and w not in alias and same_surname:
            alias[w] = o
    artist = np.array([alias.get(a, a) for a in artist])
    print(f"{len(alias)} WikiArt spellings joined by shared works:", "; ".join(f"{a} = {b}" for a, b in list(alias.items())[:12]))

    # ---- repeats: follow each work to the best copy (union-find, base < open < wikiart)
    parent = np.arange(n)

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(pi.tolist(), pj.tolist()):
        a, b = root(a), root(b)
        if a != b:
            parent[max(a, b)] = min(a, b)  # rows are ordered base, open, wikiart
    parent = np.array([root(x) for x in range(n)])
    groups = defaultdict(list)
    for k in range(n):
        groups[parent[k]].append(k)
    size = Counter(len(g) for g in groups.values())
    print("copies per work:", dict(sorted(size.items())[:8]), "largest", max(size))

    # ---- movement, dates and the rest, using every copy of the work
    wd = defaultdict(list)
    genres, types = {}, defaultdict(set)
    with open(ATLAS / "works_wikidata.jsonl", encoding="utf8") as f:
        import hashlib
        for x in f:
            r = json.loads(x)
            if r["file"]:
                i = "c" + hashlib.sha1(r["file"].encode("utf8")).hexdigest()[:12]
                wd[i] += r["dates"]
                genres.setdefault(i, r["genres"])
                types[i].update(r["types"])
    other = {r["id"]: r for r in rows(ATLAS / "dates_other.csv")}
    seen = rows(ROOT / "data_manifest/atlas_screen.csv")  # looked at one by one: scripts/atlas/screen_works.py
    out = {r["id"] for r in rows(ROOT / "data_manifest/viz_exclude.csv")} | {r["id"] for r in seen if r["more_than_the_work"] == "1"}
    left = [i in out for i in ids.tolist()]
    framed = {r["id"] for r in rows(ROOT / "data_manifest/framed.csv")} | {r["id"] for r in seen if r["frame"] == "1"}
    rec, why = [], Counter()
    for k in sorted(groups):
        g = sorted(groups[k], key=lambda t: (left[t], t))  # a screened-out photo gives way to a good copy
        h = g[0]
        i = ids[h]
        ws = [wa[ids[t]] for t in g if src[t] == "wikiart"]
        style = ws[0]["style"] if ws else ""
        mv, by = style_movement(style, ws[0]["artist"]) if ws else "", "work"
        opened = [t for t in g if src[t] != "wikiart"]
        if not mv and opened:
            mv, by = info[ids[opened[0]]]["movement_2015"], "artist"
        cands = []
        for t in opened:
            o = other.get(ids[t])
            if o:
                cands += from_met(o["begin"], o["end"]) + from_text(o["text"])
            cands += from_wikidata(wd.get(ids[t], []))
        if not cands:
            for r in ws:
                cands += from_wikiart(r["date"])
        photo_dated = mv.startswith(("1 - ", "28 - ")) and not ws
        year, prec = (None, "") if photo_dated else settle(cands)
        why["conflict" if prec == "conflict" else "dated" if year is not None else "no date"] += 1
        r = info.get(i)
        who = artist[h] or next((artist[t] for t in g if cut[h] and artist[t]), "")  # another copy may have the name
        rec.append({
            "id": i, "source": src[h], "copies": len(g), "title": (r or wa.get(i))["title"].strip(), "artist": who, "cut_title": bool(cut[h]) and not who,
            "group": r["group"] if r and mv.startswith(PLACES) else "", "movement": mv, "movement_by": by if mv else "",
            "style": style if style != "None" else "", "genre": (genres.get(i) or [ws[0]["genre"] if ws else ""])[0],
            "medium": medium(set().union(*(types.get(ids[t], ()) for t in opened)), ws[0]["genre"] or "" if ws else None),
            "year": year, "year_precision": prec if year is not None else "",
            "licence": r["licence"] if r else "", "link": r["page_url"] if r else "",
            "show_image": bool(r and r["licence"] in FREE), "left_out": left[h], "framed": i in framed, "grey": bool(stats[h, 3] < GREY),
        })
    t = pa.Table.from_pylist(rec)
    pq.write_table(t, ATLAS / "works.parquet")

    # ---- report
    print(f"\n{len(rec)} works from {n} images;", dict(Counter(r["source"] for r in rec)), dict(why))
    print("date precision", dict(Counter(r["year_precision"] for r in rec)))
    print(f"\n{'movement':28s} works  artists  dated  open image  grey  by work")
    by = defaultdict(list)
    for r in rec:
        if not r["left_out"]:
            by[r["movement"]].append(r)
    for m in sorted(by, key=lambda m: int(m.split(" - ")[0]) if m else 99):
        v = by[m]
        share = [sum(map(f, v)) / len(v) for f in (lambda r: r["year"] is not None, lambda r: r["show_image"],
                                                   lambda r: r["grey"], lambda r: r["movement_by"] == "work")]
        print(f"{m or '(outside the 29)':28s} {len(v):5d} {len({r['artist'] or r['group'] for r in v}):7d}  "
              + "  ".join(f"{s:6.0%}" for s in share))


if __name__ == "__main__":
    main()
