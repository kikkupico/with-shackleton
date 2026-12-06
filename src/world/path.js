import * as THREE from 'three';
import { lerp, smooth } from './noise.js';

// A walking route made of legs: the stretches a chapter actually walks, often
// kilometres apart on the real map. One curve runs through all of them (the
// story cuts across the gaps behind a fade), but only the legs are carved.
//
// legs: [[{ x, z, name?, drop?, w?, R? }, ...], ...]
// Track height follows the ground (`height`), smoothed along the route, so
// carving flattens the path across its width without trenching or banking.
// A point with `drop` makes a step down there of `drop` metres, `w` wide,
// eased back into the ground over `R` metres either side (the waterfall).
const STEP = 5;   // metres between track samples
const CELL = 40;  // spatial grid for nearest-point queries

export class Path {
  constructor(legs, { height, smoothM = 20, reach = 60 } = {}) {
    const pts = legs.flat();
    let chord = 0;
    for (let i = 1; i < pts.length; i++) chord += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z);
    this.curve = new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3(p.x, 0, p.z)), false, 'centripetal');
    this.curve.arcLengthDivisions = Math.max(200, Math.ceil(chord / 2));
    this.length = this.curve.getLength();

    // arc length of each control point
    const L = this.curve.getLengths(this.curve.arcLengthDivisions);
    this.ctrl = pts.map((_, i) => L[Math.round(i / (pts.length - 1) * this.curve.arcLengthDivisions)]);
    this.named = {};
    pts.forEach((p, i) => { if (p.name) this.named[p.name] = this.ctrl[i]; });
    let k = 0;
    this.legs = legs.map(leg => { const r = { s0: this.ctrl[k], s1: this.ctrl[k + leg.length - 1] }; k += leg.length; return r; });

    // track samples
    const n = Math.ceil(this.length / STEP);
    const xs = new Float32Array(n + 1), zs = new Float32Array(n + 1), raw = new Float32Array(n + 1);
    const carveOn = new Uint8Array(n + 1);
    const P = new THREE.Vector3();
    for (let i = 0; i <= n; i++) {
      const s = i / n * this.length;
      this.curve.getPointAt(i / n, P);
      xs[i] = P.x; zs[i] = P.z; raw[i] = height(P.x, P.z);
      carveOn[i] = this.legs.some(l => s >= l.s0 - 15 && s <= l.s1 + 15) ? 1 : 0;
    }
    const hs = new Float32Array(n + 1), wn = Math.round(smoothM / STEP);
    for (let i = 0; i <= n; i++) {
      let sum = 0, c = 0;
      for (let j = Math.max(0, i - wn); j <= Math.min(n, i + wn); j++) { sum += raw[j]; c++; }
      hs[i] = sum / c;
    }
    pts.forEach((p, pi) => {
      if (!p.drop) return;
      const s0 = this.ctrl[pi], w = p.w ?? 4, R = p.R ?? 60, D = p.drop;
      for (let i = 0; i <= n; i++) {
        const s = i / n * this.length;
        let off;
        if (s < s0 - w / 2) off = D / 2 * smooth(s0 - R, s0 - w / 2, s);
        else if (s > s0 + w / 2) off = -D / 2 * (1 - smooth(s0 + w / 2, s0 + R, s));
        else off = lerp(D / 2, -D / 2, (s - (s0 - w / 2)) / w);
        hs[i] += off;
      }
    });
    Object.assign(this, { n, xs, zs, hs, carveOn });

    // grid of carved segments, padded by `reach` (the widest carve radius)
    this.reach = reach;
    this.grid = new Map();
    for (let i = 0; i < n; i++) {
      if (!carveOn[i] && !carveOn[i + 1]) continue;
      const x0 = Math.min(xs[i], xs[i + 1]) - reach, x1 = Math.max(xs[i], xs[i + 1]) + reach;
      const z0 = Math.min(zs[i], zs[i + 1]) - reach, z1 = Math.max(zs[i], zs[i + 1]) + reach;
      for (let cx = Math.floor(x0 / CELL); cx <= Math.floor(x1 / CELL); cx++) {
        for (let cz = Math.floor(z0 / CELL); cz <= Math.floor(z1 / CELL); cz++) {
          const key = cx * 100003 + cz;
          let a = this.grid.get(key);
          if (!a) this.grid.set(key, a = []);
          a.push(i);
        }
      }
    }
  }

  pointAt(s, out = new THREE.Vector3()) { return this.curve.getPointAt(Math.min(1, Math.max(0, s / this.length)), out); }
  tangentAt(s, out = new THREE.Vector3()) { return this.curve.getTangentAt(Math.min(1, Math.max(0, s / this.length)), out); }
  trackHeight(s) {
    const f = Math.min(this.n, Math.max(0, s / this.length * this.n)), i = Math.min(this.n - 1, Math.floor(f));
    return lerp(this.hs[i], this.hs[i + 1], f - i);
  }

  // Nearest carved track point within `reach`, or d = Infinity.
  nearest(x, z) {
    const a = this.grid.get(Math.floor(x / CELL) * 100003 + Math.floor(z / CELL));
    let best = Infinity, bh = 0, bs = 0;
    if (a) {
      const { xs, zs, hs } = this;
      for (const i of a) {
        const abx = xs[i + 1] - xs[i], abz = zs[i + 1] - zs[i];
        const l2 = abx * abx + abz * abz || 1e-6;
        let t = ((x - xs[i]) * abx + (z - zs[i]) * abz) / l2;
        t = t < 0 ? 0 : t > 1 ? 1 : t;
        const px = xs[i] + abx * t - x, pz = zs[i] + abz * t - z;
        const d2 = px * px + pz * pz;
        if (d2 < best) { best = d2; bh = hs[i] + (hs[i + 1] - hs[i]) * t; bs = (i + t) / this.n * this.length; }
      }
    }
    return { d: Math.sqrt(best), h: bh, s: bs };
  }
}

// Blend the ground toward the track's height near the route.
export function carve(path, base, inner = 5, outer = 40) {
  return (x, z) => {
    const b = base(x, z);
    const { d, h } = path.nearest(x, z);
    return d >= outer ? b : lerp(h, b, smooth(inner, outer, d));
  };
}
