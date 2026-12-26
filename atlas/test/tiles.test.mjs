import assert from 'node:assert/strict';
import test from 'node:test';
import { tiles } from '../src/core/data.js';

test('only the free works and the credited ones have a tile, in the order of the mosaic', () => {
  assert.deepEqual([...tiles({ n: 8, shown: 3, credited: [4, 7], thumbs: {} })], [0, 1, 2, -1, 3, -1, -1, 4]);
  assert.deepEqual([...tiles({ n: 3, shown: 1, thumbs: {} })], [0, -1, -1]);
  assert.deepEqual([...tiles({ n: 3, shown: 2, thumbs: null })], [-1, -1, -1]);
});
