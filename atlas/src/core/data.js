// Loads the data contract written by scripts/atlas/build_galaxy.py. Every per-work array follows
// the order of works.json. Files are fetched once and shared by the rooms.

const TYPES = { f4: Float32Array, u4: Uint32Array };

export function createData(base = 'data/') {
  const cache = new Map();
  const once = (key, make) => {
    if (!cache.has(key)) cache.set(key, make().catch((e) => { cache.delete(key); throw e; }));
    return cache.get(key);
  };
  const get = async (name) => {
    const r = await fetch(base + name);
    if (!r.ok) throw new Error(`${name}: HTTP ${r.status}`);
    return r;
  };
  return {
    base,
    json: (name) => once(name, async () => (await get(name)).json()),
    /** Little-endian typed array, as every current browser platform reads it. */
    bin: (name, type = 'f4') => once(name, async () => new TYPES[type](await (await get(name)).arrayBuffer())),
    works() { return this.json('works.json'); },
    /** id, title, year and link of every work: 60 % of the text, and not needed to draw the map. */
    texts() { return this.json('works_text.json'); },
    clouds() { return this.json('clouds.json'); },
  };
}

/** Same interface with N made-up works, to test the stage at the size of the real collection. */
export function syntheticData(real, n) {
  const seeded = (seed) => () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const made = new Map();
  const jitter = (name, width, amount) => {
    if (!made.has(name)) {
      made.set(name, real.bin(name).then((a) => {
        const rnd = seeded(name.length * 7919), m = a.length / width, out = new Float32Array(n * width);
        for (let i = 0; i < n; i++) for (let k = 0; k < width; k++) out[i * width + k] = a[(i % m) * width + k] + (rnd() - 0.5) * amount;
        return out;
      }));
    }
    return made.get(name);
  };
  const works = real.works().then((w) => {
    const rep = (a) => Array.from({ length: n }, (_, i) => a[i % w.n]);
    return {
      ...w, n, shown: 0, credited: [], thumbs: null, synthetic: true, artist: rep(w.artist), movement: rep(w.movement),
    };
  });
  return {
    ...real,
    works: () => works,
    texts: async () => ({ id: Array.from({ length: n }, (_, i) => `synthetic${i}`), title: Array.from({ length: n }, (_, i) => `Synthetic ${i}`), year: [], yearPrecision: [], link: [] }),
    bin(name, type) {
      if (name.startsWith('pos_')) return jitter(name, 2, 0.06);
      if (name === 'lab.bin') return jitter(name, 3, 0.02);
      if (name.startsWith('nn_')) return real.bin(name, type).then((a) => {
        const m = a.length / 20, out = new Uint32Array(n * 20);
        for (let i = 0; i < n; i++) for (let k = 0; k < 20; k++) out[i * 20 + k] = a[(i % m) * 20 + k];
        return out;
      });
      return real.bin(name, type);
    },
  };
}

/** Tile of a work in the mosaic, -1 without one: first the works free of conditions, then those with a credit. */
export function tiles({ n, shown, credited = [], thumbs }) {
  const at = new Int32Array(n).fill(-1);
  if (!thumbs) return at;
  for (let i = 0; i < shown; i++) at[i] = i;
  credited.forEach((i, k) => { at[i] = shown + k; });
  return at;
}

/** An image address for a work that may be shown, worked out from its page. null: none known. */
export function imageUrl(link, width = 500) {
  const file = link.match(/^https:\/\/commons\.wikimedia\.org\/wiki\/File:(.+)$/)?.[1];
  return file ? `https://commons.wikimedia.org/wiki/Special:FilePath/${file.replaceAll('?', '%3F')}?width=${width}` : null;
}
