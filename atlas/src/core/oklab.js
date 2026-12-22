// OKLab (Björn Ottosson, 2020). Colours are measured and placed in this space.

const linear = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const gamma = (c) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);

/** r, g, b in 0..1 -> [L, a, b] */
export function rgbToOklab(r, g, b) {
  const R = linear(r), G = linear(g), B = linear(b);
  const l = Math.cbrt(0.4122214708 * R + 0.5363325363 * G + 0.0514459929 * B);
  const m = Math.cbrt(0.2119034982 * R + 0.6806995451 * G + 0.1073969566 * B);
  const s = Math.cbrt(0.0883024619 * R + 0.2817188376 * G + 0.6299787005 * B);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

/** [L, a, b] -> r, g, b in 0..1, clipped to sRGB */
export function oklabToRgb(L, a, b) {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ].map((c) => gamma(Math.min(1, Math.max(0, c))));
}

export const cssColour = (L, a, b) => `rgb(${oklabToRgb(L, a, b).map((c) => Math.round(c * 255)).join(' ')})`;

/** Float32Array of L, a, b triplets -> Uint8Array of r, g, b triplets */
export function labsToRgb(lab) {
  const out = new Uint8Array(lab.length);
  for (let i = 0; i < lab.length; i += 3) {
    const c = oklabToRgb(lab[i], lab[i + 1], lab[i + 2]);
    for (let k = 0; k < 3; k++) out[i + k] = Math.round(c[k] * 255);
  }
  return out;
}

const HUES = [ // upper hue angle in OKLab degrees -> name
  [10, 'pink'], [45, 'red'], [75, 'orange'], [112, 'yellow'], [128, 'olive'], [165, 'green'], [215, 'teal'],
  [285, 'blue'], [325, 'violet'], [361, 'pink'],
];

/** A plain colour name as text keys: { hue, tone }. hue may also be 'grey', 'greyRed', 'brown', 'black', 'white'… */
export function colourName(L, a, b) {
  const c = Math.hypot(a, b);
  if (L < 0.2 && c < 0.045) return { hue: 'black', tone: null };
  if (L > 0.94 && c < 0.03) return { hue: 'white', tone: null };
  const tone = L < 0.38 ? 'dark' : L > 0.75 ? 'light' : null;
  const h = (Math.atan2(b, a) * 180) / Math.PI;
  if (c < 0.009) return { hue: 'grey', tone };
  if (c < 0.03) return { hue: h > -20 && h <= 65 ? 'greyRed' : h > 65 && h <= 112 ? 'greyYellow' : h > 112 ? 'greyGreen' : 'greyBlue', tone };
  let hue = HUES.find(([top]) => (h + 360) % 360 < top)[1];
  if (hue === 'yellow' && L < 0.72 && (h + 360) % 360 > 98) hue = 'olive'; // a dark yellow reads as green
  if ((hue === 'orange' || hue === 'yellow') && L < 0.62 && c < 0.13) hue = 'brown';
  else if ((hue === 'orange' || hue === 'yellow') && c < 0.075) hue = 'beige';
  return { hue, tone };
}
