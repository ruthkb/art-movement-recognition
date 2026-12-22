// The streamgraphs, one or two panels in one SVG. Lying down on wide screens; standing on narrow
// ones, where the movements read from top to bottom.

import { stack, streamPath, totals } from './model.js';

const NS = 'http://www.w3.org/2000/svg';
const el = (name, attrs, parent) => {
  const e = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  parent?.append(e);
  return e;
};
const TILT = (38 * Math.PI) / 180, GAP = 30; // GAP: room for a panel's caption

/** host: the figure. captions: one element per panel. animate(ms, fn): the port's. */
export function createStreams(host, animate) {
  const svg = el('svg', { class: 'streams', 'aria-hidden': 'true' });
  host.append(svg);
  let view = null, panels = [], labels = [], marker = null, along = [], upright = false, box = null, alone = null, marked = 0, run = 0;

  /** view: { keys, cols, shares, curve }; names: [{ text, gone }]; captions: elements placed over the panels */
  function set(next, names, captions, only) {
    view = next;
    alone = only;
    box = null; // until place() gives the new panels their borders
    run++;
    svg.replaceChildren();
    panels = view.shares.map((share, i) => {
      const g = el('g', {}, svg);
      const paths = view.keys.map((c, k) => el('path', { fill: c, stroke: c, 'data-k': k, ...(share[k].some((v) => v > 0) ? {} : { class: 'none' }) }, g));
      return { share, paths, caption: captions[i], borders: null, middle: 0 };
    });
    marker = el('line', { class: 'marker' }, svg);
    labels = names.map(({ text, gone }) => { const e = el('text', gone ? { class: 'gone' } : {}, svg); e.textContent = text; return e; });
    dress();
  }

  const dress = () => {
    svg.classList.toggle('alone', alone !== null);
    for (const p of panels) p.paths.forEach((e, k) => e.classList.toggle('only', k === alone));
  };

  /** Pixel borders of every stream for what is shown now. Both panels keep one scale. */
  function borders() {
    const most = Math.max(...panels.flatMap((p) => (alone === null ? totals(p.share) : p.share[alone])));
    const scale = panels[0].size / most;
    return panels.map((p) => stack(p.share, alone).map(({ lo, hi }) => {
      const px = (v) => (upright ? p.middle + v * scale : p.middle - v * scale);
      return { lo: lo.map(px), hi: hi.map(px) };
    }));
  }

  const draw = () => {
    for (const p of panels) p.paths.forEach((e, k) => { const b = p.borders[k]; e.setAttribute('d', streamPath(along, b.lo, b.hi, view.curve, upright)); });
  };

  /** next: { left, top, right, bottom } in figure pixels */
  function place(next, standing) {
    if (next.right - next.left < 60 || next.bottom - next.top < 60) return;
    box = next;
    upright = standing;
    run++;
    const widths = labels.map((e) => e.getComputedTextLength()), n = view.cols.length;
    const widest = Math.max(...widths);
    if (upright) {
      const left = box.left + widest + 10, w = box.right - left, gap = panels.length > 1 ? 14 : 0;
      const size = (w - gap * (panels.length - 1)) / panels.length;
      for (const p of panels) p.caption.style.width = `${panels.length > 1 ? size : box.right - box.left}px`;
      const head = Math.max(...panels.map((p) => p.caption.offsetHeight));
      const top = box.top + head + 14, step = (box.bottom - top - 8) / (n - 1);
      along = view.cols.map((_, j) => top + j * step);
      panels.forEach((p, i) => {
        p.size = size;
        p.middle = left + i * (p.size + gap) + p.size / 2;
        Object.assign(p.caption.style, { left: `${panels.length > 1 ? p.middle - p.size / 2 : box.left}px`, top: `${box.top}px` });
      });
      labels.forEach((e, j) => { e.setAttribute('transform', `translate(${left - 10},${along[j]})`); e.setAttribute('dy', '.35em'); });
    } else {
      const foot = widest * Math.sin(TILT) + 20, first = widths[0] * Math.cos(TILT), left = box.left + first;
      along = view.cols.map((_, j) => left + (j * (box.right - left - 4)) / (n - 1));
      const each = (box.bottom - foot - box.top) / panels.length;
      panels.forEach((p, i) => {
        p.size = each - GAP;
        p.middle = box.top + i * each + GAP + p.size / 2;
        Object.assign(p.caption.style, { left: `${left}px`, top: `${box.top + i * each + (i ? 8 : 4)}px`, width: `${box.right - left}px` });
      });
      const y = box.bottom - foot + 12;
      labels.forEach((e, j) => { e.setAttribute('transform', `translate(${along[j] + 4},${y}) rotate(-38)`); e.setAttribute('dy', '.35em'); });
    }
    borders().forEach((b, i) => { panels[i].borders = b; });
    draw();
    mark(marked);
  }

  /** Leaves one colour, on one scale in both panels, or brings all back. */
  function isolate(k) {
    if (k === alone) return;
    const from = panels.map((p) => p.borders), mine = ++run;
    const focus = k ?? alone; // only this stream is seen moving; the others fade
    alone = k;
    dress();
    if (!box) return;
    const to = borders();
    const mix = (a, b, t) => a.map((v, j) => v + (b[j] - v) * t);
    panels.forEach((p, i) => { p.borders = to[i]; });
    if (k === null) draw();
    animate(480, (t) => {
      if (mine !== run) return;
      panels.forEach((p, i) => p.paths[focus].setAttribute('d',
        streamPath(along, mix(from[i][focus].lo, to[i][focus].lo, t), mix(from[i][focus].hi, to[i][focus].hi, t), view.curve, upright)));
    });
  }

  function mark(j) {
    marked = j;
    if (!box) return;
    const a = along[j], s = panels.map((p) => p.middle - p.size / 2), e = panels.map((p) => p.middle + p.size / 2);
    const lo = Math.min(...s) - 4, hi = Math.max(...e) + 4;
    for (const [k, v] of Object.entries(upright ? { x1: lo, x2: hi, y1: a, y2: a } : { x1: a, x2: a, y1: lo, y2: hi })) marker.setAttribute(k, v);
    labels.forEach((l, i) => l.classList.toggle('on', i === j));
  }

  return {
    svg, set, place, isolate, mark,
    get upright() { return upright; },
    light(k) {
      svg.classList.toggle('lit', k !== null);
      for (const p of panels) p.paths.forEach((e, i) => e.classList.toggle('on', i === k));
    },
    /** Which colour and movement are under a pointer event. */
    under(event) {
      const k = event.target.dataset?.k;
      if (k === undefined) return null;
      const r = svg.getBoundingClientRect(), a = upright ? event.clientY - r.top : event.clientX - r.left;
      return { k: +k, j: along.reduce((best, v, j) => (Math.abs(v - a) < Math.abs(along[best] - a) ? j : best), 0) };
    },
    /** The middle of a stream at a movement, in figure pixels. */
    point(k, j) {
      const { lo, hi } = panels[0].borders[k], b = (lo[j] + hi[j]) / 2;
      return upright ? [b, along[j]] : [along[j], b];
    },
    show(on) { svg.toggleAttribute('hidden', !on); },
  };
}
