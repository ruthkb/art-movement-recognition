// Room 4. What colour are the skies and the trees of painting, and since when?
//
// The figure is one landscape made of all of them: above, every sky of a period side by side, from
// the yellowest to the bluest; below, every tree. Each stripe is one work, as wide as its weight.
// Data: elements.json, elements.bin and elements.webp, written by scripts/atlas/elements/build.py.

import './style.css';
import { button, h, segmented } from '../../core/controls.js';
import { layout, nearestPeriod } from './model.js';

const KINDS = ['sky', 'tree'];
// The four families, each in a colour of its own middle: names, not measurements.
const FAMILY = { blue: 'rgb(96 142 190)', green: 'rgb(98 122 62)', warm: 'rgb(196 158 98)', grey: 'rgb(178 178 176)' };

export default {
  id: 'elements',
  async mount(ctx) {
    const { slots, data, t, fmt, state, say, signal } = ctx;
    const [info, bytes] = await Promise.all([data.json('elements.json'), fetch(`${data.base}elements.bin`, { signal }).then((r) => { if (!r.ok) throw new Error(`elements.bin: HTTP ${r.status}`); return r.arrayBuffer(); })]);
    if (signal.aborted) return null;
    const { edges, kinds, families, stripes, heights, few } = info, P = edges.length - 1, rgb = new Uint8Array(bytes);
    const T = (key, vars) => t(`elements.${key}`, vars), phone = matchMedia('(max-width: 760px)'), calm = matchMedia('(prefers-reduced-motion: reduce)');
    const years = (k) => `${edges[k]}–${edges[k + 1] - 1}`, enough = (kind, k) => kinds[kind].artists[k] >= few;
    let at = edges.slice(0, P).findIndex((e) => String(e) === state.get('from')), size = state.get('size') === 'share' ? 1 : 0, grown = size, frame = 0;

    // ---- heading, controls, note
    slots.heading.textContent = T('ask');
    slots.lead.append(T('lead'));
    const mode = segmented({
      label: T('height'), value: size ? 'share' : 'same', options: ['same', 'share'].map((v) => ({ value: v, label: T(v) })),
      onChange: (v) => { size = v === 'share' ? 1 : 0; put(); grow(); say(T(`${v}Said`)); },
    });
    slots.controls.append(mode);
    const n = (kind) => fmt.int(kinds[kind].works.reduce((a, b) => a + b));
    slots.note.append(...['noteHow', 'noteFamilies', 'noteWeights', 'noteVarnish', 'noteWrong', 'noteSource'].map((k) => h('p', null, T(k, { measured: fmt.int(info.measured), skies: n('sky'), trees: n('tree'), few }))));

    // ---- the landscape
    slots.figure.querySelector('.no-webgl')?.remove(); // this figure needs no WebGL
    const canvas = h('canvas.landscape', { 'aria-hidden': 'true' }), g = canvas.getContext('2d');
    const periods = Array.from({ length: P }, (_, k) => {
      const said = KINDS.map((kind) => (enough(kind, k) ? T(`${kind}Said`, { has: fmt.percent(kinds[kind].has[k][0]), share: fmt.percent(kinds[kind].share[k][kind === 'sky' ? 0 : 1][0]) }) : T(`${kind}Few`))).join(' ');
      return h('button.period', { type: 'button', 'aria-pressed': 'false', tabindex: k ? '-1' : '0', 'aria-label': `${years(k)}. ${said}`, onclick: () => choose(at === k ? -1 : k) }, h('span', { 'aria-hidden': 'true' }, String(edges[k])));
    });
    const row = h('div.periods', { role: 'group', 'aria-label': T('figure') }, periods);
    const names = KINDS.map((kind) => h(`p.which.${kind}`, { 'aria-hidden': 'true' }, T(kind)));
    slots.figure.append(canvas, row, ...names);
    const panel = h('div.elements-panel');
    slots.reading.append(panel);

    // every period is painted once, then only stretched
    const painted = KINDS.map((kind, j) => Array.from({ length: P }, (_, k) => {
      if (!enough(kind, k)) return null;
      const c = Object.assign(document.createElement('canvas'), { width: stripes, height: heights }), x = c.getContext('2d'), im = x.createImageData(stripes, heights);
      for (let s = 0; s < stripes; s++) for (let y = 0; y < heights; y++) {
        const from = (((j * P + k) * stripes + s) * heights + y) * 3, to = (y * stripes + s) * 4;
        for (let i = 0; i < 3; i++) im.data[to + i] = rgb[from + i];
        im.data[to + 3] = 255;
      }
      x.putImageData(im, 0, 0);
      return stretch(c);
    }));
    function stretch(c) { // smooth from top to bottom, sharp from one work to the next
      const out = Object.assign(document.createElement('canvas'), { width: stripes, height: 256 }), x = out.getContext('2d');
      x.imageSmoothingQuality = 'high';
      for (let s = 0; s < stripes; s++) x.drawImage(c, s, 0, 1, heights, s, 0, 1, 256);
      return out;
    }

    let box = null;
    function lay() {
      const W = slots.figure.clientWidth, H = slots.figure.clientHeight;
      if (!W || !H) return;
      if (phone.matches) box = { x: 0, y: 22, w: W, h: H - 44 };
      else {
        const y = Math.max(slots.heading.getBoundingClientRect().bottom, slots.lead.getBoundingClientRect().bottom) + 26, edge = slots.heading.getBoundingClientRect().left;
        box = { x: edge, y, w: panel.getBoundingClientRect().left - 28 - edge, h: slots.controls.getBoundingClientRect().top - 40 - y };
      }
      const d = Math.min(2, devicePixelRatio || 1);
      canvas.width = Math.round(W * d); canvas.height = Math.round(H * d);
      g.setTransform(d, 0, 0, d, 0, 0);
      Object.assign(row.style, { left: `${box.x}px`, top: `${box.y}px`, width: `${box.w}px`, height: `${box.h}px` });
      draw();
    }
    function draw() {
      if (!box) return;
      const all = layout({ ...box, axis: 30, gap: phone.matches ? 1 : 2, count: P, has: KINDS.map((kind) => kinds[kind].has.map((x) => x[0])), size: grown });
      g.clearRect(0, 0, slots.figure.clientWidth, slots.figure.clientHeight);
      g.imageSmoothingEnabled = false;
      all.blocks.forEach((r, i) => {
        const im = painted[i < P ? 0 : 1][i % P];
        g.globalAlpha = at < 0 || at === i % P ? 1 : 0.38;
        if (im) g.drawImage(im, r.x, r.y, r.w, r.h);
        else { g.globalAlpha = 1; g.strokeStyle = getComputedStyle(slots.figure).getPropertyValue('--line'); g.setLineDash([3, 4]); g.strokeRect(r.x + 0.5, i < P ? r.y + r.h - 24.5 : r.y + 0.5, r.w - 1, 24); }
      });
      g.globalAlpha = 1;
      row.style.setProperty('--axis', `${all.sky}px`);
      names[0].style.transform = `translate(${box.x}px, ${box.y - 21}px)`;
      names[1].style.transform = `translate(${box.x}px, ${box.y + box.h + 3}px)`;
    }
    function grow() {
      cancelAnimationFrame(frame);
      const from = grown, t0 = performance.now(), ms = calm.matches ? 0 : 700;
      const step = (now) => {
        const k = ms ? Math.min(1, Math.max(0, now - t0) / ms) : 1;
        grown = from + (size - from) * (1 - (1 - k) ** 4);
        draw();
        if (k < 1) frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
    }

    row.addEventListener('keydown', (e) => {
      const i = periods.indexOf(e.target), to = nearestPeriod(e.key, i, P);
      if (e.key === 'Escape' && at >= 0) choose(-1);
      else if (to !== null) { periods.forEach((p, k) => p.setAttribute('tabindex', k === to ? '0' : '-1')); periods[to].focus(); } else return;
      e.preventDefault();
    }, { signal });

    // ---- what is chosen
    const put = () => state.set({ from: at < 0 ? null : edges[at], size: size ? 'share' : null });
    function choose(k) {
      at = k;
      put();
      refresh();
      say(at < 0 ? T('allSaid') : periods[at].getAttribute('aria-label'));
    }
    function refresh() {
      periods.forEach((p, k) => { p.setAttribute('aria-pressed', String(k === at)); if (at >= 0) p.setAttribute('tabindex', k === at ? '0' : '-1'); });
      panel.replaceChildren(...(at < 0 ? readAll() : readPeriod(at)));
      panel.scrollTop = 0;
      draw();
    }

    function bar(kind, k) {
      const s = kinds[kind].share[k];
      return [h('div.mix', { 'aria-hidden': 'true' }, families.map((f, i) => h('i', { style: { '--w': s[i][0], background: FAMILY[f] } }))),
        h('ul.families', null, families.map((f, i) => h('li', { title: T('between', { low: fmt.percent(s[i][1]), high: fmt.percent(s[i][2]) }) }, h('i', { 'aria-hidden': 'true', style: { background: FAMILY[f] } }), `${T(`families.${f}`)} `, h('b', null, fmt.percent(s[i][0])))))];
    }
    function readAll() {
      const v = (kind, from, f) => fmt.percent(kinds[kind].share[edges.indexOf(from)][f][0]), has = (kind, from) => fmt.percent(kinds[kind].has[edges.indexOf(from)][0]);
      const vars = { b1: v('sky', 1800, 0), b2: v('sky', 1900, 0), b3: v('sky', 1975, 0), h0: has('sky', 1450), h1: has('sky', 1850), h2: has('sky', 1950), g1: v('tree', 1600, 1), g2: v('tree', 1900, 1), w1: v('tree', 1900, 2) };
      return [...['blue', 'strong', 'green', 'century'].flatMap((k) => [h('h2', null, T(`facts.${k}`)), h('p', null, T(`facts.${k}Text`, vars))]), h('p.small', null, T('pick'))];
    }
    function readPeriod(k) {
      const out = [h('h2.years-title', { tabindex: '-1' }, years(k))];
      for (const kind of KINDS) {
        const x = kinds[kind];
        out.push(h('h3', null, T(kind)));
        if (!enough(kind, k)) { out.push(h('p.small', null, T('tooFew', { few }))); continue; }
        const [v, low, high] = x.has[k].map(fmt.percent);
        out.push(h('p', null, T(`${kind}Has`, { v, low, high })), ...bar(kind, k), h('p.small', null, T(`${kind}Count`, { works: fmt.int(x.works[k]), artists: fmt.int(x.artists[k]) })), examples(x.examples[k], kind));
      }
      out.push(button(T('back'), () => { const was = periods[at]; choose(-1); was.focus({ preventScroll: true }); }));
      return out.filter(Boolean);
    }
    function examples(list, kind) {
      if (!list.length) return h('p.small', null, T('noImages'));
      const { tile, cols } = info, part = (n, w, hh, alone) => ({ width: `${w}px`, height: `${hh}px`, 'background-image': `url(${data.base}elements.webp)`, 'background-position': `${-((n % cols) * 2 + alone) * tile}px ${-Math.floor(n / cols) * tile}px` });
      return h('ul.pairs', null, list.map(([n, w, hh, title, artist, year, link, how]) => h('li', null,
        h('span.cutout', { role: 'img', 'aria-label': T('picture', { title }), style: part(n, w, hh, 0) }), h('span.cutout', { role: 'img', 'aria-label': T(`${kind}Alone`), style: part(n, w, hh, 1) }),
        h('span.about-work', null, link ? h('a', { href: link, target: '_blank', rel: 'noreferrer', lang: 'mul' }, title) : h('span', { lang: 'mul' }, title), h('span', null, `${artist}, ${how === 'decade' ? t('galaxy.yearDecade', { y: Math.floor(year / 10) * 10 }) : how === 'circa' ? t('galaxy.yearCirca', { y: year }) : year}`)))));
    }

    const watch = new ResizeObserver(lay);
    for (const el of [slots.figure, slots.heading, slots.lead, slots.controls]) watch.observe(el);
    const ground = new MutationObserver(draw);
    ground.observe(document.documentElement, { attributeFilter: ['data-ground'] });
    refresh();
    lay();
    return { unmount() { watch.disconnect(); ground.disconnect(); cancelAnimationFrame(frame); return {}; } };
  },
};
