"""Sky and vegetation in a painting, by a classifier that learned from paintings -> data/atlas/elements/

OneFormer (segment.py) is right where it says "sky", but finds the sky in a quarter of the painted skies
only: it takes the others for a wall or a ceiling. So it is used as the teacher. The pictures are cut in
28 x 28 squares, each described by SigLIP 2 (base, 224, read at 448 x 448), and a linear discriminant
learns "sky", "vegetation" or "neither" from the squares OneFormer is sure of, plus squares of works
judged by eye to have none (data_manifest/elements_pilot.csv).

    python -I scripts/atlas/elements/regions.py patches pilot [--grey]    needs torch, transformers and pyarrow
    python -I scripts/atlas/elements/regions.py patches twins [--grey]
    python -I scripts/atlas/elements/regions.py check [--grey]            needs scikit-learn

--grey describes the picture without its colours: the region is then found by shape and place alone, and
the colour measured inside it cannot come from how it was found.
check: works found and works wrongly marked, against the judgement by eye, in four parts, each judged by
a classifier that did not see it; then the same painting in the open photo and in WikiArt's copy.

Pilot, 23 December 2026, 88 works judged by eye. "Found" means more than 3% of the picture; how well the
edges of a region fit was looked at, not measured.
                      OneFormer    with colour    --grey
    sky               8 of 32      32 of 32       31 of 32     wrongly in 0, 2 and 2 of 55
    vegetation        12 of 19     19 of 19       15 of 19     wrongly in 0, 1 and 0 of 50
--grey is the one to use: turning the colours round moves a third of the sky squares and half of the
vegetation ones, so the version with colour prefers skies and plants of the usual colour. Of vegetation
it finds trees, seldom grass or hills. Stray squares remain on water, snow and corners.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[3])]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import segment  # noqa: E402

OUT, ROOT = segment.OUT, segment.ROOT
CELLS, SURE, CUT, SHOWN = 28, 0.8, 0.8, 0.03  # squares a side; teacher's certainty; ours; least share of the picture
TEACH = {"sky": ("sky",), "vegetation": ("tree", "grass", "plant", "field", "flower", "palm")}
DOUBT = ("wall", "ceiling", "floor", "curtain")  # what the teacher calls a painted sky it missed: teaches nothing


def patches(ids: list[str], grey: bool) -> dict:
    import torch
    from transformers import SiglipVisionModel
    torch.set_grad_enabled(False)
    model, out, batch = SiglipVisionModel.from_pretrained("google/siglip2-base-patch16-224").eval(), {}, []

    def run():
        x = torch.stack([torch.from_numpy(np.array(im.resize((448, 448), Image.BICUBIC))).permute(2, 0, 1).float() / 127.5 - 1 for _, im in batch])
        for (i, _), v in zip(batch, model(pixel_values=x, interpolate_pos_encoding=True).last_hidden_state):
            out[i] = v.numpy().astype(np.float16)
        batch.clear()

    for i, im in segment.pictures(ids):
        batch.append((i, im.convert("L").convert("RGB") if grey else im))
        if len(batch) == 4:
            run()
    if batch:
        run()
    return out


def teacher(i: str, z, group: np.ndarray) -> np.ndarray:
    """0 neither, 1 sky, 2 vegetation, -1 not sure, for each square."""
    size = (CELLS, CELLS)
    c = np.asarray(Image.fromarray(z["class_" + i]).resize(size, Image.NEAREST))
    s = np.asarray(Image.fromarray(z["sure_" + i].astype(np.float32)).resize(size, Image.BILINEAR))
    return np.where(s > SURE, group[c], -1).ravel()


def fit(X: np.ndarray, Y: np.ndarray, none: list[np.ndarray]):
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    rng = np.random.default_rng(2015)
    k = np.concatenate([rng.permutation(np.flatnonzero(Y == c))[:6000] for c in range(3)])
    X, Y = np.concatenate([X[k], *none]), np.concatenate([Y[k], np.zeros(sum(map(len, none)), int)])
    mean, sd = X.mean(0), X.std(0) + 1e-3
    m = LinearDiscriminantAnalysis(solver="lsqr", shrinkage=0.1, priors=[0.6, 0.2, 0.2]).fit((X - mean) / sd, Y)
    f = lambda x: m.predict_proba((x - mean) / sd)  # noqa: E731
    f.model, f.mean, f.sd = m, mean, sd
    return f


def groups(names: dict[int, str]) -> np.ndarray:
    """The teacher's classes -> 0 neither, 1 sky, 2 vegetation, -1 teaches nothing."""
    return np.array([-1 if names[k] in DOUBT else 1 if names[k] in TEACH["sky"] else 2 if names[k] in TEACH["vegetation"] else 0 for k in range(len(names))])


