"""Build data_manifest/images.csv: one row per image, with its URL, author and licence.

Same movements and artists as 2015 (data_manifest/artists_2015.csv), each artist capped at
their 2015 image count. Only open sources, so the manifest can be published:

* artists: works by that creator with an image on Wikimedia Commons (Wikidata P170 + P18),
  then, for artists still under their 2015 count, the Commons category "Paintings by <artist>";
* Prehistory and Graffiti (grouped by country in 2015): Commons categories per country;
* Antiquity (grouped by culture in 2015): The Met open access (CC0) by department and keyword.

Only metadata is fetched here (no images). Needs data_manifest/commons_coverage.csv from
scripts/probe_commons.py for the artist -> Wikidata mapping. Takes ~30-60 min, polite.

    python -I scripts/fetch_manifest.py
"""
from __future__ import annotations

import csv
import hashlib
import html
import re
import sys
import time
import urllib.parse
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.http import get_json  # noqa: E402
from common.text import clean_author, clean_title  # noqa: E402

WD_SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
MET = "https://collectionapi.metmuseum.org/public/collection/v1"
THUMB = 500  # a standard Commons thumbnail width; images are resized to 512 x 512 anyway

DROPPED_2015 = {"5 - Chinesa Moderna", "9 - Neoclassicismo", "13 - Simbolismo", "16 - Art Nouveau"}
# Wikidata P31 types that are not 2-D pictures (2015 collected paintings, frescoes, drawings, prints)
NOT_PICTURE = {"Q860861", "Q179700", "Q41176", "Q16970", "Q241045", "Q245117", "Q811979", "Q4989906",
               "Q125191", "Q571", "Q1028181", "Q2031291", "Q11303", "Q23413", "Q12280"}

PREHISTORY = {  # 2015 group -> Commons categories (walked recursively)
    "africa_do_sul": ["Rock art in South Africa"],
    "argentina": ["Rock art in Argentina"],
    "brasil": ["Rock art in Brazil", "Rock paintings in Brazil"],
    "espanha": ["Cave paintings in Spain", "Rock art in Spain"],
    "franca": ["Cave paintings in France", "Lascaux"],
    "india": ["Rock art in India"],
    "inglaterra": ["Rock art in the United Kingdom", "Rock art in England"],
    "italia": ["Rock art in Italy"],
    "libia": ["Rock art in Libya", "Tadrart Acacus"],
}
GRAFFITI = {
    "Afica do Sul": "South Africa", "Argentina": "Argentina", "Austrália": "Australia", "Brasil": "Brazil",
    "China": "China", "EUA": "the United States", "França": "France", "Inglaterra": "England",
    "Islândia": "Iceland", "Israel": "Israel", "Japao": "Japan", "Russia": "Russia",
}
ANTIQUITY = {  # 2015 group -> Met (departmentId, keyword) searches, in order
    "Bizantina": [(17, "Byzantine")],
    "Chinesa Antiga": [(6, "Han dynasty"), (6, "Zhou dynasty"), (6, "Shang dynasty"), (6, "Six Dynasties"),
                       (6, "Tang dynasty")],
    "Egípcia": [(10, "painted"), (10, "painting")],
    "Grega": [(13, "Greek vase"), (13, "Greek painted"), (13, "Greek")],
    "Islâmica": [(14, "painting"), (14, "folio")],
    "Paleocristã": [(17, "Early Christian"), (17, "Coptic"), (13, "Late Antique")],
    "Romana": [(13, "Roman fresco"), (13, "Roman painted"), (13, "Roman")],
}
FIELDS = ["id", "movement_2015", "group", "source", "title", "author", "licence", "licence_url",
          "page_url", "image_url", "width", "height"]


def order_key(s: str) -> str:
    """Deterministic, alphabet-independent order for capping."""
    return hashlib.sha1(s.encode("utf8")).hexdigest()


def strip(s: str, n: int = 160) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


