import * as THREE from 'three';
import { smooth, clamp } from './noise.js';

// A heightfield mesh from a height(x, z) function, coloured per vertex.
export function buildTerrain({ size = 2000, seg = 256, cx = 0, cz = 0, height, colorAt }) {
  const geo = new THREE.PlaneGeometry(size, size, seg, seg);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i) + cx, z = p.getZ(i) + cz;
    p.setXYZ(i, x, height(x, z), z);
  }
  geo.computeVertexNormals();
  const n = geo.attributes.normal;
  const col = new Float32Array(p.count * 3);
  const c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    colorAt(c, p.getX(i), p.getY(i), p.getZ(i), n.getY(i));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.computeBoundingSphere();
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.93, metalness: 0 }));
  return mesh;
}

const SNOW = new THREE.Color('#f1f5f9'), SNOW_B = new THREE.Color('#c9d8ea');
const ROCK = new THREE.Color('#2b2d2f'), ROCK2 = new THREE.Color('#4d4c4a');
const SHINGLE = new THREE.Color('#4b4740'), ICE = new THREE.Color('#bfe0ee'), ICE_B = new THREE.Color('#6fa8c6');
const _t = new THREE.Color();

// Terraces: flat ledges that hold snow, steep risers of bare rock.
export function terrace(h, step = 18, mix = 0.6) {
  const t = h / step, f = t - Math.floor(t);
  const k = Math.min(1, Math.max(0, (f - 0.25) / 0.5));
  return h + ((Math.floor(t) + k * k * (3 - 2 * k)) * step - h) * mix;
}

// Snow on the flats, rock on the steeps, shingle at the waterline, glacier where told.
export function snowPalette(N, { glacier = null, beachTop = 3.5, snowLine = 0 } = {}) {
  return (c, x, y, z, ny) => {
    const slope = 1 - ny;
    const nn = N.fbm(x * 0.03, z * 0.03, 3);
    const rock = smooth(0.36, 0.58, slope + nn * 0.14);
    c.copy(SNOW).lerp(SNOW_B, clamp(smooth(0.05, 0.3, slope) * 0.8 + nn * 0.2, 0, 1));
    _t.copy(ROCK).lerp(ROCK2, clamp(0.5 + N.n(x * 0.02, z * 0.02) * 0.6, 0, 1));
    c.lerp(_t, rock);
    if (snowLine > 0) c.lerp(_t, smooth(snowLine, snowLine * 0.4, y) * 0.75);
    if (glacier) {
      const g = glacier(x, z);
      if (g > 0) {
        _t.copy(ICE).lerp(ICE_B, smooth(0.2, 0.6, slope));
        _t.lerp(SNOW, clamp(0.4 + nn, 0, 1) * (1 - smooth(0.25, 0.5, slope)));
        c.lerp(_t, g);
      }
    }
    if (y < beachTop) c.lerp(SHINGLE, smooth(beachTop, beachTop - 2, y));
  };
}

// The whole heightmap at coarse resolution, for distant mountains and coast.
// setHole() sinks it under the detailed window so the two never fight.
export function buildOverview(frame, { step = 3, colorAt, sink = 40 }) {
  const dem = frame.dem;
  const cols = Math.floor((dem.w - 1) / step) + 1, rows = Math.floor((dem.h - 1) / step) + 1;
  const pos = new Float32Array(cols * rows * 3);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const gc = c * step, gr = r * step;
      const lat = dem.meta.north - (gr + 0.5) * dem.dLat, lon = dem.meta.west + (gc + 0.5) * dem.dLon;
      const [x, z] = frame.toLocal(lat, lon);
      const i = (r * cols + c) * 3;
      pos[i] = x; pos[i + 1] = dem.v(gc, gr); pos[i + 2] = z;
    }
  }
  const idx = [];
  for (let r = 0; r < rows - 1; r++) {
    for (let c = 0; c < cols - 1; c++) {
      const a = r * cols + c, b = a + 1, d = a + cols, e = d + 1;
      idx.push(a, d, b, b, d, e);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setIndex(idx);
  // Winding depends on the frame's bearing; make normals point up either way.
  geo.computeVertexNormals();
  if (geo.attributes.normal.getY(Math.floor(cols * rows / 2)) < 0) {
    const ix = geo.index.array;
    for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; }
    geo.computeVertexNormals();
  }
  const n = geo.attributes.normal, col = new Float32Array(cols * rows * 3), c = new THREE.Color();
  for (let i = 0; i < cols * rows; i++) {
    colorAt(c, pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2], n.getY(i));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.computeBoundingSphere();
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
    vertexColors: true, roughness: 0.95, metalness: 0, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 4,
  }));
  const orig = pos.slice();
  const cell = 30 * step;
  function setHole(cx, cz, half) {
    const p = geo.attributes.position.array, m = half - cell * 1.5;
    for (let i = 0; i < cols * rows; i++) {
      const inside = Math.abs(orig[i * 3] - cx) < m && Math.abs(orig[i * 3 + 2] - cz) < m;
      p[i * 3 + 1] = orig[i * 3 + 1] - (inside ? sink : 0);
    }
    geo.attributes.position.needsUpdate = true;
  }
  return { mesh, setHole };
}

// Real ground: the heightmap plus a few metres of noise for close-up texture,
// faded out at the waterline so coastlines stay where the map puts them.
export function realGround(frame, N, detail = 2.2) {
  return (x, z) => {
    const h = frame.height(x, z);
    if (h < 0.5) return h;
    const k = smooth(0.5, 12, h);
    return h + k * detail * (N.fbm(x * 0.018, z * 0.018, 4) + 0.3 * N.fbm(x * 0.09, z * 0.09, 2));
  };
}

// A detailed window that can be moved (behind a fade) plus, with a heightmap,
// the coarse overview of the whole area around it.
export function createTerrainSet(scene, { frame, height, colorAt, size = 3000, seg = 360, overviewStep = 3 }) {
  const overview = frame?.dem ? buildOverview(frame, { step: overviewStep, colorAt }) : null;
  if (overview) scene.add(overview.mesh);
  let mesh = null;
  return {
    overview,
    get mesh() { return mesh; },
    recenter(cx, cz) {
      if (mesh) { scene.remove(mesh); mesh.geometry.dispose(); mesh.material.dispose(); }
      mesh = buildTerrain({ size, seg, cx, cz, height, colorAt });
      scene.add(mesh);
      overview?.setHole(cx, cz, size / 2);
      return mesh;
    },
  };
}

// The real coastline as a function z = shore(x): for each x in [x0, x1], the
// first z, scanning from zFrom towards zTo, where land meets sea (from sea to
// land or land to sea, whichever zFrom is on). Sampled every `step` metres and
// lightly smoothed.
export function shoreLine(height, { x0 = -300, x1 = 300, step = 10, zFrom = 0, zTo = 1500, dz = 2 } = {}) {
  const xs = [], zs = [], dir = Math.sign(zTo - zFrom);
  for (let x = x0; x <= x1; x += step) {
    let z = zFrom;
    const startLand = height(x, z) >= 0.3;
    while ((z - zTo) * dir < 0 && (height(x, z) >= 0.3) === startLand) z += dz * dir;
    xs.push(x); zs.push(z);
  }
  const sm = zs.map((_, i) => (zs[Math.max(0, i - 1)] + 2 * zs[i] + zs[Math.min(zs.length - 1, i + 1)]) / 4);
  return x => {
    const f = clamp((x - x0) / step, 0, xs.length - 1), i = Math.min(xs.length - 2, Math.floor(f));
    return sm[i] + (sm[i + 1] - sm[i]) * (f - i);
  };
}
