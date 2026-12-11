"""Download the images listed in data_manifest/images.csv into data/images/ (git-ignored).

Thumbnails only (500 px from Commons, "web-large" from the Met), a few at a time, with
retries that honour Retry-After. Resumable: files already on disk are skipped.
Stops if the folder grows past --max-gb.

    python -I scripts/fetch_images.py [--workers 4] [--max-gb 1.6] [--min-per-movement 200]

Movements with fewer manifest rows than --min-per-movement are skipped (extract_features
drops them anyway). The order is shuffled with a fixed seed, so if the size cap is hit
every movement is cut by about the same share.

Images that Commons serves only as originals (already 500 px wide or less, ~5 % of the
manifest) would come from upload.wikimedia.org, which rate-limits scripts much harder than
the thumbnail host. They are fetched from the thumbnail host instead, at the largest
standard width below the original (330 or 250 px; every image is resized to 512 x 512
before the descriptors anyway). The few narrower than 250 px stay on upload.wikimedia.org. Those are fetched in a second pass, one at a time with a pause, and the pass
honours short Retry-After pauses but stops at a long one (a temporary block) instead of
retrying. Run the script again later to resume.
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.http import UA, fetch  # noqa: E402

OUT = ROOT / "data/images"


def as_thumb(url: str, width: int) -> str:
    """upload.wikimedia.org original -> thumb.wikimedia.org thumbnail at a standard width."""
    path = url.split("?")[0].split("/wikipedia/commons/", 1)[1]  # e.g. 2/23/Name.jpg
    return f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{path}/{width}px-{path.rsplit('/', 1)[1]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-gb", type=float, default=1.6)
    ap.add_argument("--min-per-movement", type=int, default=200)
    ap.add_argument("--originals-delay", type=float, default=3.0)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(ROOT / "data_manifest/images.csv", encoding="utf8")))
    size = Counter(r["movement_2015"] for r in rows)
    skipped = sorted(m for m, k in size.items() if k < a.min_per_movement)
    if skipped:
        print("skipped (too few images):", ", ".join(f"{m} ({size[m]})" for m in skipped))
    rows = [r for r in rows if size[r["movement_2015"]] >= a.min_per_movement]
    random.Random(2015).shuffle(rows)
    todo = [r for r in rows if not (OUT / f"{r['id']}.jpg").exists()]
    for r in todo:
        if "upload.wikimedia.org" in r["image_url"] and int(r["width"] or 0) >= 250:
            r["image_url"] = as_thumb(r["image_url"], 330 if int(r["width"]) >= 330 else 250)
    originals = [r for r in todo if "upload.wikimedia.org" in r["image_url"]]
    todo = [r for r in todo if "upload.wikimedia.org" not in r["image_url"]]
    total = sum(p.stat().st_size for p in OUT.glob("*.jpg"))
    print(f"{len(rows)} in manifest, {len(rows) - len(todo) - len(originals)} on disk, "
          f"{len(todo)} thumbnails + {len(originals)} originals to fetch", flush=True)
    lock, failed, n, stop = threading.Lock(), [], 0, threading.Event()

    def one(r):
        nonlocal total, n
        if stop.is_set():
            return
        try:
            data = fetch(r["image_url"], tries=5, timeout=60)
        except Exception as e:  # noqa: BLE001
            with lock:
                failed.append((r["id"], str(e)[:120]))
            return
        tmp = OUT / f"{r['id']}.part"
        tmp.write_bytes(data)
        tmp.replace(OUT / f"{r['id']}.jpg")  # name only; extract_features opens it with PIL
        with lock:
            total += len(data)
            n += 1
            if n % 500 == 0:
                print(f"  {n}/{len(todo)}  {total / 1e9:.2f} GB", flush=True)
            if total > a.max_gb * 1e9:
                stop.set()
        time.sleep(0.25)

    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        for f in as_completed([ex.submit(one, r) for r in todo]):
            f.result()
    n_orig, limited = 0, ""
    for r in originals:
        if stop.is_set():
            break
        req = urllib.request.Request(r["image_url"], headers=UA)
        data = None
        for _ in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as h:
                    data = h.read()
                break
            except urllib.error.HTTPError as e:
                wait = int(e.headers.get("Retry-After") or 0) if e.code == 429 else -1
                if 0 <= wait <= 10:  # short pause asked for: honour it and try again
                    time.sleep(max(wait, 1) * 2)
                    continue
                if e.code == 429:
                    limited = str(wait)
                else:
                    failed.append((r["id"], f"HTTP {e.code}"))
                break
            except Exception as e:  # noqa: BLE001
                failed.append((r["id"], str(e)[:120]))
                break
        if limited:
            break
        if data is None:
            continue
        (OUT / f"{r['id']}.jpg").write_bytes(data)
        total += len(data)
        n_orig += 1
        time.sleep(a.originals_delay)
    print(f"originals: {n_orig} of {len(originals)} fetched"
          + (f"; stopped at HTTP 429 (Retry-After {limited} s), run again later" if limited else ""))
    with open(OUT / "_failed.csv", "w", newline="", encoding="utf8") as f:
        csv.writer(f).writerows([("id", "error"), *failed])
    print(f"done: {n} fetched, {len(failed)} failed, {total / 1e9:.2f} GB on disk, "
          f"{(time.time() - t0) / 60:.0f} min{'  (stopped at --max-gb)' if stop.is_set() else ''}")


if __name__ == "__main__":
    main()
