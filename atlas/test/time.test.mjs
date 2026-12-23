// npm test: joining two lists of colours, and what the time view says about a trend.
import assert from 'node:assert/strict';
import test from 'node:test';
import { compare, union } from '../src/rooms/cloud/model.js';

test('one list of colours out of two', () => {
  const a = Float32Array.of(0.1, 0, 0, 0.2, 0, 0), b = Float32Array.of(0.2, 0, 0, 0.3, 0, 0, 0.1, 0, 0);
  const { bins, index } = union(a, b);
  assert.deepEqual([...index], [1, 2, 0]);
  assert.deepEqual([...bins], [...Float32Array.of(0.1, 0, 0, 0.2, 0, 0, 0.3, 0, 0)]);
});

test('a cloud keeps its distances in the joined list', () => {
  const a = Float32Array.of(0.1, 0, 0, 0.9, 0, 0), b = Float32Array.of(0.9, 0, 0, 0.5, 0.1, 0);
  const { bins, index } = union(a, b), put = (w) => { const out = new Float32Array(bins.length / 3); w.forEach((x, i) => { out[index[i]] = x; }); return out; };
  assert.ok(Math.abs(compare(bins, put([1, 0]), put([0.25, 0.75])).apart - 0.75) < 1e-6);
});
