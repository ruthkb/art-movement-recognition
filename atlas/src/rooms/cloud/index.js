// Room 1. What does one movement use more than another? It opens on the difference; the raw
// clouds, which overlap heavily, are one control away.
//
// options.layout  'pair'    both sides at once, each in its own frame, turning together
//                 'single'  one frame, and a control for which side it shows
// options.heading 'ask'     the question, with the movements as pickers inside the sentence
//                 'minus'   the two movements as a subtraction
// options.wheel   'always' | 'ctrl'

import { button, gestures, h, segmented, select, tip, zoomers } from '../../core/controls.js';
import { colourName, cssColour } from '../../core/oklab.js';
import { createCloud, orient } from './layer.js';
import { compare, gather } from './model.js';

const START = { yaw: 0.62, pitch: 0.2 };
const FEW = 4; // artists; at or below, the room warns

export default {
  id: 'cloud',
  async mount(ctx) {
    const { slots, port, data, t, fmt, options, state, say, signal } = ctx;
    const [works, info, bins] = await Promise.all([data.works(), data.clouds(), data.bin('cloud_bins.bin')]);
    const movements = works.movements, byId = new Map(movements.map((m) => [m.id, m]));
    const name = (id) => byId.get(id)[ctx.lang];
    const valid = (id, or) => (byId.has(id) ? id : or);
    let a = valid(state.get('a'), 'impressionism'), b = valid(state.get('b'), 'baroque');
    let whole = state.get('show') === 'whole', side = state.get('side') === 'b' ? 'b' : 'a';
    const pair = options.layout === 'pair';

    // ---- heading and controls
    const picks = movements.map((m) => ({ value: m.id, label: m[ctx.lang] }));
    const pickA = select({ label: t('cloud.pickA'), value: a, options: picks, onChange: (v) => change(v, b) });
    const pickB = select({ label: t('cloud.pickB'), value: b, options: picks, onChange: (v) => change(a, v) });
    if (options.heading === 'minus') {
      slots.heading.classList.add('minus');
      slots.heading.append(h('span.term', null, pickA), h('span.sign', { role: 'img', 'aria-label': ctx.lang === 'pt' ? 'menos' : 'minus' }, '−'), h('span.term', null, pickB));
    } else {
      const [x, y, z] = t('cloud.ask');
      slots.heading.append(x, pickA, y, pickB, z);
    }
    const show = segmented({
      label: t('cloud.show'), value: whole ? 'whole' : 'diff',
      options: [{ value: 'diff', label: t('cloud.difference') }, { value: 'whole', label: t('cloud.whole') }],
      onChange: (v) => { whole = v === 'whole'; state.set({ show: whole ? 'whole' : null }); retarget(); },
    });
    const which = pair ? null : segmented({
      label: t('cloud.side'), value: side, options: [{ value: 'a', label: '' }, { value: 'b', label: '' }],
      onChange: (v) => { side = v; state.set({ side: v === 'b' ? 'b' : null }); retarget(); },
    });
    slots.controls.append(...[which, show, zoomers(t, (k) => zoom(k)), button(t('resetView'), () => home())].filter(Boolean));
    const size = h('p'), few = h('p.few');
    slots.note.append(size, h('p', null, t('cloud.weights')), h('p', null, t('cloud.spread')), few);

    // ---- figure
    const sides = (pair ? ['a', 'b'] : ['one']).map((id) => {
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
    port.passes = sides.filter((s) => s.cloud).map((s) => ({ scene: s.cloud.scene, camera: s.cloud.camera, get rect() { return s.rect; } }));
    port.onGround = (g, i) => { for (const s of sides) s.cloud?.tint(g, i); };
    port.onResize = (W, H) => {
      const tall = H > W;
      sides.forEach((s, k) => {
        s.rect = sides.length === 1 ? [0, 0, 1, 1] : tall ? [0, k / 2, 1, 0.5] : [k / 2, 0, 0.5, 1];
        const inset = options.inset?.(W, H, s.rect) ?? [0, 0, 0, 0]; // room for text laid over the figure: top, right, bottom, left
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
      signal, wheel: options.wheel,
      drag: (dx, dy) => { yaw += dx * 0.008; pitch = Math.min(1.5, Math.max(-1.5, pitch + dy * 0.008)); port.invalidate(); },
      zoom,
      hover: (x, y) => {
        const i = x === null ? -1 : pick(x, y);
        if (i < 0) { hint.hide(); return; }
        const lab = [bins[i * 3], bins[i * 3 + 1], bins[i * 3 + 2]];
        hint.show(x, y, h('span.chip', { style: { background: cssColour(...lab) } }), h('strong', null, fmt.colour(colourName(...lab))),
          h('span.row', null, h('b', null, fmt.share(A[i])), ` ${name(a)}`), h('span.row', null, h('b', null, fmt.share(B[i])), ` ${name(b)}`));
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
    let A, B, now, ticket = 0;

    async function change(x, y) {
      const mine = ++ticket;
      const [p, q] = await Promise.all([data.bin(`cloud_${x}.bin`), data.bin(`cloud_${y}.bin`)]);
      if (signal.aborted || mine !== ticket) return;
      [a, b, A, B] = [x, y, p, q];
      now = compare(bins, A, B);
      state.set({ a, b });
      const tv = fmt.percent(now.apart), own = [a, b].map((m) => info.movements[m].halves).filter((v) => v !== null);
      const mean = own.reduce((s, v) => s + 1 - v, 0) / own.length;
      slots.lead.textContent = a === b ? t('cloud.leadSame') : t('cloud.lead', { a: name(a), b: name(b), tv, own: fmt.percent(mean) });
      const scarce = [a, b].some((m) => byId.get(m).artists <= FEW);
      few.hidden = !scarce;
      few.textContent = scarce ? t('cloud.few') : '';
      which?.relabel([t('cloud.more', { m: name(a) }), t('cloud.more', { m: name(b) })]);
      say(t('cloud.changed', { a: name(a), b: name(b), tv }));
      retarget(); // not awaited: the room is ready before its first movement ends
    }

    const sample = (m) => t(byId.get(m).artists === 1 ? 'cloud.sampleOne' : 'cloud.sample', { works: fmt.int(byId.get(m).works), artists: byId.get(m).artists });

    function weightsOf(which) {
      const src = which === 'a' ? A : B;
      if (whole) return src;
      const out = new Float32Array(src.length), sign = which === 'a' ? 1 : -1;
      for (let i = 0; i < out.length; i++) out[i] = Math.max(0, now.diff[i] * sign);
      return out;
    }

    function retarget() {
      size.textContent = t(whole ? 'cloud.sizeWhole' : 'cloud.size');
      for (const s of sides) {
        const id = s.id === 'one' ? side : s.id, m = id === 'a' ? a : b;
        s.caption.replaceChildren(h('strong', null, whole ? name(m) : t('cloud.more', { m: name(m) })), ' ', h('span', null, sample(m)));
        s.cloud?.aim(weightsOf(id));
      }
      read();
      return port.animate(900, (k) => { for (const s of sides) s.cloud?.at(k); });
    }

    /** The same facts as text: the colours that make up most of the difference, each with both shares. */
    function read() {
      const lists = [['a', a, A, now.moreA, 1], ['b', b, B, now.moreB, -1]].map(([id, m, own, more]) => {
        const groups = whole ? gather(bins, own, 1, A, B) : more;
        const top = Math.max(...groups.map((g) => g.weight));
        return h('section.uses', { 'data-side': id, 'data-current': pair || id === side },
          h('h3', null, t(whole ? 'cloud.wholeHead' : 'cloud.more', { m: name(m) })),
          h('p.head', { 'aria-hidden': 'true' }, h('b', null, name(m)), h('i', null, name(id === 'a' ? b : a))),
          h('ol', null, groups.map((g) => {
            const colour = fmt.colour(colourName(...g.lab)), x = fmt.share(g.a), y = fmt.share(g.b);
            const focus = (on) => { for (const s of sides) s.cloud?.light(on ? g.bins : null); port.invalidate(); };
            return h('li', { style: { '--w': (g.weight / top).toFixed(4), '--share': (g.weight * 1000).toFixed(2) } }, h('button.use', {
              type: 'button', 'aria-label': `${colour}: ${name(a)} ${x}, ${name(b)} ${y}`,
              onmouseenter: () => focus(true), onmouseleave: () => focus(false), onfocus: () => focus(true), onblur: () => focus(false),
              onclick: () => { if (!pair && side !== id) { side = id; which.set(id); state.set({ side: id === 'b' ? 'b' : null }); retarget(); } },
            }, h('span.chip', { style: { background: cssColour(...g.lab) } }), h('span.colour', null, colour),
            h('span.shares', null, h('b', null, id === 'a' ? x : y, h('em', null, ` ${name(m)}`)), h('i', null, id === 'a' ? y : x, h('em', null, ` ${name(id === 'a' ? b : a)}`)))));
          })));
      });
      slots.reading.replaceChildren(...lists);
    }

    await change(a, b);
    return {
      unmount() {
        const s = sides[0];
        return s.cloud && { a, b, project: Object.fromEntries((pair ? ['a', 'b'] : ['a']).map((id, k) => [id, projector(sides[k], port)])) };
      },
    };
  },
};

/** Where an OKLab colour is on screen now, in 0..1 of the stage: lets the next room start from here. */
function projector({ cloud, rect: [x, y, w, h] }) {
  return (L, a, b) => { const [px, py] = cloud.project(L, a, b); return [x + (px / cloud.w) * w, y + (py / cloud.h) * h]; };
}
