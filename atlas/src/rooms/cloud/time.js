// Time in the cloud room: the timeline (play, scrub) and the measures drawn on the same axis.
// Data: time.json, time_bins.bin, time_clouds.bin, written by scripts/atlas/time/build.py.
//
// The timeline stops at periods only. Between two stops the cloud moves in a straight line from
// one to the other: that is drawing, not data, so no number is shown for it.

import { button, h } from '../../core/controls.js';
import { union } from './model.js';

// Fixed scales. Contrast is in the units of lightness and gets the same span, so that a flat line
// looks flat. The ends of every scale are written beside it.
export const MEASURES = [
  { id: 'lightness', scale: 100, from: 35, to: 65, digits: 0 },
  { id: 'chroma', scale: 100, from: 3, to: 7, digits: 1 },
  { id: 'variety', scale: 1, from: 5, to: 30, digits: 0 },
  { id: 'cool', scale: 100, from: 0, to: 40, digits: 0, unit: '%' },
  { id: 'contrast', scale: 100, from: 2, to: 32, digits: 0 },
];

export async function loadTime(data, bins) {
  const [info, more, flat] = await Promise.all([data.json('time.json'), data.bin('time_bins.bin'), data.bin('time_clouds.bin')]);
  const { bins: all, index } = union(bins, more), n = more.length / 3;
  const clouds = info.periods.map((_, k) => {
    const out = new Float32Array(all.length / 3);
    for (let i = 0; i < n; i++) out[index[i]] = flat[k * n + i];
    return out;
  });
  return { ...info, bins: all, clouds, label: (k) => `${info.periods[k].from}–${info.periods[k].to}` };
}

/** The century of a period, as named in time.json: "1500-1599". */
export const centuryOf = (era, k) => Object.keys(era.trends).find((c) => {
  const [lo, hi] = c.split('-').map(Number);
  return era.periods[k].from >= lo && era.periods[k].from <= hi;
});

/** "0.53" of lightness -> "53", in the page's number format */
export function show(m, x, locale, unit = m.unit ?? '') {
  const v = (x * m.scale).toLocaleString(locale, { minimumFractionDigits: m.digits, maximumFractionDigits: m.digits });
  return v + unit;
}

const NS = 'http://www.w3.org/2000/svg';
const W = 1000, H = 100; // the drawing stretches to its box; strokes keep their width

function chart(era, m) {
  const last = era.periods.length - 1, d = era.measures[m.id];
  const at = (k, v) => `${((k / last) * W).toFixed(1)} ${(H - ((v * m.scale - m.from) / (m.to - m.from)) * H).toFixed(1)}`;
  const line = (vs) => vs.map((v, k) => (v === null ? '' : `${k && vs[k - 1] !== null ? 'L' : 'M'}${at(k, v)}`)).join('');
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  svg.setAttribute('preserveAspectRatio', 'none');
  svg.setAttribute('aria-hidden', 'true');
  const add = (cls, path) => { const p = document.createElementNS(NS, 'path'); p.setAttribute('class', cls); p.setAttribute('d', path); svg.append(p); };
  add('floor', `M0 ${H}H${W}`);
  add('band', `${line(d.high)}${d.low.map((v, k) => [k, v]).reverse().map(([k, v]) => `L${at(k, v)}`).join('')}Z`);
  add('wikiart', line(d.wikiart));
  add('all', line(d.value));
  add('open', d.open.map((v, k) => (v === null ? '' : `M${at(k, v)}h0`)).join(''));
  return svg;
}

