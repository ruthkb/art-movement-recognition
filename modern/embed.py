"""SigLIP 2 image embeddings for every image in data_manifest/split.csv, plus the prompt
embeddings for zero-shot -> data/features/siglip2.npz.

Needs torch and transformers (see modern/requirements.txt); the rest of the repo does not.

    python -I modern/embed.py [--batch 32]
"""
from __future__ import annotations

import argparse
import csv
import gc
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.movements import ENGLISH, order, prompts  # noqa: E402

MODEL = "google/siglip2-base-patch16-224"
CHUNK = 512


def features(out):
    """transformers returns a tensor (v4) or a ModelOutput (v5) from get_*_features."""
    return out.pooler_output if hasattr(out, "pooler_output") else out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--threads", type=int, default=0, help="torch CPU threads (0 = default)")
    a = ap.parse_args()
    import torch
    from transformers import AutoModel, AutoProcessor
    torch.set_grad_enabled(False)
    if a.threads:
        torch.set_num_threads(a.threads)
    proc = AutoProcessor.from_pretrained(MODEL)
    model = AutoModel.from_pretrained(MODEL).eval()

    rows = list(csv.DictReader(open(ROOT / "data_manifest/split.csv", encoding="utf8")))
    movements = sorted({r["movement_2015"] for r in rows}, key=order)
    texts = [p for m in movements for p in prompts(m)]
    owner = [m for m in movements for _ in prompts(m)]
    tin = proc(text=[t.lower() for t in texts], padding="max_length", max_length=64, return_tensors="pt")
    temb = features(model.get_text_features(**tin))
    temb = (temb / temb.norm(dim=-1, keepdim=True)).numpy()
    logit_scale, logit_bias = float(model.logit_scale.exp()), float(model.logit_bias)
    # The text tower (256k-token vocabulary, ~0.8 GB) is not needed for the images: free it.
    del model.text_model, tin
    gc.collect()

    # Resumable: every CHUNK images are saved to data/features/siglip2_parts/ and skipped on a re-run.
    parts = ROOT / "data/features/siglip2_parts"
    parts.mkdir(parents=True, exist_ok=True)
    embs, spent, timed = [], 0.0, 0
    for c in range(0, len(rows), CHUNK):
        part = parts / f"{c:06d}.npz"
        ids = [r["id"] for r in rows[c:c + CHUNK]]
        if part.exists() and np.load(part)["id"].tolist() == ids:
            embs.append(np.load(part)["emb"])
            continue
        t0, chunk = time.time(), []
        for k in range(0, len(ids), a.batch):
            imgs = [Image.open(ROOT / "data/images" / f"{i}.jpg").convert("RGB") for i in ids[k:k + a.batch]]
            f = features(model.get_image_features(**proc(images=imgs, return_tensors="pt")))
            chunk.append((f / f.norm(dim=-1, keepdim=True)).numpy())
        chunk = np.concatenate(chunk).astype(np.float32)
        np.savez(part, id=np.array(ids), emb=chunk)
        embs.append(chunk)
        spent, timed = spent + time.time() - t0, timed + len(ids)
        print(f"  {c + len(ids)}/{len(rows)}  {1000 * spent / timed:.0f} ms/image", flush=True)
    secs = spent / timed if timed else float("nan")
    out = ROOT / "data/features/siglip2.npz"
    np.savez_compressed(out, id=np.array([r["id"] for r in rows]), emb=np.concatenate(embs).astype(np.float32),
                        text_emb=temb.astype(np.float32), text=np.array(texts), text_owner=np.array(owner),
                        logit_scale=logit_scale, logit_bias=logit_bias,
                        seconds_per_image=secs)
    print(f"wrote {out}: {len(rows)} images, {1000 * secs:.0f} ms/image, "
          f"{len(movements)} movements ({', '.join(ENGLISH[m] for m in movements)})")


if __name__ == "__main__":
    main()
