"""List every open work by the 2015 artists, without the 2015 per-artist cap.

data_manifest/images.csv keeps each artist at the number of images used in 2015, so that the
two classifiers are compared on the same mix. The Atlas has no such need: it takes all the
2-D works of those artists that Wikidata links to an image on Wikimedia Commons, including the
movements the comparison had to drop. It also reads each work's date (with its precision),
genre and Wikidata id, for the works already on disk too.

Metadata only, no images; fetch_open_images.py can run once the first step is done, since a
thumbnail address follows from the file name. The second step is slow (Commons limits it). Two resumable steps, in data/atlas/ (git-ignored):

    works_wikidata.jsonl   one line per (artist, file): date, precision, genres, types
    open.csv               one line per file not yet in images.csv: URL, licence, author

    python -I scripts/atlas/fetch_open_manifest.py
"""
from __future__ import annotations

import csv
import json
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from common.http import get_json  # noqa: E402
from fetch_manifest import FIELDS, NOT_PICTURE, WD_SPARQL, image_info, order_key  # noqa: E402

OUT = ROOT / "data/atlas"
QUERY = """SELECT ?w ?img ?t ?d ?p ?g WHERE {{ ?w wdt:P170 wd:{q} ; wdt:P18 ?img .
  OPTIONAL {{ ?w wdt:P31 ?t }}
  OPTIONAL {{ ?w p:P571/psv:P571 [ wikibase:timeValue ?d ; wikibase:timePrecision ?p ] }}
  OPTIONAL {{ ?w wdt:P136 ?gi . ?gi rdfs:label ?g FILTER(lang(?g) = "en") }} }}"""


def works_of(q: str) -> list[dict]:
    res = get_json(WD_SPARQL, {"query": QUERY.format(q=q), "format": "json"}, timeout=70)
    out: dict[str, dict] = {}
    for b in res["results"]["bindings"]:
        f = "File:" + urllib.parse.unquote(b["img"]["value"].rsplit("/", 1)[1]).replace("_", " ")
        o = out.setdefault(f, {"artist": q, "file": f, "item": b["w"]["value"].rsplit("/", 1)[1],
                               "dates": [], "genres": [], "types": []})
        if "d" in b:
            v = [b["d"]["value"], int(b["p"]["value"])]
            if v not in o["dates"]:
                o["dates"].append(v)
        for k, name in (("g", "genres"), ("t", "types")):
            v = b.get(k, {}).get("value", "").rsplit("/", 1)[-1]
            if v and v not in o[name]:
                o[name].append(v)
    return [out[f] for f in sorted(out, key=order_key)]


def new_files() -> list[tuple[str, str, str, str]]:
    """(id, Commons file, movement, artist) of every 2-D work not in images.csv. An artist in
    two 2015 movements counts for the first, as in images.csv."""
    works = defaultdict(list)
    with open(OUT / "works_wikidata.jsonl", encoding="utf8") as f:
        for x in f:
            w = json.loads(x)
            if w["file"] and not set(w["types"]) & NOT_PICTURE:
                works[w["artist"]].append(w["file"])
    with open(ROOT / "data_manifest/images.csv", encoding="utf8") as f:
        have = {r["id"] for r in csv.DictReader(f)}
    with open(ROOT / "data_manifest/commons_coverage.csv", encoding="utf8") as f:
        artists = [r for r in csv.DictReader(f) if r["wikidata"]]
    out = []
    for r in artists:
        for t in works[r["wikidata"]]:
            i = "c" + order_key(t)[:12]
            if i not in have:
                have.add(i)
                out.append((i, t, r["movement_2015"], r["artist_or_group"]))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "data_manifest/commons_coverage.csv", encoding="utf8") as f:
        artists = [r for r in csv.DictReader(f) if r["wikidata"]]
    jl, done = OUT / "works_wikidata.jsonl", set()
    if jl.exists():
        done = {json.loads(x)["artist"] for x in open(jl, encoding="utf8")}
    qids = sorted({r["wikidata"] for r in artists} - done)
    print(f"{len(qids)} artists to look up", flush=True)
    with open(jl, "a", encoding="utf8") as f:
        for k, q in enumerate(qids):
            for w in works_of(q) or [{"artist": q, "file": ""}]:
                f.write(json.dumps(w, ensure_ascii=False) + "\n")
            f.flush()
            if k % 25 == 24:
                print(f"  {k + 1}/{len(qids)}", flush=True)
            time.sleep(0.5)

    out, seen = OUT / "open.csv", OUT / "open_seen.txt"  # seen: files looked up, usable or not
    looked = set(seen.read_text("utf8").split()) if seen.exists() else set()
    todo = [x for x in new_files() if x[0] not in looked]
    print(f"{len(todo)} new files to look up", flush=True)
    new, kept, t0 = not out.exists(), Counter(), time.time()
    chunks = [todo[k:k + 50] for k in range(0, len(todo), 50)]
    with open(out, "a", newline="", encoding="utf8") as f, open(seen, "a", encoding="utf8") as s:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for n, c in enumerate(chunks):
            info = image_info([x[1] for x in c])
            time.sleep(6.5)  # the API allows 10 requests a minute to a client without contact details
            for i, t, m, g in c:
                if t in info:
                    w.writerow({"id": i, "movement_2015": m, "group": g, "source": "wikidata", **info[t]})
                    kept[m] += 1
            s.write("\n".join(x[0] for x in c) + "\n")
            f.flush(), s.flush()
            if n % 100 == 99:
                print(f"  {(n + 1) * 50}/{len(todo)}  {time.time() - t0:.0f}s", flush=True)
    print("new usable works:", sum(kept.values()), dict(sorted(kept.items(), key=lambda k: int(k[0].split(" - ")[0]))))


if __name__ == "__main__":
    main()
