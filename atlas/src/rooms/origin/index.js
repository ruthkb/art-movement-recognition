// Room 5. Where did this come from? The 2015 streamgraph from its own data, the 2026 rebuild
// beside it, the lost scatterplot redrawn, and the line from there to this atlas.
//
// 2015 and 2026 numbers are never mixed: each panel and each sentence says its year. The data is
// made by scripts/atlas/origin/build_origin.py from viz/, and is part of this folder.

import { button, h, segmented, select, tip } from '../../core/controls.js';
import { colourName, rgbToOklab } from '../../core/oklab.js';
import { build, canonical, commonest, missing2015, readPoints, summary, totals } from './model.js';
import { createScatter } from './scatter.js';
import { story } from './story.js';
import { createStreams } from './streams.js';
import streams from './streams.json';
import './style.css';

const VIEWS = ['2015', 'both', 'works', 'story'];
const WORKS_2015 = 38833; // viz/README.md
const FIRST = 'impressionism';
const DARK = '#242424';

export default {
  id: 'origin',
  async mount(ctx) {
    const { slots, port, t, fmt, lang, state, say, signal } = ctx;
    const bytes = await fetch(new URL('./points.bin', import.meta.url), { signal }).then((r) => {
      if (!r.ok) throw new Error(`points.bin: HTTP ${r.status}`);
      return r.arrayBuffer();
    });
    const model = build(streams), points = readPoints(new Uint8Array(bytes)), { movements } = model;
    slots.figure.querySelector('.no-webgl')?.remove(); // nothing in this room needs WebGL
    const phone = matchMedia('(max-width: 760px)');
    const lost = missing2015(streams), works2026 = fmt.int(points.n), shared = model.both.cols.length;

    let view = VIEWS.includes(state.get('view')) ? state.get('view') : '2015';
    let chosen = movements.findIndex((m) => m.id === state.get('m')); // -1: none yet, or every work
    let colour = state.get('c') ? canonical(`#${state.get('c')}`) : null;
    let cursor = null; // { k, j } under the keyboard

    const name = (m) => movements[m][lang];
    const tone = (hex) => fmt.colour(colourName(...rgbToOklab(...[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255))));
    const streaming = () => view === '2015' || view === 'both';
    const now = () => (view === 'both' ? model.both : model.original);
    const keyOf = (hex) => { const k = hex ? now().keys.findIndex((c) => canonical(c) === hex) : -1; return k < 0 ? null : k; };
    /** The column of the chosen movement in the present chart. */
    const column = () => {
      const { cols } = now(), first = movements.findIndex((m) => m.id === FIRST);
      return cols.indexOf(cols.includes(chosen) ? chosen : first); // 11 movements are only in 2015
    };
    /** A share as text. The 2015 file has three decimals, wrote zero as 0.001, and has no row for some colours. */
    const percent = (v, year, j) => {
      if (year === '2015' && v === 0) return t('origin.noRow');
      const zero = year === '2015' && v <= (view === 'both' ? model.both.least[j] : 0.001) * 1.000001;
      return zero ? t('origin.upTo', { v: `${fmt.one(0.1)}%` }) : `${fmt.one(v * 100)}%`;
    };
    const years = () => (view === 'both' ? ['2015', '2026'] : ['2015']);

    // ---- fixed parts
    slots.heading.textContent = t('questions.origin');
    const views = segmented({ label: t('origin.show'), value: view, options: VIEWS.map((v) => ({ value: v, label: t(`origin.views.${v}`) })), onChange: (v) => go(v) });
    let picker = null;
    const field = h('label.field', null, h('span', null, t('origin.movement')));
    const restore = button(t('origin.allColours'), () => isolate(null));
    slots.controls.append(views, field, restore);

    slots.figure.tabIndex = 0;
    slots.figure.setAttribute('role', 'group');
    const captions = [h('p.caption'), h('p.caption')];
    slots.figure.append(...captions);
    const chart = createStreams(slots.figure, (ms, fn) => port.animate(ms, fn));
    const scatter = createScatter(slots.figure, points, { across: t('origin.across'), up: t('origin.up'), greys: t('origin.greys') });
    const hint = tip(slots.figure);
    port.onGround = () => scatter.draw();

    // ---- what each view says
    const caption = (el, year, text) => el.replaceChildren(h('strong', null, year), ' ', h('span', null, text));

    function dress() {
      const numbers = { lost: fmt.percent(lost.share), n: fmt.int(WORKS_2015), works: works2026, shared, all: movements.length };
      slots.reading.parentElement.dataset.view = view;
      slots.lead.textContent = t(`origin.lead.${view}`, numbers);
      slots.note.replaceChildren(...t(`origin.notes.${view}`).map((s) => h('p', null, s.replace(/\{(\w+)\}/g, (_, k) => ({ ...numbers, ...range2015 })[k]))));
      slots.figure.setAttribute('aria-label', t(`origin.figure.${view}`, numbers));
      slots.figure.tabIndex = view === 'story' ? -1 : 0;
      chart.show(streaming());
      scatter.show(view === 'works');
      captions[0].hidden = view === 'story';
      captions[1].hidden = view !== 'both';
      if (streaming()) {
        caption(captions[0], '2015', t(view === 'both' ? 'origin.data2015Scaled' : 'origin.data2015'));
        caption(captions[1], '2026', t('origin.data2026', numbers));
        const k = keyOf(colour);
        if (k === null) colour = null;
        chart.set(now(), now().cols.map((m) => ({ text: name(m), gone: view === '2015' && movements[m].works2026 === null })), captions, k);
        chart.mark(column());
      }
      if (view === 'works') caption(captions[0], '2026', t('origin.redrawn'));
      const offered = view === '2015' ? model.original.cols : model.both.cols;
      const options = offered.map((m) => ({ value: movements[m].id, label: name(m) }));
      if (view === 'works') options.unshift({ value: '', label: t('origin.everyWork') });
      const value = view === 'works' ? (model.both.cols.includes(chosen) ? movements[chosen].id : '') : movements[now().cols[column()]].id;
      picker?.remove();
      picker = select({ label: t('origin.movement'), value, options, onChange: (id) => choose(movements.findIndex((m) => m.id === id)) });
      field.append(picker);
      field.hidden = view === 'story';
      restore.hidden = !streaming() || colour === null;
      if (view === 'works') scatter.choose(model.both.cols.includes(chosen) ? chosen : -1);
      read();
      layout();
    }

    const sums = totals(model.original.shares[0]);
    const range2015 = { least: fmt.percent(Math.min(...sums)), most: fmt.percent(Math.max(...sums)), used: model.original.keys.length };

    /** The same facts as text. */
    function read() {
      if (view === 'story') {
        const at = model.both.keys.indexOf(DARK), of = (id, i) => fmt.share(model.both.shares[i][at][model.both.cols.findIndex((m) => movements[m].id === id)]);
        slots.reading.replaceChildren(...story(ctx, { hex: DARK, a15: of('realism', 0), b15: of('impressionism', 0), a26: of('realism', 1), b26: of('impressionism', 1) }, () => { colour = DARK; go('both'); slots.figure.focus(); }));
        return;
      }
      if (view === 'works') {
        const m = model.both.cols.includes(chosen) ? chosen : -1, s = summary(points, m);
        const row = (key, value) => h('div', null, h('dt', null, t(`origin.${key}`)), h('dd', null, value));
        slots.reading.replaceChildren(h('section.facts', null, h('h2', null, m < 0 ? t('origin.everyWork') : name(m)),
          h('dl', null, row('works', fmt.int(s.works)), row('medianLuminance', fmt.int(s.lum)), row('medianRed', fmt.int(s.red)), row('redder', fmt.percent(s.redder)))));
        return;
      }
      const j = column(), who = name(now().cols[j]), only = keyOf(colour);
      slots.reading.replaceChildren(...now().shares.map((share, i) => {
        const year = years()[i], top = commonest(share, j, view === 'both' ? 8 : 14);
        const title = only === null
          ? t('origin.commonest', { who, year, n: top.length, sum: `${fmt.one(top.reduce((s, c) => s + c.share, 0) * 100)}%` })
          : t('origin.alone', { who, year, colour: tone(now().keys[only]), hex: now().keys[only], v: percent(share[only][j], year, j) });
        return h('section.mix', null, h('h2', null, title), h('ol', null, top.map(({ k, share: v }) => h('li', { style: { '--share': (v * 1000).toFixed(1) } },
          h('button', {
            type: 'button', 'aria-pressed': String(k === only), 'aria-label': `${tone(now().keys[k])} ${now().keys[k]}: ${percent(v, year, j)}`,
            onclick: () => { isolate(k === keyOf(colour) ? null : k); },
            onmouseenter: () => chart.light(k), onmouseleave: () => chart.light(null), onfocus: () => chart.light(k), onblur: () => chart.light(null),
          }, h('span.chip', { style: { background: now().keys[k] } }), h('span', null, percent(v, year, j)))))));
      }));
    }

    // ---- changes
    function go(v) {
      view = v;
      cursor = null;
      hint.hide();
      chart.light(null);
      views.set(v);
      state.set({ view: v === '2015' ? null : v });
      dress();
      save();
      say(`${t(`origin.views.${v}`)}. ${slots.lead.textContent}`);
    }

    const save = () => state.set({ m: chosen < 0 ? null : movements[chosen].id, c: colour ? colour.slice(1) : null });

    function choose(m, spoken = true) {
      chosen = m;
      save();
      if (view === 'works') scatter.choose(m); else chart.mark(column());
      picker.set(m < 0 ? '' : movements[m].id);
      read();
      if (spoken) say(slots.reading.querySelector('h2').textContent);
    }

    function isolate(k) {
      const back = slots.reading.contains(document.activeElement) ? [...slots.reading.querySelectorAll('button')].indexOf(document.activeElement) : -1;
      const lost = document.activeElement === restore;
      colour = k === null ? null : canonical(now().keys[k]);
      save();
      chart.light(null);
      chart.isolate(k);
      restore.hidden = k === null;
      read();
      if (back >= 0) slots.reading.querySelectorAll('button')[back]?.focus(); // the list was written again
      if (lost) slots.figure.focus();
      say(k === null ? t('origin.allBack') : [...slots.reading.querySelectorAll('h2')].map((e) => e.textContent).join('. '));
    }

    // ---- pointer
    const listen = (el, type, fn) => el.addEventListener(type, fn, { signal });
    const inside = (e) => { const r = slots.figure.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };

    function describe({ k, j }, x, y) {
      const hex = now().keys[k], m = now().cols[j];
      const rows = now().shares.map((share, i) => h('span.row', null, h('b', null, percent(share[k][j], years()[i], j)), ` ${t('origin.in', { year: years()[i] })}`));
      hint.show(x, y, h('span.chip', { style: { background: hex } }), h('strong', null, tone(hex)), h('span', null, `${hex}, ${name(m)}`), ...rows);
      return `${tone(hex)} ${hex}, ${name(m)}: ${rows.map((r) => r.textContent).join(', ')}`;
    }

    listen(chart.svg, 'pointermove', (e) => {
      const hit = e.pointerType === 'touch' ? null : chart.under(e);
      if (!hit) { if (e.pointerType !== 'touch') quiet(); return; }
      cursor = null;
      chart.light(hit.k);
      chart.mark(hit.j);
      describe(hit, ...inside(e));
    });
    const quiet = () => { hint.hide(); if (streaming()) { chart.light(null); chart.mark(column()); } };
    listen(chart.svg, 'pointerleave', quiet);
    listen(chart.svg, 'click', (e) => {
      const hit = chart.under(e);
      hint.hide();
      if (hit) choose(now().cols[hit.j], false);
      isolate(colour || !hit ? null : hit.k);
    });
    listen(scatter.canvas, 'pointermove', (e) => {
      const [x, y] = inside(e), i = scatter.find(x, y);
      if (i < 0) { hint.hide(); return; }
      hint.show(x, y, h('span.chip', { style: { background: points.colour[i] } }), h('strong', null, name(points.movement[i])),
        h('span', null, t('origin.dot', { lum: fmt.int(points.lum[i]), red: points.red[i] })));
    });
    listen(scatter.canvas, 'pointerleave', () => hint.hide());

    // ---- keyboard: along the movements, across the colours
    listen(slots.figure, 'keydown', (e) => {
      if (e.target !== slots.figure || e.altKey || e.metaKey || e.ctrlKey || view === 'story') return;
      const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
      if (view === 'works') {
        if (!step?.[0]) return;
        const list = [-1, ...model.both.cols];
        choose(list[(list.indexOf(list.includes(chosen) ? chosen : -1) + step[0] + list.length) % list.length]);
      } else if (e.key === 'Escape' && colour) isolate(null);
      else if (e.key === 'Enter' && cursor) { const { k } = cursor; isolate(colour ? null : k); }
      else if (step) walk(...(chart.upright ? [-step[1], step[0]] : step));
      else return;
      e.preventDefault();
    });

    function walk(dj, dk) {
      const { cols, shares, keys } = now(), only = keyOf(colour);
      const j = Math.min(cols.length - 1, Math.max(0, (cursor?.j ?? column()) + dj));
      let k = only ?? cursor?.k ?? commonest(shares[0], j, 1)[0].k;
      if (cursor && dk && only === null) {
        let next = k + dk; // colours that are not in this movement are stepped over
        while (next >= 0 && next < keys.length && shares.every((s) => s[next][j] <= 0.001)) next += dk;
        if (next >= 0 && next < keys.length) k = next;
      }
      cursor = { k, j };
      choose(cols[j], false);
      chart.light(only === null ? k : null);
      say(describe(cursor, ...chart.point(k, j)));
    }
    listen(slots.figure, 'blur', () => { cursor = null; quiet(); });

    // ---- layout: the figure keeps clear of the text laid over it
    function layout() {
      const W = slots.figure.clientWidth, H = slots.figure.clientHeight, room = slots.reading.parentElement;
      if (phone.matches) {
        const box = { left: 16, top: 0, right: W - 16, bottom: H };
        if (streaming()) chart.place(box, true);
        if (view === 'works') scatter.place({ ...box, left: 6, right: W - 6, top: 40 });
        Object.assign(captions[0].style, view === 'works' ? { left: '16px', top: '0px', width: `${W - 32}px` } : {});
        return;
      }
      const words = Math.max(...[slots.heading, slots.lead].map((e) => e.getBoundingClientRect().bottom));
      const foot = slots.controls.getBoundingClientRect().top;
      room.style.setProperty('--words', `${Math.round(words)}px`);
      room.style.setProperty('--foot', `${Math.round(innerHeight - foot)}px`);
      const edge = slots.heading.getBoundingClientRect().left;
      const box = { left: edge, top: words + 22, right: W - edge, bottom: (view === 'works' ? foot : slots.reading.getBoundingClientRect().top) - 14 };
      if (streaming()) chart.place(box, false);
      if (view === 'works') {
        scatter.place({ ...box, left: edge + Math.min(330, W * 0.3) });
        Object.assign(captions[0].style, { left: `${edge}px`, top: `${words + 26}px`, width: `${Math.min(300, W * 0.27)}px` });
        room.style.setProperty('--facts', `${Math.round(words + 26 + captions[0].offsetHeight + 22)}px`);
      }
    }
    const watch = new ResizeObserver(() => layout());
    for (const e of [slots.figure, slots.lead, slots.controls, slots.reading]) watch.observe(e);
    document.fonts?.ready.then(() => { if (!signal.aborted) layout(); });

    dress();
    return { unmount() { watch.disconnect(); } };
  },
};
