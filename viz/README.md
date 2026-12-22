# viz: colour across art history

The two charts from my 2015 Data Visualization project (UFMG, Prof. Raquel Minardi): the
streamgraph, in three pages, and the scatterplot of every work by its colour.

| Page | What |
|---|---|
| [`streamgraph-2015/`](streamgraph-2015/index.html) | **The 2015 original**, ported from D3 v2 to plain SVG, drawing the real 2015 data, with the three features it still lacked in June 2015 finished in 2026 |
| [`index.html`](index.html) | **The 2026 recreation** from the rebuilt dataset, same palette method |
| [`compare.html`](compare.html) | **Both side by side** on the 18 movements they share, one colour list and one stacking order, linked hover and isolation |
| [`scatter.html`](scatter.html) | **The scatterplot, 2026**: every work of the rebuilt dataset by its mean colour |

The streamgraph method, in 2015 and now:

- **Per image:** an average colour, snapped to a 512-colour RGB palette (8 levels per channel,
  nearest by Euclidean distance). In 2015 the mean RGB colour; on the 2026 page the mean taken
  in HSV (see below); on the comparison page the 2015 method, for both years.
- **x:** the movements in historical order, evenly spaced (not a time scale).
- **y:** the share of each movement's works per palette colour. Streams are painted in the
  palette colour itself.

| | 2015 | 2026 rebuild |
|---|---|---|
| Images | 38,833 | 16,252 (of 16,894: photos showing walls, rooms or people left out) |
| Movements | 29 | 18 (the twentieth-century movements still in copyright are missing) |
| Palette colours in the data | 133 of 512 (the report says 141) | 102 of 512 (mean RGB), 125 (HSV mean) |
| Built with | PHP 5 (colours) + D3 v2 | NumPy (colours) + plain SVG and JavaScript, no dependencies |

## Why the 2026 colours are greyer, and what was done

Weighted by stream area, the 2015 colours have a mean saturation of 0.41; the 2026 data, with the
same method (mean RGB), 0.24, with the same brightness. It is so in every movement, and the
computation is not the cause: the dominant colour (most frequent pixel) instead of the mean
gives 0.23, and the palette snapping changes almost nothing. Possible reasons:

- **The 2015 file probably lost its greys.** Six greyish colours, `#6d6d6d`, `#6d6d49`,
  `#929292`, `#92926d`, `#6d4949` and `#926d6d`, have no row at all in the 2015 `data.csv`, not
  even with the 0.001 that stands for zero. In the 2026 data they hold 46 % of the works, and in
  2015 colours right next to them are common (`#494949`, `#6d6d92`, `#6d9292`). The report counts
  141 colours and the file has 133, so some may have been lost between the two. Which ones is not
  recorded, so this cannot be proved. Counting only the colours the 2015 file has, the 2026
  saturation is 0.30 instead of 0.25: about a third of the difference.
- **The mean cancels complementary colours.** Yellow and blue, or red and green, average to
  grey; a yellow, blue and red Kandinsky comes out almost grey. This was so in 2015 too.
- **The photos.** Commons has museum photographs, with true colour, frames, and sometimes the
  wall, the room, visitors or the street around the work; 2015 used web images, often more
  saturated. The 2015 images are lost, so that part cannot be checked.
- **Colour profiles.** About 10 % of the files are Adobe RGB or eciRGB; read as if they were
  sRGB, they look duller.

So the 2026 data now:

1. **Converts every image to sRGB** with its embedded profile ([`scripts/extract_colour.py`](../scripts/extract_colour.py)).
2. **Leaves out 642 photos (3.8 %) that show more than the work**: wall, room, architecture,
   visitors, a street, a sign or a letter. A logistic regression on the SigLIP 2 image
   embeddings, trained on 240 borderline images labelled by eye plus the clear cases from
   zero-shot prompts ([`scripts/screen_viz.py`](../scripts/screen_viz.py),
   [`scripts/screen_viz_fit.py`](../scripts/screen_viz_fit.py)); on the hand-labelled images it
   gets 90 % right in cross-validation (precision 0.94, recall 0.82). For prehistory, antiquity
   and graffiti a wall, rock face or lettering is the work, so only people and signs count
   there. The list is [`data_manifest/viz_exclude.csv`](../data_manifest/viz_exclude.csv); the
   classification still uses every image.
3. **Averages in HSV on the 2026 page**: mean saturation, mean brightness, and the hue averaged
   on the colour wheel, weighted by each pixel's chroma, so grey pixels don't pull the hue.

| Weighted saturation | |
|---|---:|
| 2015 data (mean RGB, web images) | 0.41 |
| 2026, mean RGB, as before | 0.24 |
| 2026, mean RGB, sRGB and photos left out (comparison page) | 0.25 |
| 2026, the same, counting only the colours the 2015 file has | 0.30 |
| 2026, HSV mean, sRGB and photos left out (2026 page) | 0.30 |

The HSV mean is not the 2015 method, so the comparison page keeps the mean RGB for both years.
The two 0.30s are a coincidence: one leaves colours out, the other averages differently.

## The 2015 page

The original `index.html` and `data.csv` (emailed on 2015-06-30) survived. The page was nearly
done; three things were still missing, and are finished here:

1. **The tooltip follows the mouse** (in 2015 it sat at a fixed position).
2. **An image per colour and movement in the tooltip** (in 2015 it was one test image). The
   2015 images are lost, so the tooltip shows the 2026 work closest to that colour, when there
   is one, and says so.