def check(tag: str):
    from common.oklab import from_srgb
    names = {int(k): v.split(",")[0].strip() for k, v in json.loads((segment.MODEL / "config.json").read_text(encoding="utf8"))["id2label"].items()}
    group = groups(names)
    eye = {r["id"]: (r["sky"], r["vegetation"]) for r in csv.DictReader((ROOT / "data_manifest/elements_pilot.csv").open(encoding="utf8"))}
    twins = json.loads((OUT / "twins.json").read_text())
    pilot = json.loads((OUT / "pilot.json").read_text())
    P, T = {}, {}
    for name, ids in (("pilot", pilot), ("twins", twins)):
        with np.load(OUT / f"{name}_patches{tag}.npz") as p, np.load(OUT / f"{name}_masks.npz") as z:
            for i in ids:
                P[i], T[i] = p[i].astype(np.float32), teacher(i, z, group)

    def taught(ids):
        k = {i: np.flatnonzero(T[i] >= 0) for i in ids}
        return np.concatenate([P[i][k[i]] for i in ids]), np.concatenate([T[i][k[i]] for i in ids])

    rng, none = np.random.default_rng(1), [i for i in eye if eye[i] == ("no", "no")]
    part = {i: n % 4 for n, i in enumerate(rng.permutation(sorted(eye)).tolist())}
    X, Y = taught([i for i in twins + pilot if i not in eye])
    found = {}
    for h in range(4):
        f = fit(X, Y, [P[i][rng.permutation(CELLS**2)[:200]] for i in none if part[i] != h])
        found |= {i: f(P[i]) for i in eye if part[i] == h}
    for c, name in enumerate(TEACH, 1):
        share = {i: (found[i][:, c] > CUT).mean() > SHOWN for i in eye}
        yes, no = [i for i in eye if eye[i][c - 1] == "yes"], [i for i in eye if eye[i][c - 1] == "no"]
        print(f"{name}: found in {sum(share[i] for i in yes)} of {len(yes)} works that have it, in {sum(share[i] for i in no)} of {len(no)} that do not")

    pairs, R = [(twins[k], twins[k + 1]) for k in range(0, len(twins), 2)], {}
    for h in (0, 1):
        f = fit(*taught([i for p in pairs[1 - h::2] for i in p]), [P[i][::4] for i in none])
        R |= {i: f(P[i]) for p in pairs[h::2] for i in p}
    colour = {i: from_srgb(np.asarray(im.resize((CELLS * 4,) * 2, Image.BOX))).reshape(CELLS, 4, CELLS, 4, 3).mean((1, 3)).reshape(-1, 3) for i, im in segment.pictures(twins)}
    for c, name in enumerate(TEACH, 1):
        on = {i: R[i][:, c] > CUT for i in twins}
        both = [p for p in pairs if min(on[i].mean() for i in p) > SHOWN]
        v = np.array([[colour[i][on[i]].mean(0) for i in p] for p in both])
        v = np.stack([v[..., 0], np.hypot(v[..., 1], v[..., 2])], -1)
        says = " ".join(f"{w} r {np.corrcoef(v[:, 0, k], v[:, 1, k])[0, 1]:.2f} shift {np.mean(v[:, 1, k] - v[:, 0, k]):+.3f} spread {v[:, 0, k].std():.3f}" for k, w in enumerate(("lightness", "chroma")))
        print(f"{name}, twins: open {sum(on[a].mean() > SHOWN for a, _ in pairs)}, WikiArt {sum(on[b].mean() > SHOWN for _, b in pairs)}, both {len(both)}; {says}")


def main():
    args = [a for a in sys.argv[1:] if a != "--grey"]
    tag = "_grey" if "--grey" in sys.argv else ""
    if args[0] == "patches":
        got = patches(json.loads((OUT / f"{args[1]}.json").read_text()), bool(tag))
        np.savez(OUT / f"{args[1]}_patches{tag}.npz", **got)
        print(len(got), "pictures")
    else:
        check(tag)


if __name__ == "__main__":
    main()
