// Where each period's block goes. No DOM here, so that it can be tested.

/**
 * Two rows that meet at an axis: skies grow up from it, trees grow down.
 * has: [sky shares, tree shares]; size 0: all as tall as their row; 1: as tall as the share of
 * works that have the element, the largest share of the two rows filling its row.
 */
export function layout({ x, y, w, h, axis, gap, count, has, size }) {
  const sky = Math.round((h - axis) * 0.6), rows = [sky, h - axis - sky], step = w / count;
  // one scale for both rows: a tree share and a sky share of the same height are the same share
  const unit = Math.min(...rows.map((r, j) => r / Math.max(...has[j]))), blocks = [];
  has.forEach((shares, j) => shares.forEach((v, k) => {
    const tall = rows[j] + (Math.min(rows[j], v * unit) - rows[j]) * size;
    blocks.push({ x: x + k * step, y: j ? y + sky + axis : y + sky - tall, w: step - gap, h: tall });
  }));
  return { blocks, sky, unit };
}

/** The period a key moves to, or null if the key is not for moving. */
export function nearestPeriod(key, i, count) {
  const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: count - 1 }[key];
  return to === undefined ? null : Math.min(count - 1, Math.max(0, to));
}
