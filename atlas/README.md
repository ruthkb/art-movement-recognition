# Atlas cromático (front end)

An interactive atlas of colour in art. Vite, plain ES modules, Three.js and D3; it builds to static
files with relative paths.

The page is a viewing booth for colour: one screen, a neutral ground the visitor sets (dark, mid or
light), the 3D filling it and the text over it. It was chosen on 2026-12-22 over a second direction,
a white book that scrolls; that one is in the history, commit `ecfb99a`.

## Run

```powershell
$env:ART_DATA = "<path to>\data"
python -I ..\scripts\atlas\build_sample.py   # sample data -> public/data/ (git-ignored)
python -I ..\scripts\atlas\export_cloud.py   # the real clouds of the 29 movements, over the sample ones
python -I ..\scripts\atlas\harmony\build.py  # the pairs of colours, for the Harmony room
npm install
npm run dev                                  # http://localhost:8795
npm test                                     # OKLab against its published values
npm run build                                # static site -> dist/ (takes public/data/ with it)
```

`dist/` contains a mosaic of small images of public-domain and CC0 works. Decide what to publish
before copying it anywhere.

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
| `src/rooms/<room>/` | `cloud`, `galaxy`, `harmony` and `origin` work; `elements` is a placeholder |
| `src/main.js`, `src/style.css` | the page around the rooms: layout, type, navigation |

A session that builds a room replaces `src/rooms/<room>/index.js` and adds its strings to
`text.js`. It fills `ctx.slots` (heading, lead, controls, figure, reading, note) and does not
style them: `src/style.css` does. `slots.reading` must give the figure's facts as text.

## Data

The format is described at the top of `scripts/atlas/build_sample.py`. Every per-work file follows
the order of `works.json`. The real data uses the same names in the same folder.

The other rooms read their own files, which git ignores. Rebuild them, from the root of the
repository, whenever `data/atlas/works.parquet` or the colour histograms change:

    python -I -X utf8 scripts/atlas/export_cloud.py     Cloud, movements
    python -I -X utf8 scripts/atlas/time/build.py       Cloud, periods
    python -I -X utf8 scripts/atlas/harmony/build.py    Harmony

- A work with `showImage: false` (WikiArt, and works whose licence asks for attribution) is only
  ever a dot in its own colour, with title and link.
- `thumbs` is optional. The galaxy puts **one** mosaic on the GPU: 4096 x 4096 pixels, about 85 MB
  of video memory with its mipmaps (2048 on phones). For 100,000 works use 16 px tiles or fewer
  images, not seven pages of 32 px.
- For a Commons work the larger picture is asked from Wikimedia when a visitor selects it.
