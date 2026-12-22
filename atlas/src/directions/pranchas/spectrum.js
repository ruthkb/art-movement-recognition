// The opening strip: works from the collection side by side, ordered by hue, the greys at the end.
export async function spectrum(canvas, data) {
  const [works, lab] = await Promise.all([data.works(), data.bin('lab.bin')]);
  if (!works.thumbs) { canvas.remove(); return; }
  const sheet = await createImageBitmap(await (await fetch(data.base + works.thumbs.files[0])).blob());
  const { cols: per, tile } = works.thumbs;
  const able = [];
  for (let i = 0; i < Math.min(works.n, per * per); i++) {
    if (!works.showImage[i]) continue;
    const a = lab[i * 3 + 1], b = lab[i * 3 + 2];
    able.push({ i, L: lab[i * 3], c: Math.hypot(a, b), h: (Math.atan2(b, a) * 180 / Math.PI + 380) % 360 });
  }
  // columns = hue, in equal numbers of works; the most colourful works of each hue; rows = lightness
  const draw = () => {
    const dpr = Math.min(devicePixelRatio, 2), w = canvas.clientWidth, h = canvas.clientHeight, rows = 7, s = h / rows, n = Math.ceil(w / s);
    canvas.width = w * dpr;
    canvas.height = h * dpr;
    const g = canvas.getContext('2d');
    g.scale(dpr, dpr);
    const slots = Array.from({ length: n }, () => []);
    for (const x of able) slots[Math.min(n - 1, Math.floor((x.h / 360) * n))].push(x);
    const filled = slots.filter((x) => x.length >= rows);
    for (let k = 0; k < n; k++) {
      const pool = filled[Math.floor((k / n) * filled.length)], twin = k && filled[Math.floor(((k - 1) / n) * filled.length)] === pool;
      pool.used = twin ? pool.used + rows : 0;
      if (!pool.sorted) { pool.sort((x, y) => y.c - x.c); pool.sorted = true; }
      const from = pool.used + rows <= pool.length ? pool.used : 0;
      pool.slice(from, from + rows).sort((x, y) => y.L - x.L).forEach(({ i }, r) =>
        g.drawImage(sheet, (i % per) * tile, Math.floor(i / per) * tile, tile, tile, k * s, r * s, s + 0.5, s + 0.5));
    }
  };
  draw();
  let last = canvas.clientWidth;
  new ResizeObserver(() => { if (canvas.clientWidth !== last) { last = canvas.clientWidth; draw(); } }).observe(canvas);
}
