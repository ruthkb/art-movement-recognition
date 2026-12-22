// The cloud: one flat disc per OKLab bin, area proportional to a weight, inside the outline of
// everything a screen can show (the sRGB cube seen in OKLab).

import {
  BufferAttribute, BufferGeometry, Color, Group, LineBasicMaterial, LineSegments, PerspectiveCamera, Points,
  Quaternion, Scene, ShaderMaterial, Vector3,
} from 'three';
import { labsToRgb, rgbToOklab } from '../../core/oklab.js';

const AREA = 0.36; // world radius of a disc = AREA * sqrt(weight)
const SPREAD = 1.6; // hue and chroma are drawn this much wider than lightness: paintings sit close to grey
const FOV = 26, FAR = 2.75;
const X = new Vector3(1, 0, 0), Y = new Vector3(0, 1, 0), Q = new Quaternion();

/** OKLab -> world: lightness up, a to the right, b towards the back */
const place = (L, a, b) => [a * SPREAD, L - 0.5, -b * SPREAD];

export function createCloud(bins) {
  const n = bins.length / 3, pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) pos.set(place(bins[i * 3], bins[i * 3 + 1], bins[i * 3 + 2]), i * 3);
  const geometry = new BufferGeometry();
  geometry.setAttribute('position', new BufferAttribute(pos, 3));
  geometry.setAttribute('colour', new BufferAttribute(labsToRgb(bins), 3, true));
  const from = new BufferAttribute(new Float32Array(n), 1), to = new BufferAttribute(new Float32Array(n), 1);
  const lit = new BufferAttribute(new Float32Array(n).fill(1), 1);
  geometry.setAttribute('w0', from);
  geometry.setAttribute('w1', to);
  geometry.setAttribute('lit', lit);

  const material = new ShaderMaterial({
    uniforms: { t: { value: 1 }, px: { value: 1 }, area: { value: AREA }, ground: { value: new Color() }, ink: { value: new Color() } },
    vertexShader: /* glsl */`
      attribute vec3 colour; attribute float w0, w1, lit;
      uniform float t, px, area;
      varying vec3 c; varying float r, on;
      void main() {
        vec4 p = modelViewMatrix * vec4(position, 1.0);
        gl_Position = projectionMatrix * p;
        float w = mix(w0, w1, t);
        r = area * sqrt(max(w, 0.0)) * px / -p.z;       // radius in drawing-buffer pixels
        if (w < 4e-6) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        r = max(r, 0.9);
        gl_PointSize = 2.0 * r + 2.0;
        c = colour; on = lit;
      }`,
    fragmentShader: /* glsl */`
      uniform vec3 ground, ink;
      varying vec3 c; varying float r, on;
      void main() {
        float d = length(gl_PointCoord - 0.5) * (2.0 * r + 2.0);
        float a = clamp(r + 0.5 - d, 0.0, 1.0);
        if (a <= 0.0) discard;
        // a hairline towards the ink keeps a disc visible when its colour is close to the ground
        float near = 1.0 - smoothstep(0.02, 0.22, distance(c, ground));
        float rim = smoothstep(r - 1.6, r - 0.6, d) * step(2.2, r);
        vec3 col = mix(c, ink, rim * (0.18 + 0.4 * near));
        gl_FragColor = vec4(mix(mix(ground, col, 0.16), col, on), a);
      }`,
  });
  material.alphaToCoverage = true;
  const points = new Points(geometry, material);
  points.frustumCulled = false;

  const outline = new LineBasicMaterial({ transparent: true, opacity: 0.34 });
  const cage = new LineSegments(cube(), outline);
  const axis = new LineSegments(new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array([0, -0.5, 0, 0, 0.5, 0]), 3)), outline);
  const turn = new Group().add(points, cage, axis);
  const scene = new Scene().add(turn);
  const camera = new PerspectiveCamera(FOV, 1, 0.1, 10);
  camera.position.z = FAR;

  const current = new Float32Array(n);
  const v = new Vector3();
  return {
    scene, camera, turn, n, weights: current,
    /** Sets where the disc areas go; t = 0..1 moves them there from where they are. */
    aim(weights) {
      from.array.set(current);
      to.array.set(weights);
      from.needsUpdate = to.needsUpdate = true;
      material.uniforms.t.value = 0;
    },
    at(t) {
      material.uniforms.t.value = t;
      for (let i = 0; i < n; i++) current[i] = from.array[i] + (to.array[i] - from.array[i]) * t;
    },
    /** Brings a set of bins forward; null brings all back. */
    light(set) {
      if (set) { lit.array.fill(0); for (const i of set) lit.array[i] = 1; } else lit.array.fill(1);
      lit.needsUpdate = true;
    },
    resize(w, h, dpr) {
      camera.aspect = w / h;
      // keep the whole solid in view in tall and wide frames
      camera.fov = camera.aspect >= 0.95 ? FOV : (2 * Math.atan(Math.tan((FOV * Math.PI) / 360) * 0.95 / camera.aspect) * 180) / Math.PI;
      camera.updateProjectionMatrix();
      material.uniforms.px.value = (h * dpr) / 2 / Math.tan((camera.fov * Math.PI) / 360);
      this.w = w; this.h = h;
    },
    tint(ground, ink) {
      material.uniforms.ground.value.copy(ground);
      material.uniforms.ink.value.copy(ink);
      outline.color.copy(ink);
    },
    zoom(k) { camera.position.z = Math.min(5, Math.max(1.1, camera.position.z / k)); camera.updateMatrixWorld(); },
    resetZoom() { camera.position.z = FAR; camera.updateMatrixWorld(); },
    /** OKLab -> [x, y, radius per sqrt(weight)] in CSS pixels of this cloud's own frame */
    project(L, a, b) {
      v.set(...place(L, a, b)).applyQuaternion(turn.quaternion);
      const z = camera.position.z - v.z, k = this.h / 2 / Math.tan((camera.fov * Math.PI) / 360) / z;
      return [this.w / 2 + v.x * k, this.h / 2 - v.y * k, AREA * k, z];
    },
  };
}

/** The 12 edges of the RGB cube, bent into OKLab. */
function cube(steps = 14) {
  const out = [];
  for (let axis = 0; axis < 3; axis++) {
    for (const p of [0, 1]) for (const q of [0, 1]) {
      const at = (s) => { const c = [p, q]; c.splice(axis, 0, s); return place(...rgbToOklab(...c)); };
      for (let i = 0; i < steps; i++) out.push(...at(i / steps), ...at((i + 1) / steps));
    }
  }
  return new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array(out), 3));
}

/** Yaw and pitch as one rotation, shared by every cloud on screen. */
export function orient(quaternion, yaw, pitch) {
  return quaternion.setFromAxisAngle(X, pitch).multiply(Q.setFromAxisAngle(Y, yaw));
}
