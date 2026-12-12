# The 2015 method, reconstructed

Two UFMG courses in the first semester of 2015 shared one dataset:

- **Machine Learning** (report *SVM e Bootstrap Aggregation aplicados ao Reconhecimento de Movimentos Artísticos*): classify a painting into one of 25 art movements.
- **Data Visualization** (Prof. Raquel Minardi; report *Classificação e Visualização de Movimentos Artísticos*): show how colour changes across art history, with a streamgraph and a scatterplot of the images themselves.

The classification code and the images were lost; the visualization page turned up later.
What survived:

| Source | What it gives |
|---|---|
| ML report (`tp_ml.doc`, emailed 2015-06-25) | method, parameters, every number below |
| VD report (`relatorio.pdf`, Drive) | colour extraction, palette, both visualizations |
| Spreadsheet *Movimentos Artísticos* | the 183 artists (or regions/cultures) per movement, with image counts ([`data_manifest/artists_2015.csv`](data_manifest/artists_2015.csv)), and the bagging splits |
| Spreadsheet *Resultados TP ML* | the six models' votes for 250 validation images (10 per movement) |
| Code from the Computer Vision course, same month | the BIC / LCH / Unser extractors and the OpenCV `CvSVM` training loop the ML project was built on (8 object classes, not art) |
| Streamgraph page (`index.html`, `data.csv`, emailed 2015-06-30) | the D3 v2 visualization and its colour shares for 29 movements ([`viz/`](viz/README.md)) |

## Data (2015)

- Sources: Web Gallery of Art, The Metropolitan Museum of Art, National Gallery of Art, plus Google Image Search through *Extreme Picture Finder* for specific artists, with bad results removed by hand.
- 38,833 images collected; **25,043 images, 25 movements, 183 artists** used for classification (the visualization used all 38,833 in 29 movements; Chinese Modern, Neoclassicism, Art Nouveau and Symbolism were dropped from classification because they scored too badly).
- Prehistory and Antiquity have no movements, so the ages themselves are classes; their images are grouped by country or culture, not artist.
- All images resized to 512×512 and saved as JPEG (BIC) and PGM (Unser).

## Features

| Descriptor | What it measures | Size | Library |
|---|---|---|---|
| **BIC** (Border/Interior pixel Classification, Stehling et al. 2002) | colour: RGB quantized to 64 colours; each pixel is *border* if a 4-neighbour has a different colour, else *interior*; one 64-bin histogram each | 128 | Penatti/Torres descriptor library (Unicamp) |
| **Unser** (sum and difference histograms, Unser 1986) | texture: 8 statistics (mean, contrast, correlation, energy, entropy, homogeneity, max probability, standard deviation) × 4 directions | 32 | same library |
| LCH (local colour histogram) | colour, 4×4 grid × 64 colours | 1024 | extracted, not used in the final model |

The library writes each bin as one byte (`fprintf("%c")`), and the C++ code reads each byte back as a float. Histograms were normalized and compressed to 0–255 by the library.

## Classifier

OpenCV 2 `CvSVM`, C-SVC, RBF kernel, `C = 7`, `gamma = 0.01` (BIC, Unser) or `0.001` (LCH), up to 10⁶ iterations, ε = 10⁻⁶.
Grid search ranges in the report: γ ∈ [2⁻¹⁰, 2³], C ∈ [2², 2¹⁵]; it settled on γ ≈ 0.01 and C ≈ 4 for most models (the surviving code uses C = 7).
A polynomial kernel was tried and dropped.

## Ensemble

- **Early fusion:** BIC and Unser concatenated into one normalized vector (`D_mix`). Unser alone is weak, but it gets right some images BIC gets wrong.
- **Bagging:** six training subsets with the same number of images per movement (160) and about 50 % overlap. For movements with fewer than ~300 images the subsets are almost identical, so bagging changes nothing for them.
  - five subsets trained on BIC → `D1 … D5`
  - one subset trained twice: on Unser (`D_unser`) and on BIC+Unser (`D_mix`)
- **V1:** plain majority vote of `D1 … D5`.
- **V2:** the same vote; ties go to the model with the lower error; if the winner has **2 votes or fewer**, use `D_mix`'s answer instead.

## Results reported in 2015

| Setup | Accuracy |
|---|---|
| 2 very different movements, 200 images each, 5-fold | BIC 98 %, Unser 71 % |
| 25 movements, BIC alone | 39.6 % |
| 25 movements, Unser alone | 24.4 % |
| V1, majority vote | 44.4 % |
| **V2, weighted vote with `D_mix` fallback** | **66.4 %** (1,000 validation images, 40 per movement) |

Best movements: Prehistory (100 %), Baroque, Realism, De Stijl, Pop Art, Op Art. Worst: Post-Impressionism, Futurism, Dada, Surrealism. The report blames classes split by meaning, period or region rather than colour and brushwork, and suggests local descriptors (SURF, PCA-SIFT) in a cascade as future work.

## What the reports leave open

- The exact train/validation file lists and which images came from which source.
- Whether "validation" was ever used for tuning (the 66.4 % may be optimistic).
- `D_mix` is described as "64 bins" but BIC + Unser is 128 + 32 = 160 values.
- How the per-model error used for tie-breaking was measured.

