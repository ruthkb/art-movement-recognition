// What both visual directions need before their own layout: language, data, stage, live region.
import { h } from './controls.js';
import { createData, syntheticData } from './data.js';
import { createStage } from './stage.js';
import { createText, pickLanguage } from './text.js';

export function boot() {
  const text = createText(pickLanguage());
  document.documentElement.lang = text.lang === 'pt' ? 'pt-BR' : 'en';
  document.title = text.t('title');
  const query = new URLSearchParams(location.search);
  const real = createData(import.meta.env.BASE_URL + 'data/');
  const synthetic = Math.min(500000, Number(query.get('n')) || 0); // ?n=100000: the stage at full size
  const data = synthetic ? syntheticData(real, synthetic) : real;
  const stage = createStage();
  const live = h('p.live', { role: 'status', 'aria-live': 'polite' });
  document.body.append(live);
  window.atlas = { stage, data }; // for the console and for measuring
  return { text, data, stage, say: (s) => { live.textContent = s; }, languages: languages(text) };
}

function languages(text) {
  const links = ['pt', 'en'].map((lang) => {
    const a = h('a', { lang, hreflang: lang, 'aria-current': lang === text.lang ? 'true' : null }, lang.toUpperCase());
    a.addEventListener('click', (e) => { // keep the view: the address holds it
      e.preventDefault();
      const u = new URL(location.href);
      u.searchParams.set('lang', lang);
      location.assign(u);
      if (u.search === location.search) location.reload();
    });
    a.href = `?lang=${lang}`;
    return a;
  });
  return h('nav.languages', { 'aria-label': text.t('language') }, links);
}

export const roomInHash = (rooms) => { const id = location.hash.slice(1).split('?')[0]; return rooms.includes(id) ? id : null; };

/** Empty elements for a room to fill, in reading order. */
export function makeSlots(level) {
  return {
    heading: h(`${level}.heading`, { tabindex: '-1' }),
    lead: h('p.lead'),
    controls: h('div.controls'),
    figure: h('div.figure'),
    reading: h('div.reading'),
    note: h('div.note'),
  };
}
