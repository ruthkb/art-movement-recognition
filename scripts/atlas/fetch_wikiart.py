"""Download the compact WikiArt mirror (103,250 works, 256 x 256, 1.7 GB) into data/wikiart/.

https://huggingface.co/datasets/Artificio/WikiArt has no licence of its own, and WikiArt images
include works still in copyright. They are used here for non-commercial analysis on this
computer only: the files stay git-ignored and the Atlas never publishes them, only numbers
measured from them, with the title, artist and year.

Pinned to one revision, resumable, and each file is checked against its SHA-256.

    python -I scripts/atlas/fetch_wikiart.py
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/wikiart"
BASE = "https://huggingface.co/datasets/Artificio/WikiArt/resolve/b9190341f1939b12ce99c0b3120590e9d24033dc/data/"
FILES = {
    "train-00000-of-00004-3c65976b59bc0ab4.parquet": "588ba3c572dce7d98086791d577aea7c46c8c823776b9fee2caf1cd17aea6625",
    "train-00001-of-00004-441bd829579dead0.parquet": "df295e65659a145f43af17b2f700756991a34908fb46d049ba73315f5d7bd3a8",
    "train-00002-of-00004-7b0bbb36fb350222.parquet": "fdac371a10862daa7bf822f1194aa6b7e74bb76bd0449f5088324ac69222986b",
    "train-00003-of-00004-971fec8ddd44fece.parquet": "c3de73454545c24790f72e681c858eb2b0b7962ad5bc9a7e57dd6b06e8cd7a19",
}


def get(item) -> bool:
    name, want = item
    dst = OUT / name
    if not dst.exists():
        part = OUT / (name + ".part")
        r = subprocess.run(["curl", "-sSfL", "--retry", "8", "--retry-all-errors", "-C", "-", "-o", str(part), BASE + name])
        if r.returncode:
            print(name, "curl exit", r.returncode, flush=True)
            return False
        part.replace(dst)
    with open(dst, "rb") as f:
        ok = hashlib.file_digest(f, "sha256").hexdigest() == want
    print(name, f"{dst.stat().st_size / 1e6:.0f} MB", "sha256 ok" if ok else "SHA-256 MISMATCH", flush=True)
    return ok


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        sys.exit(0 if all(list(ex.map(get, FILES.items()))) else 1)
