# art-movement-recognition

Classifying paintings into art movements, twice: with **my 2015 method** (colour and texture
histograms, SVMs, bagging and a vote), rebuilt, and with **a 2026 image-text model**, side by side
on the same images and the same split.

## The story

In the first semester of 2015, at UFMG, two courses shared one dataset that I collected: about
38,000 images of works from prehistory to graffiti, in 29 movements.

- For **Machine Learning**, I classified a work into one of 25 movements with SVMs on colour
  (BIC) and texture (Unser) descriptors, bagging, and a vote between the models. The report was
  *SVM e Bootstrap Aggregation aplicados ao Reconhecimento de Movimentos Artísticos*.
- For **Data Visualization** (Prof. Raquel Minardi), I showed how colour changes across art
  history, with a streamgraph and a scatterplot of the images themselves.

Later the classification code and the images were lost. What survived: the ML report
(attached to a June 2015 email), the visualization report, two spreadsheets (the 183 artists per
movement with image counts, and the votes for 250 validation images), the Computer Vision code
from the same month that the ML project was built on, and, attached to another June 2015 email,
the streamgraph page with its colour data.

This repository rebuilds the method from those sources, on new images whose licences allow it.
**`original/` is a reimplementation, not the recovered 2015 code**; [METHOD.md](METHOD.md) says
where each detail comes from and which ones had to be assumed.

