import { SimplexNoise } from 'three/addons/math/SimplexNoise.js';

export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function makeNoise(seed = 1) {
  const s = new SimplexNoise({ random: rng(seed) });
  const n = (x, y) => s.noise(x, y);
  const fbm = (x, y, o = 5) => {
    let v = 0, a = 0.5, f = 1;
    for (let i = 0; i < o; i++) { v += a * n(x * f, y * f); f *= 2.03; a *= 0.5; }
    return v;
  };
  const ridged = (x, y, o = 5) => {
    let v = 0, a = 0.5, f = 1, w = 1;
    for (let i = 0; i < o; i++) {
      let r = 1 - Math.abs(n(x * f, y * f));
      r *= r; r *= w; w = Math.min(1, r * 1.6);
      v += a * r; f *= 2.1; a *= 0.5;
    }
    return v;
  };
  return { n, fbm, ridged };
}

export const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
export const lerp = (a, b, t) => a + (b - a) * t;
export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
export const lerpAngle = (a, b, t) => {
  let d = b - a;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  return a + d * t;
};
