// npm test: the Origin room draws the 2015 numbers as they are in viz/streamgraph-2015/data.csv, and
// its 2026 numbers are those of viz/. The first test reads the values back from the drawn paths.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { build, canonical, missing2015, readPoints, stack, streamPath, totals } from '../src/rooms/origin/model.js';

const read = (path) => readFileSync(new URL(path, import.meta.url));
const viz = (name) => { const s = read(`../../viz/${name}`).toString('utf8'); return JSON.parse(s.slice(s.indexOf('= ') + 2).trim().replace(/;$/, '')); };
const streams = JSON.parse(read('../src/rooms/origin/streams.json'));
const model = build(streams);
const csv = read('../../viz/streamgraph-2015/data.csv').toString('utf8').trim().split(/\r?\n/).slice(1)
  .map((line) => line.split(',')).filter(([key]) => /^[0-9a-f]{6}$/i.test(key));

/** The borders of a stream where the movements are, from the text of its path. */
function borders(d, n, upright) {
  const [out, back] = d.slice(1, -1).split('L').map((half) => half.split('C').map((s) => s.split(' ').at(-1).split(',').map(Number)));
  assert.equal(out.length, n);
  assert.equal(back.length, n);
  const across = upright ? 0 : 1;
  return out.map((p, j) => Math.abs(p[across] - back[n - 1 - j][across]));
}

test('the 2015 streams are as thick as data.csv says', () => {
  const { keys, cols, shares: [share], curve } = model.original;
  assert.deepEqual([keys.length, cols.length, csv.length], [133, 29, 133 * 29]);
  assert.deepEqual(keys, [...new Set(csv.map(([key]) => `#${key.toLowerCase()}`))], 'the order of the file');
  const scale = 420 / Math.max(...totals(share)), along = cols.map((j) => 40 + j * 46);
  for (const upright of [false, true]) {
    const drawn = new Map(stack(share).map(({ lo, hi }, k) =>
      [keys[k], borders(streamPath(along, lo.map((v) => 300 - v * scale), hi.map((v) => 300 - v * scale), curve, upright), cols.length, upright)]));
    for (const [key, value, date] of csv) {
      const v = drawn.get(`#${key.toLowerCase()}`)[date - 1] / scale;
      assert.ok(Math.abs(v - value) < 0.0001, `${key} in ${date}: drawn ${v}, file ${value}`);
    }
  }
});

test('side by side: 18 movements, one list, dark to light, each adding up to 1', () => {
  const { keys, cols, shares: [before, after] } = model.both, B = viz('data-mean.js');
  assert.equal(cols.length, 18);
  assert.equal(new Set(keys).size, keys.length);
  for (const share of [before, after]) for (const sum of totals(share)) assert.ok(Math.abs(sum - 1) < 1e-9);
  B.colours.forEach((c, k) => B.movements.forEach((m, j) => {
    assert.equal(streams.movements[cols[j]].en, m.name);
    assert.ok(Math.abs(after[keys.indexOf(c)][j] - B.counts[k][j] / m.n) < 1e-12);
  }));
  const at = (id) => cols.findIndex((j) => streams.movements[j].id === id), dark = keys.indexOf('#242424');
  assert.deepEqual([before, after].map((s) => (100 * s[dark][at('baroque')]).toFixed(1)), ['8.8', '9.0'], 'the pair viz/README.md quotes');
});

test('the scatterplot has the works of viz/scatter-points.js', () => {
  const P = viz('scatter-points.js'), points = readPoints(new Uint8Array(read('../src/rooms/origin/points.bin')));
  assert.equal(points.n, 16252);
  P.r.forEach((r, i) => {
    assert.equal(points.colour[i], `rgb(${r},${P.g[i]},${P.b[i]})`);
    assert.equal(streams.movements[points.movement[i]].en, P.movements[P.m[i]].name);
  });
});

test('the numbers the room states about greyness', () => {
  const lost = missing2015(streams);
  assert.deepEqual(lost.colours.toSorted(), ['#6d4949', '#6d6d49', '#6d6d6d', '#926d6d', '#92926d', '#929292']);
  assert.equal((100 * lost.share).toFixed(0), '46');
  for (const c of lost.colours) assert.ok(!csv.some(([key]) => canonical(`#${key}`) === c));
  const saturation = (rows) => {
    let sum = 0, all = 0;
    for (const [hex, weight] of rows) {
      const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)), max = Math.max(...c);
      sum += weight * (max ? (max - Math.min(...c)) / max : 0); all += weight;
    }
    return (sum / all).toFixed(2);
  };
  const had = new Set(csv.map(([key]) => canonical(`#${key}`)));
  const now = streams.y2026.colours.map((c, k) => [c, streams.y2026.counts[k].reduce((s, n) => s + (n ?? 0), 0)]);
  assert.equal(saturation(csv.filter(([, v]) => +v > 0.001).map(([key, v]) => [canonical(`#${key}`), +v])), '0.41');
  assert.equal(saturation(now), '0.25');
  assert.equal(saturation(now.filter(([c]) => had.has(c))), '0.30');
});

test('48 and 49 are the same level', () => assert.equal(canonical('#b64824'), '#b64924'));
