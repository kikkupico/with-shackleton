import * as THREE from 'three';
import { makeNoise, rng } from './noise.js';

const matCache = new Map();
export function mat(color, o = {}) {
  const key = color + JSON.stringify(o);
  if (!matCache.has(key)) matCache.set(key, new THREE.MeshStandardMaterial({ color, roughness: 0.9, metalness: 0, flatShading: true, ...o }));
  return matCache.get(key);
}
export function clearMatCache() { matCache.clear(); }

const M = (g, m) => new THREE.Mesh(g, m);

// ---------------------------------------------------------------- figures
const G = {
  leg: new THREE.BoxGeometry(0.17, 0.82, 0.19).translate(0, -0.41, 0),
  boot: new THREE.BoxGeometry(0.19, 0.13, 0.3).translate(0, -0.84, 0.04),
  torso: new THREE.CylinderGeometry(0.2, 0.25, 0.64, 7).translate(0, 0.32, 0),
  skirt: new THREE.CylinderGeometry(0.255, 0.3, 0.3, 7).translate(0, -0.08, 0),
  arm: new THREE.BoxGeometry(0.11, 0.6, 0.12).translate(0, -0.3, 0),
  mitt: new THREE.IcosahedronGeometry(0.075, 0).translate(0, -0.64, 0),
  head: new THREE.IcosahedronGeometry(0.13, 1),
  hood: new THREE.SphereGeometry(0.15, 8, 6, 0, Math.PI * 2, 0, Math.PI * 0.62),
  cap: new THREE.CylinderGeometry(0.115, 0.145, 0.12, 8),
  brim: new THREE.CylinderGeometry(0.2, 0.2, 0.02, 10),
  beard: new THREE.BoxGeometry(0.19, 0.12, 0.09),
  scarf: new THREE.TorusGeometry(0.13, 0.05, 4, 9).rotateX(Math.PI / 2),
  pack: new THREE.BoxGeometry(0.34, 0.4, 0.17),
  coil: new THREE.TorusGeometry(0.17, 0.035, 4, 12),
};

export function makeFigure({ coat = '#7a7258', trousers = '#3b3a36', hat = '#2a2a2e', hatType = 'balaclava', beard = true,
  skin = '#c99b7a', scarf = null, pack = false, coil = false, scale = 1 } = {}) {
  const root = new THREE.Group();
  const body = new THREE.Group(); body.position.y = 0.86; root.add(body);
  const mC = mat(coat), mT = mat(trousers), mH = mat(hat), mS = mat(skin), mBoot = mat('#1d1916'), mMitt = mat('#2a2622');
  const legL = new THREE.Group(), legR = new THREE.Group();
  legL.position.x = 0.1; legR.position.x = -0.1;
  for (const l of [legL, legR]) { l.add(M(G.leg, mT), M(G.boot, mBoot)); body.add(l); }
  const torso = new THREE.Group(); body.add(torso);
  torso.add(M(G.torso, mC), M(G.skirt, mC));
  const head = new THREE.Group(); head.position.y = 0.8; torso.add(head);
  head.add(M(G.head, mS));
  if (hatType === 'balaclava') { const h = M(G.hood, mH); h.position.set(0, 0.015, -0.025); head.add(h); }
  if (hatType === 'cap') { const h = M(G.cap, mH); h.position.y = 0.1; head.add(h); }
  if (hatType === 'hat') { const h = M(G.cap, mH); h.position.y = 0.11; const b = M(G.brim, mH); b.position.y = 0.06; head.add(h, b); }
  if (beard) { const b = M(G.beard, mat('#3a2a1e')); b.position.set(0, -0.075, 0.085); head.add(b); }
  if (scarf) { const s = M(G.scarf, mat(scarf)); s.position.y = 0.66; torso.add(s); }
  if (pack) { const p = M(G.pack, mat('#5b4a35')); p.position.set(0, 0.38, -0.24); torso.add(p); }
  if (coil) { const c = M(G.coil, mat('#bba878')); c.position.set(0.05, 0.35, 0.2); c.rotation.set(0.3, 0, 0.8); torso.add(c); }
  const armL = new THREE.Group(), armR = new THREE.Group();
  armL.position.set(0.27, 0.58, 0); armR.position.set(-0.27, 0.58, 0);
  for (const a of [armL, armR]) { a.add(M(G.arm, mC), M(G.mitt, mMitt)); torso.add(a); }
  root.scale.setScalar(scale);
  return { root, body, torso, head, legL, legR, armL, armR, phase: Math.random() * 10 };
}

