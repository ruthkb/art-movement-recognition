// Room 1. What does one movement use more than another? It opens on the difference; the raw
// clouds, which overlap heavily, are one control away.
//
// Both sides show at once, each in its own frame, turning together. The two sides are movements,
// or two periods of 25 years (time.js): then the first moves along the timeline and the second
// stays as what it is compared with. Everything else is the same, so one reading serves both.
// options.inset   (width, height, rect) -> [top, right, bottom, left] pixels kept free of the cloud

import { button, gestures, h, segmented, select, tip, zoomers } from '../../core/controls.js';
import { colourName, cssColour } from '../../core/oklab.js';
import { motion } from '../../core/stage.js';
import { createCloud, orient } from './layer.js';
import { compare, gather } from './model.js';
import './style.css';
import { createTimeline, loadTime } from './time.js';

const START = { yaw: 0.62, pitch: 0.2 };
const FEW = 4; // artists; at or below, the room warns
const PERIODS = { p: 1425, q: 1600 }; // time opens at its beginning, against the darkest years
const PACE = 1100; // ms from one period to the next while playing
const linear = (x) => x;

export default {
  id: 'cloud',
  async mount(ctx) {
    const { slots, port, data, t, fmt, options, state, say, signal } = ctx;
    const [info, own] = await Promise.all([data.clouds(), data.bin('cloud_bins.bin')]);
    let bins = own; // grows when time is loaded: see enterTime
    const movements = info.list ?? (await data.works()).movements, byId = new Map(movements.map((m) => [m.id, m]));
    const name = (id) => byId.get(id)[ctx.lang];
    const valid = (id, or) => (byId.has(id) ? id : or);
    let a = valid(state.get('a'), 'impressionism'), b = valid(state.get('b'), 'baroque');
    let whole = state.get('show') === 'whole';
    let era = null, line = null, uses = null, timed = false, playing = false, p = 0, q = 0;
    const phone = matchMedia('(max-width: 760px)');

    // ---- heading and controls
    const picks = movements.map((m) => ({ value: m.id, label: m[ctx.lang] }));
    const pickA = select({ label: t('cloud.pickA'), value: a, options: picks, onChange: (v) => change(v, b) });
    const pickB = select({ label: t('cloud.pickB'), value: b, options: picks, onChange: (v) => change(a, v) });
    const ask = (words, x, y) => slots.heading.replaceChildren(words[0], x, words[1], y, words[2]);
    let pickP = null, pickQ = null;
    const opensInTime = state.get('by') === 'time';
    if (!opensInTime) ask(t('cloud.ask'), pickA, pickB);
    const by = segmented({
      label: t('cloud.time.compare'), value: opensInTime ? 'periods' : 'movements',
      options: ['movements', 'periods'].map((v) => ({ value: v, label: t(`cloud.time.${v}`) })),
      onChange: (v) => (v === 'periods' ? enterTime().then(() => { if (timed && !playing && !motion.reduced && !signal.aborted) run(); }) : leaveTime()), // it shows what it does by playing
    });
    const show = segmented({
      label: t('cloud.show'), value: whole ? 'whole' : 'diff',
      options: [{ value: 'diff', label: t('cloud.difference') }, { value: 'whole', label: t('cloud.whole') }],
      onChange: (v) => { whole = v === 'whole'; state.set({ show: whole ? 'whole' : null }); retarget(); },
    });
    slots.controls.append(by, show, zoomers(t, (k) => zoom(k)), button(t('resetView'), () => home()));
    const size = h('p'), few = h('p.few');
    const weights = h('p', null, t('cloud.weights')), more = h('div.time-notes', { hidden: true, tabIndex: 0, role: 'group', 'aria-label': t('cloud.time.panel') });
    slots.note.append(size, weights, h('p', null, t('cloud.spread')), few, more);

    // ---- figure
    const sides = ['a', 'b'].map((id) => {
      const cloud = port.available ? createCloud(bins) : null;
      const box = h('div.frame', { 'data-side': id });
      const caption = h('p.caption');
      const marks = [['light', 1, 0, 0], ['dark', 0, 0, 0], ['yellow', 0.968, -0.071, 0.199], ['red', 0.628, 0.225, 0.126],
        ['blue', 0.452, -0.032, -0.312], ['green', 0.866, -0.234, 0.179]].map(([key, ...lab]) => {
        const el = h('span.mark', { 'aria-hidden': 'true' }, key === 'light' || key === 'dark' ? t(`cloud.${key}`) : t(`hues.${key}`));
        return { el, lab };
      });
      box.append(caption, ...marks.map((m) => m.el));
      slots.figure.append(box);
      return { id, cloud, box, caption, marks, rect: [0, 0, 1, 1] };
    });
    const hint = tip(slots.figure);
    slots.figure.tabIndex = 0;
    slots.figure.setAttribute('role', 'group');
    slots.figure.setAttribute('aria-label', t('cloud.figure'));

    let yaw = START.yaw, pitch = START.pitch;
    const passes = () => { port.passes = sides.filter((s) => s.cloud).map((s) => ({ scene: s.cloud.scene, camera: s.cloud.camera, get rect() { return s.rect; } })); };
    passes();
    port.onGround = (g, i) => { for (const s of sides) s.cloud?.tint(g, i); };
    port.onResize = (W, H) => {
      const tall = H > W;
      // the timeline takes a column on the right, or the foot of the figure on a phone
      const wide = timed && !phone.matches ? 1 - (W - line.head.offsetLeft) / W : 1, high = timed && phone.matches ? 1 - line.head.offsetHeight / H : 1;
      sides.forEach((s, k) => {
        s.rect = tall ? [0, (k / 2) * high, wide, 0.5 * high] : [(k / 2) * wide, 0, 0.5 * wide, high];
        const inset = [...(options.inset?.(W, H, s.rect) ?? [0, 0, 0, 0])]; // room for text laid over the figure: top, right, bottom, left
        // the captions stand 1.9rem above the frame, and the heading paints a border of its own around itself
        if (!phone.matches && !s.rect[1]) inset[0] = Math.max(inset[0], slots.heading.getBoundingClientRect().bottom + 42);
        // where the lead sits under the heading it reaches down to the captions; one line more for what it says of chance
        if (timed && !phone.matches && !s.rect[1]) inset[0] = Math.max(inset[0], slots.lead.getBoundingClientRect().bottom + (W <= 1100 ? 54 : 32));
        const [x, y, w, k2] = s.rect;
        s.rect = [x + inset[3] / W, y + inset[0] / H, w - (inset[1] + inset[3]) / W, k2 - (inset[0] + inset[2]) / H];
        const [X, Y, w2, h2] = s.rect;
        s.cloud?.resize(w2 * W, h2 * H, port.dpr);
        Object.assign(s.box.style, { left: `${X * 100}%`, top: `${Y * 100}%`, width: `${w2 * 100}%`, height: `${h2 * 100}%` });
      });
    };
    port.onFrame = () => {
      for (const s of sides) {
        if (!s.cloud) continue;
        orient(s.cloud.turn.quaternion, yaw, pitch);
        const [cx, cy] = s.cloud.project(0.55, 0, 0);
        for (const { el, lab } of s.marks) {
          const [x, y] = s.cloud.project(...lab), d = Math.hypot(x - cx, y - cy) || 1;
          el.style.transform = `translate(-50%, -50%) translate(${(x + ((x - cx) / d) * 20).toFixed(1)}px, ${(y + ((y - cy) / d) * 14).toFixed(1)}px)`;
        }
      }
    };

    function pick(x, y) {
      const W = port.width, H = port.height;
      for (const s of sides) {
        const [X, Y, w, k] = s.rect, px = x - X * W, py = y - Y * H;
        if (!s.cloud || px < 0 || py < 0 || px > w * W || py > k * H) continue;
        let best = -1, near = Infinity;
        for (let i = 0; i < s.cloud.n; i++) {
          if (s.cloud.weights[i] < 4e-6) continue;
          const [qx, qy, r, z] = s.cloud.project(bins[i * 3], bins[i * 3 + 1], bins[i * 3 + 2]);
          const d = Math.hypot(qx - px, qy - py), R = Math.max(7, r * Math.sqrt(s.cloud.weights[i]));
          if (d < R && z + d * 0.004 < near) { near = z + d * 0.004; best = i; }
        }
        if (best >= 0) return best;
      }
      return -1;
    }

    gestures(slots.figure, {
      signal,
      drag: (dx, dy) => { yaw += dx * 0.008; pitch = Math.min(1.5, Math.max(-1.5, pitch + dy * 0.008)); port.invalidate(); },
      zoom,
      hover: (x, y) => {
        const i = x === null ? -1 : pick(x, y);
        if (i < 0) { hint.hide(); return; }
        const lab = [bins[i * 3], bins[i * 3 + 1], bins[i * 3 + 2]];
        hint.show(x, y, h('span.chip', { style: { background: cssColour(...lab) } }), h('strong', null, fmt.colour(colourName(...lab))),
          h('span.row', null, h('b', null, fmt.share(A[i])), ` ${label('a')}`), h('span.row', null, h('b', null, fmt.share(B[i])), ` ${label('b')}`));
      },
      key: (e) => {
        const turn = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, -0.1], ArrowDown: [0, 0.1] }[e.key];
        if (turn) { yaw += turn[0]; pitch = Math.min(1.5, Math.max(-1.5, pitch + turn[1])); }
        else if (e.key === '+' || e.key === '=') zoom(1.15);
        else if (e.key === '-') zoom(1 / 1.15);
        else if (e.key === '0') home();
        else return false;
        port.invalidate();
        return true;
      },
    });

    function zoom(k) { for (const s of sides) s.cloud?.zoom(k); port.invalidate(); }

    function home() {
      const y0 = yaw, p0 = pitch;
      for (const s of sides) s.cloud?.resetZoom();
      const turns = Math.round((y0 - START.yaw) / (2 * Math.PI)) * 2 * Math.PI;
      return port.animate(700, (k) => { yaw = y0 + (START.yaw + turns - y0) * k; pitch = p0 + (START.pitch - p0) * k; });
    }

    // ---- what is shown
    let A, B, now, ticket = 0, moving = 0;
    const label = (side) => (timed ? era.label(side === 'a' ? p : q) : name(side === 'a' ? a : b));
    /** A cloud written over the movements' own bins, over all the bins in use. */
    const fit = (w) => { if (w.length === bins.length / 3) return w; const out = new Float32Array(bins.length / 3); out.set(w); return out; };

    async function change(x, y) {
      const mine = ++ticket;
      const [f, g] = await Promise.all([data.bin(`cloud_${x}.bin`), data.bin(`cloud_${y}.bin`)]);
      if (signal.aborted || mine !== ticket) return;
      [a, b, A, B] = [x, y, fit(f), fit(g)];
      now = compare(bins, A, B);
      state.set({ a, b });
      const tv = fmt.percent(now.apart), own = [a, b].map((m) => info.movements[m].halves).filter((v) => v !== null);
      const mean = own.reduce((s, v) => s + 1 - v, 0) / own.length;
      slots.lead.textContent = a === b ? t('cloud.leadSame') : t('cloud.lead', { a: name(a), b: name(b), tv, own: fmt.percent(mean) });
      const scarce = [a, b].some((m) => byId.get(m).artists <= FEW);
      few.hidden = !scarce;
      few.textContent = scarce ? t('cloud.few') : '';
      say(t('cloud.changed', { a: name(a), b: name(b), tv }));
      retarget(); // not awaited: the room is ready before its first movement ends
    }

    // ---- time
    const nearest = (year, or) => {
      const y = Number(year ?? or), k = era.periods.findIndex((d) => y >= d.from && y <= d.to);
      return k < 0 ? nearest(null, or) : k;
    };

    async function enterTime() {
      const mine = ++ticket;
      try {
        era ??= await loadTime(data, own);
      } catch (e) {
        console.error(e);
        if (mine !== ticket || signal.aborted) return;
        by.set('movements');
        state.set({ by: null });
        if (A) slots.lead.textContent = t('cloud.time.failed'); else say(t('cloud.time.failed')); // opening: the movements come next
        return;
      }
      if (signal.aborted || mine !== ticket) return;
      if (!line) build();
      timed = true;
      p = nearest(state.get('p'), PERIODS.p);
      q = nearest(state.get('q'), PERIODS.q);
      state.set({ by: 'time' });
      by.set('periods');
      ask(t('cloud.time.ask'), pickP, pickQ);
      slots.figure.append(line.head);
      slots.reading.replaceChildren(uses, line.panel);
      weights.textContent = t('cloud.time.weights');
      few.hidden = true;
      more.hidden = false;
      period(p, q, { ms: 900 });
      port.onResize(port.width, port.height); // after the words are in place: they take room
    }

    /** Once: the timeline, and clouds over the bins of both views, so one can turn into the other. */
    function build() {
      bins = era.bins;
      for (const s of sides) {
        if (!s.cloud) continue;
        const old = s.cloud, z = old.camera.position.z, shown = fit(old.weights);
        s.cloud = createCloud(bins);
        s.cloud.aim(shown);
        s.cloud.at(1);
        s.cloud.zoom(s.cloud.camera.position.z / z);
        old.scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
      }
      passes();
      port.onGround(port.ground, port.ink);
      const periods = era.periods.map((_, k) => ({ value: String(k), label: era.label(k) }));
      pickP = select({ label: t('cloud.time.pickA'), value: String(p), options: periods, onChange: (v) => { stop(); period(+v, q); } });
      pickQ = select({ label: t('cloud.time.pickB'), value: String(q), options: periods, onChange: (v) => { stop(); period(p, +v); } });
      line = createTimeline({
        era, t, fmt, locale: ctx.lang === 'pt' ? 'pt-BR' : 'en-GB', signal,
        onScrub: (k) => { stop(); period(k, q, { ms: 350, hush: true }); }, // the slider reads its own value out
        onPlay: () => (playing ? stop() : run()),
      });
      uses = h('div.time-uses');
      const n = era.counts, beyond = 1 - n.counted / n.paintings;
      more.append(...['steps', 'left', 'test', 'mix', 'cannot'].map((k) => h('p', null, t(`cloud.time.notes.${k}`, {
        counted: fmt.int(n.counted), all: fmt.int(n.paintings), share: fmt.percent(beyond), century: fmt.int(n.century), far: fmt.int(n.far), pieces: fmt.int(n['not people']), low: fmt.percent(Math.min(...era.periods.map((d) => d.wikiart))),
        first: era.label(0), wall: fmt.int(era.noWhite[0] * 100), light: fmt.int(era.measures.lightness.value[0] * 100),
      }))));
    }

    function leaveTime() {
      stop();
      timed = false;
      line?.head.remove();
      state.set({ by: null, p: null, q: null });
      ask(t('cloud.ask'), pickA, pickB);
      weights.textContent = t('cloud.weights');
      more.hidden = true;
      port.onResize(port.width, port.height);
      return change(a, b);
    }

    function period(i, j, { ms = 700, ease, hush = false } = {}) {
      ticket++; // a movement still loading is no longer wanted
      [p, q, A, B] = [i, j, era.clouds[i], era.clouds[j]];
      now = compare(bins, A, B);
      state.set({ p: era.periods[p].from, q: era.periods[q].from });
      pickP.set(String(p));
      pickQ.set(String(q));
      const names = { a: era.label(p), b: era.label(q), tv: fmt.percent(now.apart) };
      const halves = (2 - era.periods[p].halves - era.periods[q].halves) / 2;
      slots.lead.textContent = p === q ? t('cloud.time.leadSame')
        : t('cloud.time.lead', { ...names, own: fmt.percent(halves) }) + (era.pairs.q[p][q] < 0.05 ? '' : ` ${t('cloud.time.chance')}`);
      line.set(p, q, motion.reduced ? 0 : ms);
      if (!hush) say(p === q ? t('cloud.time.leadSame') : t('cloud.changed', names));
      return retarget(ms, ease);
    }

    async function run() {
      const last = era.periods.length - 1;
      playing = true;
      line.playing(true);
      if (p === last) await period(0, q, { ms: 900, hush: true });
      while (playing && p < last && !document.hidden) {
        const t0 = performance.now();
        await period(p + 1, q, { ms: PACE, ease: linear, hush: true });
        const left = PACE - (performance.now() - t0); // reduced motion: the cloud jumps, the pace stays
        if (left > 60) await new Promise((done) => setTimeout(done, left));
        if (signal.aborted) return;
      }
      if (playing) { stop(); say(slots.lead.textContent); }
    }

    function stop() {
      if (!playing) return;
      playing = false;
      line.playing(false);
    }

    const sample = (side) => {
      const m = timed ? era.periods[side === 'a' ? p : q] : byId.get(side === 'a' ? a : b);
      return t(m.artists === 1 ? 'cloud.sampleOne' : 'cloud.sample', { works: fmt.int(m.works), artists: m.artists });
    };

    function weightsOf(which) {
      const src = which === 'a' ? A : B;
      if (whole) return src;
      const out = new Float32Array(src.length), sign = which === 'a' ? 1 : -1;
      for (let i = 0; i < out.length; i++) out[i] = Math.max(0, now.diff[i] * sign);
      return out;
    }

    function retarget(ms = 900, ease) {
      const mine = ++moving;
      size.textContent = t(`cloud.${timed ? 'time.' : ''}${whole ? 'sizeWhole' : 'size'}`);
      for (const s of sides) {
        s.caption.replaceChildren(h('strong', null, whole ? label(s.id) : t('cloud.more', { m: label(s.id) })), ' ', h('span', null, sample(s.id)));
        s.cloud?.aim(weightsOf(s.id));
      }
      read();
      return port.animate(ms, (k) => { if (mine === moving) for (const s of sides) s.cloud?.at(k); }, ease);
    }

    /** The same facts as text: the colours that make up most of the difference, each with both shares. */
    function read() {
      const lists = [['a', A, now.moreA], ['b', B, now.moreB]].map(([id, own, more]) => {
        const mine = label(id), other = label(id === 'a' ? 'b' : 'a');
        const groups = whole ? gather(bins, own, 1, A, B) : more;
        const top = Math.max(...groups.map((g) => g.weight));
        return h('section.uses', { 'data-side': id },
          h('h3', null, t(whole ? 'cloud.wholeHead' : 'cloud.more', { m: mine })),
          h('p.head', { 'aria-hidden': 'true' }, h('b', null, mine), h('i', null, other)),
          h('ol', null, groups.map((g) => {
            const colour = fmt.colour(colourName(...g.lab)), x = fmt.share(g.a), y = fmt.share(g.b);
            const focus = (on) => { for (const s of sides) s.cloud?.light(on ? g.bins : null); port.invalidate(); };
            return h('li', { style: { '--w': (g.weight / top).toFixed(4), '--share': (g.weight * 1000).toFixed(2) } }, h('button.use', {
              type: 'button', 'aria-label': `${colour}: ${label('a')} ${x}, ${label('b')} ${y}`,
              onmouseenter: () => focus(true), onmouseleave: () => focus(false), onfocus: () => focus(true), onblur: () => focus(false),
            }, h('span.chip', { style: { background: cssColour(...g.lab) } }), h('span.colour', null, colour),
            h('span.shares', null, h('b', null, id === 'a' ? x : y, h('em', null, ` ${mine}`)), h('i', null, id === 'a' ? y : x, h('em', null, ` ${other}`)))));
          })));
      });
      (timed ? uses : slots.reading).replaceChildren(...lists);
    }

    document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); }, { signal });
    if (opensInTime) await enterTime();
    if (!timed && !signal.aborted) { ask(t('cloud.ask'), pickA, pickB); await change(a, b); }
    return {
      unmount() {
        stop();
        // in time, the works that travel on are those of the movement each period has most of
        if (timed) [a, b] = [era.periods[p].movement, era.periods[q].movement];
        return port.available && { a, b, project: Object.fromEntries(sides.map((s) => [s.id, projector(s)])) };
      },
    };
  },
};

/** Where an OKLab colour is on screen now, in 0..1 of the stage: lets the next room start from here. */
function projector({ cloud, rect: [x, y, w, h] }) {
  return (L, a, b) => { const [px, py] = cloud.project(L, a, b); return [x + (px / cloud.w) * w, y + (py / cloud.h) * h]; };
}
