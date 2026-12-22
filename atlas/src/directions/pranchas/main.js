// Direction "Pranchas": a book of plates that scrolls. White page, large type, and the 3D as an
// object lying on the page beside its colour samples. Rooms follow each other; index tabs on the
// right edge jump between them. The stage's canvas moves to whichever plate is being read, and
// leaves its last picture in the others.

import '@fontsource-variable/commissioner/full.css';
import '../../core/base.css';
import './style.css';
import { h } from '../../core/controls.js';
import { openRoom } from '../../core/room.js';
import { boot, makeSlots, roomInHash } from '../../core/shell.js';
import { ROOMS, loadRoom } from '../../rooms/index.js';
import { spectrum } from './spectrum.js';

const { text, data, stage, say, languages } = boot();
const { t } = text;
stage.setGround([1, 1, 1], [0.07, 0.07, 0.07]);

const OPTIONS = {
  cloud: { layout: 'single', heading: 'minus', wheel: 'ctrl' },
  galaxy: { wheel: 'ctrl', scrub: false, start: 'c7e274f9f987f' },
};

const tabs = h('nav.tabs', { 'aria-label': t('roomsNav') }, h('ol', null, ROOMS.map((id) =>
  h('li', null, h('a', { href: `#${id}`, 'data-room': id }, t(`rooms.${id}`))))));
const wall = h('canvas.wall', { role: 'img', 'aria-label': text.lang === 'pt' ? 'Obras do acervo, em ordem de matiz' : 'Works of the collection, ordered by hue' });
const opening = h('header.opening', null, h('div.bar', null, h('span'), languages), h('h1', null, t('title')), h('p.tagline', null, t('tagline')), wall);

const rooms = ROOMS.map((id) => {
  const slots = makeSlots('h2');
  const el = h('section.plate', { id, 'data-room': id, 'aria-label': t(`rooms.${id}`) },
    h('p.question', null, t(`questions.${id}`)), slots.heading,
    h('div.beside', null, slots.lead, slots.controls, h('div.fine', null, slots.note, h('p.measured', null, t('measured')))),
    slots.figure, slots.reading);
  return { id, el, slots, handle: null, seen: 0 };
});
const main = h('main', { id: 'main' }, rooms.map((r) => r.el));
document.body.prepend(h('a.skip', { href: '#main' }, t('skip')), opening, main, tabs);

let current = roomInHash(ROOMS);
const hashes = new Map(current ? [[current, location.hash]] : []);
function writeHash(id, values) {
  const q = new URLSearchParams([...values]).toString();
  hashes.set(id, `#${id}${q ? `?${q}` : ''}`);
  if (id === current) history.replaceState(null, '', location.pathname + location.search + hashes.get(id));
}

function open(room) {
  if (room.opening) return room.opening;
  return (room.opening = load(room));
}

async function load(room) {
  room.el.setAttribute('aria-busy', 'true');
  try {
    const module = await loadRoom(room.id);
    if (module.placeholder) { room.el.dataset.soon = ''; room.slots.figure.remove(); }
    room.handle = openRoom(module, { stage, data, text, slots: room.slots, options: OPTIONS[room.id], say, writeHash });
    if (!module.placeholder) focusStage();
    await room.handle.ready;
  } catch (e) {
    console.error(e);
    room.slots.lead.textContent = t('failed');
  }
  room.el.removeAttribute('aria-busy');
}

/** The canvas goes to the figure that shows most of itself. */
function focusStage() {
  const best = rooms.filter((r) => r.handle?.port && r.el.dataset.soon === undefined).sort((a, b) => b.seen - a.seen)[0];
  if (best) stage.activate(best.handle.port);
}
const steps = Array.from({ length: 21 }, (_, i) => i / 20);
const near = new IntersectionObserver((es) => { for (const e of es) if (e.isIntersecting) open(rooms.find((r) => r.el === e.target)); }, { rootMargin: '60% 0px' });
const seen = new IntersectionObserver((es) => {
  for (const e of es) rooms.find((r) => r.slots.figure === e.target).seen = e.intersectionRect.height;
  focusStage();
}, { threshold: steps });
const reading = new IntersectionObserver((es) => {
  for (const e of es) {
    if (!e.isIntersecting) continue;
    current = e.target.id;
    for (const a of tabs.querySelectorAll('a')) if (a.dataset.room === current) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
    history.replaceState(null, '', location.pathname + location.search + (hashes.get(current) ?? `#${current}`));
  }
}, { rootMargin: '-45% 0px -54% 0px' });
for (const r of rooms) { near.observe(r.el); seen.observe(r.slots.figure); reading.observe(r.el); }

if (current) {
  // An address that names a room: open it and those above it first, so the page does not move under it.
  history.scrollRestoration = 'manual';
  const target = current, r = rooms.find((x) => x.id === target), jump = () => r.el.scrollIntoView({ behavior: 'instant' });
  Promise.all(rooms.slice(0, rooms.indexOf(r) + 1).map(open)).then(() => document.fonts.ready).then(() => { if (!moved) jump(); });
  let moved = false;
  for (const type of ['wheel', 'touchstart', 'keydown', 'pointerdown']) addEventListener(type, () => { moved = true; }, { once: true, passive: true });
  jump();
}
spectrum(wall, data).catch((e) => { console.warn('No opening strip:', e.message); wall.remove(); });
