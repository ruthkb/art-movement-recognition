"""Where the sky and the vegetation are in 11 thousand works, and their colours -> data/atlas/elements/measure/

    python -I scripts/atlas/elements/measure.py prepare      picks the works, learns the classifier (scikit-learn, pyarrow)
    python -I scripts/atlas/elements/measure.py run [n]      measures them (torch, transformers, pyarrow); n: stop after n

At most 10 works of an artist, taken at random among the dated paintings that count for colour: the
averages give every artist the same weight, so more works of a prolific one would change little. The
classifier is the --grey one of regions.py: it looks for the region without seeing its colours.

run may be stopped at any moment and started again: it goes on where it stopped. It writes part_*.npz,
200 works each: id; sky and vegetation, the probability in each of the 28 x 28 squares (0 to 255); and
lab, the mean OKLab colour of each square. The cut is chosen afterwards, without measuring again.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3])]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import regions  # noqa: E402
import segment  # noqa: E402
from common.oklab import from_srgb  # noqa: E402

OUT, CELLS, PER_ARTIST, PART = segment.OUT / "measure", regions.CELLS, 10, 200


def prepare():
    import pyarrow.parquet as pq
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [r for r in pq.read_table(segment.ATLAS / "works.parquet").to_pylist()
            if r["movement"] and r["artist"] and r["year"] and r["medium"] in ("painting", "")
            and not (r["grey"] or r["framed"] or r["left_out"] or r["cut_title"]) and not r["movement"].startswith(("1 -", "2 -", "28 -"))]
    rng, count, ids = np.random.default_rng(2015), {}, []
    for k in rng.permutation(len(rows)):
        a = rows[k]["artist"]
        if count.setdefault(a, 0) < PER_ARTIST:
            count[a] += 1
            ids.append(rows[k]["id"])
    (OUT / "ids.json").write_text(json.dumps(ids))
    print(len(ids), "works,", len(count), "artists,", sum(i.startswith("w") for i in ids), "from WikiArt")

    names = {int(k): v.split(",")[0].strip() for k, v in json.loads((segment.MODEL / "config.json").read_text(encoding="utf8"))["id2label"].items()}
    group = regions.groups(names)
    eye = {r["id"]: (r["sky"], r["vegetation"]) for r in csv.DictReader((segment.ROOT / "data_manifest/elements_pilot.csv").open(encoding="utf8"))}
    X, Y, none = [], [], []
    for name in ("twins", "pilot"):
        with np.load(segment.OUT / f"{name}_patches_grey.npz") as p, np.load(segment.OUT / f"{name}_masks.npz") as z:
            for i in json.loads((segment.OUT / f"{name}.json").read_text()):
                if i in eye:
                    if eye[i] == ("no", "no"):
                        none.append(p[i][rng.permutation(CELLS**2)[:200]].astype(np.float32))
                else:
                    y = regions.teacher(i, z, group)
                    X.append(p[i][y >= 0].astype(np.float32))
                    Y.append(y[y >= 0])
    f = regions.fit(np.concatenate(X), np.concatenate(Y), none)
    m = f.model
    assert isinstance(m, LinearDiscriminantAnalysis)
    np.savez(OUT / "classifier.npz", coef=m.coef_, intercept=m.intercept_, mean=f.mean, sd=f.sd)
    x = none[0]
    assert np.allclose(f(x), probability(x, np.load(OUT / "classifier.npz")), atol=1e-4)


def probability(x: np.ndarray, c) -> np.ndarray:
    s = (x - c["mean"]) / c["sd"] @ c["coef"].T + c["intercept"]
    s = np.exp(s - s.max(-1, keepdims=True))
    return s / s.sum(-1, keepdims=True)


def run(limit: int):
    import torch
    from transformers import SiglipVisionModel
    if sys.platform == "win32":  # the computer stays usable meanwhile
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)  # below normal
    torch.set_grad_enabled(False)
    c = dict(np.load(OUT / "classifier.npz"))
    done, parts = set(), sorted(OUT.glob("part_*.npz"))
    for p in parts:
        with np.load(p) as z:
            done |= set(z["id"].tolist())
    ids = [i for i in json.loads((OUT / "ids.json").read_text()) if i not in done]
    print(len(done), "done,", len(ids), "to go", flush=True)
    model = SiglipVisionModel.from_pretrained("google/siglip2-base-patch16-224").eval()
    rows, batch, n, number, t0 = [], [], 0, len(parts), time.time()

    def flush():
        x = torch.stack([torch.from_numpy(np.array(im.convert("L").convert("RGB").resize((448, 448), Image.BICUBIC))).permute(2, 0, 1).float() / 127.5 - 1 for _, im in batch])
        for (i, im), v in zip(batch, model(pixel_values=x, interpolate_pos_encoding=True).last_hidden_state.numpy()):
            lab = from_srgb(np.asarray(im.resize((CELLS * 4,) * 2, Image.BOX))).reshape(CELLS, 4, CELLS, 4, 3).mean((1, 3))
            p = (probability(v, c)[:, 1:] * 255).round().astype(np.uint8).reshape(CELLS, CELLS, 2)
            rows.append((i, p[..., 0], p[..., 1], lab.astype(np.float16)))
        batch.clear()

    def save():
        nonlocal number
        tmp = OUT / "saving.npz"
        np.savez_compressed(tmp, id=np.array([r[0] for r in rows]), **{k: np.stack([r[j] for r in rows]) for j, k in enumerate(("sky", "vegetation", "lab"), 1)})
        tmp.replace(OUT / f"part_{number:04d}.npz")
        number += 1
        rows.clear()
        print(f"{len(done) + n} works, {(time.time() - t0) / n:.1f} s each, {time.strftime('%H:%M')}", flush=True)

    for i, im in segment.pictures(ids):
        batch.append((i, im))
        n += 1
        if len(batch) == 4:
            flush()
        if len(rows) >= PART:
            save()
        if n == limit:
            break
    if batch:
        flush()
    if rows:
        save()
    print("finished" if n == len(ids) else "stopped", flush=True)


if __name__ == "__main__":
    prepare() if sys.argv[1] == "prepare" else run(int(sys.argv[2]) if len(sys.argv) > 2 else 0)
