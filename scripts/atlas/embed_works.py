"""SigLIP 2 embedding of the Atlas works that do not have one yet -> data/atlas/siglip_parts/*.npz

The 2026 comparison set already has its own (modern/embed.py, data/features/siglip2.npz). This
does the rest of works.parquet, with the same model and the same preparation of the image, in
order of use: paintings of the 29 movements, then their other works, then works outside the 29.

It takes many hours without a GPU, so it is made to be stopped: each part (up to 512 works) is
saved on its own and skipped the next time. It loads only the image half of the model (0.4 GB
instead of 1.5), runs at low priority, waits while the laptop is on battery, and keeps Windows
from going to sleep while it is working.

Needs torch and transformers (modern/requirements.txt) and pyarrow.

    python -I scripts/atlas/embed_works.py [--hours 9] [--threads 4] [--batch 16]
    python -I scripts/atlas/embed_works.py --check 64     compares with the embeddings we have
    python -I scripts/atlas/embed_works.py --twins 1000   WikiArt's photo of works we keep in an open one
                                                          -> data/atlas/siglip_twins.npz

The twins measure how much an embedding depends on where the photo comes from: build_galaxy.py.
"""
from __future__ import annotations

import argparse
import ctypes
import io
import os
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"  # the model is on disk already

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ATLAS, PARTS = ROOT / "data/atlas", ROOT / "data/atlas/siglip_parts"
MODEL = "google/siglip2-base-patch16-224"
CHUNK = 512


class Power(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("percent", ctypes.c_byte),
                ("saver", ctypes.c_byte), ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]


def on_battery() -> bool:
    if os.name != "nt":
        return False
    p = Power()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p))
    return p.ac == 0


def awake(on: bool):
    if os.name == "nt":  # ES_CONTINUOUS, plus ES_SYSTEM_REQUIRED while working; no setting is changed
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x1 if on else 0))


def low_priority():
    if os.name == "nt":
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)  # below normal


def jobs(have: set[str]) -> list[tuple]:
    """(rank, name, source, where, ids), in the order to run."""
    t = pq.read_table(ATLAS / "works.parquet", columns=["id", "source", "movement", "medium", "grey", "left_out"]).to_pylist()
    rank = {}
    for r in t:
        if r["id"] in have or r["left_out"]:
            continue
        painting = r["medium"] in ("painting", "") and not r["grey"]
        rank[r["id"]] = (r["source"], 2 if not r["movement"] else 0 if painting else 1)
    rng, out = np.random.default_rng(2015), []
    for k in range(3):
        for s, folder in (("base", ROOT / "data/images"), ("open", ATLAS / "images")):
            ids = sorted(i for i, v in rank.items() if v == (s, k))
            ids = [ids[j] for j in rng.permutation(len(ids))]
            out += [(k, f"{k}_{s}_{c // CHUNK:04d}", folder, None, ids[c:c + CHUNK]) for c in range(0, len(ids), CHUNK)]
        for f, p in enumerate(sorted((ROOT / "data/wikiart").glob("*.parquet"))):
            q = pq.ParquetFile(p)
            for g in range(q.num_row_groups):
                names = q.read_row_group(g, columns=["filename"])["filename"].to_pylist()
                rows = [j for j, n in enumerate(names) if rank.get("w" + n.rsplit(".", 1)[0]) == ("wikiart", k)]
                for c in range(0, len(rows), CHUNK):
                    part = rows[c:c + CHUNK]
                    out.append((k, f"{k}_wikiart_{f}_{g:03d}_{c // CHUNK}", p, (g, part), ["w" + names[j].rsplit(".", 1)[0] for j in part]))
    # shuffled within each rank: a run that stops half-way leaves a fair sample of movements and sources
    order = rng.permutation(len(out))
    return sorted((out[i] for i in order), key=lambda j: j[0])


def images(where, pick, ids):
    if pick is None:
        for i in ids:
            yield i, where / f"{i}.jpg"
    else:
        col = pq.ParquetFile(where).read_row_group(pick[0], columns=["image"])["image"]
        for i, j in zip(ids, pick[1]):
            yield i, io.BytesIO(col[j].as_py()["bytes"])


class Eye:
    def __init__(self, threads: int):
        import torch
        from transformers import AutoImageProcessor, SiglipVisionModel
        torch.set_grad_enabled(False)
        torch.set_num_threads(threads)
        self.torch = torch
        self.proc = AutoImageProcessor.from_pretrained(MODEL)
        self.model = SiglipVisionModel.from_pretrained(MODEL).eval()

    def __call__(self, ims: list) -> np.ndarray:
        f = self.model(**self.proc(images=ims, return_tensors="pt")).pooler_output
        return (f / f.norm(dim=-1, keepdim=True)).numpy().astype(np.float32)


def check(eye: Eye, n: int, batch: int):
    with np.load(ROOT / "data/features/siglip2.npz") as z:
        ids, emb = z["id"], z["emb"]
    pick = np.random.default_rng(1).permutation(len(ids))[:n]
    t0, new = time.time(), []
    for k in range(0, n, batch):
        new.append(eye([Image.open(ROOT / "data/images" / f"{ids[i]}.jpg").convert("RGB") for i in pick[k:k + batch]]))
    cos = (np.concatenate(new) * emb[pick]).sum(1)
    print(f"{n} images: cosine with the stored embedding min {cos.min():.6f}, {1000 * (time.time() - t0) / n:.0f} ms/image")


