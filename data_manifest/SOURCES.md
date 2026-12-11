# Choosing a data source (2026)

The 2015 images are lost, and part of them came from Google Image Search, so they could not be
republished anyway. The rebuild needs a source that covers the same movements and artists and
whose licences allow a public repository to point at it. Only manifests (image URL, author,
licence) are committed; images are downloaded at run time and stay in `data/` (git-ignored).

## Candidates

| | Wikimedia Commons via Wikidata (by artist) + Met open access | Hugging Face `huggan/wikiart` |
|---|---|---|
| Licence | public domain / CC0 / CC BY(-SA), per file, recorded in the manifest | "unknown", non-commercial research only, WikiArt terms |
| Download | only the images needed, 512 px thumbnails | 33.7 GB of parquet, all or nothing (the datasets-server row API refuses this dataset: scan limit) |
| Same artists as 2015 | yes, resolved one by one (`scripts/probe_commons.py`) | 129 artists, mostly other ones |
| Prehistory, antiquity, graffiti | Commons categories by country (as in 2015) and Met CC0 objects by culture | none |
| Post-1950 movements | almost nothing: the works are still in copyright | Abstract Expressionism and Pop Art only |

## Coverage per movement

`scripts/probe_commons.py` counts, for each 2015 artist, the Wikidata items they created that have
an image on Commons. `scripts/coverage_report.py` caps each artist at their 2015 image count and
sums per movement. These are lower bounds: Commons categories such as *Paintings by Umberto
Boccioni* hold more files than Wikidata links to.

| # | Movement (2015) | used 2015 | images 2015 | Commons, same artists (capped) | artists with >= 20 | huggan/wikiart style |
|---|---|---|---:|---:|---:|---|
| 1 | Prehistory | yes | 937 | by place: Commons rock-art categories (e.g. *Serra da Capivara*: 700 files) |  | - |
| 2 | Antiquity | yes | 779 | by culture: Met open access, CC0 (Egyptian 2,235 "painting" hits, Greek and Roman 5,368, Islamic 5,305, Byzantine 2,323) |  | - |
| 3 | Gothic | yes | 954 | 380 (40 %) | 4/4 | - |
| 4 | Renaissance | yes | 1384 | 1110 (80 %) | 9/9 | Early_/High_/Northern_Renaissance |
| 5 | Chinese Modern | no | 462 | 311 (67 %) | 3/3 | - |
| 6 | Mannerism | yes | 854 | 594 (70 %) | 5/5 | Mannerism_Late_Renaissance |
| 7 | Baroque | yes | 1791 | 1491 (83 %) | 10/10 | Baroque |
| 8 | Rococo | yes | 1076 | 981 (91 %) | 6/6 | Rococo |
| 9 | Neoclassicism | no | 354 | 354 (100 %) | 2/2 | - |
| 10 | Romanticism | yes | 1135 | 1135 (100 %) | 6/6 | Romanticism |
| 11 | Realism | yes | 856 | 767 (90 %) | 4/4 | Realism |
| 12 | Impressionism | yes | 2673 | 1889 (71 %) | 12/15 | Impressionism |
| 13 | Symbolism | no | 902 | 477 (53 %) | 3/4 | Symbolism |
| 14 | Post-Impressionism | yes | 1076 | 827 (77 %) | 4/6 | Post_Impressionism |
| 15 | Neo-Impressionism | yes | 755 | 529 (70 %) | 3/4 | Pointillism |
| 16 | Art Nouveau | no | 632 | 352 (56 %) | 3/4 | Art_Nouveau |
| 17 | Russian Avant-garde | yes | 505 | 181 (36 %) | 1/3 | - |
| 18 | Fauvism | yes | 946 | 331 (35 %) | 2/5 | Fauvism |
| 19 | Expressionism | yes | 1789 | 985 (55 %) | 5/10 | Expressionism |
| 20 | Cubism | yes | 1060 | 390 (37 %) | 2/6 | Cubism (+ Analytical, Synthetic) |
| 21 | Futurism | yes | 465 | 91 (20 %) | 1/5 | - |
| 22 | Dada | yes | 277 | 16 (6 %) | 0/2 | - |
| 23 | De Stijl | yes | 232 | 232 (100 %) | 2/2 | - |
| 24 | Surrealism | yes | 1284 | 45 (4 %) | 1/10 | - |
| 25 | Abstract Expressionism | yes | 909 | 62 (7 %) | 1/12 | Abstract_Expressionism |
| 26 | Pop Art | yes | 405 | 10 (2 %) | 0/4 | Pop_Art |
| 27 | Op Art | yes | 1029 | 9 (1 %) | 0/5 | - |
| 28 | Graffiti | yes | 1309 | by place: Commons *Graffiti in &lt;country&gt;* categories (e.g. England 166 files + 51 subcategories) |  | - |
| 29 | Hyperrealism | yes | 667 | 1 (0 %) | 0/9 | - |

