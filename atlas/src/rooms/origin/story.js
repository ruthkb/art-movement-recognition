// From 2015 to this atlas, as text: what was reported, what was redone, and what a mean colour
// can and cannot tell, with the room that takes each question further.

import { button, h } from '../../core/controls.js';
import { loadRoom } from '../index.js';

// As written in the 2015 report (README.md, METHOD.md): 25 movements, 1,000 validation images. Not re-run.
export const REPORTED_2015 = { bic: 0.396, unser: 0.244, v1: 0.444, v2: 0.664, pair: 0.98 };
// The same method rebuilt in 2026 on 18 movements and other images (results/COMPARISON.md).
export const REBUILT_2026 = { v2: 0.374 };

export function story({ t, fmt }, dark, seeDark) {
  const share = (x) => fmt.share(x);
  const rows = ['bic', 'unser', 'v1', 'v2'].map((k) => h('li', { style: { '--share': REPORTED_2015[k] } },
    h('span', null, t(`origin.story.${k}`)), h('b', null, share(REPORTED_2015[k]))));
  const swatch = (name, ...colours) => h('span.swatch', { role: 'img', 'aria-label': name }, colours.map((c) => h('i', { style: { background: c } })));
  const grey = 'rgb(127.5 127.5 127.5)'; // the mean of the two halves, channel by channel
  const rooms = ['cloud', 'galaxy', 'harmony', 'elements'].map((id) => {
    const soon = h('span.soon');
    loadRoom(id).then((room) => { if (room.placeholder) soon.textContent = ` (${t('soon').toLowerCase()})`; }, () => {});
    return h('li', null, h('a', { href: `#${id}` }, t(`rooms.${id}`)), ' ', t(`origin.story.to.${id}`), soon);
  });
  const part = (key, ...body) => h('section', null, h('h2', null, t(`origin.story.${key}`)), ...body);
  const p = (key, vars) => h('p', null, t(`origin.story.${key}`, vars));
  return [
    part('then', p('thenText'), h('ul.scores', null, rows), p('thenPair', { pair: fmt.percent(REPORTED_2015.pair) })),
    part('again', p('againText', { v2: share(REBUILT_2026.v2) }), p('againWhy', { reported: share(REPORTED_2015.v2) })),
    part('tells', p('tellsText', dark), button(t('origin.story.see'), seeDark)),
    part('hides', h('p.sum', null, swatch(t('origin.story.halves'), 'rgb(255 255 0)', 'rgb(0 0 255)'), h('span', { 'aria-hidden': 'true' }, '→'), swatch(t('origin.story.mean'), grey)),
      p('hidesText'), h('ul.onward', null, rooms)),
  ];
}
