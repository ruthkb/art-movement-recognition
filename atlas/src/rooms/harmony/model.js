// The room's arithmetic, without a page: where each colour stands on the circle, how a link is
// drawn, which pairs a choice brings up. Numbers come from scripts/atlas/harmony/build.py.

const RING = ['pink', 'red', 'orange', 'brown', 'yellow', 'beige', 'olive', 'green', 'teal', 'blue', 'violet'];
const NEUTRAL = ['black', 'grey', 'white'];
const GAP = 0.9; // empty places on each side of the neutrals

/** Angle of each colour, in radians clockwise from the top. The hues go round; the neutrals stand together below. */
export function places(colours) {
  const by = (list) => colours.map((c, i) => ({ ...c, i })).filter((c) => list.includes(c.hue))
    .sort((a, b) => list.indexOf(a.hue) - list.indexOf(b.hue) || a.level - b.level).map((c) => c.i);
  const hues = by(RING), greys = by(NEUTRAL), step = (2 * Math.PI) / (colours.length + 2 * GAP);
  const angle = new Array(colours.length);
  greys.forEach((i, k) => { angle[i] = Math.PI + ((greys.length - 1) / 2 - k) * step; });
  const from = Math.PI + ((greys.length - 1) / 2 + 1 + GAP) * step;
  hues.forEach((i, k) => { angle[i] = from + k * step; });
  return { angle, order: [...hues, ...greys] };
}

export const id = (c) => (c.tone ? `${c.hue}-${c.tone}` : c.hue);

/** Stroke width from the ratio alone: 1.2 is a thin line, 2 a heavy one; 0.5 is as heavy as 2. */
export const width = (ratio) => Math.min(11, 1.2 + 8 * Math.abs(Math.log2(Math.max(ratio, 0.05))));

/** A curve between two places, drawn towards the centre so that near colours stay near the rim. */
export function curve([x1, y1], [x2, y2], [cx, cy]) {
  const pull = 0.62, mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
  return `M${x1.toFixed(1)} ${y1.toFixed(1)}Q${(mx + (cx - mx) * pull).toFixed(1)} ${(my + (cy - my) * pull).toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
}

const strongest = (a, b) => Math.abs(Math.log(Math.max(b.ratio, 1e-3))) - Math.abs(Math.log(Math.max(a.ratio, 1e-3)));

/** The pairs drawn: every link above chance, or every pair rarer than chance, strongest first. */
export const drawn = (pairs, show) => pairs.filter((p) => p.is === (show === 'below' ? 'rare' : 'link')).sort(strongest);

/** Everything known about one colour: above, below, as chance would have it, not tested, and its shades. */
export function around(pairs, colour, count) {
  const mine = pairs.filter((p) => p.c.includes(colour)), of = (kind) => mine.filter((p) => p.is === kind).sort(strongest);
  const seen = new Set(mine.map(({ c }) => (c[0] === colour ? c[1] : c[0])));
  return { above: of('link'), below: of('rare'), chance: of('chance'), few: of('few'), absent: count - 1 - seen.size };
}

export const other = (pair, colour) => (pair.c[0] === colour ? pair.c[1] : pair.c[0]);
export const same = (p, q) => Boolean(p && q && p.c[0] === q.c[0] && p.c[1] === q.c[1]);
