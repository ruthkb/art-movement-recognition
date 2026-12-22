// The single WebGL stage. There is one canvas and one renderer for the whole atlas; each room
// draws through a "port" tied to a host element, and the active port owns the canvas. It draws
// only when something changed.
//
//   const stage = createStage();
//   const port = stage.port(hostElement);
//   port.passes = [{ scene, camera, rect: [x, y, w, h] }];   // rect in 0..1, y from the top
//   port.onResize = (width, height) => {};  port.onFrame = () => {};
//   port.invalidate();  await port.animate(ms, (t) => {});
//   stage.activate(port);  port.dispose();
//
// Colours are written to the screen as they are (sRGB in, sRGB out), with no lighting and no tone
// mapping, so a dot has exactly the colour that was measured.

import { easeCubicInOut } from 'd3';
import { Color, LinearSRGBColorSpace, NoToneMapping, WebGLRenderer } from 'three';

const MAX_PIXELS = 3.4e6; // drawing buffer limit: integrated graphics

export const motion = {
  query: matchMedia('(prefers-reduced-motion: reduce)'),
  get reduced() { return this.query.matches; },
};

export function createStage() {
  let renderer = null;
  try {
    const canvas = document.createElement('canvas');
    // three.js would ask for a canvas with alpha, and the page would shine through the soft edges
    const context = canvas.getContext('webgl2', { antialias: true, alpha: false, depth: true, powerPreference: 'high-performance' });
    if (!context) throw new Error('no context');
    renderer = new WebGLRenderer({ canvas, context, antialias: true });
    renderer.toneMapping = NoToneMapping;
    renderer.outputColorSpace = LinearSRGBColorSpace; // no conversion on the way out: numbers are already sRGB
    renderer.autoClear = false;
    renderer.setScissorTest(true);
  } catch (e) {
    console.warn('WebGL 2 is not available:', e.message);
  }
  const canvas = renderer?.domElement;
  canvas?.setAttribute('aria-hidden', 'true');
  canvas?.classList.add('stage-canvas');

  const ground = new Color(), ink = new Color();
  const ports = new Set();
  let active = null, queued = 0, width = 0, height = 0;
  const stats = { frames: 0, times: [] };

  const observer = new ResizeObserver(() => { measure(); draw(); });

  function measure() {
    if (!active || !renderer) return;
    width = active.host.clientWidth;
    height = active.host.clientHeight;
    if (!width || !height) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2, Math.sqrt(MAX_PIXELS / (width * height)));
    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height, false);
    active.width = width;
    active.height = height;
    active.dpr = dpr;
    active.onResize?.(width, height);
  }

  function draw(now = performance.now()) {
    cancelAnimationFrame(queued); // a direct draw replaces the one waiting, or they would pile up
    queued = 0;
    if (!active || !renderer || !width || !height) return;
    for (const step of [...active.tweens]) step(now);
    active.onFrame?.();
    renderer.setScissor(0, 0, width, height);
    renderer.setViewport(0, 0, width, height);
    renderer.setClearColor(ground, 1);
    renderer.clear();
    for (const { scene, camera, rect: [x, y, w, h] = [0, 0, 1, 1] } of active.passes) {
      renderer.setViewport(x * width, (1 - y - h) * height, w * width, h * height);
      renderer.setScissor(x * width, (1 - y - h) * height, w * width, h * height);
      renderer.clearDepth();
      renderer.render(scene, camera);
    }
    stats.frames++;
    stats.times.push(performance.now());
    if (stats.times.length > 600) stats.times.shift();
    if (active.tweens.size) invalidate();
  }

  const invalidate = () => { if (!queued) queued = requestAnimationFrame(draw); };

  /** Leaves the last picture in the host that is losing the canvas. */
  function keepPicture(port) {
    draw();
    const still = document.createElement('canvas');
    still.width = canvas.width;
    still.height = canvas.height;
    still.className = 'stage-canvas stage-still';
    still.setAttribute('aria-hidden', 'true');
    still.getContext('2d').drawImage(canvas, 0, 0);
    port.still?.remove();
    port.still = still;
    port.host.prepend(still);
  }

  const stage = {
    available: Boolean(renderer),
    canvas,
    stats,
    get gpu() { return renderer?.capabilities; },
    /** ground and ink: [r, g, b] in 0..1. Neutral greys only. */
    setGround(g, i) {
      ground.setRGB(...g, 'srgb-linear'); // "linear" = keep the numbers as they are
      ink.setRGB(...i, 'srgb-linear');
      for (const p of ports) p.onGround?.(ground, ink);
      invalidate();
    },
    ground,
    ink,
    port(host) {
      let resized = null, grounded = null;
      const port = {
        host, passes: [], tweens: new Set(), width: host.clientWidth, height: host.clientHeight,
        onFrame: null, still: null, dpr: 1,
        // both are called at once with the present state, then on every change
        set onResize(fn) { resized = fn; if (port.width) fn?.(port.width, port.height); },
        get onResize() { return resized; },
        set onGround(fn) { grounded = fn; fn?.(ground, ink); },
        get onGround() { return grounded; },
        ground, ink,
        available: Boolean(renderer),
        get active() { return active === port; },
        invalidate() { if (active === port) invalidate(); },
        /** Runs fn(0..1) over ms. Jumps to the end under reduced motion or when not on screen. */
        animate(ms, fn, ease = easeCubicInOut) {
          return new Promise((done) => {
            if (motion.reduced || active !== port || document.hidden) { fn(1); port.invalidate(); done(true); return; }
            const t0 = performance.now();
            const step = (now) => {
              const t = Math.min(1, Math.max(0, (now - t0) / ms));
              fn(ease(t));
              if (t === 1) { port.tweens.delete(step); done(true); }
            };
            step.finish = () => { fn(1); port.tweens.delete(step); done(true); };
            step.stop = () => { port.tweens.delete(step); done(false); };
            port.tweens.add(step);
            invalidate();
          });
        },
        dispose() {
          for (const s of [...port.tweens]) s.stop();
          port.still?.remove();
          ports.delete(port);
          if (active === port) { observer.disconnect(); canvas?.remove(); active = null; }
          for (const { scene } of port.passes) scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
        },
      };
      ports.add(port);
      return port;
    },
    activate(port) {
      if (active === port || !renderer) return;
      if (active) {
        for (const s of [...active.tweens]) s.finish();
        keepPicture(active);
        observer.disconnect();
      }
      active = port;
      port.host.prepend(canvas);
      measure();
      port.onGround?.(ground, ink);
      draw();
      port.still?.remove();
      port.still = null;
      observer.observe(port.host);
    },
    /** Draws n frames in a row and gives the mean time per frame, the GPU's work included. */
    async measure(n = 60, before = () => {}) {
      const gl = renderer.getContext(), px = new Uint8Array(4), t = [];
      for (let i = 0; i < n; i++) {
        before(i / n);
        const t0 = performance.now();
        draw();
        gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); // waits for the GPU
        t.push(performance.now() - t0);
        await new Promise((r) => setTimeout(r));
      }
      const slow = t.map((ms, i) => [i, Math.round(ms)]).filter(([, ms]) => ms > 17);
      t.sort((a, b) => a - b);
      return { slow, median: t[n >> 1], p95: t[Math.floor(n * 0.95)], buffer: [canvas.width, canvas.height] };
    },
  };
  return stage;
}