# ---------------------------------------------------------------- Wikidata / Commons
def wikidata_works(qids: list[str]) -> dict[str, list[str]]:
    """creator QID -> Commons file titles of their 2-D works, in a stable order."""
    out: dict[str, dict[str, set]] = defaultdict(dict)
    for k in range(0, len(qids), 15):
        vals = " ".join(f"wd:{q}" for q in qids[k:k + 15])
        q = f"""SELECT ?a ?w ?img ?t WHERE {{ VALUES ?a {{ {vals} }}
                ?w wdt:P170 ?a ; wdt:P18 ?img . OPTIONAL {{ ?w wdt:P31 ?t }} }}"""
        res = get_json(WD_SPARQL, {"query": q, "format": "json"})
        for b in res["results"]["bindings"]:
            a = b["a"]["value"].rsplit("/", 1)[1]
            f = "File:" + urllib.parse.unquote(b["img"]["value"].rsplit("/", 1)[1]).replace("_", " ")
            t = b.get("t", {}).get("value", "").rsplit("/", 1)[-1]
            out[a].setdefault(f, set()).add(t)
        time.sleep(2)
    return {a: sorted((f for f, ts in fs.items() if not ts & NOT_PICTURE), key=order_key) for a, fs in out.items()}


def commons_category_of(qids: list[str]) -> dict[str, str]:
    """creator QID -> their Commons category name (Wikidata P373)."""
    vals = " ".join(f"wd:{q}" for q in qids)
    res = get_json(WD_SPARQL, {"query": f"SELECT ?a ?c WHERE {{ VALUES ?a {{ {vals} }} ?a wdt:P373 ?c }}",
                               "format": "json"})
    return {b["a"]["value"].rsplit("/", 1)[1]: b["c"]["value"] for b in res["results"]["bindings"]}


def category_files(cat: str, depth: int, limit: int) -> list[str]:
    """File titles in a Commons category and its subcategories (breadth first)."""
    seen, files, queue = set(), [], [(cat, 0)]
    while queue and len(files) < limit:
        c, d = queue.pop(0)
        if c in seen:
            continue
        seen.add(c)
        params = {"action": "query", "list": "categorymembers", "cmtitle": "Category:" + c,
                  "cmtype": "file|subcat", "cmlimit": 500, "format": "json", "maxlag": 5}
        while True:
            r = get_json(COMMONS, params)
            time.sleep(0.3)
            for m in r.get("query", {}).get("categorymembers", []):
                if m["ns"] == 6:
                    files.append(m["title"])
                elif m["ns"] == 14 and d < depth:
                    queue.append((m["title"].split(":", 1)[1], d + 1))
            if "continue" not in r:
                break
            params.update(r["continue"])
    return list(dict.fromkeys(files))


def image_info(titles: list[str]) -> dict[str, dict]:
    """Commons file title -> thumbnail URL, size, licence and author."""
    out = {}
    for k in range(0, len(titles), 50):
        r = get_json(COMMONS, {"action": "query", "titles": "|".join(titles[k:k + 50]), "prop": "imageinfo",
                               "iiprop": "url|size|mime|extmetadata", "iiurlwidth": THUMB, "format": "json",
                               "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|ObjectName",
                               "maxlag": 5})
        time.sleep(0.3)
        norm = {n["to"]: n["from"] for n in r.get("query", {}).get("normalized", [])}
        for p in r.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [None])[0]
            if not ii or ii.get("mime") not in ("image/jpeg", "image/png", "image/tiff", "image/webp"):
                continue
            if min(ii.get("width", 0), ii.get("height", 0)) < 200:
                continue
            em = ii.get("extmetadata", {})
            out[norm.get(p["title"], p["title"])] = {
                "title": clean_title(strip(em.get("ObjectName", {}).get("value") or p["title"][5:])),
                "author": clean_author(strip(em.get("Artist", {}).get("value", ""))),
                "licence": strip(em.get("LicenseShortName", {}).get("value", "")),
                "licence_url": em.get("LicenseUrl", {}).get("value", ""),
                "page_url": ii["descriptionurl"], "image_url": ii.get("thumburl") or ii["url"],
                "width": ii.get("width"), "height": ii.get("height"),
            }
    return out


def rows_from_commons(movement, group, source, titles, cap, have) -> list[dict]:
    rows = []
    for k in range(0, len(titles), 200):  # look up in chunks until the cap is reached
        chunk = [t for t in titles[k:k + 200] if t not in have]
        info = image_info(chunk)
        for t in chunk:
            if t in info and len(rows) < cap:
                have.add(t)
                rows.append({"id": "c" + order_key(t)[:12], "movement_2015": movement, "group": group,
                             "source": source, **info[t]})
        if len(rows) >= cap:
            break
    return rows


