# Comparison: the 2015 method and SigLIP 2 on the same images

Rebuilt dataset: **16,894 images, 18 movements** from Wikimedia Commons and the Met (see [`data_manifest/SOURCES.md`](../data_manifest/SOURCES.md)). Split as in 2015: 40 random validation images per movement (720), the rest (16,174) for training. Chance level: 5.6 %.

## 2015, as reported (lost data, not re-run)

25 movements, 25,043 images, 1,000 validation images (40 per movement). Kept here only for context: the images, the split and some sources (Google Image Search) differ, so these numbers are not comparable one-to-one with the table below.

| BIC alone | Unser alone | V1 (majority) | V2 (with D_mix fallback) |
|---:|---:|---:|---:|
| 39.6 % | 24.4 % | 44.4 % | 66.4 % |

## This rebuild, 18 movements, same split for every method

| Method | Validation accuracy |
|---|---:|
| 2015 method: one BIC SVM (mean of D1–D5) | 33.9 % |
| 2015 method: Unser SVM | 19.3 % |
| 2015 method: D_mix SVM (BIC + Unser) | 26.4 % |
| 2015 method: V1, majority of D1–D5 | 37.8 % |
| **2015 method: V2, majority or D_mix** | **37.4 %** |
| SigLIP 2 zero-shot (prompts only, no training) | 38.6 % |
| SigLIP 2 + linear probe, 160 images per movement (one 2015 subset) | 76.0 % |
| **SigLIP 2 + linear probe, all training images** | **78.9 %** |

With 40 validation images per movement (720 in all), an accuracy near 40 % has a 95 % margin of about ±3.6 points, and one near 78 % about ±3.0.

In V2, 67.6 % of the validation images were decided by a 3-of-5 BIC majority; the rest fell back to D_mix.

Labels come from the artist (or, for prehistory, antiquity and graffiti, the place or culture), as the 2015 artist list does, not from each work. An artist's early work therefore counts in their later movement: Mondrian's and van Doesburg's early landscapes and portraits are labelled De Stijl, and Malevich's early paintings Russian Avant-garde. This caps every method. Of the 23 De Stijl validation works the linear probe got wrong, 22 are figurative landscapes, portraits and still lifes, the kind both painted before De Stijl began in 1917, and it sent them mostly to Impressionism, Expressionism or Realism. The one modern Mondrian it missed is *Composition with Large Yellow Plane*, which it called Russian Avant-garde.

## Two very different movements (2015: BIC 98 %, Unser 71 %)

Baroque vs Impressionism, 200 images each, 5-fold cross-validation: BIC 75.5 %, Unser 64.8 %. The 2015 report does not name its pair.

## Per movement (validation, 40 images each)

| Movement | 2015 method V2 | SigLIP 2 zero-shot | SigLIP 2 linear probe |
|---|---:|---:|---:|
| Prehistory | 55.0 % | 80.0 % | 87.5 % |
| Antiquity | 60.0 % | 82.5 % | 100.0 % |
| Gothic | 32.5 % | 7.5 % | 80.0 % |
| Renaissance | 27.5 % | 70.0 % | 75.0 % |
| Mannerism | 40.0 % | 30.0 % | 70.0 % |
| Baroque | 27.5 % | 30.0 % | 97.5 % |
| Rococo | 37.5 % | 20.0 % | 77.5 % |
| Romanticism | 22.5 % | 57.5 % | 92.5 % |
| Realism | 32.5 % | 7.5 % | 82.5 % |
| Impressionism | 17.5 % | 0.0 % | 87.5 % |
| Post-Impressionism | 25.0 % | 72.5 % | 75.0 % |
| Neo-Impressionism | 55.0 % | 5.0 % | 77.5 % |
| Russian Avant-garde | 47.5 % | 22.5 % | 52.5 % |
| Fauvism | 35.0 % | 15.0 % | 65.0 % |
| Expressionism | 25.0 % | 25.0 % | 82.5 % |
| Cubism | 45.0 % | 65.0 % | 80.0 % |
| De Stijl | 42.5 % | 22.5 % | 42.5 % |
| Graffiti | 45.0 % | 82.5 % | 95.0 % |

## Most frequent confusions

- 2015 method (V2): Baroque → Realism (9); Post-Impressionism → Neo-Impressionism (8); Graffiti → Prehistory (7); Renaissance → Mannerism (6); Impressionism → Neo-Impressionism (6); Gothic → Fauvism (5)
- SigLIP 2 zero-shot: Neo-Impressionism → Post-Impressionism (34); Impressionism → Post-Impressionism (32); Gothic → Renaissance (32); Realism → Romanticism (22); Fauvism → Post-Impressionism (19); Mannerism → Renaissance (17)
- SigLIP 2 linear probe: De Stijl → Impressionism (6); De Stijl → Expressionism (6); Neo-Impressionism → Impressionism (6); Fauvism → Post-Impressionism (5); Gothic → Renaissance (5); Mannerism → Baroque (5)

## Cost on this laptop (CPU)

- 2015 features (BIC + Unser at 512 × 512): 391.6 ms per image per worker; training and voting the seven SVMs: 1.2 min.
- SigLIP 2 base embedding: 1106.2 ms per image; zero-shot and probe: 611.8 s.
- Both measured on a laptop that was short of memory (other programs held most of its 16 GB, so the model was partly swapped to disk): read them as an upper bound, not a benchmark.
