"""Who to credit for the works whose licence asks for it -> data_manifest/credits.csv

3,246 works of the Galaxy have a free licence that asks for attribution (CC BY, CC BY-SA, FAL). They
may be shown as images next to that credit. For a photograph of a painting, the author field of
Wikimedia Commons often names the painter, while the licence belongs to whoever took the picture: this
asks Commons again, for the attribution line, the source and the account that sent the file.

A photographer's licence covers the photograph, not what is in it. Left out here, whatever the
licence of the photo:
    * graffiti and murals: their authors are mostly alive, and what may be done with a picture of a
      work in the street changes from country to country;
    * painters who died after 1955, less than 70 years before the end of 2025;
    * files without a licence at the source, or that name nobody.
Some photographs from Italian state museums (`restrictions`: ita-mibac) also need a permit, but only
for commercial use, which this is not.

    python -I -X utf8 scripts/atlas/credits.py      metadata only, about 5 minutes; resumable
"""
from __future__ import annotations

import csv
import re
import sys
import time
import unicodedata
import urllib.parse
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

OUT, RAW = ROOT / "data_manifest/credits.csv", ROOT / "data/atlas/credits_raw.csv"
STREET = "28 - Grafite"
RECENT = {"Pablo Picasso", "Georges Braque", "René Magritte", "Charles Camoin"}  # died 1973, 1963, 1967, 1965
FIELDS = ["id", "credit", "role", "source", "licence", "licence_url", "page_url"]


def asks(r: dict) -> bool:
    """Is this row of works.parquet a work that a credit is enough to show?"""
    return bool(r["link"] and not r["show_image"] and r["movement"] != STREET and r["artist"] not in RECENT)


def plain(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z]+", s))


def tidy(s: str) -> str:
    s = re.sub(r"^No machine-readable author provided\. (.+?) assumed \(based on copyright claims\)\.?$", r"\1", s)
    s = re.sub(r"\S+@\S+", "", s)
    s = re.sub(r"\s+I'd appreciate.*$", "", s)
    s = re.sub(r"^(I, )?(User|Usuario|Utente|Benutzer):|^I, ", "", s.strip())
    return re.sub(r"\s+([,.;:)])", r"\1", re.sub(r"\s+", " ", s)).strip(" ,;|")


def fetch(rows: list[dict]):
    from common import http
    from common.http import get_json
    http.UA = {"User-Agent": "photo-credit-lookup/1.0 (metadata only, one request at a time)"}
    from fetch_manifest import COMMONS, strip
    names = ["id", "user", "artist", "credit", "attribution", "licence", "licence_url", "restrictions"]
    done = {r["id"] for r in csv.DictReader(open(RAW, encoding="utf8"))} if RAW.exists() else set()
    title = {r["id"]: urllib.parse.unquote(r["link"].split("/wiki/", 1)[1]).replace("_", " ") for r in rows if r["id"] not in done}
    todo = list(title)
    with open(RAW, "a", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, names)
        if not done:
            w.writeheader()
        for k in range(0, len(todo), 50):
            part = todo[k:k + 50]
            r = get_json(COMMONS, {"action": "query", "titles": "|".join(title[i] for i in part), "prop": "imageinfo", "format": "json",
                                   "iiprop": "user|extmetadata", "maxlag": 5,
                                   "iiextmetadatafilter": "Artist|Credit|Attribution|LicenseShortName|LicenseUrl|Restrictions"})["query"]
            back = {n["to"]: n["from"] for n in r.get("normalized", [])}
            info = {back.get(p["title"], p["title"]): p["imageinfo"][0] for p in r["pages"].values() if p.get("imageinfo")}
            for i in part:
                v = info.get(title[i])
                m = {a: b["value"] for a, b in (v or {}).get("extmetadata", {}).items()}
                w.writerow({"id": i, "user": (v or {}).get("user", ""), "artist": strip(m.get("Artist", "")), "credit": strip(m.get("Credit", ""), 200),
                            "attribution": strip(m.get("Attribution", "")), "licence": strip(m.get("LicenseShortName", "")),
                            "licence_url": m.get("LicenseUrl", ""), "restrictions": strip(m.get("Restrictions", ""))})
            f.flush()
            print(f"  {k + len(part)}/{len(todo)}", flush=True)
            time.sleep(6.5)  # the API allows 10 requests a minute to a client without contact details


def choose(work: dict, v: dict) -> tuple[str, str, str]:
    """(who, photo | upload, where from) of the photograph of a work."""
    painter = plain(work["artist"]).split()
    note = "" if ".mw-parser" in v["credit"] else v["credit"]
    site = re.search(r"https?://(?:www\.)?([^/\s]+)", note)
    for who in (tidy(v["attribution"]), tidy(v["artist"])):
        if who and "Example" not in who and not re.match(r"(unknown|anonymous|see |creative commons)", who, re.I) and not (painter and painter[-1] in plain(who).split()):
            return who, "photo", ""
    flickr = re.search(r", ([^,]+?) , \d{4}-\d\d-\d\d", note)  # "title , who , date", as sent from Flickr
    if flickr:
        return flickr[1].strip(), "photo", ""
    if re.match(r"(own work|self|trabajo propio|opera propria)", note, re.I):
        return v["user"], "photo", ""
    return v["user"], "upload", site[1].lower() if site else ""


def main():
    import pyarrow.parquet as pq
    rows = [r for r in pq.read_table(ROOT / "data/atlas/works.parquet").to_pylist() if asks(r) and r["movement"]
            and r["medium"] in ("painting", "") and not (r["grey"] or r["framed"] or r["left_out"])]  # the Galaxy's
    print(f"{len(rows)} works")
    fetch(rows)
    raw = {r["id"]: r for r in csv.DictReader(open(RAW, encoding="utf8"))}
    out, lost = [], Counter()
    for r in sorted(rows, key=lambda r: r["id"]):
        v = raw[r["id"]]
        who, role, source = choose(r, v)
        if not v["user"] or not v["licence"] or not who:
            lost["gone from Commons" if not v["user"] else "no licence or name"] += 1
            continue
        out.append({"id": r["id"], "credit": who, "role": role, "source": source, "licence": v["licence"], "licence_url": v["licence_url"], "page_url": r["link"]})
    with open(OUT, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"{len(out)} with credit, left out: {dict(lost)}; {Counter(r['role'] for r in out)}; {Counter(r['licence'] for r in out)}")


if __name__ == "__main__":
    main()
