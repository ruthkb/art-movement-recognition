// Small DOM helpers and form controls. Each direction styles them; the markup is shared. All text
// goes in as text nodes: titles and names come from outside sources.

/** h('button.small', { onclick, 'aria-label': '…' }, 'Text', child) */
export function h(spec, props, ...children) {
  const [tag, ...classes] = spec.split('.');
  const el = document.createElement(tag || 'div');
  if (classes.length) el.className = classes.join(' ');
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'style') for (const [p, x] of Object.entries(v)) el.style.setProperty(p, x);
    else if (k in el && typeof v !== 'string') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

/** options: [{ value, label }] or [{ group, options }] */
export function select({ label, value, options, onChange }) {
  const opt = (o) => h('option', { value: o.value, selected: o.value === value }, o.label);
  const el = h('select.pick', { 'aria-label': label, onchange: () => { fit(); onChange(el.value); } },
    options.map((o) => (o.options ? h('optgroup', { label: o.group }, o.options.map(opt)) : opt(o))));
  // Browsers with field-sizing size it in CSS; elsewhere the width follows the chosen text.
  const fit = () => el.style.setProperty('--chars', el.selectedOptions[0]?.textContent.length ?? 8);
  fit();
  el.set = (v) => { el.value = v; fit(); };
  return el;
}

let serial = 0;

/** A choice between a few options: real radio buttons, so arrows and screen readers work. */
export function segmented({ label, value, options, onChange }) {
  const name = `seg${++serial}`;
  const el = h('fieldset.segmented', null, h('legend', null, label), h('div.segments', null, options.map((o) =>
    h('label', null, h('input', {
      type: 'radio', name, value: o.value, checked: o.value === value, onchange: () => onChange(o.value),
    }), h('span', null, o.label)))));
  el.set = (v) => { for (const i of el.querySelectorAll('input')) i.checked = i.value === v; };
  el.relabel = (labels) => el.querySelectorAll('span').forEach((s, i) => { s.textContent = labels[i]; });
  return el;
}

export function range({ label, from, to, value = 0, onInput }) {
  const input = h('input', {
    type: 'range', min: '0', max: '1', step: '0.005', value: String(value), 'aria-label': label,
    oninput: () => { paint(); onInput(+input.value); },
  });
  const paint = () => {
    input.style.setProperty('--at', input.value);
    input.setAttribute('aria-valuetext', `${from} ${Math.round((1 - input.value) * 100)}%, ${to} ${Math.round(input.value * 100)}%`);
  };
  paint();
  const el = h('div.range', null, h('span', { 'aria-hidden': 'true' }, from), input, h('span', { 'aria-hidden': 'true' }, to));
  el.set = (v) => { input.value = v; paint(); };
  return el;
}

export const button = (label, onClick, spec = 'button.act') => h(spec, { type: 'button', onclick: onClick }, label);

/** Zoom for whoever has no wheel or pinch. */
export const zoomers = (t, zoom) => h('div.zoomers', null,
  h('button', { type: 'button', 'aria-label': t('zoomOut'), title: t('zoomOut'), onclick: () => zoom(1 / 1.4) }, '−'),
  h('button', { type: 'button', 'aria-label': t('zoomIn'), title: t('zoomIn'), onclick: () => zoom(1.4) }, '+'));

/** A tip that follows the pointer inside a figure. show(x, y, nodes) in figure pixels. */
export function tip(host) {
  const el = h('div.tip', { hidden: true });
  host.append(el);
  return {
    el,
    show(x, y, ...nodes) {
      el.replaceChildren(...nodes);
      el.hidden = false;
      const w = el.offsetWidth, k = el.offsetHeight, W = host.clientWidth, H = host.clientHeight;
      const left = x + 16 + w > W ? x - 16 - w : x + 16, top = Math.min(Math.max(8, y - k / 2), H - k - 8);
      el.style.transform = `translate(${Math.round(Math.max(8, Math.min(left, W - w - 8)))}px, ${Math.round(top)}px)`;
    },
    hide() { el.hidden = true; },
  };
}

/**
 * Pointer, wheel and keyboard input on a figure, as three plain gestures.
 *   drag(dx, dy, event)  zoom(factor, x, y)  tap(x, y)  hover(x, y) or hover(null)  key(event) -> true if used
 * wheel: 'always' where the figure is the whole page, 'ctrl' where the page scrolls.
 */
export function gestures(el, { drag, zoom, tap, hover, key, wheel = 'always', signal }) {
  const down = new Map();
  let moved = 0, spread = 0;
  const at = (e) => { const r = el.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const onUi = (e) => e.target.closest?.('button, a, select, input, label, .panel');
  const on = (type, fn, opts) => el.addEventListener(type, fn, { signal, ...opts });
  on('pointerdown', (e) => {
    if (onUi(e) || e.button) return;
    down.set(e.pointerId, at(e));
    if (down.size === 1) moved = 0;
    el.setPointerCapture(e.pointerId);
    hover?.(null);
  });
  on('pointermove', (e) => {
    const p = at(e), last = down.get(e.pointerId);
    if (!last) { if (e.pointerType === 'mouse' && !onUi(e)) hover?.(...p); else hover?.(null); return; }
    down.set(e.pointerId, p);
    if (down.size === 1) {
      moved += Math.hypot(p[0] - last[0], p[1] - last[1]);
      if (moved > 3) { el.classList.add('dragging'); drag?.(p[0] - last[0], p[1] - last[1], e); }
    } else if (down.size === 2) {
      const [a, b] = [...down.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (spread) zoom?.(d / spread, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      spread = d;
      moved = 99;
    }
  });
  const up = (e) => {
    if (!down.delete(e.pointerId)) return;
    spread = 0;
    if (!down.size) {
      el.classList.remove('dragging');
      if (e.type === 'pointerup' && moved <= 3) tap?.(...at(e));
    }
  };
  on('pointerup', up);
  on('pointercancel', up);
  on('pointerleave', () => hover?.(null));
  on('wheel', (e) => {
    if (onUi(e) || (wheel === 'ctrl' && !e.ctrlKey)) return;
    e.preventDefault();
    zoom?.(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), ...at(e));
  }, { passive: false });
  on('keydown', (e) => {
    if (e.target !== el || e.altKey || e.metaKey || e.ctrlKey) return;
    if (key?.(e)) e.preventDefault();
  });
}