Commons-only reaches the 200 images per movement the 2015 protocol needs (160 per bagging subset
plus 40 for validation) in 14 artist-based movements, plus Prehistory, Antiquity and Graffiti
from place-based categories, and probably Russian Avant-garde and Futurism once the
*Paintings by …* categories are added: **about 19 of the 25 movements**.
The six that no licence-clean source covers are Dada, Surrealism, Abstract Expressionism, Pop Art,
Op Art and Hyperrealism: their artists died after 1955 or are alive.
`huggan/wikiart` would add only two of them (Abstract Expressionism, Pop Art) for a 33.7 GB download.

## Decision

**Wikimedia Commons (via Wikidata) + Met open access** (decided December 2026). `huggan/wikiart`
was rejected: its licence is unclear, it is 33.7 GB all or nothing, and it would add only two
movements.

`scripts/fetch_manifest.py` builds [`images.csv`](images.csv): one row per image with title,
author, licence, licence URL, the Commons/Met page and the thumbnail URL. For each artist it takes
Wikidata works with a Commons image (ordered by file hash, so the choice is reproducible), then
the *Paintings by …* category if the artist is still under their 2015 count. Prehistory and
Graffiti come from Commons categories by country, as the 2015 groups were; Antiquity comes from
Met objects in the public domain (CC0), by culture. Each artist or group is capped at its 2015
image count.

Manifest: 17,315 images. Seven movements have fewer than the 200 the protocol needs and are
dropped before download (`scripts/fetch_images.py --min-per-movement 200`):

| Movement | images found |
|---|---:|
| Futurism | 158 |
| Surrealism | 105 |
| Abstract Expressionism | 99 |
| Dada, Pop Art, Op Art | 4 each |
| Hyperrealism | 1 |

That leaves **18 of the 25 movements** of 2015 (16,940 images). The download is 500 px
thumbnails, capped at 1.6 GB, in a fixed shuffled order, so a cap cut hits every movement
alike.

What happened in practice (December 2026): 16,899 images, 1.50 GB, in about 3 hours. The
cap was never reached.

- **Rate limits.** With 4 parallel requests, the thumbnail host answered with more HTTP 429s
  than images. With 2 it allows about 100 images a minute.
- **Small originals.** About 800 images are 500 px wide or less, so Commons links the
  original file. The originals host blocked the script for 10 minutes after a handful of
  requests. Those images were fetched from the thumbnail host at 330 or 250 px instead
  (everything is resized to 512 x 512 before the descriptors).
- **Missing.** 32 images under 250 px wide remain on the blocked host, and 9 fetches
  failed: 41 images in all (0.2 %).
- **Duplicates.** Five Met objects were listed under two antiquity groups (Greek and Roman, and
  Byzantine and Early Christian, share a department); one of them landed in both the training
  and the validation set. The manifest is now de-duplicated (17,310 rows), the builder and the
  feature extraction keep one row per image, and every result was re-run: **16,894 images**.

The final counts after decoding are in `results/features.json` and the README.