These choices are marked in the code where they are made.

## What the surviving SVM models add (2026)

The three `.xml` models from the Computer Vision course (8 object classes, same library, same
`CvSVM` settings) store their support vectors, i.e. real descriptor values as the SVM saw them:

- **BIC values are 10 levels, not bytes.** Every BIC value is 48–57, the ASCII digits `0`–`9`.
  The library log-compressed each bin (Stehling et al.: share of pixels scaled to 0–255, then
  0 / (0,1) / [1,2) / [2,4) … [128,255] → 0 … 9) and wrote it as a digit. The constant +48 does not
  change RBF distances. With these values the median squared distance between two images is ≈ 308,
  so `gamma = 0.01` gives a kernel of ≈ 0.05: a sensible setting. `original/descriptors.py` reproduces
  this compression.
- **Unser values span the whole byte range, and `gamma = 0.01` is far too large for them.** The median
  squared distance between two Unser vectors is ≈ 6,600, so the kernel between two typical images is
  ≈ e⁻⁶⁶ ≈ 0. The SVM then behaves like a lookup of its nearest training images: 1,960 of the 2,624
  training vectors became support vectors (BIC: 1,004). This is a likely reason why Unser alone was
  weak (71 % on two classes, 24.4 % on 25). The library's exact Unser byte mapping is unknown, so the
  rebuild maps each of the 32 values to the mean and spread it has in the 2015 vectors (see
  `unser_bytes()`), which keeps that behaviour.
- **`D_mix` inherits the Unser scale.** In BIC + Unser concatenated, the Unser part dominates the distance.

## A property of the V2 vote

With five voters, two answers can only tie when the winner has 2 votes or fewer (2–2–1), and in that
case V2 already falls back to `D_mix`. So the "ties go to the lower-error model" rule never changes a
result: V2 is, in effect, "if at least 3 of the 5 BIC models agree, take that answer; otherwise take
`D_mix`'s". The rebuild still implements the tie-break as written.

## The rebuild (2026): data and choices

**Data.** Same artists as in 2015 (and the same countries or cultures for prehistory, antiquity and
graffiti), from Wikimedia Commons and the Met's open access. Each artist or group is capped at its
2015 count. 18 of the 25 movements reach the 200 images the protocol needs; the seven that don't are
the twentieth-century movements whose works are still in copyright. Result: 16,894 images, 500 px
thumbnails. Details in [`data_manifest/SOURCES.md`](data_manifest/SOURCES.md).

**Choices the reports leave open, and what the code does** (each is also marked in the code):

| Open point | Rebuild |
|---|---|
| Train/validation lists | 40 random validation images per movement, seed 2015, the rest for training ([`split.csv`](data_manifest/split.csv)); every method uses this split |
| Validation used for tuning? | No: C and γ are fixed at the 2015 values; the SigLIP probe picks its C by 3-fold cross-validation on the training images only |
| Bagging subsets | 160 per movement, consecutive subsets share half their images; small movements wrap around, so their subsets are nearly identical, as the report says |
| Per-model error for V2's tie-break | error on the training images left out of that model's subset (never decides anything: see above) |
| BIC byte mapping | log compression to 10 levels, from the surviving models |
| Unser byte mapping | z-score on the training images, then the per-value mean and spread of the 2015 Unser vectors, clipped to 0–255 |
| `D_mix` "64 bins" | BIC + Unser concatenated (160 values) |
| Two-movement test | Baroque vs Impressionism, 200 random images each, 5-fold; the 2015 pair is not named |
| Descriptor library | BIC and Unser written from their papers with NumPy; Unser on grey levels, 1-pixel offsets at 0°, 45°, 90°, 135° |

**Modern side.** SigLIP 2 base (`google/siglip2-base-patch16-224`), image embeddings L2-normalized.
*Zero-shot*: each movement is described by three prompts ("a Baroque painting", "an artwork in the
style of Baroque", "Baroque art"; prehistory, antiquity, Russian avant-garde, Neo-Impressionism and graffiti get wordings of their own, such as "a pointillist painting"); an image
goes to the movement with the highest mean similarity. *Linear probe*: logistic regression on the
embeddings, once with 160 images per movement (the size of one 2015 subset) and once with all the
training images.

## Visualization (2015)

- Per image: dominant colour (most frequent pixel colour), mean colour, luminance `0.299 R + 0.587 G + 0.114 B` and hue, computed in PHP 5.
- Mean colours (≈ 9,000 distinct) snapped to a 512-colour RGB palette by Euclidean distance; 141 palette colours were actually used.
- **Streamgraph** (D3): movements in historical order on x, share of works per palette colour on y; tooltip with an example work per colour and movement; click a colour to isolate it.
- **Scatterplot** of all 38,833 images as 10×10 thumbnails (luminance vs. red). Too heavy for the browser and for the Wix upload, so only a screenshot was published.

The 2026 charts follow this, with three changes made because the rebuilt images came out greyer
than the 2015 ones (details in [`viz/README.md`](viz/README.md)): every image is converted to sRGB
with its colour profile, 642 photos showing the wall, room or people around the work are left
out, and the 2026 streamgraph averages colour in HSV instead of RGB. The comparison page keeps the
mean RGB colour for both years.