// Low-cost procedural posing.
export function pose(f, { walk = 0, phase = 0, sit = 0, wave = 0, t = 0, lean = 0, armsFwd = 0, chop = 0, look = 0 } = {}) {
  const sw = Math.sin(phase) * 0.55 * walk;
  f.legL.rotation.x = sw - sit * 1.5;
  f.legR.rotation.x = -sw - sit * 1.5;
  f.body.position.y = 0.86 - sit * 0.44 + Math.abs(Math.cos(phase)) * 0.035 * walk;
  f.torso.rotation.x = lean + walk * 0.08;
  f.head.rotation.y = look;
  f.armL.rotation.set(-sw * 0.8 - armsFwd, 0, 0.08);
  f.armR.rotation.set(sw * 0.8 - armsFwd, 0, -0.08);
  if (wave > 0) {
    f.armR.rotation.set(0, 0, -(2.55 + Math.sin(t * 7) * 0.35) * wave);
  }
  if (chop > 0) {
    f.armR.rotation.set(-1.2 - Math.sin(chop * Math.PI) * 1.4, 0, -0.1);
    f.armL.rotation.set(-1.0 - Math.sin(chop * Math.PI) * 1.2, 0, 0.1);
  }
}

// ---------------------------------------------------------------- hulls
// Lofted double-ended hull: U-shaped sections along the length, open on top.
export function hullGeometry({ L = 6.9, B = 1.85, D = 0.85, sheer = 0.2, N = 28, Mx = 12, full = 2.4, colorTop = '#6b5139', colorHull = '#3a2c22', band = 0.14 }) {
  const pos = [], col = [], idx = [];
  const cT = new THREE.Color(colorTop), cH = new THREE.Color(colorHull);
  const w = u => (B / 2) * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(u), full)), 0.55) + 0.012;
  const top = u => sheer * u * u;
  for (let i = 0; i <= N; i++) {
    const u = -1 + (2 * i) / N;
    const d = D * (0.78 + 0.22 * (1 - u * u));
    for (let j = 0; j <= Mx; j++) {
      const s = -1 + (2 * j) / Mx;
      const y = top(u) - d * (1 - Math.pow(Math.abs(s), 1.7));
      pos.push(s * w(u), y, (u * L) / 2);
      const c = top(u) - y < band ? cT : cH;
      col.push(c.r, c.g, c.b);
    }
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < Mx; j++) {
    const a = i * (Mx + 1) + j, b = a + Mx + 1;
    idx.push(a, b, a + 1, b, b + 1, a + 1);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return { geo, w, top, L };
}

function deckGeometry(h, u0, u1, crown = 0.05, N = 14, Mx = 8) {
  const pos = [], idx = [];
  for (let i = 0; i <= N; i++) {
    const u = u0 + ((u1 - u0) * i) / N;
    for (let j = 0; j <= Mx; j++) {
      const s = -1 + (2 * j) / Mx;
      pos.push(s * h.w(u) * 0.985, h.top(u) + crown * (1 - s * s), (u * h.L) / 2);
    }
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < Mx; j++) {
    const a = i * (Mx + 1) + j, b = a + Mx + 1;
    idx.push(a, a + 1, b, b, a + 1, b + 1);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return geo;
}

function sailGeometry(w, h, belly, skew = 0) {
  const g = new THREE.PlaneGeometry(w, h, 6, 8);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i);
    const u = x / w + 0.5, v = y / h + 0.5;
    p.setZ(i, belly * Math.sin(Math.PI * u) * Math.sin(Math.PI * Math.min(1, v * 1.1)));
    p.setY(i, y + skew * u * v);
  }
  g.computeVertexNormals();
  return g;
}

