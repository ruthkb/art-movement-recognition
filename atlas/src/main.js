// The page: a viewing booth. One screen, neutral ground, the stage fills everything and
// the text lies over it. Rooms are one continuous space: going from the cloud to the galaxy, the
// works leave from the colours they had. The visitor sets the grey the colours are judged on.

import '@fontsource-variable/martian-grotesk/standard.css';
import './core/base.css';
import './style.css';
import { h, segmented } from './core/controls.js';
import { openRoom } from './core/room.js';
import { boot, makeSlots, roomInHash } from './core/shell.js';
import { ROOMS, loadRoom } from './rooms/index.js';

const { text, data, stage, say, languages } = boot();
const { t } = text;
const grey = (v) => [v / 255, v / 255, v / 255];
const GROUNDS = { dark: [grey(38), grey(240)], mid: [grey(153), grey(8)], light: [grey(240), grey(12)] };
const phone = matchMedia('(max-width: 760px)');

const OPTIONS = {
  cloud: {
    inset: (W, H, [, y]) => (phone.matches ? [50, 0, 18, 0] : [y ? 0 : Math.max(178, H * 0.21), 0, 200, 0]),
  },
  galaxy: { start: 'c7e274f9f987f', inset: (W) => (phone.matches ? [8, 8, 8, 8] : [150, W > 1100 ? 330 : 0, 130, 0]) },
};

const setGround = (id) => {
  const [g, i] = GROUNDS[id];
  document.documentElement.dataset.ground = id;
  stage.setGround(g, i);
};
const chooseGround = (id) => { // the visitor's own choice is kept, and wins over the link's
  setGround(id);
  try { localStorage.setItem('atlas-ground', id); } catch { /* private mode */ }
  const u = new URL(location.href);
  if (u.searchParams.has('ground')) { u.searchParams.delete('ground'); history.replaceState(history.state, '', u); }
};
let ground = 'mid';
try { ground = localStorage.getItem('atlas-ground') ?? 'mid'; } catch { /* private mode */ }
const asked = new URLSearchParams(location.search).get('ground'); // ?ground=light: a link can choose it
if (asked in GROUNDS) ground = asked;
if (!(ground in GROUNDS)) ground = 'mid';

const rail = h('nav.rail', { 'aria-label': t('roomsNav') }, h('ol', null, ROOMS.map((id) =>
  h('li', null, h('a', { href: `#${id}`, 'data-room': id }, t(`rooms.${id}`))))));
const main = h('main', { id: 'main' });
document.body.prepend(
  h('a.skip', { href: '#main', onclick: (e) => { e.preventDefault(); main.querySelector('.heading')?.focus(); } }, t('skip')),
  h('header.top', null, h('p.brand', null, t('title')), segmented({
    label: t('ground'), value: ground, onChange: chooseGround,
    options: ['dark', 'mid', 'light'].map((v) => ({ value: v, label: t(`ground${v[0].toUpperCase()}${v.slice(1)}`) })),
  }), languages),
  main, rail);
document.querySelector('.top .segmented').classList.add('grounds');
setGround(ground);

let room = null, turn = 0;

async function go(id, first = false) {
  const mine = ++turn;
  for (const a of rail.querySelectorAll('a')) if (a.dataset.room === id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  const module = await loadRoom(id);
  if (mine !== turn) return;
  const from = room?.close() ?? null;
  const slots = makeSlots('h1');
  const about = h('details.about-room', null, h('summary', null, text.lang === 'pt' ? 'Como ler' : 'How to read it'), slots.note, h('p.measured', null, t('measured')));
  const article = h('article.room', { 'data-room': id, 'data-soon': Boolean(module.placeholder) },
    h('div.words', null, slots.heading, slots.lead), slots.figure, slots.controls, slots.reading, about);
  main.replaceChildren(article);
  article.setAttribute('aria-busy', 'true');
  const writeHash = (room, values) => {
    const q = new URLSearchParams([...values]).toString();
    history.replaceState(null, '', `${location.pathname}${location.search}#${room}${q ? `?${q}` : ''}`);
  };
  room = openRoom(module, { stage, data, text, slots, options: OPTIONS[id], from, say, writeHash });
  stage.activate(room.port);
  if (!first) { say(t(`rooms.${id}`)); slots.heading.focus({ preventScroll: true }); }
  try { await room.ready; } catch (e) {
    console.error(e);
    if (mine === turn) slots.lead.textContent = t('failed');
  }
  article.removeAttribute('aria-busy');
}

addEventListener('hashchange', () => { const id = roomInHash(ROOMS); if (id && id !== room?.id) go(id); });
go(roomInHash(ROOMS) ?? 'cloud', true);
