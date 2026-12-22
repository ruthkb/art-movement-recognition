"""sRGB -> OKLab (Björn Ottosson, 2020) and the histogram grid shared by the Atlas.

OKLab is close to perceptually uniform: equal distances look about equally different, and
averaging in it doesn't shift lightness the way RGB does. The grid covers the whole sRGB gamut
(a -0.234..0.276, b -0.312..0.199) in cells of 0.05 in L and 0.02 in a and b.
"""
from __future__ import annotations

import numpy as np

NL, NA, NB = 20, 32, 32
AB0, STEP = -0.32, 0.02
BINS = NL * NA * NB  # 20480, fits uint16

_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])


_V = np.arange(256) / 255
_LINEAR = np.where(_V <= 0.04045, _V / 12.92, ((_V + 0.055) / 1.055) ** 2.4).astype(np.float32)


def from_srgb(rgb: np.ndarray) -> np.ndarray:
    """(..., 3) integers in 0..255 -> (..., 3) L, a, b (float32)."""
    rgb = np.asarray(rgb)
    # one flat (n, 3) product: on a 3-D array NumPy would call BLAS once per image row
    lin = _LINEAR[rgb.reshape(-1, 3)]
    return (np.cbrt(lin @ _M1.T.astype(np.float32)) @ _M2.T.astype(np.float32)).reshape(rgb.shape)


def bin_index(lab: np.ndarray) -> np.ndarray:
    li = np.clip((lab[..., 0] * NL).astype(int), 0, NL - 1)
    ai = np.clip(np.floor((lab[..., 1] - AB0) / STEP).astype(int), 0, NA - 1)
    bi = np.clip(np.floor((lab[..., 2] - AB0) / STEP).astype(int), 0, NB - 1)
    return (li * NA + ai) * NB + bi


def bin_centre(i: np.ndarray) -> np.ndarray:
    i = np.asarray(i)
    li, ai, bi = i // (NA * NB), i // NB % NA, i % NB
    return np.stack([(li + 0.5) / NL, AB0 + (ai + 0.5) * STEP, AB0 + (bi + 0.5) * STEP], -1)
