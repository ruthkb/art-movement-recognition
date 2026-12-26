"""Learns the 29 movements from every dated or undated work of the Atlas -> data/atlas/photo/head.npz

A network of two layers over the SigLIP 2 embeddings: 768 -> 768 -> 29. A work weighs 1 / sqrt(works of
its artist), and every movement weighs the same, so that neither a prolific painter nor a large movement
decides alone. The embedding has length 28, about the square root of 768, when it enters.

    python -I -X utf8 -W ignore scripts/atlas/photo/learn.py             needs torch and pyarrow, about 1 min

Tested on 25 December 2026 (every movement the same weight; "first" and "among three"):
                                       artists not seen        other works of artists seen
    14 thousand works, one layer       55.8%   82.5%           62.9%   86.6%
    110 thousand works, one layer      56.3%   83.3%           69.8%   89.9%
    110 thousand works, two layers     57.3%   83.9%           72.4%   91.3%
Artists not seen: five parts split by artist, judged on the 14 thousand works of the first line. Seen: a
tenth of the works, taken at random.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / ".venv/Lib/site-packages"))  # pyarrow, where torch has a place of its own

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402

ATLAS, LENGTH, EPOCHS = ROOT / "data/atlas", 28, 12


def works():
    """The works to learn from: their rows, movement, artist and vector."""
    T = pq.read_table(ATLAS / "works.parquet").to_pylist()
    ok = [i for i, r in enumerate(T) if r["movement"] and not (r["left_out"] or r["grey"] or r["framed"])]
    names = sorted({T[i]["movement"] for i in ok}, key=lambda m: int(m.split(" ")[0]))
    y = torch.tensor([names.index(T[i]["movement"]) for i in ok])
    who = np.array([T[i]["artist"] or T[i]["group"] or T[i]["id"] for i in ok])
    x = torch.from_numpy(np.load(ATLAS / "siglip.npy", mmap_mode="r")[ok].astype(np.float32))
    return T, ok, names, y, who, x / x.norm(dim=1, keepdim=True) * LENGTH


def train(x, y, who, classes):
    torch.manual_seed(2015)
    net = nn.Sequential(nn.Dropout(0.2), nn.Linear(768, 768), nn.GELU("tanh"), nn.Dropout(0.5), nn.Linear(768, classes))
    a = np.unique(who, return_inverse=True)[1]
    w = 1 / np.sqrt(np.bincount(a)[a])
    of = np.bincount(y.numpy(), w, classes)
    w = torch.tensor(w * of.sum() / (classes * np.maximum(of, 1e-9)[y.numpy()]), dtype=torch.float32)
    opt = torch.optim.AdamW(net.parameters(), lr=7e-4, weight_decay=0.05)
    steps = EPOCHS * -(-len(y) // 512)
    pace = torch.optim.lr_scheduler.OneCycleLR(opt, 7e-4, total_steps=steps, pct_start=0.1)
    for _ in range(EPOCHS):
        for b in torch.randperm(len(y)).split(512):
            loss = (nn.functional.cross_entropy(net(x[b]), y[b], reduction="none", label_smoothing=0.05) * w[b]).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            pace.step()
    return net.eval()


def main():
    torch.set_num_threads(8)
    t0 = time.time()
    _, ok, names, y, who, x = works()
    net = train(x, y, who, len(names))
    a, b = net[1], net[4]
    np.savez(ATLAS / "photo/head.npz", w=a.weight.detach().numpy() * LENGTH, b=a.bias.detach().numpy(), w2=b.weight.detach().numpy(), b2=b.bias.detach().numpy(), works=len(ok), artists=len(set(who.tolist())))
    print(f"{len(ok)} works, {len(set(who.tolist()))} artists, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
