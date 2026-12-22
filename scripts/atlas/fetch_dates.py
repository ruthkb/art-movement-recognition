"""Dates of the works in data_manifest/images.csv that did not come from Wikidata -> data/atlas/dates_other.csv

* "Paintings by ..." categories: the date field of the Commons page, as text;
* the Met: begin and end year of the object.

Prehistory and Graffiti are left out: on Commons their date is the photograph's. Resumable, one
request at a time (the Commons API allows 10 a minute to a client without contact details).

    python -I scripts/atlas/fetch_dates.py
"""
from __future__ import annotations

import csv
import re
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from common.http import get_json  # noqa: E402

OUT = ROOT / "data/atlas/dates_other.csv"
COMMONS = "https://commons.wikimedia.org/w/api.php"
MET = "https://collectionapi.metmuseum.org/public/collection/v1/objects/"


def main():
    with open(ROOT / "data_manifest/images.csv", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    done = set()
    if OUT.exists():
        with open(OUT, encoding="utf8") as f:
            done = {r["id"] for r in csv.DictReader(f)}
    todo = [r for r in rows if r["id"] not in done]
    com = [r for r in todo if r["source"] == "commons-category" and not r["movement_2015"].startswith(("1 - ", "28 - "))]
    met = [r for r in todo if r["source"] == "met"]
    print(f"{len(com)} on Commons, {len(met)} at the Met", flush=True)
    with open(OUT, "a", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        if not done:
            w.writerow(("id", "text", "begin", "end"))
        for k in range(0, len(com), 50):
            name = {urllib.parse.unquote(r["page_url"].rsplit("/File:", 1)[1]).replace("_", " "): r["id"] for r in com[k:k + 50]}
            r = get_json(COMMONS, {"action": "query", "titles": "|".join("File:" + n for n in name), "prop": "imageinfo",
                                   "iiprop": "extmetadata", "iiextmetadatafilter": "DateTimeOriginal", "format": "json"})
            for p in r["query"]["pages"].values():
                em = (p.get("imageinfo") or [{}])[0].get("extmetadata") or {}
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", em.get("DateTimeOriginal", {}).get("value", ""))).strip()
                i = name.get(p["title"].split(":", 1)[1])
                if i:
                    w.writerow((i, t[:120], "", ""))
            f.flush()
            time.sleep(6.5)
        refused = 0
        for n, r in enumerate(met):  # after Commons, slowly: the Met answers 403 to a fast client
            try:
                o = get_json(MET + re.findall(r"\d+", r["page_url"])[-1], tries=1, timeout=20)
                w.writerow((r["id"], o.get("objectDate", ""), o.get("objectBeginDate", ""), o.get("objectEndDate", "")))
                refused = 0
            except Exception as e:  # noqa: BLE001
                refused += 1
                print("  met", r["id"], str(e)[-60:], flush=True)
                if refused == 4:
                    print("  the Met keeps refusing: stopped, run again later", flush=True)
                    break
                time.sleep(30 * refused)
            time.sleep(1.5)
            if n % 100 == 99:
                f.flush()
                print(f"  met {n + 1}/{len(met)}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