// The James Caird: 22½ ft whaler, decked with canvas, two masts.
export function makeCaird({ reef = 0 } = {}) {
  const g = new THREE.Group();
  const h = hullGeometry({});
  const hullMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, flatShading: true, side: THREE.DoubleSide });
  g.add(M(h.geo, hullMat));

  const canvas = new THREE.Color('#b9ab8a');
  const deckMat = new THREE.MeshStandardMaterial({ color: canvas.clone(), roughness: 0.95, flatShading: true, side: THREE.DoubleSide });
  const H0 = -0.84, H1 = -0.6;               // hatch (cockpit) spans u = H0..H1
  g.add(M(deckGeometry(h, -1, H0), deckMat), M(deckGeometry(h, H1, 1), deckMat));
  const zA = (H0 * h.L) / 2, zB = (H1 * h.L) / 2, zH = (zA + zB) / 2, lenH = zB - zA;
  const wH = h.w((H0 + H1) / 2) * 2 * 0.86;
  const well = new THREE.Mesh(new THREE.BoxGeometry(wH, 0.62, lenH), mat('#2a2119', { side: THREE.BackSide }));
  const deckY = h.top((H0 + H1) / 2);
  well.position.set(0, deckY - 0.3, zH);
  g.add(well);
  // coaming around the hatch
  const wood = mat('#5d4430');
  for (const z of [zA, zB]) { const c = M(new THREE.BoxGeometry(wH + 0.1, 0.09, 0.05), wood); c.position.set(0, deckY + 0.08, z); g.add(c); }
  // gunwale rails
  const railPts = s => { const pts = []; for (let i = 0; i <= 24; i++) { const u = -1 + i / 12; pts.push(new THREE.Vector3(s * h.w(u), h.top(u) + 0.02, (u * h.L) / 2)); } return pts; };
  for (const s of [-1, 1]) g.add(M(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(railPts(s)), 40, 0.035, 4), wood));

  // water slopping in the cockpit well
  const water = new THREE.Mesh(new THREE.PlaneGeometry(wH * 0.98, lenH * 0.96).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: '#33505a', roughness: 0.2, transparent: true, opacity: 0.85 }));
  water.position.set(0, deckY - 0.58, zH); water.visible = false;
  g.add(water);

  // masts and sails
  const spar = mat('#7a6045');
  const mainZ = 0.65, mizZ = -1.15;
  const mast = M(new THREE.CylinderGeometry(0.045, 0.06, 4.4, 6), spar); mast.position.set(0, h.top(0.19) + 2.2, mainZ);
  const miz = M(new THREE.CylinderGeometry(0.035, 0.045, 2.6, 6), spar); miz.position.set(0, h.top(-0.42) + 1.3, mizZ);
  g.add(mast, miz);
  const sailMat = new THREE.MeshStandardMaterial({ color: '#cdbf9f', roughness: 0.95, side: THREE.DoubleSide, flatShading: true });
  const sh = 1 - reef * 0.45;
  const main = new THREE.Group(); main.position.set(0, 0, mainZ); main.rotation.y = -0.8; g.add(main);
  const ms = M(sailGeometry(1.75, 2.8 * sh, 0.26, 0.45), sailMat); ms.rotation.y = Math.PI / 2; ms.position.set(0, 0.8 + 1.4 * sh, -0.85); main.add(ms);
  const mizG = new THREE.Group(); mizG.position.set(0, 0, mizZ); mizG.rotation.y = -0.85; g.add(mizG);
  const zs = M(sailGeometry(0.8, 1.5 * sh, 0.1, 0.2), sailMat); zs.rotation.y = Math.PI / 2; zs.position.set(0, 0.75 + 0.75 * sh, -0.42); mizG.add(zs);
  const jibG = new THREE.BufferGeometry();
  jibG.setAttribute('position', new THREE.Float32BufferAttribute([0, 0.75 + 3.0 * sh, mainZ + 0.05, 0, 0.5, 3.35, 0.35, 0.55, mainZ + 0.5], 3));
  jibG.computeVertexNormals();
  g.add(M(jibG, sailMat));
  // stays
  const stay = new THREE.LineBasicMaterial({ color: '#2a241c' });
  const line = (a, b) => g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(...a), new THREE.Vector3(...b)]), stay));
  line([0, 4.3, mainZ], [0, 0.45, 3.4]); line([0, 4.3, mainZ], [0.8, 0.12, mainZ - 0.6]); line([0, 4.3, mainZ], [-0.8, 0.12, mainZ - 0.6]);

  // rudder and tiller
  const rud = M(new THREE.BoxGeometry(0.05, 0.95, 0.42), wood); rud.position.set(0, -0.2, -h.L / 2 - 0.15); g.add(rud);
  const tiller = M(new THREE.BoxGeometry(0.05, 0.05, 1.0), wood); tiller.position.set(0, h.top(-1) + 0.12, -h.L / 2 + 0.38); tiller.rotation.x = 0.12; g.add(tiller);

  // ice crust: instanced shards over deck, rails and spars
  const R = rng(7), shards = [];
  const tmpQ = new THREE.Quaternion(), tmpE = new THREE.Euler();
  for (let i = 0; i < 220; i++) {
    let u = -0.97 + R() * 1.94;
    if (u > H0 - 0.02 && u < H1 + 0.02) u = R() < 0.5 ? H0 - 0.06 : H1 + 0.06;
    const s = (R() * 2 - 1) * (R() < 0.45 ? 1 : 0.85);
    const p = new THREE.Vector3(s * h.w(u) * 0.97, h.top(u) + 0.05 * (1 - s * s) + 0.02, (u * h.L) / 2);
    shards.push({ p, q: tmpQ.setFromEuler(tmpE.set(R() * 3, R() * 3, R() * 3)).clone(), s: new THREE.Vector3(0.07 + R() * 0.14, 0.03 + R() * 0.05, 0.07 + R() * 0.13) });
  }
  for (let i = 0; i < 40; i++) {
    const onMain = i < 28, y = R() * (onMain ? 4.0 : 2.4);
    shards.push({ p: new THREE.Vector3((R() - 0.5) * 0.08, (onMain ? h.top(0.19) : h.top(-0.42)) + y, onMain ? mainZ : mizZ),
      q: tmpQ.setFromEuler(tmpE.set(R() * 3, R() * 3, R() * 3)).clone(), s: new THREE.Vector3(0.05 + R() * 0.04, 0.06 + R() * 0.1, 0.05 + R() * 0.04) });
  }
  const ice = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 0),
    new THREE.MeshStandardMaterial({ color: '#e4f1f7', roughness: 0.25, flatShading: true, emissive: '#16303c', emissiveIntensity: 0.4 }), shards.length);
  ice.frustumCulled = false;
  g.add(ice);
  const iceCol = new THREE.Color('#e6eef2'), sailCol = new THREE.Color('#cdbf9f');
  const m4 = new THREE.Matrix4(), sc = new THREE.Vector3();
  const setIce = v => {
    shards.forEach((s, i) => { sc.copy(s.s).multiplyScalar(Math.max(0.0001, v)); m4.compose(s.p, s.q, sc); ice.setMatrixAt(i, m4); });
    ice.instanceMatrix.needsUpdate = true;
    ice.visible = v > 0.005;
    deckMat.color.copy(canvas).lerp(iceCol, v * 0.75);
    sailMat.color.copy(sailCol).lerp(iceCol, v * 0.6);
  };
  setIce(0);

  return {
    group: g, hull: h, deckY,
    seat: new THREE.Vector3(-0.3, deckY + 0.95, zH),
    hatch: { z: zH, w: wH, len: lenH, floor: deckY - 0.6 },
    deckAt: u => h.top(u) + 0.05,
    zAt: u => (u * h.L) / 2,
    setIce,
    setWater: v => { water.visible = v > 0.01; water.position.y = deckY - 0.58 + v * 0.42; },
    tiller,
  };
}

