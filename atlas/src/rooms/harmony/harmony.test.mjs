// npm test: the room's arithmetic, both languages, and, when the data is there, that every file agrees with the index.
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { createText } from '../../core/text.js';
import { around, drawn, id, places, width } from './model.js';

const pair = (a, b, is, ratio) => ({ c: [a, b], is, ratio });
const pairs = [pair(0, 1, 'link', 1.3), pair(0, 2, 'rare', 0.5), pair(1, 2, 'chance', 1.1), pair(0, 3, 'link', 2), pair(2, 3, 'rare', 0.2)];

test('strongest first, above and below apart', () => {
  assert.deepEqual(drawn(pairs, 'above').map((p) => p.ratio), [2, 1.3]);
  assert.deepEqual(drawn(pairs, 'below').map((p) => p.ratio), [0.2, 0.5]);
  const a = around(pairs, 0, 6);
  assert.deepEqual([a.above.length, a.below.length, a.chance.length, a.absent], [2, 1, 0, 2]);
});

test('width: half as often weighs as much as twice as often', () => {
  assert.equal(width(2), width(0.5));
  assert.ok(width(1.2) < width(1.5) && width(0) <= 11);
});

test('every string in both languages, with the same places to fill', () => {
  const [pt, en] = ['pt', 'en'].map((l) => createText(l).t('harmony'));
  const walk = (a, b, at) => {
    assert.deepEqual(Object.keys(a), Object.keys(b), at);
    for (const k of Object.keys(a)) {
      if (typeof a[k] === 'object') walk(a[k], b[k], `${at}.${k}`);
      else assert.deepEqual((a[k].match(/\{\w+\}/g) ?? []).sort(), (b[k].match(/\{\w+\}/g) ?? []).sort(), `${at}.${k}`);
    }
  };
  walk(pt, en, 'harmony');
});

const folder = new URL('../../../public/data/', import.meta.url), read = (f) => JSON.parse(readFileSync(new URL(f, folder), 'utf8'));

test('data: files agree with the index', { skip: !existsSync(new URL('harmony.json', folder)) }, () => {
  const { colours, movements } = read('harmony.json'), { angle, order } = places(colours);
  assert.equal(new Set(order).size, colours.length);
  assert.equal(new Set(colours.map(id)).size, colours.length);
  assert.equal(new Set(angle.map((a) => (((a % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)).toFixed(3))).size, colours.length);
  for (const m of movements) {
    const page = read(`harmony_${m.id}.json`), count = (is) => page.pairs.filter((p) => p.is === is).length;
    assert.deepEqual([count('link'), count('rare'), count('link') + count('rare') + count('chance')], [m.links, m.rare, m.tested], m.id);
    for (const p of page.pairs) {
      if (p.is === 'link') assert.ok(p.ratio >= 1.2 && p.examples.length > 0 && p.holds, `${m.id} ${p.c}`);
      if (p.is === 'rare') assert.ok(p.ratio < 1);
      if (p.observed > 0.001 && p.expected > 0.001) assert.ok(Math.abs(p.observed / p.expected - p.ratio) < 0.02 * p.ratio + 0.01, `${m.id} ${p.c}`);
    }
    for (const w of page.works) assert.ok(!(w.source === 'wikiart' && w.image), `${m.id}: a WikiArt image`);
  }
});
