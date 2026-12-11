"""How many images of each 2015 artist are on Wikimedia Commons (via Wikidata)?

Reads data_manifest/artists_2015.csv, resolves each artist to a Wikidata item,
counts works by that creator that have an image (P18), and writes
data_manifest/commons_coverage.csv. Prehistory / antiquity rows are places or
cultures, not artists, and are skipped here (they come from museum open access).
"""
import csv, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = {"User-Agent": "art-movement-recognition/0.1 (research rebuild; python urllib)"}
SKIP = {"1 - Pre_historia", "2 - Antiga"}
FIX = {  # spreadsheet spellings -> names Wikidata knows
    "Maximilien Luce foi": "Maximilien Luce", "Max Ernest": "Max Ernst",
    "Jean-Baptiste-Siméon": "Jean-Baptiste-Siméon Chardin",
    "Ivan Konstantinovich": "Ivan Aivazovsky", "Bernardino Luin": "Bernardino Luini",
    "Henri Raymond de Toulouse-Lau...": "Henri de Toulouse-Lautrec",
    "dimitrescu stefan": "Ștefan Dimitrescu", "Rafael Sanzio": "Raphael",
    "Polidoro de Caravaggio": "Polidoro da Caravaggio", "Ivan Konstantinovich Aivazovsky": "Ivan Aivazovsky",
}

def get(url):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            err = e
            wait = int(e.headers.get("Retry-After") or 0) or 10 * (i + 1)
            time.sleep(min(wait, 120))
    raise err

QID = {  # names the search resolves to the wrong person
    "Raphael": ("Q5597", "Raphael", "italian renaissance painter (1483-1520)"),
    # "steve mills" (hyperrealism) resolves to a footballer; harmless, his works are not on Commons
}

def qid(name):
    if name in QID:
        return QID[name]
    q = urllib.parse.urlencode({"action": "wbsearchentities", "search": name, "language": "en",
                                "type": "item", "limit": 7, "format": "json"})
    hits = get("https://www.wikidata.org/w/api.php?" + q).get("search", [])
    for h in hits:
        d = (h.get("description") or "").lower()
        if any(k in d for k in ("painter", "artist", "sculptor", "graffiti", "printmaker", "calligrapher")):
            return h["id"], h.get("label"), d
    return (hits[0]["id"], hits[0].get("label"), hits[0].get("description", "")) if hits else (None, None, None)

def main():
    rows = list(csv.DictReader(open(ROOT / "data_manifest/artists_2015.csv", encoding="utf8")))
    out = []
    for r in rows:
        if r["movement_2015"] in SKIP:
            continue
        name = FIX.get(r["artist_or_group"], r["artist_or_group"])
        q, label, desc = qid(name)
        out.append({**r, "wikidata": q or "", "wikidata_label": label or "", "description": desc or ""})
        time.sleep(1.0)
    ids = " ".join(f"wd:{o['wikidata']}" for o in out if o["wikidata"])
    sparql = f"""SELECT ?a (COUNT(DISTINCT ?w) AS ?n) WHERE {{ VALUES ?a {{ {ids} }}
                 ?w wdt:P170 ?a ; wdt:P18 [] . }} GROUP BY ?a"""
    res = get("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": sparql, "format": "json"}))
    n = {b["a"]["value"].rsplit("/", 1)[1]: int(b["n"]["value"]) for b in res["results"]["bindings"]}
    for o in out:
        o["commons_works_with_image"] = n.get(o["wikidata"], 0)
    path = ROOT / "data_manifest/commons_coverage.csv"
    with open(path, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
    print(f"wrote {path} ({len(out)} artists)")

if __name__ == "__main__":
    main()