# ---------------------------------------------------------------- The Met
def met_rows(movement, group, searches, cap, have) -> list[dict]:
    """Met public-domain objects; `have` holds the objects already taken by another group, since
    some departments serve two 2015 groups (Greek and Roman, Byzantine and Early Christian)."""
    rows, seen = [], set()
    for dept, q in searches:
        offset = 0
        while len(rows) < cap:
            r = get_json(f"{MET}.1/search", {"hasImages": "true", "departmentId": dept, "q": q,
                                             "offset": offset, "limit": 100})
            ids = r.get("objectIDs") or []
            if not ids:
                break
            for oid in ids:
                if oid in seen or f"m{oid}" in have or len(rows) >= cap:
                    continue
                seen.add(oid)
                try:
                    o = get_json(f"{MET}/objects/{oid}")
                except Exception:
                    continue
                time.sleep(0.1)
                if not (o.get("isPublicDomain") and o.get("primaryImageSmall")):
                    continue
                have.add(f"m{oid}")
                rows.append({"id": f"m{oid}", "movement_2015": movement, "group": group, "source": "met",
                             "title": strip(o.get("title", "")),
                             "author": strip(o.get("artistDisplayName") or o.get("culture") or "The Met"),
                             "licence": "CC0 (Met Open Access)",
                             "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                             "page_url": o.get("objectURL", ""), "image_url": o["primaryImageSmall"],
                             "width": "", "height": ""})
            offset += 100
            if offset >= r.get("total", 0):
                break
    return rows


# ---------------------------------------------------------------- main
def main():
    want = [r for r in csv.DictReader(open(ROOT / "data_manifest/artists_2015.csv", encoding="utf8"))
            if r["movement_2015"] not in DROPPED_2015]
    cov = {(r["movement_2015"], r["artist_or_group"]): r["wikidata"]
           for r in csv.DictReader(open(ROOT / "data_manifest/commons_coverage.csv", encoding="utf8"))}
    out_path = ROOT / "data_manifest/images.csv"
    done, written = set(), set()
    if out_path.exists():  # resume: skip groups already written
        old = list(csv.DictReader(open(out_path, encoding="utf8")))
        done = {(r["movement_2015"], r["group"]) for r in old}
        written = {r["id"] for r in old}
    f = open(out_path, "a", newline="", encoding="utf8")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if not done:
        w.writeheader()
    have: set = set()

    artists = [r for r in want if cov.get((r["movement_2015"], r["artist_or_group"]))]
    qids = sorted({cov[(r["movement_2015"], r["artist_or_group"])] for r in artists})
    print(f"Wikidata works for {len(qids)} artists ...", flush=True)
    works = wikidata_works(qids)
    cats = commons_category_of(qids)

    for r in want:
        m, g, cap = r["movement_2015"], r["artist_or_group"], int(r["images_2015"])
        if (m, g) in done:
            continue
        t0 = time.time()
        if m.startswith("1 - "):
            files = []
            for c in PREHISTORY[g]:
                files += category_files(c, depth=3, limit=4 * cap)
            rows = rows_from_commons(m, g, "commons-category", sorted(set(files), key=order_key), cap, have)
        elif m.startswith("28 - "):
            files = category_files(f"Graffiti in {GRAFFITI[g]}", depth=3, limit=4 * cap)
            rows = rows_from_commons(m, g, "commons-category", sorted(set(files), key=order_key), cap, have)
        elif m.startswith("2 - "):
            rows = met_rows(m, g, ANTIQUITY[g], cap, have)
        else:
            q = cov.get((m, g))
            rows = rows_from_commons(m, g, "wikidata", works.get(q, []), cap, have) if q else []
            if len(rows) < cap and q in cats:
                extra = category_files(f"Paintings by {cats[q]}", depth=2, limit=3 * cap)
                rows += rows_from_commons(m, g, "commons-category", sorted(extra, key=order_key),
                                          cap - len(rows), have)
        rows = [x for x in rows if x["id"] not in written]  # one image, one row (one class, one split)
        written.update(x["id"] for x in rows)
        w.writerows(rows)
        f.flush()
        print(f"{m:28s} {g[:30]:30s} {len(rows):4d}/{cap:<4d} {time.time() - t0:5.0f}s", flush=True)
    f.close()


if __name__ == "__main__":
    main()