3. **Movement names on the x axis** instead of the numbers 1 to 29.

Kept from 2015: the white chart, the 1350 × 600 layout, the silhouette offset, cardinal curves
(tension 0.7, so neighbouring streams sometimes overlap, as they did), the values as they are,
streams fading to 0.6 around the hovered one with a 0.5 px black outline, and the white vertical
line that follows the mouse.

What reading the 2015 code and data showed:

- The streams were coloured by layer index through a fixed list (`z(i)`), not by key. The list
  happens to follow the file's order exactly, so every stream did get its own colour.
- Zero shares were written as 0.001, so every colour runs through every movement.
- A movement's values add up to between 0.64 and 1.66, not to 1, so the band's height varied.
  How the shares were normalized in 2015 is not recorded.
- One row group has an empty key (a blank line in the export); the port leaves it out.
- 133 colours have a row, against the 141 in the report. Six common greyish ones are among the
  missing (see [above](#why-the-2026-colours-are-greyer-and-what-was-done)).
- The levels are spelled `00 24 49 6d 92 b6 da ff`, with a few `48` for `49`. The 2026 data
  uses the same spelling, so colours match across the two years.

The original `index.html` stays in the private archive; `streamgraph-2015/data.csv` is the 2015
data file, unchanged.

## Comparing the two

`compare.html` rescales the 2015 values so that each movement adds up to 100 %. Both panels use
one colour list and one stacking order (dark at the bottom), and an isolated colour is drawn on
one scale in both panels. Some of what they show holds in both years. Near-black (#242424), for
example, drops from Realism to Impressionism, from 13.0 % to 1.2 % of the works in 2015 and from
6.4 % to 1.4 % in 2026, and in Baroque it is 8.8 % and 9.0 %. Its peak does not hold: Realism in
2015, Baroque in 2026.

Overall the 2026 panel is greyer, and part of that is probably the 2015 file: six greyish colours
that hold 46 % of the 2026 works are missing from it (see above). Their streams appear only in the
2026 panel, and the tooltip says "not in the file" for 2015 instead of 0 %.

## The scatterplot

In 2015 the second chart placed every image by its mean colour, luminance on x and red on y, and
drew each one as a 10 × 10 px thumbnail. With 38,833 images it was too heavy for the browser, and
only a screenshot made it into the report; the page and the images are lost.

`scatter.html` redraws it from the 2026 dataset on a canvas: 16,252 works (the photos showing
walls, rooms or people left out, as in the streamgraph), each a point in its
own mean colour, on the same axes. Movements can be brought forward (the others stay as grey
marks), the view zooms (buttons or Ctrl + scroll) and pans, and hovering shows the work, its
movement, author and licence, with the image loaded from Wikimedia Commons or the Met. A click
opens the work's source page. A table gives the median luminance and red per movement.

Red and luminance go together, so the works lie along a diagonal; a point above it is redder
than its brightness alone would make it. Mean colours are of the whole image, frames and
backgrounds included.

**Thumbnails, locally.** `scripts/build_scatter_atlas.py` builds `viz/local/atlas.jpg`, every
downloaded image as a 16 × 16 px tile. When that file is there, the page offers a "Thumbnails"
view that draws each work as its own image, as in 2015. The atlas is git-ignored and not
published: it is a collage of the images, and most of their licences ask for attribution per
work, which the hover tooltip gives and a collage would not.

## Files

- `index.html`, `compare.html`, `streamgraph-2015/index.html`: the pages. No libraries, no
  build step.
- `data.js` (HSV mean, for `index.html`) and `data-mean.js` (mean RGB, for `compare.html`): 2026
  data, generated by [`scripts/build_streamgraph.py`](../scripts/build_streamgraph.py) from
  `data/features/colour.npz` and the manifest. Numbers plus each example's title,
  author, licence and links. The example images are loaded from Wikimedia Commons or the Met
  when the page is viewed; none are stored here.
- `scatter-points.js` (mean colour and movement per work) and `scatter-meta.js` (title, author,
  licence and a compact image link per work, loaded after the first draw): generated by
  [`scripts/build_scatter.py`](../scripts/build_scatter.py).
- `local/`: the thumbnail atlas, built locally, git-ignored.
- `streamgraph-2015/data.csv`: the 2015 data. `streamgraph-2015/data.js` is generated from it by
  [`scripts/build_streamgraph_2015.py`](../scripts/build_streamgraph_2015.py).
- `exclude_examples.txt`: images never shown as an example (they still count in the shares and
  are drawn in the scatterplot, without image or title).

## View it

The data is loaded with plain `<script>` tags, so opening the pages from disk works in most
browsers. Or serve the folder:

```powershell
python -m http.server 8792 --directory viz
```

and open <http://localhost:8792>.

## Embed it

Copy the whole `viz/` folder and embed a page in an iframe, e.g.

```html
<iframe src="/art-colour/compare.html" title="Colour across art history, 2015 and 2026" style="width:100%;height:980px;border:0"></iframe>
```

Below 760 px of width the streamgraphs scroll horizontally instead of squeezing the labels; the
scatterplot fills the width. In an iframe the scatterplot needs about 1,000 px of height
(`scatter-meta.js` is 2.4 MB and loads after the chart is drawn).
