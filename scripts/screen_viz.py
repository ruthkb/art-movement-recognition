"""Find the photos whose colour is not the work's: the work on a gallery wall, in a room, with
people in front of it. SigLIP 2 zero-shot on the saved image embeddings (data/features/siglip2.npz).

Stage 1 of 2: zero-shot scores per kind (wall or room, people, photo of a place, text, frame)
to data/screen/scores.npz. Stage 2, scripts/screen_viz_fit.py, trains a linear classifier on
hand-labelled borderline images plus the clear cases from these scores, and writes
data_manifest/viz_exclude.csv. The colour visualizations leave those images out; the
classification does not (it uses every image, as in 2015).

For prehistory, antiquity and graffiti a wall, a rock face or lettering is the work itself, so there only
people count.

    set HF_HUB_OFFLINE=1
    python -I scripts/screen_viz.py [--threshold 0.4] [--sheets]    (needs torch + transformers)
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from common.movements import ENGLISH, order  # noqa: E402

MODEL = "google/siglip2-base-patch16-224"
CLEAN = [
    "a flat reproduction of a painting filling the whole picture",
    "a scan of an artwork, cropped to its edges",
    "a painted portrait of a person",
    "a painting of a group of people",
    "an engraving or drawing of a person",
    "a painting of a landscape",
    "a realistic oil painting of a city street",
    "a realistic oil painting of the sea",
    "a black and white etching of a landscape",
    "a black and white reproduction of a painting",
    "a close-up detail of a painted face",
    "a realistic painting of a snowy landscape",
    "a painting of a man walking with a dog",
    "a photograph of a rock painting",
    "a photograph of an ancient object on a plain background",
    "a photograph of graffiti on a wall",
    "a photograph of a street mural",
]
WALL = [
    "a photograph of a painting hanging on a gallery wall, with the wall around it",
    "a photograph of an exhibition room in a museum",
    "a photograph of several paintings displayed on a wall",
    "a photograph of a church interior",
    "a photograph of a sculpture in a gallery",
]
PEOPLE = [
    "a snapshot of museum visitors looking at art",
    "a snapshot of real people standing in a street",
    "a snapshot of a person posing in front of a wall",
    "a snapshot of a crowd at a demonstration",
    "a close-up photograph of a man's face",
    "a snapshot of young people posing for a photo",
    "a snapshot of a dancer performing in the street",
]
TEXT = [
    "a sign or plaque with text",
    "a museum label with text",
    "a handwritten letter",
    "a page of a manuscript with handwriting",
]
PHOTO = [
    "a real photograph of a landscape, not a painting",
    "a real photograph of a building",
    "a tourist snapshot",
]
FRAME = [
    "a painting in an ornate gold frame",
    "a framed painting on a white background",
]
WALL_IS_WORK = {"1 - Pre_historia", "2 - Antiga", "28 - Grafite"}


def text_embeddings(texts):
    import torch
    from transformers import AutoModel, AutoProcessor
    torch.set_grad_enabled(False)
    proc = AutoProcessor.from_pretrained(MODEL)
    model = AutoModel.from_pretrained(MODEL).eval()
    tin = proc(text=[t.lower() for t in texts], padding="max_length", max_length=64, return_tensors="pt")
    out = model.get_text_features(**tin)
    t = out.pooler_output if hasattr(out, "pooler_output") else out
    return (t / t.norm(dim=-1, keepdim=True)).numpy(), float(model.logit_scale.exp())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=0.4)
    ap.add_argument("--sheets", action="store_true", help="contact sheets in data/screen/ for checking")
    ap.add_argument("--reasons", nargs="+", default=["wall or room", "people", "photo of a place", "text"],
                    help="which kinds to leave out (also: frame)")
    a = ap.parse_args()
    texts = CLEAN + WALL + PEOPLE + PHOTO + TEXT + FRAME
    temb, scale = text_embeddings(texts)
    with np.load(ROOT / "data/features/siglip2.npz") as z:
        ids, emb = z["id"], z["emb"]
    emb = emb / np.linalg.norm(emb, axis=1, keepdims=True)
    label = {r["id"]: r["movement_2015"] for r in csv.DictReader(open(ROOT / "data_manifest/images.csv", encoding="utf8"))}
    logits = scale * emb @ temb.T
    p = np.exp(logits - logits.max(1, keepdims=True))
    p /= p.sum(1, keepdims=True)
    groups, k0 = {}, len(CLEAN)
    for name, g in (("wall or room", WALL), ("people", PEOPLE), ("photo of a place", PHOTO), ("text", TEXT), ("frame", FRAME)):
        groups[name] = p[:, k0:k0 + len(g)].sum(1)
        k0 += len(g)
    mov = np.array([label[i] for i in ids])
    for name in ("wall or room", "photo of a place", "text"):
        groups[name] = np.where(np.isin(mov, list(WALL_IS_WORK)), 0.0, groups[name])
    names = [n for n in groups if n in a.reasons]
    stack = np.stack([groups[n] for n in names], 1)
    score, reason = stack.max(1), np.array(names)[stack.argmax(1)]
    np.savez(ROOT / "data/screen/scores.npz", id=ids, movement=mov, **{n.replace(" ", "_"): v for n, v in groups.items()})
    out = score >= a.threshold
    print(f"zero-shot alone would leave out {out.sum()} of {len(ids)} images (threshold {a.threshold})")
    for m in sorted(set(mov), key=order):
        k = mov == m
        per = ", ".join(f"{n} {(out & k & (reason == n)).sum()}" for n in names)
        print(f"  {ENGLISH[m]:22s} {out[k].sum():4d} of {k.sum():5d}  ({per})")
    for n, g in groups.items():
        print(f"  all, {n} >= {a.threshold}: {(g >= a.threshold).sum()}")
    if a.sheets:
        sheets(ids, score, reason, a.threshold)


def sheets(ids, score, reason, thr):
    from PIL import Image, ImageDraw
    T = 140
    bands = [("excluded_top", np.argsort(-score)[:48]),
             ("excluded_border", np.where((score >= thr) & (score < thr + 0.1))[0]),
             ("kept_border", np.where((score < thr) & (score >= thr - 0.1))[0])]
    rng = np.random.default_rng(0)
    for name, idx in bands:
        if len(idx) > 48:
            idx = rng.choice(idx, 48, replace=False)
        sheet = Image.new("RGB", (8 * T, 6 * T), "white")
        d = ImageDraw.Draw(sheet)
        for n, k in enumerate(idx):
            with Image.open(ROOT / "data/images" / f"{ids[k]}.jpg") as im:
                im = im.convert("RGB")
                im.thumbnail((T - 6, T - 18))
                sheet.paste(im, ((n % 8) * T + 3, (n // 8) * T + 3))
            d.text(((n % 8) * T + 3, (n // 8) * T + T - 14), f"{score[k]:.2f} {reason[k][:6]}", fill="black")
        sheet.save(ROOT / "data/screen" / f"{name}.jpg", quality=85)


if __name__ == "__main__":
    main()