| Folder | What |
|---|---|
| [`original/`](original/) | The 2015 method: BIC and Unser descriptors, seven RBF SVMs, votes V1 and V2 |
| [`modern/`](modern/) | SigLIP 2 (`google/siglip2-base-patch16-224`): zero-shot from text prompts, and a linear probe |
| [`scripts/`](scripts/) | Build the image manifest, download thumbnails, extract features, write the comparison |
| [`data_manifest/`](data_manifest/) | The 2015 artist list, the 2026 image list with authors and licences, the split, how the source was chosen |
| [`results/`](results/) | The numbers and the per-image predictions ([COMPARISON.md](results/COMPARISON.md)) |
| [`viz/`](viz/) | The 2015 colour charts: the streamgraph (the original page ported with its 2015 data, a 2026 recreation, both side by side) and the scatterplot of every work by its colour |
| [`atlas/`](atlas/) | An interactive atlas of colour in 92,000 works and 29 movements, built on the same question as the 2015 streamgraph ([open it](https://ruthkb.github.io/ruthkb-minimal/research/art-movement-recognition/atlas/?lang=en)); its data comes from [`scripts/atlas/`](scripts/atlas/) |
| [`METHOD.md`](METHOD.md) | The 2015 method, reconstructed, and what the surviving SVM models add |

## The method in one paragraph

Every image is resized to 512×512. **BIC** quantizes it to 64 colours and counts, separately,
pixels on colour borders and pixels inside flat regions (128 values, log-compressed to 10
levels). **Unser** measures texture: 8 statistics of sum and difference histograms in 4
directions (32 values). Bagging draws six training subsets of 160 images per movement with about
50 % overlap. Five RBF SVMs (C = 7, γ = 0.01) are trained on BIC (D1–D5), and on the sixth subset
one on Unser and one on BIC + Unser (D_mix). **V1** is the majority vote of D1–D5. **V2** keeps the
majority when at least 3 of the 5 agree, and otherwise takes D_mix's answer.

## Data

The 2015 images are lost, and part of them came from Google Image Search, so they could not be
republished anyway. The rebuild uses the **same artists** (and, for prehistory, antiquity and
graffiti, the same countries and cultures), from licence-clean sources:

- **Wikimedia Commons**, through Wikidata (works by each 2015 artist) and Commons categories
  (rock art and graffiti by country). Public domain or CC licences, recorded per file.
- **The Metropolitan Museum of Art** open access (CC0), for antiquity.

Each artist or group is capped at its 2015 image count. Movements need at least 200 images
(160 for a bagging subset plus 40 for validation). Seven of the 25 don't reach that, because
most of their artists died after 1955 or are alive, so their works are still in copyright:
Surrealism, Abstract Expressionism, Dada, Pop Art, Op Art, Hyperrealism and Futurism. Futurism
comes closest (158 found): Boccioni and Russolo are in the public domain, Balla, Carrà and Conti
are not yet.

**Rebuilt dataset: 16,894 images, 18 movements**, 500 px thumbnails (1.5 GB). Split as in 2015:
40 random validation images per movement (720), the rest (16,174) for training. Both methods use
exactly this split ([`data_manifest/split.csv`](data_manifest/split.csv)). Why this source and not
the WikiArt dump, and what the download ran into, is in
[`data_manifest/SOURCES.md`](data_manifest/SOURCES.md).

## Results

### 2015, as reported (25 movements, lost data: not re-run)

| BIC alone | Unser alone | V1 (majority) | V2 (with D_mix fallback) | 2 movements, BIC |
|---:|---:|---:|---:|---:|
| 39.6 % | 24.4 % | 44.4 % | **66.4 %** | 98 % |

These are the numbers in the 2015 report: 25,043 images, 1,000 validation images. They are kept
apart because the test differs: 25 classes instead of 18, other images and sources (including
hand-filtered Google results), an unknown split, and possibly validation used for tuning.

### This rebuild (18 movements, same 720 validation images for every method)

Chance level is 5.6 %. With 720 validation images, the 95 % margin is about ±3.6 points near
40 % and ±3.0 near 78 %.

| Method | What it learns from | Accuracy |
|---|---|---:|
| 2015 method: one BIC SVM (mean of D1–D5) | 160 images per movement | 33.9 % |
| 2015 method: Unser SVM | 160 per movement | 19.3 % |
| 2015 method: D_mix SVM (BIC + Unser) | 160 per movement | 26.4 % |
| 2015 method: V1, majority of D1–D5 | 5 × 160 per movement | 37.8 % |
| **2015 method: V2, majority or D_mix** | 5 × 160 per movement | **37.4 %** |
| SigLIP 2, zero-shot | nothing: 3 text prompts per movement | 38.6 % |
| SigLIP 2 + linear probe | 160 per movement (one 2015 subset) | 76.0 % |
| **SigLIP 2 + linear probe** | all 16,174 training images | **78.9 %** |

Two movements, Baroque vs Impressionism, 200 images each, 5-fold: BIC 75.5 %, Unser 64.8 %
(2015: 98 % and 71 %, on a pair the report does not name).

Per movement, the confusions and the cost per image are in
[results/COMPARISON.md](results/COMPARISON.md).

### What this does and doesn't show

- **The 2015 method's ranking holds, its V2 jump doesn't.** BIC (colour) beats Unser (texture),
  and voting five BIC models adds 4 to 5 points, as in 2015 (39.6 → 44.4 % then, 33.9 → 37.8 %
  now). But V2 does not climb to 66 %: it lands on V1 (37.4 %). Two thirds of the images are
  decided by a 3-of-5 BIC majority anyway, and the D_mix fallback is weak, because in BIC + Unser
  the Unser values dominate the distance and the kernel is almost zero
  ([METHOD.md](METHOD.md)). The 2015 test cannot be repeated, so this does not show that 66.4 %
  was wrong. It shows that the method as described does not produce that jump on this data.
- **Two very different movements are easy, but not 98 % easy.** Baroque vs Impressionism gives
  75.5 % with BIC. The 2015 pair is not named and may have been further apart.
- **SigLIP 2 without training equals the whole 2015 pipeline.** From three text prompts per
  movement, it reaches 38.6 %. It recognises what is described in words (prehistory, antiquity,
  graffiti, the Renaissance: 70–83 %) and fails where neighbouring movements look alike (Gothic
  and Realism 7.5 %, Neo-Impressionism 5 %). It answers "Impressionism" once in 720 images and
  "Post-Impressionism" 162 times: 32 of the 40 Impressionist works end up there.
- **With the same 160 images per movement the 2015 SVMs saw, a linear model on SigLIP 2
  embeddings reaches 76.0 %**, twice the 2015 method on the same split. All 16,174 training
  images add only 3 more points. The features were the hard part in 2015, and in 2026 they come
  ready made.
- **Labels come from artists, not works.** Mondrian's and van Doesburg's early landscapes count as
  De Stijl, so the best model "fails" on them. Of its 23 De Stijl errors, 22 are figurative works
  of the kind both painted before 1917; the label is the problem, not the model.
- **Not compared:** the 2015 images and split (lost), the seven movements whose works are still in
  copyright, and anything the reports do not describe (see the open choices in
  [METHOD.md](METHOD.md)).

## Colour across art history

The Data Visualization half of 2015: every work's mean colour snapped to a 512-colour palette,
and for each movement the share of its works per colour, drawn as a streamgraph in the colours
themselves. The 2015 page and its data survived, so there are three pages in [`viz/`](viz/):

- [the 2015 original](viz/streamgraph-2015/index.html), ported to plain SVG, with the three
  features it still lacked in June 2015 finished (tooltip at the mouse, an image per colour and
  movement, movement names on the axis);
- [the 2026 recreation](viz/index.html) from the rebuilt dataset;
- [both side by side](viz/compare.html) on the 18 shared movements, with linked hover.

The 2026 colours come out greyer than the 2015 ones (mean saturation 0.24 against 0.41 with the
same method). Part of it is probably the 2015 file: six greyish colours that hold 46 % of the 2026
works have no row in it, though colours next to them are common there. Part may be the photos:
museum photographs, some showing the wall, the room or visitors around the work. So the 2026 charts
leave out 642 such photos, found by a small classifier on the SigLIP 2 embeddings trained on
hand-labelled examples, and convert every image to sRGB. The comparison page keeps the 2015 method
for both years: 2026 has 0.25 there, or 0.30 counting only the colours the 2015 file has. The 2026
streamgraph averages colour in HSV, which keeps saturation that the RGB mean cancels out (0.30 too,
by coincidence).

The second 2015 chart, a scatterplot of every image by its mean colour (luminance against red),
drawn with the images themselves as thumbnails, was too heavy for the browser and survives only as
a screenshot. [`viz/scatter.html`](viz/scatter.html) redraws it from the 2026 dataset: every work
a point in its own colour, with the image on hover. A thumbnail view, as in 2015, works on a
computer that has the images (it is built locally and not published).

Details, and what the 2015 code and data showed, in [`viz/README.md`](viz/README.md).

## How to run

Python 3.11 or later. Everything runs on CPU.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

1. Build the image list (metadata only, about 2 h of polite API calls; the committed
   `data_manifest/images.csv` makes this optional):

   ```powershell
   .venv\Scripts\python -I scripts/fetch_manifest.py
   ```

2. Download the thumbnails into `data/images/` (about 1.5 GB, about 3 h; resumable):

   ```powershell
   .venv\Scripts\python -I scripts/fetch_images.py --workers 2
   ```

3. The 2015 method: extract BIC and Unser (about 40 min with 3 processes), then train and vote
   (a few minutes):

   ```powershell
   .venv\Scripts\python -I scripts/extract_features.py
   .venv\Scripts\python -I original/train_eval.py
   ```

4. The modern method needs PyTorch and transformers, in their own environment. The model
   (about 1.5 GB) downloads from Hugging Face on first use:

   ```powershell
   python -m venv .venv-modern
   .venv-modern\Scripts\pip install torch --index-url https://download.pytorch.org/whl/cpu
   .venv-modern\Scripts\pip install -r modern/requirements.txt
   .venv-modern\Scripts\python -I modern/embed.py
   .venv\Scripts\python -I modern/probe.py
   ```

5. The comparison:

   ```powershell
   .venv\Scripts\python -I scripts/compare.py
   ```

6. The charts' data (`viz/data*.js`, `viz/streamgraph-2015/data.js`, `viz/scatter-*.js`), and,
   optionally, the local thumbnail atlas for the scatterplot. The photo screen needs the
   SigLIP 2 environment of step 4 for its first stage; its result,
   `data_manifest/viz_exclude.csv`, is in the repository.

   ```powershell
   $env:HF_HUB_OFFLINE = "1"; .venv\Scripts\python -I scripts/screen_viz.py
   .venv\Scripts\python -I scripts/screen_viz_fit.py
   .venv\Scripts\python -I scripts/extract_colour.py
   .venv\Scripts\python -I scripts/build_streamgraph.py
   .venv\Scripts\python -I scripts/build_streamgraph_2015.py
   .venv\Scripts\python -I scripts/build_scatter.py
   .venv\Scripts\python -I scripts/build_scatter_atlas.py
   ```

## Layout

```
original/descriptors.py    BIC (log-compressed, as in 2015) and Unser, plus the 2015 Unser scale
original/train_eval.py     bagging, the seven SVMs, V1 and V2, the two-movement test
modern/embed.py            SigLIP 2 image and prompt embeddings (resumable)
modern/probe.py            zero-shot and linear probe on the same split
common/                    movement names and prompts, polite HTTP, title and URL helpers
scripts/                   manifest, download, features, comparison, coverage report
data_manifest/             artists_2015.csv, images.csv, split.csv, SOURCES.md
results/                   *.json, per-image predictions, COMPARISON.md
viz/                       the colour charts: streamgraphs (2015 port, 2026, comparison), scatterplot
data/                      images and features (git-ignored)
```

## Licences

- **Code:** Apache-2.0 ([LICENSE](LICENSE)).
- **Images:** not in the repository. `data_manifest/images.csv` lists, for every image, its title,
  author, licence and source page on Wikimedia Commons or the Met. Most are public domain; check
  each file's licence before reusing it.
- **Model:** SigLIP 2 (Apache-2.0), downloaded from Hugging Face at run time.
- **BIC** (Stehling, Nascimento and Falcão, 2002) and **Unser** (Unser, 1986) are reimplemented
  from their papers. The 2015 project used the Unicamp descriptor library, which is not included.
