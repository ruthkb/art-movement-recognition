// Room 2. Who stands close to whom, and by which criterion? The same works, arranged by colour
// and by SigLIP 2, moving between the two without losing sight of any of them.
//
// options.start   id of a work to open with (or null)
// options.inset   (width, height) -> [top, right, bottom, left] pixels kept free of the map

import { quadtree } from 'd3';
import { button, gestures, h, range, segmented, select, tip, zoomers } from '../../core/controls.js';
import { imageUrl, tiles } from '../../core/data.js';
import { cssColour, labsToRgb } from '../../core/oklab.js';
import { createGalaxy } from './layer.js';

const K = 20;
const roman = (n) => ['X', 'IX', 'V', 'IV', 'I'].reduce((s, r, k) => { const v = [10, 9, 5, 4, 1][k]; while (n >= v) { s += r; n -= v; } return s; }, '');
const ordinal = (n) => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] ?? 'th'}`;

export default {
  id: 'galaxy',
  async mount(ctx) {
    const { slots, port, data, t, fmt, options, state, say, signal, from } = ctx;
    const [works, lab, xyColor, xySiglip] = await Promise.all([
      data.works(), data.bin('lab.bin'), data.bin('pos_color.bin'), data.bin('pos_siglip.bin')]);
    const n = works.n, rgb = labsToRgb(lab);
    const small = Math.min(screen.width, screen.height) < 700 || (navigator.deviceMemory ?? 8) <= 4;
    const tileOf = tiles(works), creditOf = new Map((works.credited ?? []).map((i, k) => [i, k]));
    const map = port.available ? createGalaxy(n, rgb, { thumbs: works.thumbs, tileOf, gpuLimit: 92 }) : null;
    let text = null, near = null; // titles and neighbours arrive after the map: see `rest`
    const xy = { color: xyColor, siglip: xySiglip };
    let by = state.get('by') === 'siglip' ? 'siglip' : 'color', at = by === 'siglip' ? 1 : 0;
    let only = works.movements.findIndex((m) => m.id === state.get('movement'));
    let picked = -1, tree = null, tied = by; // tied: whose neighbours are drawn
    const view = { x: 0, y: 0, zoom: 1 };

    // ---- text and controls
    slots.heading.textContent = t('galaxy.ask');
    slots.lead.textContent = works.synthetic ? t('galaxy.synthetic', { n: fmt.int(n) }) : t('galaxy.lead', { n: fmt.int(n), kept: fmt.percent(works.kept) });
    slots.note.append(h('p', null, t('galaxy.note')), h('p', null, t('galaxy.collection', { n: fmt.int(works.source.twins), before: fmt.percent(works.source.before), after: fmt.percent(works.source.after) })),
      works.credited?.length ? h('p', null, `${t('galaxy.credits', { n: fmt.int(works.credited.length) })} `, h('a', { href: `${data.base}credits.html`, target: '_blank' }, t('galaxy.creditsPage')), '.') : '');
    const criterion = segmented({
      label: t('galaxy.by'), value: by, options: ['color', 'siglip'].map((v) => ({ value: v, label: t(`galaxy.${v}`) })), onChange: (v) => arrange(v),
    });
    const slider = range({ label: t('galaxy.morph'), from: t('galaxy.colorShort'), to: t('galaxy.siglipShort'), value: at, onInput: scrub });
    const filter = select({
      label: t('galaxy.movement'), value: only < 0 ? '' : works.movements[only].id,
      options: [{ value: '', label: t('galaxy.all') }, ...works.movements.map((m) => ({ value: m.id, label: `${m[ctx.lang]} (${fmt.int(m.works)})` }))],
      onChange: (v) => { only = works.movements.findIndex((m) => m.id === v); state.set({ movement: v || null }); dress(); },
    });
    slots.controls.append(...[criterion, slider, h('label.field', null, h('span', null, t('galaxy.movement')), filter),
      button(t('galaxy.random'), () => choose(random(), { travel: true })), zoomers(t, (k) => zoomAt(k, frame.cx, frame.cy)), button(t('resetView'), () => home())].filter(Boolean));

    // ---- figure
    slots.figure.tabIndex = 0;
    slots.figure.setAttribute('role', 'group');
    slots.figure.setAttribute('aria-label', t('galaxy.figure'));
    const aim = h('span.aim', { 'aria-hidden': 'true' });
    slots.figure.append(aim);
    const hint = tip(slots.figure);
    if (map) port.passes = [{ scene: map.scene, camera: map.camera }];
    port.onGround = (g, i) => map?.tint(g, i);
    const frame = { k: 1, kx: 1, cx: 0, cy: 0 };
    port.onResize = (W, H) => {
      const [top, right, bottom, left] = options.inset?.(W, H) ?? [0, 0, 0, 0];
      const w = W - left - right, k = H - top - bottom;
      Object.assign(frame, { k: Math.min(w, k) * 0.47, cx: left + w / 2, cy: top + k / 2 });
      frame.kx = frame.k * Math.min(1.45, Math.max(1, (w / k) * 0.95)); // a UMAP has no fixed proportions: fill a wide frame
      frame.ky = frame.k * Math.min(1.35, Math.max(1, (k / w) * 0.95));
      Object.assign(aim.style, { left: `${frame.cx}px`, top: `${frame.cy}px` });
    };
    const toScreen = ([x, y]) => [frame.cx + (x - view.x) * frame.kx * view.zoom, frame.cy - (y - view.y) * frame.ky * view.zoom];
    const toWorld = (px, py) => [(px - frame.cx) / frame.kx / view.zoom + view.x, view.y - (py - frame.cy) / frame.ky / view.zoom];
    port.onFrame = () => {
      if (!map) return;
      const { uniforms: u } = map, W = port.width, H = port.height;
      const sx = (frame.kx * view.zoom * 2) / W, sy = (frame.ky * view.zoom * 2) / H;
      u.scale.value.set(sx, sy);
      u.centre.value.set(view.x - (frame.cx / W * 2 - 1) / sx, view.y + (frame.cy / H * 2 - 1) / sy);
      const base = Math.min(9, Math.max(2, Math.sqrt((frame.kx * frame.ky * 2.6) / n)));
      u.size.value = Math.min(56, base * view.zoom ** 0.86) * port.dpr;
      u.limit.value = 92 * port.dpr;
    };

    // ---- moving between criteria
    function setAt(v) { at = v; if (map) map.uniforms.t.value = v; tree = null; slider.set(v); }
    let trip = 0, arriving = null, bound = null; // bound: the places the works are on their way to
    async function arrange(v) {
      if (arriving) await arriving;
      const mine = ++trip, a0 = at, a1 = v === 'siglip' ? 1 : 0;
      by = v;
      bound = xy[v];
      state.set({ by: v === 'siglip' ? v : null });
      say(t('galaxy.now', { by: t(`galaxy.${v}`) }));
      hint.hide();
      // the old neighbours stay tied on the way, so one sees them part; the new ones take over on arrival
      await port.animate(2200 * Math.max(0.35, Math.abs(a1 - a0)), (k) => { if (mine === trip) setAt(a0 + (a1 - a0) * k); }, (x) => x);
      if (mine === trip) bound = null;
      if (mine === trip && !signal.aborted) { tied = by; if (picked >= 0) tie(); }
    }
    async function scrub(v) {
      if (arriving) await arriving;
      trip++;
      bound = null;
      setAt(v);
      const side = v < 0.5 ? 'color' : 'siglip';
      if (side !== by) { by = side; criterion.set(side); state.set({ by: side === 'siglip' ? side : null }); }
      if ((v === 0 || v === 1) && tied !== by) { tied = by; if (picked >= 0) tie(); }
      port.invalidate();
    }

    // ---- choosing a work
    const random = () => { let i; do i = Math.floor(Math.random() * n); while (only >= 0 && works.movement[i] !== only); return i; };
    const isShown = (i) => tileOf[i] >= 0;
    /** Who took the photo and under which licence, for the works that are shown on that condition. */
    const credit = (i) => {
      const c = text?.credit?.[creditOf.get(i)];
      if (!c) return null;
      const [who, sent, source, k] = c, [licence, href] = text.licences[k];
      return { who: t(sent ? 'galaxy.sentBy' : 'galaxy.photoBy', { who }), source: source ? t('galaxy.photoFrom', { source }) : '', licence, href };
    };
    const title = (i) => (text ? text.title[i] || t('galaxy.untitled') : '…');
    const artist = (i) => works.artists[works.artist[i]] ?? t('galaxy.unknownArtist');
    const year = (i) => {
      const y = text?.year[i], how = text?.yearPrecision[i];
      if (!text) return '…';
      if (!y) return t('galaxy.unknownYear');
      if (how === 'century') return t('galaxy.yearCentury', { n: ctx.lang === 'pt' ? roman(Math.ceil(y / 100)) : ordinal(Math.ceil(y / 100)) });
      return how === 'decade' ? t('galaxy.yearDecade', { y: Math.floor(y / 10) * 10 }) : how === 'circa' ? t('galaxy.yearCirca', { y }) : String(y);
    };
    const movement = (i) => works.movements[works.movement[i]][ctx.lang];
    const neighbours = (kind, i) => (near ? Array.from(near[kind].subarray(i * K, (i + 1) * K)) : []);

    function dress() {
      const close = picked >= 0 ? new Set(neighbours(tied, picked)) : null;
      map?.dress((i) => {
        if (i === picked) return [1, 4.4];
        if (close?.has(i)) return [1, 2.7];
        const out = only >= 0 && works.movement[i] !== only;
        return out ? [0.13, 0.7] : [close ? 0.78 : 1, only >= 0 ? 1.25 : 1];
      });
      port.invalidate();
    }
    function tie() { map?.tie(picked, neighbours(tied, picked)); dress(); }

    function choose(i, { travel = false, quiet = false } = {}) {
      picked = i;
      state.set({ work: i < 0 ? null : text?.id[i] ?? null });
      slots.reading.toggleAttribute('data-filled', i >= 0);
      if (i < 0) { slots.reading.replaceChildren(); map?.tie(-1, null); dress(); return null; }
      describe(i);
      tie();
      if (!quiet) say(t('galaxy.picked', { title: title(i), artist: artist(i) }));
      return travel && map ? flyTo(bound ? bound.subarray(i * 2, i * 2 + 2) : map.where(i), Math.max(view.zoom, 2.6)) : null;
    }

    function sprite(i, px) {
      const c = { background: cssColour(lab[i * 3], lab[i * 3 + 1], lab[i * 3 + 2]) };
      if (works.thumbs && isShown(i)) {
        const { cols, files } = works.thumbs, k = tileOf[i];
        const [x, y] = [k % cols, Math.floor(k / cols)].map((v) => `${(v / (cols - 1)) * 100}%`);
        c.background = `url(${data.base}${files[0]}) ${x} ${y} / ${cols * 100}%`;
      }
      return h('span.tile', { 'data-image': isShown(i), style: { ...c, width: `${px}px`, height: `${px}px` } });
    }

    function describe(i) {
      const list = { color: neighbours('color', i), siglip: neighbours('siglip', i) };
      const both = new Set(list.color.filter((j) => list.siglip.includes(j)));
      const picture = h('div.picture', null);
      const owed = credit(i);
      const link = text?.link[i], src = link && isShown(i) ? imageUrl(link) : null;
      if (src) {
        const img = h('img', { src, alt: title(i), referrerpolicy: 'no-referrer', decoding: 'async', onerror: () => img.replaceWith(sprite(i, 128)) });
        picture.append(img);
      } else picture.append(sprite(i, isShown(i) ? 128 : 72));
      const row = (kind) => h('section.near', { 'data-kind': kind }, h('h4', null, t(kind === 'color' ? 'galaxy.nearColor' : 'galaxy.nearSiglip')),
        h('ul', null, list[kind].map((j) => h('li', null, h('button.go', {
          type: 'button', title: `${title(j)}, ${artist(j)}`, 'aria-label': `${title(j)}, ${artist(j)}, ${movement(j)}`, 'data-both': both.has(j),
          onclick: () => { choose(j, { travel: true }); slots.reading.querySelector('.work a, .work .close')?.focus({ preventScroll: true }); },
        }, sprite(j, 32))))));
      slots.reading.replaceChildren(
        h('section.work', null, picture, h('div.about', null,
          h('h3', { lang: 'mul' }, title(i)),
          h('p', null, artist(i)),
          h('p', null, `${movement(i)}, ${year(i)}`),
          isShown(i) ? null : h('p.only', null, t(link ? 'galaxy.pointOnly' : 'galaxy.pointAlone')),
          owed ? h('p.credit', null, `${owed.who}${owed.source}. `, owed.href ? h('a', { href: owed.href, target: '_blank', rel: 'noreferrer license' }, owed.licence) : owed.licence) : null,
          link ? h('a', { href: link, target: '_blank', rel: 'noreferrer' }, t('galaxy.source')) : null),
        h('button.close', { type: 'button', onclick: () => { choose(-1); slots.figure.focus({ preventScroll: true }); } }, t('close'))),
        near ? h('div.nears', null, row('color'), row('siglip'),
          h('p.common', null, both.size > 1 ? t('galaxy.common', { k: both.size }) : t(both.size ? 'galaxy.commonOne' : 'galaxy.commonNone')),
          [...list.color, ...list.siglip].every(isShown) ? null : h('p.common', null, t('galaxy.circle'))) : '');
    }

    // ---- looking around
    function pick(px, py, reach = 14) {
      if (!map) return -1;
      const p = [0, 0];
      tree ??= quadtree(Uint32Array.from({ length: n }, (_, i) => i), (i) => map.where(i, p)[0] * frame.kx, (i) => map.where(i, p)[1] * frame.ky);
      const [x, y] = toWorld(px, py);
      const i = tree.find(x * frame.kx, y * frame.ky, Math.max(reach, map.uniforms.size.value / port.dpr * 0.7) / view.zoom);
      if (i === undefined || (only >= 0 && works.movement[i] !== only && picked < 0)) return -1;
      return i;
    }
    function flyTo([x, y], zoom, ms = 900) {
      const v0 = { ...view };
      return port.animate(ms, (k) => {
        view.zoom = v0.zoom * (zoom / v0.zoom) ** k;
        view.x = v0.x + (x - v0.x) * k;
        view.y = v0.y + (y - v0.y) * k;
      });
    }
    const home = () => flyTo([0, 0], 1, 700);
    function zoomAt(k, px, py) {
      const before = toWorld(px, py);
      view.zoom = Math.min(40, Math.max(0.7, view.zoom * k));
      const after = toWorld(px, py);
      view.x += before[0] - after[0];
      view.y += before[1] - after[1];
      hint.hide();
      port.invalidate();
    }
    gestures(slots.figure, {
      signal,
      drag: (dx, dy) => { view.x -= dx / frame.kx / view.zoom; view.y += dy / frame.ky / view.zoom; port.invalidate(); },
      zoom: zoomAt,
      tap: (x, y) => { hint.hide(); choose(pick(x, y, 22)); },
      hover: (x, y) => {
        const i = x === null || port.tweens.size ? -1 : pick(x, y);
        if (i < 0) { hint.hide(); return; }
        const [sx, sy] = toScreen(map.where(i)), owed = credit(i);
        hint.show(sx, sy, sprite(i, 64), h('strong', null, title(i)), h('span.row', null, artist(i)), h('span.row', null, movement(i)),
          owed ? h('span.row.credit', null, `${owed.who}, ${owed.licence}`) : '');
      },
      key: (e) => {
        const s = 60 / view.zoom, go = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, s], ArrowDown: [0, -s] }[e.key];
        if (go) { view.x += go[0] / frame.kx; view.y += go[1] / frame.ky; }
        else if (e.key === '+' || e.key === '=') zoomAt(1.25, frame.cx, frame.cy);
        else if (e.key === '-') zoomAt(0.8, frame.cx, frame.cy);
        else if (e.key === '0') home();
        else if (e.key === 'Enter') choose(pick(frame.cx, frame.cy, 400));
        else if (e.key === 'Escape' && picked >= 0) choose(-1);
        else return false;
        port.invalidate();
        return true;
      },
    });

    // ---- opening
    const opening = state.get('work') ?? options.start ?? '';
    let landed = false; // the works are in place
    const open = () => {
      if (!landed || !near || picked >= 0) return;
      const i = text.id.indexOf(opening);
      if (i >= 0) choose(i, { quiet: true });
    };
    const arrive = () => {
      if (!map) { landed = true; return; }
      port.onResize(port.width, port.height);
      const cloud = from?.room === 'cloud' && from.project ? from : null;
      if (cloud && !works.synthetic) {
        // The works of the two clouds leave from where their mean colour was; the others appear.
        const ids = [cloud.a, cloud.b].map((id) => works.movements.findIndex((m) => m.id === id));
        const was = new Uint8Array(n), begin = Float32Array.from(xy[by]);
        for (let i = 0; i < n; i++) {
          const side = works.movement[i] === ids[0] ? 'a' : works.movement[i] === ids[1] ? 'b' : null;
          const p = side && cloud.project[side];
          if (!p) continue;
          const [u, v] = p(lab[i * 3], lab[i * 3 + 1], lab[i * 3 + 2]);
          begin.set(toWorld(u * port.width, v * port.height), i * 2);
          was[i] = 1;
        }
        map.route(begin, xy[by], was);
        dress();
        const settle = at;
        map.uniforms.birth.value = 0;
        arriving = port.animate(1900, (k) => { map.uniforms.t.value = k; map.uniforms.birth.value = Math.max(0, k * 2 - 1); }, (x) => x).then(() => {
          arriving = null;
          if (signal.aborted) return;
          map.uniforms.birth.value = 1;
          map.route(xy.color, xy.siglip);
          setAt(settle);
          landed = true;
          open();
          port.invalidate();
        });
      } else {
        map.route(xy.color, xy.siglip);
        setAt(at);
        dress();
        landed = true;
      }
      port.invalidate();
    };
    arrive();
    const rest = Promise.all([data.texts(), data.bin('nn_color.bin', 'u4'), data.bin('nn_siglip.bin', 'u4')]).then(([words, color, siglip]) => {
      if (signal.aborted) return;
      text = words;
      near = { color, siglip };
      if (picked >= 0) choose(picked, { quiet: true }); else open();
    });
    rest.catch((e) => console.warn('No titles or neighbours:', e.message));
    if (map && works.thumbs) map.loadImages(data.base + works.thumbs.files[0], small).then(() => port.invalidate(), (e) => console.warn('No images:', e.message));
    return { unmount() { map?.dispose(); return { by }; } };
  },
};