// Two upturned boats on low stone walls: the hut at Point Wild.
export function makeUpturnedBoat({ L = 6.4, B = 1.8, D = 0.8 } = {}) {
  const h = hullGeometry({ L, B, D, sheer: 0.15, colorTop: '#4a3b2e', colorHull: '#5b4d3f' });
  const m = new THREE.Mesh(h.geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, flatShading: true, side: THREE.DoubleSide }));
  m.rotation.z = Math.PI;
  return m;
}

// ---------------------------------------------------------------- ice and rock
export function makeIceberg(seed, size, kind = 'tabular') {
  const N = makeNoise(seed), R = rng(seed);
  const geo = new THREE.IcosahedronGeometry(1, 3);
  const p = geo.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = N.fbm(v.x * 1.6 + 3, v.z * 1.6 + v.y * 1.2, 4);
    if (kind === 'tabular') {
      v.y = v.y > 0.1 ? 0.42 + n * 0.04 : v.y * 1.4;
      v.x *= 1.35 + n * 0.25; v.z *= 1.0 + n * 0.25;
    } else {
      v.multiplyScalar(1 + n * 0.45);
      v.y *= 1.3 + R() * 0.0;
      if (v.y > 0) v.y *= 1 + N.ridged(v.x * 2, v.z * 2, 2) * 0.8;
    }
    p.setXYZ(i, v.x, v.y, v.z);
  }
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: '#eef6fa', roughness: 0.45, flatShading: true, emissive: '#2a5568', emissiveIntensity: 0.18 }));
  m.scale.setScalar(size);
  m.rotation.y = R() * 6.28;
  return m;
}

