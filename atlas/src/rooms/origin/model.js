// The numbers of the room and the geometry of its streams. No DOM here: atlas/test/origin.test.mjs
// reads the drawn paths back and compares them with viz/streamgraph-2015/data.csv.

const LEVELS = ['00', '24', '49', '6d', '92', 'b6', 'da', 'ff'];
const channels = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

export const luminance = (r, g, b) => 0.299 * r + 0.587 * g + 0.114 * b; // the 2015 formula

/** The 2015 file writes the third level as 48 or 49. One spelling, so colours match across the years. */
export const canonical = (hex) => `#${channels(hex).map((v) => LEVELS.reduce((a, b) =>
  (Math.abs(parseInt(b, 16) - v) < Math.abs(parseInt(a, 16) - v) ? b : a))).join('')}`;

/**
 * original: the 2015 file as it is: its colours in its order, its values.
 * both: the movements the two years share, one colour list, dark to light, each movement adding up to 1.
 */
export function build({ movements, y2015, y2026 }) {
  const all = movements.map((_, j) => j), cols = all.filter((j) => movements[j].works2026 !== null);
  const light = (h) => luminance(...channels(h));
  const keys = [...new Set([...y2015.colours.map(canonical), ...y2026.colours])].sort((p, q) => light(p) - light(q) || p.localeCompare(q));
  const at = new Map(keys.map((k, i) => [k, i]));
  const blank = () => keys.map(() => new Array(cols.length).fill(0));
  const before = blank(), after = blank(), least = []; // least: what the file's 0.001, its zero, became
  y2015.colours.forEach((c, k) => cols.forEach((m, j) => { before[at.get(canonical(c))][j] += y2015.values[k][m]; }));
  cols.forEach((_, j) => {
    const sum = before.reduce((s, row) => s + row[j], 0);
    for (const row of before) row[j] /= sum;
    least.push(0.001 / sum);
  });
  y2026.colours.forEach((c, k) => cols.forEach((m, j) => { after[at.get(c)][j] = y2026.counts[k][m] / movements[m].works2026; }));
  return {
    movements,
    original: { keys: y2015.colours, cols: all, shares: [y2015.values], curve: 'cardinal' },
    both: { keys, cols, shares: [before, after], curve: 'bump', least },
  };
}

/**
 * Colours that are common in 2026 and have no row at all in the 2015 file, not even a zero. They are
 * mid greys and near greys whose neighbours in the palette are common in 2015, and the 2015 report
 * counts 141 colours where the file has 133: the file has probably lost them. share: of the 2026 works.
 */
export function missing2015({ movements, y2015, y2026 }, common = 0.01) {
  const had = new Set(y2015.colours.map(canonical)), works = movements.reduce((s, m) => s + (m.works2026 ?? 0), 0);
  const gone = y2026.colours.map((c, k) => ({ c, share: y2026.counts[k].reduce((s, n) => s + (n ?? 0), 0) / works })).filter((x) => !had.has(x.c) && x.share > common);
  return { colours: gone.map((x) => x.c), share: gone.reduce((s, x) => s + x.share, 0) };
}

export const totals = (share) => share[0].map((_, j) => share.reduce((s, row) => s + row[j], 0));

/** Streams piled in order around a centre line (d3's "silhouette"); a stream alone is centred by itself. */
export function stack(share, only = null) {
  if (only !== null) return share.map((row) => ({ lo: row.map((v) => -v / 2), hi: row.map((v) => v / 2) }));
  let edge = totals(share).map((t) => -t / 2);
  return share.map((row) => { const lo = edge; edge = lo.map((v, j) => v + row[j]); return { lo, hi: edge }; });
}

const CURVES = {
  // d3 v2 "cardinal" at tension 0.7, as the 2015 page used it: neighbours may overlap a little
  cardinal(p, i) {
    const a = (1 - 0.7) / 2, at = (k) => p[Math.min(p.length - 1, Math.max(0, k))];
    const pull = (k) => [a * (at(k + 1)[0] - at(k - 1)[0]), a * (at(k + 1)[1] - at(k - 1)[1])];
    const s = pull(i), e = pull(i + 1);
    return [[p[i][0] + s[0], p[i][1] + s[1]], [p[i + 1][0] - e[0], p[i + 1][1] - e[1]]];
  },
  // level at every movement: borders never cross
  bump(p, i) { const x = (p[i][0] + p[i + 1][0]) / 2; return [[x, p[i][1]], [x, p[i + 1][1]]]; },
};

/** One stream as an SVG path. along: where each movement is; lo, hi: the borders, in pixels. */
export function streamPath(along, lo, hi, curve, upright = false) {
  const put = ([a, b]) => (upright ? `${b.toFixed(2)},${a.toFixed(2)}` : `${a.toFixed(2)},${b.toFixed(2)}`);
  const run = (p) => p.slice(1).map((q, i) => `C${[...CURVES[curve](p, i), q].map(put).join(' ')}`).join('');
  const top = along.map((a, j) => [a, hi[j]]), back = along.map((a, j) => [a, lo[j]]).reverse();
  return `M${put(top[0])}${run(top)}L${put(back[0])}${run(back)}Z`;
}

/** The commonest colours of one movement: [{ k, share }] */
export const commonest = (share, j, n) => share.map((row, k) => ({ k, share: row[j] })).sort((a, b) => b.share - a.share).slice(0, n);

/** points.bin -> columns for the scatterplot */
export function readPoints(bytes) {
  const n = bytes.length / 4, lum = new Float32Array(n), red = new Uint8Array(n), movement = new Uint8Array(n), colour = new Array(n);
  for (let i = 0; i < n; i++) {
    const [r, g, b, m] = bytes.subarray(i * 4, i * 4 + 4);
    lum[i] = luminance(r, g, b); red[i] = r; movement[i] = m; colour[i] = `rgb(${r},${g},${b})`;
  }
  return { n, lum, red, movement, colour };
}

const median = (list) => { const s = Float32Array.from(list).sort(), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };

/** m: index of a movement, or -1 for every work. redder: share with more red than a grey of the same luminance. */
export function summary(points, m = -1) {
  const lum = [], red = [];
  let redder = 0;
  for (let i = 0; i < points.n; i++) {
    if (m >= 0 && points.movement[i] !== m) continue;
    lum.push(points.lum[i]); red.push(points.red[i]);
    if (points.red[i] > points.lum[i]) redder++;
  }
  return { works: lum.length, lum: median(lum), red: median(red), redder: redder / lum.length };
}
