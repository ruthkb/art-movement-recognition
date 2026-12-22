"""Download thumbnails of the works in works_wikidata.jsonl into data/atlas/images/ (git-ignored).

The address follows from the file name (Commons folders are the MD5 of it), so this does not
wait for the licence look-up of fetch_open_manifest.py.

500 px from the Commons thumbnail host, within Wikimedia's robot policy: at most two connections,
standard sizes only. The pace adapts: a 429 answer pauses both connections for the time asked and
slows them down; long stretches without one speed them up a little. Resumable.
Files that are not a readable image are discarded and listed as failed. The order is shuffled
with a fixed seed, so if --max-gb is reached every movement is cut by about the same share.
When the original is narrower than 500 px, the next standard widths are tried (330, 250).

    python -I scripts/atlas/fetch_open_images.py [--max-gb 2.8]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import random
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/atlas"))
from common.http import UA  # noqa: E402
from fetch_open_manifest import new_files  # noqa: E402

OUT = ROOT / "data/atlas/images"


def thumb(file: str, width: int) -> str:
    name = file.split(":", 1)[1].replace(" ", "_")
    name = name[:1].upper() + name[1:]
    h, q = hashlib.md5(name.encode("utf8")).hexdigest(), urllib.parse.quote(name)
    pre, post = ("lossy-page1-", ".jpg") if name.lower().endswith((".tif", ".tiff")) else ("", "")
    return f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{h[0]}/{h[:2]}/{q}/{pre}{width}px-{q}{post}"


class Pace:
    """One clock for all connections: seconds between requests, stretched by each 429."""

    def __init__(self, gap=0.7, low=0.35, high=6.0):
        self.gap, self.low, self.high = gap, low, high
        self.next, self.good, self.lock, self.refused = time.time(), 0, threading.Lock(), 0

    def wait(self):
        with self.lock:
            at = self.next = max(self.next + self.gap, time.time())
        time.sleep(max(0.0, at - time.time()))

    def ok(self):
        with self.lock:
            self.good += 1
            if self.good % 200 == 0:
                self.gap = max(self.low, self.gap * 0.9)

    def slow(self, retry_after: float):
        with self.lock:
            until = time.time() + max(retry_after, 5)
            if until > self.next + 2:  # two refusals for the same moment count once
                self.gap, self.refused = min(self.high, self.gap * 1.4), self.refused + 1
            self.next, self.good = max(self.next, until), 0


PACE = Pace()


def get(url: str) -> bytes | None:
    """The file, or None when the host has no such file or size."""
    err: Exception | None = None
    for k in range(12):
        PACE.wait()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                data = r.read()
            PACE.ok()
            return data
        except urllib.error.HTTPError as e:
            err = e
            if e.code == 429:
                PACE.slow(float(e.headers.get("Retry-After") or 5))
            elif e.code in (400, 404, 410, 414):
                return None
            elif k >= 3:
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = e
            time.sleep(5 * (k + 1))
    raise RuntimeError(f"giving up: {err}")


def image(file: str) -> bytes:
    for width in (500, 330, 250):
        data = get(thumb(file, width))
        if data is not None:
            return data
    raise FileNotFoundError("no thumbnail")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-gb", type=float, default=2.8)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [(i, f) for i, f, _, _ in new_files()
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"))]
    random.Random(2015).shuffle(rows)
    todo = [x for x in rows if not (OUT / f"{x[0]}.jpg").exists()]
    total = sum(p.stat().st_size for p in OUT.glob("*.jpg"))
    print(f"{len(rows)} listed, {len(todo)} to fetch, {total / 1e9:.2f} GB on disk", flush=True)
    lock, stop, failed, n, t0 = threading.Lock(), threading.Event(), [], 0, time.time()

    def one(x):
        nonlocal total, n
        if stop.is_set():
            return
        i, file = x
        try:
            data = image(file)
            with Image.open(io.BytesIO(data)) as im:
                im.load()
        except Exception as e:  # noqa: BLE001
            with lock:
                failed.append((i, f"{type(e).__name__}: {e}"[:140]))
            return
        tmp = OUT / f"{i}.part"
        tmp.write_bytes(data)
        tmp.replace(OUT / f"{i}.jpg")
        with lock:
            total += len(data)
            n += 1
            if n % 500 == 0:
                print(f"  {n}/{len(todo)}  {total / 1e9:.2f} GB  {(time.time() - t0) / 60:.0f} min  "
                      f"one per {PACE.gap:.2f} s, {PACE.refused} refusals", flush=True)
            if total > a.max_gb * 1e9:
                stop.set()

    with ThreadPoolExecutor(2) as ex:
        list(ex.map(one, todo))
    with open(OUT.parent / "open_failed.csv", "w", newline="", encoding="utf8") as f:
        csv.writer(f).writerows([("id", "error"), *failed])
    print(f"done: {n} fetched, {len(failed)} failed, {total / 1e9:.2f} GB on disk, {(time.time() - t0) / 60:.0f} min"
          + ("  (stopped at --max-gb)" if stop.is_set() else ""))


if __name__ == "__main__":
    main()
