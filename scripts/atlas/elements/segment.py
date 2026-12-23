"""Sky, vegetation and faces in a painting -> data/atlas/elements/<set>_{masks,faces}.npz

Regions come from OneFormer (Swin-tiny, trained on ADE20K photographs, MIT), kept in
data/models/oneformer_ade20k_swin_tiny; faces from Grounding DINO tiny, asked for "a face.". On paintings
OneFormer misses most skies, so it only teaches the classifier of regions.py. Grounding DINO took about
30 s a picture on a laptop without a graphics card, and was stopped after 8 works: skin is left for later.

    pilot   200 works with an open photo, spread over the movements, one per artist at most
    twins   60 works in both sources, in the open photo and in WikiArt's 256 x 256 copy (w...)

    python -I scripts/atlas/elements/segment.py list            writes pilot.json and twins.json (needs pyarrow)
    python -I scripts/atlas/elements/segment.py masks pilot     needs torch, transformers and pyarrow
    python -I scripts/atlas/elements/segment.py faces pilot

masks: per work the ADE20K class of each cell (uint8, a quarter of the input's side) and how sure the
model is. The classes for a picture on a wall are left out of the vote: everything here is a picture.
faces: boxes as shares of the width and height, with the score.
"""
from __future__ import annotations

import io
import json
import os
import sys
import time
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"  # the models are on disk already

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
ATLAS, OUT = ROOT / "data/atlas", ROOT / "data/atlas/elements"
MODEL = ROOT / "data/models/oneformer_ade20k_swin_tiny"
SIDE = 384  # short side of the input
PICTURE = ("painting, picture", "poster, posting", "crt screen", "screen", "bulletin board", "television", "mirror")


def lists():
    import pyarrow.parquet as pq
    rng, t = np.random.default_rng(2015), pq.read_table(ATLAS / "works.parquet").to_pylist()
    good = [r for r in t if r["movement"] and r["medium"] in ("painting", "") and not (r["grey"] or r["framed"] or r["left_out"] or r["cut_title"])]
    by = {}
    for k in rng.permutation(len(good)):
        r = good[k]
        if r["source"] != "wikiart":
            by.setdefault(r["movement"], []).append(r)
    out, used, turn = [], set(), 0
    while len(out) < 200:  # one more from every movement in turn
        for m in sorted(by):
            r = next((r for r in by[m] if (r["artist"] or r["id"]) not in used), None)
            if r and len(out) < 200:
                used.add(r["artist"] or r["id"])
                out.append(r["id"])
        turn += 1
    with np.load(ATLAS / "siglip_twins.npz") as z:
        ok = {r["id"] for r in good}
        pairs = [[a, b] for a, b in zip(z["open"].tolist(), z["wikiart"].tolist()) if a in ok]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pilot.json").write_text(json.dumps(out))
    (OUT / "twins.json").write_text(json.dumps([i for k in rng.permutation(len(pairs))[:60] for i in pairs[k]]))
    print(len(out), "works,", len({r["movement"] for r in good if r["id"] in out}), "movements")


def pictures(ids: list[str]):
    """(id, image), WikiArt's last."""
    import pyarrow.parquet as pq
    need = {i[1:] for i in ids if i.startswith("w")}
    for i in ids:
        if not i.startswith("w"):
            p = ROOT / f"data/images/{i}.jpg"
            with Image.open(p if p.exists() else ATLAS / f"images/{i}.jpg") as im:
                yield i, im.convert("RGB")
    for p in sorted((ROOT / "data/wikiart").glob("*.parquet")) if need else []:
        f = pq.ParquetFile(p)
        for g in range(f.num_row_groups):
            names = [x.rsplit(".", 1)[0] for x in f.read_row_group(g, columns=["filename"])["filename"].to_pylist()]
            hit = [k for k, x in enumerate(names) if x in need]
            if hit:
                col = f.read_row_group(g, columns=["image"])["image"]
                for k in hit:
                    yield "w" + names[k], Image.open(io.BytesIO(col[k].as_py()["bytes"])).convert("RGB")


def masks(ids: list[str]):
    import torch
    from transformers import CLIPTokenizer, OneFormerForUniversalSegmentation
    names = {int(k): v for k, v in json.loads((MODEL / "config.json").read_text(encoding="utf8"))["id2label"].items()}
    keep = torch.tensor([not names[k].startswith(PICTURE) for k in range(len(names))])
    model = OneFormerForUniversalSegmentation.from_pretrained(MODEL, use_safetensors=False).eval()  # torch loads tensors only
    task = CLIPTokenizer.from_pretrained(MODEL)(["the task is semantic"], padding="max_length", max_length=77, return_tensors="pt").input_ids
    mean, sd = torch.tensor([0.485, 0.456, 0.406])[:, None, None], torch.tensor([0.229, 0.224, 0.225])[:, None, None]
    for i, im in pictures(ids):
        r = SIDE / min(im.size)
        size = [min(round(v * r / 32) * 32, 1024) for v in im.size]
        x = torch.from_numpy(np.array(im.resize(size, Image.BICUBIC))).permute(2, 0, 1).float() / 255
        o = model(pixel_values=((x - mean) / sd)[None], task_inputs=task)
        p = o.class_queries_logits[0].softmax(-1)[:, :-1] * keep
        y = torch.einsum("qc,qhw->chw", p, o.masks_queries_logits[0].sigmoid())
        top = y.max(0)
        yield i, {"class_" + i: top.indices.numpy().astype(np.uint8),
                  "sure_" + i: (top.values / y.sum(0).clamp(min=1e-6)).numpy().astype(np.float16)}


def faces(ids: list[str]):
    import torch
    from transformers import AutoProcessor, GroundingDinoForObjectDetection
    name = "IDEA-Research/grounding-dino-tiny"
    proc, model = AutoProcessor.from_pretrained(name), GroundingDinoForObjectDetection.from_pretrained(name).eval()
    for i, im in pictures(ids):
        x = proc(images=im, text="a face.", return_tensors="pt", size={"shortest_edge": 480, "longest_edge": 900})
        r = proc.post_process_grounded_object_detection(model(**x), x.input_ids, threshold=0.25, text_threshold=0.2)[0]
        yield i, {"box_" + i: np.hstack([r["boxes"].numpy(), r["scores"].numpy()[:, None]]).astype(np.float32).reshape(-1, 5)}


def main():
    if sys.argv[1] == "list":
        lists()
        return
    import torch
    torch.set_grad_enabled(False)
    torch.set_num_threads(int(os.environ.get("THREADS", 6)))
    kind, name, t0 = sys.argv[1], sys.argv[2], time.time()
    ids = json.loads((OUT / f"{name}.json").read_text())
    f, out = OUT / f"{name}_{kind}.npz", {}
    if f.exists():
        with np.load(f) as z:
            out = dict(z)
    done = {k.split("_", 1)[1] for k in out}
    todo, n = [i for i in ids if i not in done], 0

    def save():
        tmp = f.with_suffix(".tmp")
        with open(tmp, "wb") as h:
            np.savez_compressed(h, **out)
        tmp.replace(f)

    for n, (_, x) in enumerate({"masks": masks, "faces": faces}[kind](todo), 1):
        out |= x
        if n % 20 == 0:  # it can be stopped and run again
            save()
            print(f"  {n}/{len(todo)}, {(time.time() - t0) / n:.1f} s each", flush=True)
    save()
    print(f"{name} {kind}: {n} pictures, {(time.time() - t0) / max(n, 1):.1f} s each", flush=True)


if __name__ == "__main__":
    main()
