# Atlas cromático (front end)

An interactive atlas of colour in art. Vite, plain ES modules, Three.js and D3; it builds to static
files with relative paths.

The page is a viewing booth for colour: one screen, a neutral ground the visitor sets (dark, mid or
light), the 3D filling it and the text over it. It was chosen on 2026-12-22 over a second direction,
a white book that scrolls; that one is in the history, commit `ecfb99a`.

## Run

```powershell
# the rooms' data -> public/data/ (git-ignored): see Data, below
npm install
npm run dev                                  # http://localhost:8795
npm test                                     # OKLab against its published values
npm run build                                # static site -> dist/ (takes public/data/ with it)
```

`dist/` contains mosaics of small images: public-domain and CC0 works and, in the Galaxy only, photos
whose licence asks for a credit, which goes with them. Images from WikiArt are never in it. The published copy is a folder of the portfolio,
[ruthkb-minimal](https://ruthkb.github.io/ruthkb-minimal/research/art-movement-recognition/atlas/).

`?lang=pt` or `?lang=en` sets the language. `?n=100000` replaces the works by that many made-up
points. In the console, `await atlas.stage.measure(60)` gives the time per frame, GPU included.

## Where things are

| Path | What |
|---|---|
| `src/core/stage.js` | the single WebGL canvas; rooms draw through a port |
| `src/core/room.js` | **what a room is**: `mount(ctx)` and `unmount()`, and everything in `ctx` |
| `src/core/data.js` | loads the data contract; synthetic works for tests |
| `src/core/oklab.js` | OKLab, and plain colour names |
| `src/core/controls.js` | form controls, tooltip, pointer and keyboard gestures |
| `src/core/text.js` | every string, Portuguese and English |
| `src/rooms/<room>/` | `cloud`, `galaxy`, `harmony`, `elements` and `origin` |
| `src/main.js`, `src/style.css` | the page around the rooms: layout, type, navigation |

A session that builds a room replaces `src/rooms/<room>/index.js` and adds its strings to
`text.js`. It fills `ctx.slots` (heading, lead, controls, figure, reading, note) and does not
style them: `src/style.css` does. `slots.reading` must give the figure's facts as text.

## Data

Every room reads its own files, which git ignores; each script describes its files at the top.
Rebuild them, from the root of the repository and one after the other, whenever
`data/atlas/works.parquet` or the colour histograms change:

    python -I -X utf8 scripts/atlas/export_cloud.py     Cloud, movements
    python -I -X utf8 scripts/atlas/time/build.py       Cloud, periods
    python -I -X utf8 scripts/atlas/harmony/build.py    Harmony
    python -I -X utf8 scripts/atlas/build_galaxy.py     Galaxy
    python -I -X utf8 scripts/atlas/elements/build.py   Elements

- In the Galaxy every per-work file follows the order of `works.json`. The first `shown` works may be
  shown as images. So may the rows in `credited`, always with the credit of the photo: next to the work
  when it is chosen, and in `data/credits.html`. `scripts/atlas/credits.py` finds whom to credit and says
  which works stay out (graffiti, painters who died after 1955). All the others are only ever a dot in
  their own colour, with the title and, when there is one, the link.
- The Galaxy puts **one** mosaic on the GPU: 24 px tiles, 4096 x 4096 pixels at most, about 85 MB of
  video memory with its mipmaps (2048 on phones). More images need smaller tiles, not a second page.
- The map is drawn from `works.json`, `lab.bin` and the two `pos_*.bin`. Titles, links, neighbours and
  images arrive after it.
- For a Commons work the larger picture is asked from Wikimedia when a visitor selects it.
