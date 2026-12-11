"""Per-movement coverage of the 2015 dataset by each candidate source.

Reads data_manifest/artists_2015.csv and data_manifest/commons_coverage.csv
(from scripts/probe_commons.py) and prints a markdown table: 2015 images,
Commons works with an image for the same artists (capped per artist at the
2015 count), and whether the Hugging Face huggan/wikiart dataset has a
matching style label. Writes data_manifest/coverage_by_movement.md.
"""
import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DROPPED_2015 = {"5 - Chinesa Moderna", "9 - Neoclassicismo", "16 - Art Nouveau", "13 - Simbolismo"}
# huggan/wikiart style labels that match a 2015 movement (27 styles in total)
WIKIART = {
    "4 - Renascimento": "Early_/High_/Northern_Renaissance", "6 - Maneirismo": "Mannerism_Late_Renaissance",
    "7 - Barroco": "Baroque", "8 - Rococo": "Rococo", "10 - Romantismo": "Romanticism",
    "11 - Realismo": "Realism", "12 - Impressionismo": "Impressionism",
    "14 - Pos Impressionismo": "Post_Impressionism", "15 - Neoimpressionismo": "Pointillism",
    "18 - Fauvismo": "Fauvism", "19 - Expressionismo": "Expressionism",
    "20 - Cubismo": "Cubism (+ Analytical, Synthetic)", "25 - Expressionismo abstrato": "Abstract_Expressionism",
    "26 - Pop Art": "Pop_Art", "13 - Simbolismo": "Symbolism", "16 - Art Nouveau": "Art_Nouveau",
}
# rows that are places or cultures, not artists: sourced from Commons categories / Met open access
BY_PLACE = {"1 - Pre_historia": "Commons rock-art categories", "2 - Antiga": "Met open access (CC0)",
            "28 - Grafite": "Commons graffiti-by-country categories"}


def main():
    want = defaultdict(int)
    for r in csv.DictReader(open(ROOT / "data_manifest/artists_2015.csv", encoding="utf8")):
        want[r["movement_2015"]] += int(r["images_2015"])
    got, artists, hit = defaultdict(int), defaultdict(int), defaultdict(int)
    for r in csv.DictReader(open(ROOT / "data_manifest/commons_coverage.csv", encoding="utf8")):
        m, n = r["movement_2015"], int(r["commons_works_with_image"])
        got[m] += min(n, int(r["images_2015"]))
        artists[m] += 1
        hit[m] += n >= 20
    order = sorted(want, key=lambda m: int(m.split(" - ")[0]))
    lines = ["| # | Movement (2015) | used 2015 | images 2015 | Commons, same artists (capped) | artists with >= 20 | huggan/wikiart style |",
             "|---|---|---|---:|---:|---:|---|"]
    for m in order:
        num, name = m.split(" - ", 1)
        used = "no" if m in DROPPED_2015 else "yes"
        if m in BY_PLACE:
            c, a = f"by place: {BY_PLACE[m]}", ""
        else:
            c, a = f"{got[m]} ({100 * got[m] / want[m]:.0f} %)", f"{hit[m]}/{artists[m]}"
        lines.append(f"| {num} | {name} | {used} | {want[m]} | {c} | {a} | {WIKIART.get(m, '-')} |")
    text = "\n".join(lines) + "\n"
    (ROOT / "data_manifest/coverage_by_movement.md").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
