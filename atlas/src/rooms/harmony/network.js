// The figure: colours around a circle, links between them. SVG over the empty stage.
// It only draws and reports what was pointed at; index.js decides.

import { select } from 'd3';
import { h } from '../../core/controls.js';
import { cssColour } from '../../core/oklab.js';
import { curve, id, places, same, width } from './model.js';

const NS = 'http://www.w3.org/2000/svg';

export function createNetwork(host, colours, { names, onColour, onPair, onNothing, onHover }) {
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', 'net');
  svg.setAttribute('aria-hidden', 'true'); // the figure is labelled; the reading has the facts
  host.append(svg);
  const root = select(svg);
  const linksAt = root.append('g'), hitsAt = root.append('g'), nodesAt = root.append('g');
  root.on('click', (e) => { if (e.target === svg) onNothing(); });
  const { angle, order } = places(colours);
  let box = null, at = [], centre = [0, 0], now = { pairs: [], shares: [], colour: null, pair: null, cursor: null };

  const nodes = nodesAt.selectAll('g').data(colours.map((c, i) => ({ c, i }))).join('g').attr('class', 'node').attr('data-colour', (d) => id(d.c));
  nodes.append('circle').attr('class', 'reach').attr('r', 17);
  nodes.append('circle').attr('class', 'halo');
  nodes.append('circle').attr('class', 'dot').attr('fill', (d) => cssColour(...d.c.lab));
  nodes.append('text');
  const lines = (i) => (box.small ? names[i].split(' ') : [names[i]]); // two short lines on a phone
  nodes.on('click', (e, d) => onColour(d.i)).on('pointerenter', (e, d) => onHover({ colour: d.i }, at[d.i])).on('pointerleave', () => onHover(null));

  const radius = (i) => (box.small ? 4.5 : 6) + (box.small ? 7 : 12) * Math.sqrt(now.shares[i] ?? 0);

  /** box: { x, y, w, h, small } the part of the host free for the drawing, labels included */
  function place(b) {
    box = b;
    const side = b.small ? 102 : 142, up = b.small ? 46 : 48;
    const ry = Math.max(60, b.h / 2 - up), rx = Math.max(60, Math.min(b.w / 2 - side, ry * 1.42));
    centre = [b.x + b.w / 2, b.y + b.h / 2];
    at = angle.map((a) => [centre[0] + rx * Math.sin(a), centre[1] - ry * Math.cos(a)]);
    draw();
  }

  /** Names go outwards from their colour. Near the top and the bottom the circle is flat, so each one
   *  is moved a line beyond the one before it, from the sides to the middle. */
  function labels(shown) {
    const line = 15, out = [];
    const side = (i) => (Math.abs(Math.sin(angle[i])) < 0.09 ? 'middle' : Math.sin(angle[i]) > 0 ? 'start' : 'end');
    for (const up of [-1, 1]) {
      const half = angle.map((_, i) => i).filter((i) => Math.sign(-Math.cos(angle[i])) === up).sort((a, b) => Math.abs(Math.cos(angle[a])) - Math.abs(Math.cos(angle[b])));
      const last = { start: -Infinity, end: -Infinity };
      for (const i of half) {
        const s = side(i), r = radius(i) + (s === 'middle' ? 13 : 9), own = up * (at[i][1] - Math.cos(angle[i]) * r - centre[1]);
        const y = Math.max(own, (s === 'middle' ? Math.max(last.start, last.end) : last[s]) + line);
        if (s !== 'middle' && shown(i)) last[s] = y + (lines(i).length - 1) * 12;
        out[i] = { s, x: s === 'middle' ? 0 : Math.sin(angle[i]) * r, y: centre[1] + up * y - at[i][1] };
      }
    }
    return out;
  }

  function draw() {
    if (!box) return;
    const { pairs, colour, pair, cursor, faint } = now;
    const lit = (p) => (pair ? same(p, pair) : colour === null || p.c.includes(colour));
    const key = (p) => p.c.join('-'), path = (p) => curve(at[p.c[0]], at[p.c[1]], centre);
    linksAt.classed('faint', Boolean(faint) && !pair && colour === null);
    linksAt.selectAll('path').data(pairs, key).join('path').attr('class', 'link').attr('d', path)
      .style('stroke-width', (p) => `${(width(p.ratio) * (box.small ? 0.7 : 1) * (faint ? 0.3 : 1)).toFixed(2)}px`)
      .attr('data-holds', (p) => p.holds ?? null).classed('dim', (p) => !lit(p)).classed('picked', (p) => same(p, pair));
    hitsAt.selectAll('path').data(pairs, key).join('path').attr('class', 'hit').attr('d', path)
      .on('click', (e, p) => onPair(p)).on('pointerenter pointermove', (e, p) => { const r = svg.getBoundingClientRect(); onHover({ pair: p }, [e.clientX - r.left, e.clientY - r.top]); })
      .on('pointerleave', () => onHover(null));
    const near = new Set(pairs.filter(lit).flatMap((p) => p.c));
    const chosen = (i) => (pair ? pair.c.includes(i) : i === colour);
    nodes.attr('transform', (d) => `translate(${at[d.i].map((v) => v.toFixed(1)).join(' ')})`)
      .classed('dim', (d) => (pair || colour !== null) && !chosen(d.i) && !near.has(d.i)).classed('chosen', (d) => chosen(d.i))
      .classed('cursor', (d) => d.i === cursor).classed('named', (d) => chosen(d.i) || d.i === cursor || (near.has(d.i) && (near.size <= 14 || colour !== null)));
    nodes.select('.dot').attr('r', (d) => radius(d.i));
    nodes.select('.halo').attr('r', (d) => radius(d.i) + 4);
    const name = labels((i) => !box.small || nodes.filter((d) => d.i === i).classed('named'));
    nodes.select('text').attr('text-anchor', (d) => name[d.i].s).selectAll('tspan').data((d) => lines(d.i).map((text, k, all) => ({ ...name[d.i], text, k: k - (all.length - 1) / 2 }))).join('tspan')
      .attr('x', (d) => d.x).attr('y', (d) => d.y + d.k * 12).text((d) => d.text);
  }

  return {
    order, place,
    where: (i) => at[i],
    show(next) { now = { ...now, ...next }; draw(); },
    remove() { svg.remove(); },
  };
}

/** Two colours side by side, as they are in the works. */
export const chips = (colours, list) => h('span.pair-chips', { 'aria-hidden': 'true' }, list.map((i) => h('i', { style: { background: cssColour(...colours[i].lab) } })));

