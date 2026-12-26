import assert from 'node:assert/strict';
import { test } from 'node:test';
import { layout, nearestPeriod } from './model.js';

const base = { x: 10, y: 20, w: 300, h: 430, axis: 30, gap: 2, count: 3, has: [[0.1, 0.4, 0.2], [0.05, 0.2, 0.1]] };

test('same height: both rows are full and meet at the axis', () => {
  const { blocks, sky } = layout({ ...base, size: 0 });
  assert.equal(sky, 240);
  for (const b of blocks.slice(0, 3)) assert.deepEqual([b.y, b.h], [20, 240]);
  for (const b of blocks.slice(3)) assert.deepEqual([b.y, b.h], [290, 160]);
});

test('by share: heights follow the shares, on one scale for skies and trees', () => {
  const { blocks, unit } = layout({ ...base, size: 1 });
  blocks.forEach((b, i) => assert.ok(Math.abs(b.h - base.has[Math.floor(i / 3)][i % 3] * unit) < 1e-9));
  for (const b of blocks.slice(0, 3)) assert.ok(Math.abs(b.y + b.h - 260) < 1e-9 && b.y >= 20);
  for (const b of blocks.slice(3)) assert.ok(b.y === 290 && b.y + b.h <= 450);
});

test('arrows stay inside the periods', () => {
  assert.deepEqual([nearestPeriod('ArrowLeft', 0, 3), nearestPeriod('ArrowRight', 2, 3), nearestPeriod('End', 0, 3), nearestPeriod('a', 1, 3)], [0, 2, 2, null]);
});
