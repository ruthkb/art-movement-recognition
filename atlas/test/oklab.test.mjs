// npm test: OKLab against its published values. One wrong digit in the matrix flattens every cloud.
import assert from 'node:assert/strict';
import test from 'node:test';
import { colourName, oklabToRgb, rgbToOklab } from '../src/core/oklab.js';

const PUBLISHED = {
  white: [[1, 1, 1], [1, 0, 0]], red: [[1, 0, 0], [0.62796, 0.22486, 0.12585]], green: [[0, 1, 0], [0.86644, -0.23389, 0.1795]],
  blue: [[0, 0, 1], [0.45201, -0.03246, -0.31153]], yellow: [[1, 1, 0], [0.96798, -0.07137, 0.19857]],
};

test('sRGB primaries', () => {
  for (const [name, [rgb, lab]] of Object.entries(PUBLISHED)) {
    rgbToOklab(...rgb).forEach((x, i) => assert.ok(Math.abs(x - lab[i]) < 2e-4, `${name}[${i}] = ${x}`));
  }
});

test('there and back', () => {
  for (let r = 0; r <= 1; r += 0.125) for (let g = 0; g <= 1; g += 0.125) for (let b = 0; b <= 1; b += 0.125) {
    oklabToRgb(...rgbToOklab(r, g, b)).forEach((x, i) => assert.ok(Math.abs(x - [r, g, b][i]) < 1e-4));
  }
});

test('names of plain colours', () => {
  const name = (...rgb) => colourName(...rgbToOklab(...rgb)).hue;
  assert.deepEqual([name(1, 0, 0), name(1, 1, 0), name(0, 0.6, 0), name(0, 0, 1), name(0, 0, 0), name(1, 1, 1), name(0.5, 0.5, 0.5), name(0.4, 0.26, 0.13)],
    ['red', 'yellow', 'green', 'blue', 'black', 'white', 'grey', 'brown']);
});