/** onScrub(period) while the visitor moves through time; onPlay() for the button. */
export function createTimeline({ era, t, fmt, locale, signal, onScrub, onPlay }) {
  const T = (k, v) => t(`cloud.time.${k}`, v), last = era.periods.length - 1;
  const sample = (k) => t('cloud.sample', { works: fmt.int(era.periods[k].works), artists: fmt.int(era.periods[k].artists) });

  // ---- the head: lies over the figure, so it stays with the cloud on a phone
  const play = button(T('play'), onPlay, 'button.play');
  const when = h('strong'), who = h('span');
  const input = h('input', { type: 'range', min: '0', max: String(last), step: '1', 'aria-label': T('scrub'), oninput: () => onScrub(+input.value) });
  const head = h('div.time-head.panel', null, h('div.time-now', null, play, h('p', null, when, who)), h('div.range.time-range', null, input));

  // ---- the measures
  const rows = MEASURES.map((m) => {
    const value = h('b'), range = h('span'), trend = h('span.trend');
    const el = h('div.measure', null, h('p', null, T(`measures.${m.id}`), ' ', value, ' ', range, ' ', trend),
      h('div.plot', null, chart(era, m), h('i.cap', { 'aria-hidden': 'true' }, show(m, m.to / m.scale, locale)), h('i.base', { 'aria-hidden': 'true' }, show(m, m.from / m.scale, locale)),
        h('div.playhead.against'), h('div.playhead')));
    return { m, el, value, range, trend };
  });
  const years = h('p.years', { 'aria-hidden': 'true' }, era.periods.map((p, k) => (p.from % 100 ? null : h('span', { style: { '--at': k / last } }, String(p.from)))));
  const which = h('p.which');
  const stack = h('div.measures', null, which, rows.map((r) => r.el), years);
  const panel = h('section.time-panel', { 'aria-label': T('panel') }, stack, h('p.small', null, T('legend')), table());

  function table() {
    const cell = (m, k) => show(m, era.measures[m.id].value[k], locale);
    const span = (m, k) => T('range', { low: show(m, era.measures[m.id].low[k], locale), high: show(m, era.measures[m.id].high[k], locale) });
    const names = MEASURES.map((m) => h('th', { scope: 'col' }, T(`measures.${m.id}`)));
    return h('details', null, h('summary', null, T('table')), h('div.wide', { tabIndex: 0, role: 'group', 'aria-label': T('table') },
      h('table', null, h('caption', null, T('tableTrends')), h('thead', null, h('tr', null, h('th', { scope: 'col' }, T('century')), names.map((n) => n.cloneNode(true)))),
        h('tbody', null, Object.keys(era.trends).filter((c) => c !== 'all').map((c) => h('tr', null, h('th', { scope: 'row' }, T(`centuries.${c}`)), MEASURES.map((m) => h('td', null, change(m, c))))))),
      h('table', null, h('caption', null, T('tableValues')), h('thead', null, h('tr', null, h('th', { scope: 'col' }, T('period')), h('th', { scope: 'col' }, T('artists')), names)),
        h('tbody', null, era.periods.map((p, k) => h('tr', null, h('th', { scope: 'row' }, era.label(k)), h('td', null, fmt.int(p.artists)), MEASURES.map((m) => h('td', { title: span(m, k) }, cell(m, k)))))))));
  }

  /** What the measure does in a century: a direction only when it goes beyond chance. */
  function change(m, c) {
    const x = era.trends[c][m.id];
    if (!(x.q < 0.05)) return T('flat');
    return T(x.slope > 0 ? 'up' : 'down', { x: show(m, Math.abs(x.slope), locale, '') }) + (x.holds ? '' : T('weak'));
  }

  // dragging over the charts moves through time as the slider does
  const plot = stack.querySelector('.plot');
  let held = false;
  const scrub = (e) => {
    const r = plot.getBoundingClientRect(), k = Math.min(last, Math.max(0, Math.round(((e.clientX - r.left) / r.width) * last)));
    if (k !== +input.value) onScrub(k);
  };
  stack.addEventListener('pointerdown', (e) => { if (e.button) return; held = true; stack.setPointerCapture(e.pointerId); scrub(e); }, { signal });
  stack.addEventListener('pointermove', (e) => { if (held) scrub(e); }, { signal });
  for (const type of ['pointerup', 'pointercancel']) stack.addEventListener(type, () => { held = false; }, { signal });

  let century = null;
  return {
    head, panel,
    playing(on) { play.textContent = T(on ? 'pause' : 'play'); play.dataset.on = on; },
    /** period k against period q; ms: how long the cloud takes to get there */
    set(k, q, ms) {
      input.value = String(k);
      when.textContent = era.label(k);
      who.textContent = sample(k);
      input.setAttribute('aria-valuetext', `${era.label(k)}, ${sample(k)}`);
      stack.style.setProperty('--ms', `${ms}ms`);
      stack.style.setProperty('--now', k / last);
      stack.style.setProperty('--against', q / last);
      const c = centuryOf(era, k);
      for (const { m, value, range, trend } of rows) {
        const d = era.measures[m.id];
        value.textContent = show(m, d.value[k], locale);
        range.textContent = T('range', { low: show(m, d.low[k], locale), high: show(m, d.high[k], locale) });
        if (c !== century) trend.textContent = change(m, c);
      }
      if (c !== century) which.textContent = T('trendIn', { c: T(`centuries.${c}`) });
      century = c;
    },
  };
}
