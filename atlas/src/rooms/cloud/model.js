// What one movement uses more than another, from the share of pixels per OKLab bin.

/** Two clouds over the same bins -> difference, how far apart they are, and the colours that weigh most. */
export function compare(bins, a, b) {
  const n = a.length, diff = new Float32Array(n);
  let apart = 0;
  for (let i = 0; i < n; i++) {
    diff[i] = a[i] - b[i];
    apart += Math.abs(diff[i]) / 2; // half the sum = the share of pixels that would have to change bin
  }
  return { diff, apart, moreA: gather(bins, diff, 1, a, b), moreB: gather(bins, diff, -1, a, b) };
}

/**
 * Bins are too fine to read one by one. Starting from the largest, joins the bins within `reach`
 * of it, and repeats. Only bins of the asked sign are joined, so "more in A" never hides a "less".
 */
export function gather(bins, weight, sign, a, b, { count = 8, reach = 0.075 } = {}) {
  const n = weight.length, taken = new Uint8Array(n), groups = [];
  const by = Array.from({ length: n }, (_, i) => i).filter((i) => weight[i] * sign > 0).sort((i, j) => (weight[j] - weight[i]) * sign);
  for (const seed of by) {
    if (groups.length === count) break;
    if (taken[seed]) continue;
    const g = { bins: [], weight: 0, a: 0, b: 0, lab: [0, 0, 0] };
    for (const i of by) {
      if (taken[i]) continue;
      const d = Math.hypot(bins[i * 3] - bins[seed * 3], bins[i * 3 + 1] - bins[seed * 3 + 1], bins[i * 3 + 2] - bins[seed * 3 + 2]);
      if (d > reach) continue;
      const w = weight[i] * sign;
      taken[i] = 1;
      g.bins.push(i);
      g.weight += w;
      g.a += a[i];
      g.b += b[i];
      for (let k = 0; k < 3; k++) g.lab[k] += bins[i * 3 + k] * w;
    }
    g.lab = g.lab.map((x) => x / g.weight);
    groups.push(g);
  }
  return groups.sort((x, y) => y.weight - x.weight);
}

/**
 * Two lists of colours (L, a, b triplets) as one, the first in its own order, so that clouds over
 * either can be drawn, compared and turned into each other. index: where each of the second went.
 */
export function union(first, second) {
  const key = (v, i) => `${v[i * 3]},${v[i * 3 + 1]},${v[i * 3 + 2]}`;
  const at = new Map(Array.from({ length: first.length / 3 }, (_, i) => [key(first, i), i]));
  const index = new Uint32Array(second.length / 3), extra = [];
  for (let i = 0; i < index.length; i++) {
    let k = at.get(key(second, i));
    if (k === undefined) { k = (first.length + extra.length) / 3; extra.push(second[i * 3], second[i * 3 + 1], second[i * 3 + 2]); }
    index[i] = k;
  }
  const bins = new Float32Array(first.length + extra.length);
  bins.set(first);
  bins.set(extra, first.length);
  return { bins, index };
}