export function makeRock(seed, size, color = '#3b3835') {
  const N = makeNoise(seed);
  const geo = new THREE.IcosahedronGeometry(1, 1);
  const p = geo.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    v.multiplyScalar(1 + N.fbm(v.x * 1.3, v.z * 1.3 + v.y, 3) * 0.6);
    p.setXYZ(i, v.x, v.y, v.z);
  }
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, mat(color));
  m.scale.setScalar(size);
  return m;
}

export function makeFloe(seed, r) {
  const R = rng(seed);
  const geo = new THREE.CylinderGeometry(r, r * 1.08, 0.6, 7 + Math.floor(R() * 4), 1);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const k = 0.75 + R() * 0.5;
    p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k);
    if (p.getY(i) > 0) p.setY(i, 0.3 + R() * 0.15);
  }
  geo.computeVertexNormals();
  return new THREE.Mesh(geo, mat('#e9f2f6', { emissive: '#203c48', emissiveIntensity: 0.15 }));
}

// ---------------------------------------------------------------- birds
export function makeBird({ span = 3.2, body = '#f4f3ee', wing = '#3b3b3b', scale = 1 } = {}) {
  const g = new THREE.Group();
  const b = M(new THREE.CylinderGeometry(0.09, 0.16, 0.95, 6).rotateX(Math.PI / 2), mat(body)); g.add(b);
  const head = M(new THREE.IcosahedronGeometry(0.11, 0), mat(body)); head.position.set(0, 0.04, 0.52); g.add(head);
  const beak = M(new THREE.ConeGeometry(0.035, 0.22, 4).rotateX(Math.PI / 2), mat('#e3c27a')); beak.position.set(0, 0.02, 0.68); g.add(beak);
  const tail = M(new THREE.BoxGeometry(0.22, 0.02, 0.2), mat(body)); tail.position.set(0, 0, -0.55); g.add(tail);
  const wg = new THREE.BoxGeometry(span / 2, 0.025, 0.3);
  const wingL = new THREE.Group(), wingR = new THREE.Group();
  const wl = M(wg.clone().translate(span / 4, 0, 0), mat(wing)), wr = M(wg.clone().translate(-span / 4, 0, 0), mat(wing));
  wingL.add(wl); wingR.add(wr); g.add(wingL, wingR);
  g.scale.setScalar(scale);
  return {
    group: g,
    flap(t, amt) {
      const a = Math.sin(t * 7) * 0.55 * amt + 0.06;
      wingL.rotation.z = a; wingR.rotation.z = -a;
    },
  };
}

