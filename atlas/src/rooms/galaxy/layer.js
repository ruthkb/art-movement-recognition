// The galaxy: every work a mark that keeps its identity while it moves between two layouts.
// Far away a work is a dot in its own colour; close up, if it may be shown, it is its own image.
// Movement happens on the GPU: each work holds a start and an end, and one number moves them all.

import {
  BufferAttribute, BufferGeometry, Camera, Color, LineSegments, LinearFilter, LinearMipmapLinearFilter,
  Points, Scene, ShaderMaterial, Texture, Vector2,
} from 'three';

const STAGGER = 0.35; // share of the journey by which the last work leaves after the first
const GLSL_MOVE = /* glsl */`
  attribute vec2 p0, p1; attribute float delay;
  uniform float t; uniform vec2 centre, scale;
  vec2 place() {
    float k = clamp(t * ${(1 + STAGGER).toFixed(3)} - ${STAGGER.toFixed(3)} * delay, 0.0, 1.0);
    k = k * k * (3.0 - 2.0 * k);
    return (mix(p0, p1, k) - centre) * scale;
  }`;

export function createGalaxy(n, rgb, { thumbs, showImage, gpuLimit }) {
  const uniforms = {
    t: { value: 0 }, centre: { value: new Vector2() }, scale: { value: new Vector2(1, 1) }, size: { value: 4 }, birth: { value: 1 },
    limit: { value: gpuLimit }, atlas: { value: null }, hasAtlas: { value: 0 }, cols: { value: thumbs?.cols ?? 1 },
    ground: { value: new Color() }, ink: { value: new Color() },
  };
  const p0 = new BufferAttribute(new Float32Array(n * 2), 2), p1 = new BufferAttribute(new Float32Array(n * 2), 2);
  const delay = new Float32Array(n), tile = new Float32Array(n), perPage = (thumbs?.cols ?? 1) ** 2;
  for (let i = 0; i < n; i++) {
    delay[i] = (i * 0.61803398875) % 1;
    tile[i] = thumbs && showImage[i] && i < perPage ? i : -1; // one page of images on the GPU: see README
  }
  const look = new BufferAttribute(new Float32Array(n * 2).fill(1), 2); // presence 0..1, size factor
  const old = new BufferAttribute(new Uint8Array(n).fill(1), 1); // 1: was already on screen in the last room
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(new Float32Array(n * 3), 3)); // three.js wants one; unused
  geometry.setAttribute('p0', p0);
  geometry.setAttribute('p1', p1);
  geometry.setAttribute('delay', new BufferAttribute(delay, 1));
  geometry.setAttribute('tile', new BufferAttribute(tile, 1));
  geometry.setAttribute('look', look);
  geometry.setAttribute('old', old);
  geometry.setAttribute('colour', new BufferAttribute(rgb, 3, true));

  const material = new ShaderMaterial({
    uniforms,
    vertexShader: /* glsl */`
      ${GLSL_MOVE}
      attribute vec3 colour; attribute vec2 look; attribute float tile, old;
      uniform float size, birth, limit;
      varying vec3 c; varying float s, on, id;
      void main() {
        gl_Position = vec4(place(), 0.9 - 0.1 * look.x - 0.2 * min(look.y, 4.0) + 0.0001 * delay, 1.0);
        s = min(size * look.y * mix(birth, 1.0, old), limit);
        gl_PointSize = s + 2.0;
        c = colour; on = look.x; id = tile;
        if (s < 0.3) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
      }`,
    fragmentShader: /* glsl */`
      uniform sampler2D atlas; uniform float hasAtlas, cols; uniform vec3 ground, ink;
      varying vec3 c; varying float s, on, id;
      void main() {
        vec2 p = (gl_PointCoord - 0.5) * (s + 2.0);
        float far = length(p), box = max(abs(p.x), abs(p.y));
        float image = id < -0.5 ? 0.0 : hasAtlas * smoothstep(9.0, 15.0, s);
        float d = image > 0.0 ? mix(far, box, image) : far;
        float a = clamp(s * 0.5 + 0.5 - d, 0.0, 1.0);
        if (a <= 0.0) discard;
        vec3 col = c;
        if (image > 0.0) {
          vec2 q = clamp(p / s + 0.5, 0.5 / 32.0, 1.0 - 0.5 / 32.0);
          vec2 cell = vec2(mod(id, cols), floor(id / cols));
          col = mix(c, textureGrad(atlas, (cell + q) / cols, vec2(1.0 / (s * cols), 0.0), vec2(0.0, 1.0 / (s * cols))).rgb, image);
        }
        float near = 1.0 - smoothstep(0.02, 0.2, distance(c, ground));
        float rim = smoothstep(s * 0.5 - 1.6, s * 0.5 - 0.6, d) * step(3.5, s);
        col = mix(col, ink, rim * (0.12 + 0.35 * near) * (1.0 - image));
        gl_FragColor = vec4(mix(ground, col, on), a);
      }`,
  });
  material.alphaToCoverage = true;
  const points = new Points(geometry, material);
  points.frustumCulled = false;

  const threads = new LineSegments(new BufferGeometry(), new ShaderMaterial({
    uniforms: { ...uniforms, strength: { value: 0.75 } },
    vertexShader: `${GLSL_MOVE} void main() { gl_Position = vec4(place(), 0.45, 1.0); }`,
    fragmentShader: 'uniform vec3 ink, ground; uniform float strength; void main() { gl_FragColor = vec4(mix(ground, ink, strength), 1.0); }',
  }));
  threads.frustumCulled = false;
  threads.visible = false;
  const scene = new Scene().add(threads, points);

  return {
    scene, camera: new Camera(), n, uniforms,
    /** xy arrays the works go from and to; `was`: works already on screen (others grow in). */
    route(from, to, was = null) {
      p0.array.set(from);
      p1.array.set(to);
      p0.needsUpdate = p1.needsUpdate = true;
      if (was) old.array.set(was); else old.array.fill(1);
      old.needsUpdate = true;
      if (threads.visible) this.tie(this.tied.from, this.tied.to);
    },
    /** The same journey as the shader's, for one work. */
    where(i, out = [0, 0]) {
      let k = Math.min(1, Math.max(0, uniforms.t.value * (1 + STAGGER) - STAGGER * delay[i]));
      k = k * k * (3 - 2 * k);
      out[0] = p0.array[i * 2] + (p1.array[i * 2] - p0.array[i * 2]) * k;
      out[1] = p0.array[i * 2 + 1] + (p1.array[i * 2 + 1] - p0.array[i * 2 + 1]) * k;
      return out;
    },
    /** paint(i) -> [presence, size factor] */
    dress(paint) {
      for (let i = 0; i < n; i++) look.array.set(paint(i), i * 2);
      look.needsUpdate = true;
    },
    /** Draws a line from one work to each of a list, and keeps it tied while they move. */
    tie(from, to) {
      threads.visible = Boolean(to?.length);
      this.tied = { from, to };
      if (!threads.visible) return;
      const m = to.length * 2, a = new Float32Array(m * 2), b = new Float32Array(m * 2), d = new Float32Array(m);
      to.forEach((j, k) => [from, j].forEach((i, e) => {
        const v = k * 2 + e;
        a.set(p0.array.subarray(i * 2, i * 2 + 2), v * 2);
        b.set(p1.array.subarray(i * 2, i * 2 + 2), v * 2);
        d[v] = delay[i];
      }));
      threads.geometry.dispose();
      threads.geometry = new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array(m * 3), 3))
        .setAttribute('p0', new BufferAttribute(a, 2)).setAttribute('p1', new BufferAttribute(b, 2)).setAttribute('delay', new BufferAttribute(d, 1));
    },
    tint(ground, ink) { uniforms.ground.value.copy(ground); uniforms.ink.value.copy(ink); },
    async loadImages(url, small) {
      const blob = await (await fetch(url)).blob();
      const { width } = small ? { width: 2048 } : { width: 4096 };
      const bitmap = await createImageBitmap(blob, { resizeWidth: width, resizeHeight: width, resizeQuality: 'medium' });
      const tex = new Texture(bitmap);
      tex.flipY = false;
      tex.magFilter = LinearFilter;
      tex.minFilter = LinearMipmapLinearFilter;
      tex.generateMipmaps = true;
      tex.needsUpdate = true;
      tex.onUpdate = () => { bitmap.close(); tex.onUpdate = null; };
      uniforms.atlas.value = tex;
      uniforms.hasAtlas.value = 1;
    },
    dispose() { uniforms.atlas.value?.dispose(); },
  };
}
