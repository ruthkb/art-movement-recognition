// Room 3. Which colours appear together more than chance would explain? It opens on the links above
// chance; the pairs that keep apart, which are many more, are one control away.
//
// The figure is an SVG network; the reading holds the same facts, and everything in it can be
// reached with the keyboard. Data: harmony.json and harmony_<movement>.json.

import './style.css';
import { button, h, segmented, select, tip } from '../../core/controls.js';
import { cssColour } from '../../core/oklab.js';
import { around, drawn, id, other, same } from './model.js';
import { chips, createNetwork } from './network.js';

const FIRST = 'all';

export default {
  id: 'harmony',
  async mount(ctx) {
    const { slots, data, t, fmt, state, say, signal } = ctx;
    const info = await data.json('harmony.json');
    if (signal.aborted) return null;
    const { colours, movements, method } = info, byId = new Map(movements.map((m) => [m.id, m]));
    const names = colours.map((c) => fmt.colour(c)), index = new Map(colours.map((c, i) => [id(c), i]));
    const two = new Intl.NumberFormat(ctx.lang === 'pt' ? 'pt-BR' : 'en-GB', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const times = (x) => (x >= 10 ? fmt.one(x) : two.format(x));
    const say2 = (p) => `${names[p.c[0]]} + ${names[p.c[1]]}`;
    const phone = matchMedia('(max-width: 760px)');
    const T = (key, vars) => t(`harmony.${key}`, vars);
    const some = (key, n, vars) => T(n === 1 ? `${key}One` : key, { n: fmt.int(n), ...vars });

    let m = byId.has(state.get('m')) ? state.get('m') : FIRST, show = state.get('show') === 'below' ? 'below' : 'above';
    let colour = index.get(state.get('colour')) ?? null, pair = null, page = null, ticket = 0, cursor = null;

    // ---- heading, controls, note
    const label = (x) => (x.id === 'all' ? T('all') : x[ctx.lang]);
    const pick = select({ label: T('movement'), value: m, options: movements.map((x) => ({ value: x.id, label: label(x) })), onChange: (v) => open(v) });
    const [before, after] = T('ask');
    slots.heading.append(before, pick, after);
    const mode = segmented({
      label: T('show'), value: show, options: ['above', 'below'].map((v) => ({ value: v, label: T(v) })),
      onChange: (v) => { show = v; if (pair) pair = null; put(); refresh(); say(summary()); },
    });
    const which = select({
      label: T('colour'), value: colour === null ? '' : id(colours[colour]), onChange: (v) => choose(v === '' ? null : index.get(v)),
      options: [{ value: '', label: T('everyColour') }, ...colours.map((c, i) => ({ value: id(c), label: names[i] })).sort((a, b) => a.label.localeCompare(b.label, ctx.lang))],
    });
    slots.controls.append(mode, h('label.field', null, h('span', null, T('colour')), which));
    slots.note.append(...['noteLine', 'noteChance', 'noteShades', 'noteWeights', 'noteSource', 'noteTest'].map((k) => h('p', null, T(k, {
      ratio: times(method.ratio), present: fmt.percent(method.present), shades: info.shades, colours: colours.length,
      tests: fmt.int(method.tests), q: fmt.percent(method.q), holds: times(method.holds), open: fmt.percent(method.open) }))));

    // ---- figure
    slots.figure.querySelector('.no-webgl')?.remove(); // this figure needs no WebGL
    slots.figure.tabIndex = 0;
    slots.figure.setAttribute('role', 'group');
    slots.figure.setAttribute('aria-label', T('figure'));
    const net = createNetwork(slots.figure, colours, {
      names, onColour: (i) => choose(i === colour && !pair ? null : i), onPair: (p) => inspect(p), onNothing: () => choose(null),
      onHover: (what, at) => {
        if (!what || !page) { hint.hide(); return; }
        if (what.pair) hint.show(...at, chips(colours, what.pair.c), h('strong', null, say2(what.pair)), h('span', null, T('times', { x: times(what.pair.ratio) })));
        else hint.show(...at, h('span.chip', { style: { background: cssColour(...colours[what.colour].lab) } }), h('strong', null, names[what.colour]),
          h('span', null, T('inWorks', { share: fmt.share(page.colours[what.colour].share) })));
      },
    });
    const hint = tip(slots.figure);
    const panel = h('div.harmony-panel');
    slots.reading.append(panel);

    const lay = () => {
      const W = slots.figure.clientWidth, H = slots.figure.clientHeight;
      if (!W || !H) return;
      if (phone.matches) { net.place({ x: 0, y: 0, w: W, h: H, small: true }); return; }
      const top = Math.max(slots.heading.getBoundingClientRect().bottom, slots.lead.getBoundingClientRect().bottom) + 14;
      const right = panel.getBoundingClientRect().left - 14, bottom = slots.controls.getBoundingClientRect().top - 12;
      net.place({ x: 14, y: top, w: right - 14, h: bottom - top, small: false });
    };
    const watch = new ResizeObserver(lay);
    for (const el of [slots.figure, slots.heading, slots.lead, slots.controls]) watch.observe(el);
    signal.addEventListener('abort', () => watch.disconnect());

    slots.figure.addEventListener('keydown', (e) => {
      if (e.target !== slots.figure || e.altKey || e.metaKey || e.ctrlKey) return;
      const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key], n = net.order.length;
      if (step) {
        const k = cursor === null ? (colour === null ? (step > 0 ? -1 : 0) : net.order.indexOf(colour)) : net.order.indexOf(cursor);
        cursor = net.order[(k + step + n) % n];
        net.show({ cursor });
        say(`${names[cursor]}, ${T('inWorks', { share: fmt.share(page.colours[cursor].share) })}`);
      } else if ((e.key === 'Enter' || e.key === ' ') && cursor !== null) choose(cursor);
      else if (e.key === 'Escape' && (pair || colour !== null)) { if (pair && colour !== null) inspect(null); else choose(null); }
      else return;
      e.preventDefault();
    }, { signal });
    slots.figure.addEventListener('blur', () => { cursor = null; net.show({ cursor }); }, { signal });

    // ---- what is chosen
    function put() {
      state.set({ m: m === FIRST ? null : m, show: show === 'below' ? show : null, colour: colour === null ? null : id(colours[colour]),
        pair: pair ? pair.c.map((i) => id(colours[i])).join('.') : null });
    }

    function choose(i) {
      colour = i;
      pair = null;
      which.set(i === null ? '' : id(colours[i]));
      put();
      refresh();
      if (i !== null) say(`${names[i]}. ${counts(i)}`);
    }

    function inspect(p, focus = false) {
      pair = p;
      if (p && ((p.is === 'rare') !== (show === 'below')) && ['rare', 'link'].includes(p.is)) { show = p.is === 'rare' ? 'below' : 'above'; mode.set(show); }
      put();
      refresh();
      if (p) say(`${say2(p)}: ${T('times', { x: times(p.ratio) })}`);
      if (focus) panel.querySelector('h2')?.focus({ preventScroll: !phone.matches });
    }

    function pairFrom(text) {
      const [a, b] = (text ?? '').split('.').map((x) => index.get(x));
      return page.pairs.find((p) => p.c.includes(a) && p.c.includes(b) && a !== b) ?? null;
    }

    async function open(v, first = false) {
      const mine = ++ticket, next = await data.json(`harmony_${v}.json`);
      if (signal.aborted || mine !== ticket) return;
      const kept = pair && !first ? pair.c : null;
      m = v;
      page = next;
      pair = first ? pairFrom(state.get('pair')) : kept && (page.pairs.find((p) => same(p, { c: kept })) ?? null);
      if (pair?.is === 'rare') show = 'below'; else if (pair?.is === 'link') show = 'above';
      mode.set(show);
      put();
      slots.lead.replaceChildren(...lead());
      refresh();
      if (!first) say(summary());
    }

    // ---- words
    const now = () => byId.get(m);
    const summary = () => {
      const x = now();
      if (x.sample === 'few') return some('untested', x.artists);
      return show === 'above' ? some(x.links ? 'found' : 'foundNone', x.links, { tested: fmt.int(x.tested) }) : some(x.rare ? 'apart' : 'apartNone', x.rare, { tested: fmt.int(x.tested) });
    };
    function lead() {
      const x = now(), out = [T('sample', { works: fmt.int(x.works), artists: fmt.int(x.artists) }), ' '];
      if (x.sample === 'few') return [...out, h('strong', null, some('untested', x.artists))];
      out.push(some(x.links ? 'found' : 'foundNone', x.links, { tested: fmt.int(x.tested) }), ' ', some(x.rare ? 'apart' : 'apartNone', x.rare, { tested: fmt.int(x.tested) }), ' ');
      const o = page.opposites['blue + orange'];
      if (o.above || o.below) out.push(T(o.below ? 'opposites' : 'oppositesAbove', { x: times(o.ratio) }), ' ');
      else if (o.q !== null) out.push(T('oppositesChance'), ' ');
      if (x.sample === 'small') out.push(h('strong', null, some('small', x.artists)));
      return out;
    }
    const counts = (i) => { const a = around(page.pairs, i, colours.length); return `${T('listAbove')}: ${a.above.length}. ${T('listBelow')}: ${a.below.length}.`; };

    // ---- the reading: a list of pairs, a colour, or a pair
    function refresh() {
      const pairs = drawn(page.pairs, show);
      const extra = pair && !pairs.some((p) => same(p, pair)) ? [pair] : []; // a pair at chance is drawn only while it is chosen
      net.show({ pairs: [...pairs, ...extra], faint: show === 'below', shares: page.colours.map((c) => c.share), colour, pair });
      hint.hide();
      panel.replaceChildren(...(pair ? readPair() : colour !== null ? readColour() : readAll(pairs)));
      panel.scrollTop = 0;
    }

    const row = (p, from = null) => h('li', null, h('button.link-row', { type: 'button', 'data-holds': p.holds ?? null, onclick: () => inspect(p, true) },
      chips(colours, from === null ? p.c : [other(p, from)]), h('span', null, from === null ? say2(p) : names[other(p, from)]),
      h('b', null, `${times(p.ratio)}×`)));
    const title = (text, ...kids) => h('h2', { tabindex: '-1' }, ...kids, text);
    const list = (pairs, from) => h('ol.rows', null, pairs.map((p) => row(p, from)));
    const dashes = (pairs) => (pairs.some((p) => p.holds && p.holds !== 'yes') ? h('p.small', null, T('dashed')) : null);

    function readAll(pairs) {
      if (now().sample === 'few') return [title(T('noTest')), h('p', null, T('noTestMore', { min: method.minArtists }))];
      if (!pairs.length) return [title(T(show === 'above' ? 'emptyAbove' : 'emptyBelow')), h('p', null, T(show === 'above' ? 'emptyAboveMore' : 'emptyBelowMore'))];
      return [title(T(show === 'above' ? 'listAbove' : 'listBelow')), h('p.small', null, T('ratioIs')), list(pairs), dashes(pairs)].filter(Boolean);
    }

    function readColour() {
      const a = around(page.pairs, colour, colours.length), c = page.colours[colour], out = [];
      out.push(title(names[colour], h('span.chip', { 'aria-hidden': 'true', style: { background: cssColour(...colours[colour].lab) } })),
        h('p', null, T('inWorks', { share: fmt.share(c.share) })));
      for (const [key, pairs] of [['listAbove', a.above], ['listBelow', a.below], ['listFew', a.few]]) {
        if (pairs.length) out.push(h('h3', null, T(key)), list(pairs, colour), key === 'listAbove' ? dashes(pairs) : null);
      }
      if (!a.above.length && now().sample !== 'few') out.splice(2, 0, h('p', null, T('noneAbove')));
      if (a.chance.length) out.push(h('details', null, h('summary', null, some('listChance', a.chance.length)), list(a.chance, colour)));
      out.push(...works(c.examples.map(([w, x]) => [w, [[colour, x]]]), T('worksColour')));
      out.push(button(T('back'), () => { choose(null); panel.querySelector('h2')?.focus({ preventScroll: true }); }));
      return out.filter(Boolean);
    }

    function readPair() {
      const p = pair, wide = Math.max(p.observed, p.expected) || 1;
      const bar = (key, v) => h('div.bar', null, h('span', null, T(key)), h('i', { 'aria-hidden': 'true', style: { '--w': (v / wide).toFixed(4) } }), h('b', null, fmt.share(v)));
      const out = [title(say2(p), chips(colours, p.c)), h('p.big', null, T('times', { x: times(p.ratio) })),
        h('p', null, T('between', { low: times(p.low), high: times(p.high) })),
        h('div.bars', null, bar('observed', p.observed), bar('expected', p.expected)),
        h('p', null, some('held', p.works, { artists: fmt.int(p.artists) })), h('p', null, T(`is.${p.is}`))];
      if (p.again) {
        if (p.holds) out.push(h('p', null, T(`holds.${p.holds}`)));
        const line = (k) => [h('dt', null, T(`again.${k}`)), h('dd', null, p.again[k] === null ? T('unknown') : `${times(p.again[k])}×`)];
        out.push(h('details', null, h('summary', null, T('againTitle')), h('dl', null, ['open', 'wikiart', 'at1', 'at5', 'artist'].flatMap(line))));
      }
      if (p.examples?.length) out.push(...works(p.examples.map(([w, x, y]) => [w, [[p.c[0], x], [p.c[1], y]]]), T(p.is === 'rare' ? 'worksRare' : 'worksPair')));
      out.push(button(colour === null ? T('back') : T('backColour', { colour: names[colour] }), () => { inspect(null); panel.querySelector('h2')?.focus({ preventScroll: true }); }));
      return out;
    }

    function works(items, heading) {
      if (!items.length) return [];
      const { sheet } = page;
      return [h('h3', null, heading), h('ul.examples', null, items.map(([w, areas]) => {
        const x = page.works[w], [k, iw, ih] = x.image ?? [];
        const picture = x.image ? h('span.thumb', { role: 'img', 'aria-label': T('picture', { title: x.title }), style: {
          width: `${iw}px`, height: `${ih}px`, 'background-image': `url(${data.base}${sheet.file})`,
          'background-position': `${-(k % sheet.cols) * sheet.tile}px ${-Math.floor(k / sheet.cols) * sheet.tile}px` } }) : null;
        const text = h('span.about-work', null, x.link ? h('a', { href: x.link, target: '_blank', rel: 'noreferrer', lang: 'mul' }, x.title) : h('span', { lang: 'mul' }, x.title),
          h('span', null, [x.artist, x.year].filter(Boolean).join(', ')),
          h('span.areas', null, areas.map(([c, v]) => h('span', null, h('i', { 'aria-hidden': 'true', style: { background: cssColour(...colours[c].lab) } }), `${names[c]} ${fmt.percent(v)}`))),
          picture ? null : h('span.small', null, T(x.source === 'wikiart' ? 'textOnlyWikiart' : 'textOnly')));
        return h('li', { 'data-image': Boolean(picture) }, picture, text);
      }))];
    }

    await open(m, true);
    lay();
    return { unmount() { watch.disconnect(); net.remove(); return {}; } };
  },
};
