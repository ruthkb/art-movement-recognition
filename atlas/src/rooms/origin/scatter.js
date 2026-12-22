// The scatterplot of 2015, redrawn from the 2026 works: luminance across, red upwards, each work
// a dot in its own mean colour. Plain canvas: 16,252 dots are drawn once per change.

import { quadtree } from 'd3';

const PAD = { left: 46, right: 10, top: 28, bottom: 42 };

export function createScatter(host, points, words) {
  const canvas = document.createElement('canvas');
  canvas.className = 'scatter';
  canvas.setAttribute('aria-hidden', 'true');
  host.append(canvas);
  const g = canvas.getContext('2d');
  let box = null, only = -1, tree = null;
  const x = (v) => PAD.left + (v / 255) * (box.w - PAD.left - PAD.right);
  const y = (v) => box.h - PAD.bottom - (v / 255) * (box.h - PAD.top - PAD.bottom);

  function place({ left, top, right, bottom }) {
    const h = bottom - top, w = Math.min(right - left, h * 2.1);
    if (w < 60 || h < 60) return;
    box = { left: right - w, top, w, h };
    const dpr = Math.min(devicePixelRatio || 1, 2);
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    Object.assign(canvas.style, { left: `${box.left}px`, top: `${top}px`, width: `${w}px`, height: `${h}px` });
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    plant();
    draw();
  }

  function plant() {
    const ids = [];
    for (let i = 0; i < points.n; i++) if (only < 0 || points.movement[i] === only) ids.push(i);
    tree = quadtree(ids, (i) => x(points.lum[i]), (i) => y(points.red[i]));
  }

  function draw() {
    if (!box) return;
    const css = getComputedStyle(document.documentElement), ink = css.getPropertyValue('--ink'), soft = css.getPropertyValue('--soft'), line = css.getPropertyValue('--line');
    g.clearRect(0, 0, box.w, box.h);
    g.font = `11px ${getComputedStyle(host).fontFamily}`;
    g.lineWidth = 1;
    g.fillStyle = soft;
    g.strokeStyle = line;
    g.textBaseline = 'top';
    for (const v of [0, 50, 100, 150, 200, 250]) {
      const px = Math.round(x(v)) + 0.5, py = Math.round(y(v)) + 0.5;
      g.beginPath(); g.moveTo(px, y(0)); g.lineTo(px, y(0) + 5); g.moveTo(x(0), py); g.lineTo(x(0) - 5, py); g.stroke();
      g.textAlign = 'center'; g.fillText(v, px, y(0) + 8);
      g.textAlign = 'right'; g.fillText(v, x(0) - 9, py - 5);
    }
    g.strokeRect(x(0) + 0.5, Math.round(y(255)) + 0.5, x(255) - x(0), y(0) - y(255));
    g.fillStyle = ink;
    g.textAlign = 'right'; g.fillText(words.across, x(255), box.h - 14);
    g.textAlign = 'left'; g.fillText(words.up, x(0), 8);

    const dot = box.w < 500 ? 2 : 2.6, half = dot / 2;
    if (only >= 0) {
      g.fillStyle = ink;
      g.globalAlpha = 0.14;
      for (let i = 0; i < points.n; i++) if (points.movement[i] !== only) g.fillRect(x(points.lum[i]) - 0.5, y(points.red[i]) - 0.5, 1, 1);
      g.globalAlpha = 1;
    }
    for (let i = 0; i < points.n; i++) {
      if (only >= 0 && points.movement[i] !== only) continue;
      g.fillStyle = points.colour[i];
      g.fillRect(x(points.lum[i]) - half, y(points.red[i]) - half, dot, dot);
    }
    // greys have as much red as luminance
    g.strokeStyle = ink;
    g.setLineDash([5, 4]);
    g.beginPath(); g.moveTo(x(0), y(0)); g.lineTo(x(255), y(255)); g.stroke();
    g.setLineDash([]);
    g.fillStyle = ink;
    g.textAlign = 'right';
    const start = 251 - (255 * g.measureText(words.greys).width) / (x(255) - x(0)); // clear of the line, under it
    g.fillText(words.greys, x(251), y(start) + 5);
  }

  return {
    canvas, place, draw,
    choose(m) { only = m; if (box) { plant(); draw(); } },
    /** The work nearest to a place in the figure, or -1. */
    find(px, py) { return (box && tree.find(px - box.left, py - box.top, 9)) ?? -1; },
    show(on) { canvas.hidden = !on; },
  };
}