// ---------------------------------------------------------------- station
export function makeCatcher() {
  const g = new THREE.Group();
  const h = hullGeometry({ L: 32, B: 6.4, D: 3.6, sheer: 0.9, full: 3.2, N: 24, Mx: 10, colorTop: '#2a2a2c', colorHull: '#1c1c1e', band: 0.4 });
  g.add(M(h.geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, flatShading: true, side: THREE.DoubleSide })));
  const deck = M(new THREE.BoxGeometry(5.6, 0.2, 28), mat('#6b5a45')); deck.position.y = 0.05; g.add(deck);
  const sup = M(new THREE.BoxGeometry(4.2, 2.6, 7), mat('#e8e4da')); sup.position.set(0, 1.4, -2); g.add(sup);
  const wh = M(new THREE.BoxGeometry(3, 1.8, 2.6), mat('#efebe2')); wh.position.set(0, 3.6, 0.2); g.add(wh);
  const fun = M(new THREE.CylinderGeometry(0.85, 0.95, 4.2, 10), mat('#1b1b1b')); fun.position.set(0, 4.6, -3.6); fun.rotation.x = -0.1; g.add(fun);
  const band = M(new THREE.CylinderGeometry(0.88, 0.88, 0.6, 10), mat('#b8b2a2')); band.position.set(0, 5.6, -3.7); band.rotation.x = -0.1; g.add(band);
  const fm = M(new THREE.CylinderGeometry(0.12, 0.16, 13, 6), mat('#4a3a2a')); fm.position.set(0, 6.5, 6); g.add(fm);
  const am = M(new THREE.CylinderGeometry(0.1, 0.13, 9, 6), mat('#4a3a2a')); am.position.set(0, 4.5, -9); g.add(am);
  const plat = M(new THREE.CylinderGeometry(1.1, 1.1, 0.4, 10), mat('#3a3a3a')); plat.position.set(0, 1.2, 14.2); g.add(plat);
  const gun = M(new THREE.CylinderGeometry(0.16, 0.2, 1.6, 8).rotateX(Math.PI / 2), mat('#222')); gun.position.set(0, 1.8, 14.6); g.add(gun);
  return g;
}

export function gableRoof(w, d, rh) {
  const s = new THREE.Shape([new THREE.Vector2(-w / 2 - 0.3, 0), new THREE.Vector2(w / 2 + 0.3, 0), new THREE.Vector2(0, rh)]);
  const geo = new THREE.ExtrudeGeometry(s, { depth: d + 0.6, bevelEnabled: false });
  geo.translate(0, 0, -(d + 0.6) / 2);
  return geo;
}

export function makeBuilding({ w = 10, d = 8, h = 5, wall = '#e2ddd0', roof = '#7d2d22', windows = true, rh = null } = {}) {
  const g = new THREE.Group();
  const walls = M(new THREE.BoxGeometry(w, h, d), mat(wall)); walls.position.y = h / 2; g.add(walls);
  const r = M(gableRoof(w, d, rh ?? w * 0.32), mat(roof)); r.position.y = h; g.add(r);
  if (windows) {
    const cols = Math.max(1, Math.floor(d / 2.4)), rows = Math.max(1, Math.floor(h / 3));
    const im = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, 1.0, 0.8), mat('#20262b', { roughness: 0.3 }), cols * rows * 2);
    const m4 = new THREE.Matrix4(); let k = 0;
    for (const sx of [-1, 1]) for (let r2 = 0; r2 < rows; r2++) for (let c = 0; c < cols; c++) {
      m4.makeTranslation(sx * (w / 2 + 0.02), 1.6 + r2 * 3, -d / 2 + (c + 0.5) * (d / cols));
      im.setMatrixAt(k++, m4);
    }
    g.add(im);
  }
  return g;
}

// ---------------------------------------------------------------- rope
export function makeRope(color = '#c9b98d', n = 18) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  const line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color }));
  line.frustumCulled = false;
  return {
    line,
    set(pts, sag = 0.4) {
      const p = geo.attributes.position, segs = pts.length - 1;
      for (let i = 0; i < n; i++) {
        const f = (i / (n - 1)) * segs, k = Math.min(segs - 1, Math.floor(f)), t = f - k;
        const a = pts[k], b = pts[k + 1];
        p.setXYZ(i, a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t - sag * 4 * t * (1 - t), a.z + (b.z - a.z) * t);
      }
      p.needsUpdate = true;
    },
  };
}

// Crew palette: who is who in the blockouts.
export const CREW = {
  shackleton: { coat: '#8a8466', trousers: '#3b3a36', hat: '#262628', hatType: 'balaclava', beard: false, scarf: '#5b2a24' },
  crean: { coat: '#2d3442', trousers: '#2e2c2a', hat: '#6b6355', hatType: 'cap', beard: true },
  mcnish: { coat: '#5e4a36', trousers: '#353230', hat: '#3a3530', hatType: 'cap', beard: true },
  mccarthy: { coat: '#6c6e70', trousers: '#2e2c2a', hat: '#24303a', hatType: 'balaclava', beard: true },
  vincent: { coat: '#283044', trousers: '#2e2c2a', hat: '#4a4038', hatType: 'hat', beard: true },
};