def twins(eye: Eye, n: int, batch: int):
    """The same work in both sources, checked by verify_duplicates.py: n pairs at random."""
    with np.load(ATLAS / "repeats.npz") as z:
        ids, i, j = z["id"], z["i"][z["same"]], z["j"][z["same"]]
    kept = {r["id"] for r in pq.read_table(ATLAS / "works.parquet", columns=["id", "left_out", "framed", "grey", "source"]).to_pylist()
            if r["source"] != "wikiart" and not (r["left_out"] or r["framed"] or r["grey"])}
    twin = {}  # WikiArt's name -> the open work
    for a, b in zip(ids[i].tolist(), ids[j].tolist()):
        for x, y in ((a, b), (b, a)):
            if x in kept and y.startswith("w"):
                twin[y] = x
    names = sorted(twin)
    want = {names[k] for k in np.random.default_rng(2015).permutation(len(names))[:n]}
    print(f"{len(names)} works in both, {len(want)} used", flush=True)
    out_id, out, held, t0 = [], [], [], time.time()

    def flush():
        if held:
            out.append(eye([x for _, x in held]))
            out_id.extend(w for w, _ in held)
            held.clear()

    for p in sorted((ROOT / "data/wikiart").glob("*.parquet")):
        q = pq.ParquetFile(p)
        for g in range(q.num_row_groups):
            at = ["w" + x.rsplit(".", 1)[0] for x in q.read_row_group(g, columns=["filename"])["filename"].to_pylist()]
            rows = [k for k, x in enumerate(at) if x in want]
            for w, src in images(p, (g, rows), [at[k] for k in rows]) if rows else ():
                with Image.open(src) as im:
                    held.append((w, im.convert("RGB")))
                if len(held) == batch:
                    flush()
    flush()
    np.savez(ATLAS / "siglip_twins.npz", wikiart=np.array(out_id), open=np.array([twin[w] for w in out_id]), emb=np.concatenate(out))
    print(f"{len(out_id)} twins, {time.time() - t0:.0f} s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=0, help="stop after this long (0: run to the end)")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--parts", type=int, default=0, help="stop after this many parts, for a test")
    ap.add_argument("--check", type=int, default=0)
    ap.add_argument("--twins", type=int, default=0)
    a = ap.parse_args()
    low_priority()
    if a.check:
        check(Eye(a.threads), a.check, a.batch)
        return
    if a.twins:
        twins(Eye(a.threads), a.twins, a.batch)
        return
    with np.load(ROOT / "data/features/siglip2.npz") as z:
        have = set(z["id"].tolist())
    todo = jobs(have)
    total = sum(len(j[4]) for j in todo)
    PARTS.mkdir(parents=True, exist_ok=True)
    done_ids = set()
    for p in PARTS.glob("*.npz"):
        with np.load(p) as z:
            done_ids.update(z["id"].tolist())
    print(f"{total} works to embed, {len(done_ids)} done; paintings of the 29: {sum(len(j[4]) for j in todo if j[0] == 0)}", flush=True)
    eye, t0, busy, n, made = Eye(a.threads), time.time(), 0.0, 0, 0
    try:
        for _, name, where, pick, ids in todo:
            if all(i in done_ids for i in ids):
                continue
            if (a.hours and time.time() - t0 > a.hours * 3600) or (a.parts and made >= a.parts):
                break
            while on_battery():
                awake(False)
                print("  on battery: waiting", flush=True)
                time.sleep(120)
            awake(True)
            t1, out_id, out, held = time.time(), [], [], []
            for i, src in images(where, pick, ids):
                if i in done_ids:
                    continue
                try:
                    with Image.open(src) as im:
                        held.append((i, im.convert("RGB")))
                except Exception as e:  # noqa: BLE001
                    print(f"  skipped {i}: {type(e).__name__}", flush=True)
                if len(held) == a.batch:
                    out.append(eye([x for _, x in held])), out_id.extend(i for i, _ in held)
                    held = []
            if held:
                out.append(eye([x for _, x in held])), out_id.extend(i for i, _ in held)
            if not out:
                continue
            tmp = PARTS / f"{name}.tmp"
            stamp = f"_{int(time.time())}" if (PARTS / f"{name}.npz").exists() else ""  # never over an earlier part
            with open(tmp, "wb") as f:
                np.savez(f, id=np.array(out_id), emb=np.concatenate(out))
            tmp.rename(PARTS / f"{name}{stamp}.npz")  # a part is there whole or not at all
            done_ids.update(out_id)
            busy, n, made = busy + time.time() - t1, n + len(out_id), made + 1
            left = total - len(done_ids)
            print(f"  {time.strftime('%d/%m %H:%M')}  {len(done_ids)}/{total}  {1000 * busy / n:.0f} ms/work, {left * busy / n / 3600:.1f} h left", flush=True)
    finally:
        awake(False)
    print(f"stopped: {len(done_ids)}/{total} done", flush=True)


if __name__ == "__main__":
    main()
