import * as THREE from 'three';
import { makeNoise, rng, clamp } from './noise.js';
import { TEXTURES, MODELS, clonePBR } from './assets.js';

const matCache = new Map();
export function mat(color, o = {}) {
  const key = color + JSON.stringify(o);
  if (!matCache.has(key)) {
    const { pbr, repeat, ...rest } = o;
    const pbrMaps = pbr ? clonePBR(pbr, ...(Array.isArray(repeat) ? repeat : [repeat ?? 1, repeat ?? 1])) : null;
    const m = new THREE.MeshStandardMaterial({
      color,
      roughness: 0.86,
      metalness: 0,
      ...(pbrMaps ? {
        normalMap: pbrMaps.normal,
        roughnessMap: pbrMaps.orm,
        aoMap: pbrMaps.orm,
        aoMapIntensity: 0.75,
      } : {}),
      ...rest,
    });
    matCache.set(key, m);
  }
  return matCache.get(key);
}
export function clearMatCache() { matCache.clear(); }

const M = (g, m, shadow = true) => {
  const mesh = new THREE.Mesh(g, m);
  if (shadow) { mesh.castShadow = true; mesh.receiveShadow = true; }
  return mesh;
};

function markPersistent(geo) {
  geo.userData.persistent = true;
  return geo;
}

// ---------------------------------------------------------------- figures
// Smooth-shaded procedural fallback geometries (used when ?tier=procedural or before GLB loads)
const G = {
  leg: markPersistent(new THREE.CylinderGeometry(0.095, 0.082, 0.78, 10).translate(0, -0.39, 0)),
  boot: markPersistent(new THREE.BoxGeometry(0.18, 0.14, 0.29).translate(0, -0.83, 0.045)),
  torso: markPersistent(new THREE.CylinderGeometry(0.21, 0.25, 0.64, 12).translate(0, 0.32, 0)),
  skirt: markPersistent(new THREE.CylinderGeometry(0.25, 0.29, 0.3, 12).translate(0, -0.08, 0)),
  arm: markPersistent(new THREE.CylinderGeometry(0.078, 0.064, 0.58, 9).translate(0, -0.29, 0)),
  mitt: markPersistent(new THREE.SphereGeometry(0.072, 8, 6).scale(0.9, 1.15, 1.05).translate(0, -0.63, 0.015)),
  head: markPersistent(new THREE.SphereGeometry(0.125, 12, 10)),
  hood: markPersistent(new THREE.SphereGeometry(0.145, 12, 9, 0, Math.PI * 2, 0, Math.PI * 0.64)),
  cap: markPersistent(new THREE.CylinderGeometry(0.118, 0.142, 0.12, 12)),
  brim: markPersistent(new THREE.CylinderGeometry(0.21, 0.21, 0.02, 14)),
  beard: markPersistent(new THREE.SphereGeometry(0.1, 8, 6).scale(0.95, 0.85, 0.75)),
  scarf: markPersistent(new THREE.TorusGeometry(0.135, 0.048, 6, 12).rotateX(Math.PI / 2)),
  pack: markPersistent(new THREE.BoxGeometry(0.34, 0.4, 0.17)),
  coil: markPersistent(new THREE.TorusGeometry(0.175, 0.038, 6, 14)),
};

export function makeFigure({
  coat = '#7a7258', trousers = '#3b3a36', hat = '#2a2a2e', hatType = 'balaclava', beard = true,
  skin = '#c99b7a', scarf = null, pack = false, coil = false, scale = 1,
} = {}) {
  const mC = mat(coat, { pbr: 'wool', repeat: 2, vertexColors: !!MODELS.sailor, roughness: 0.88 });
  const mT = mat(trousers, { pbr: 'wool', repeat: 1.5, vertexColors: !!MODELS.sailor, roughness: 0.9 });
  const mH = mat(hat, {
    pbr: hatType === 'hat' ? 'canvas' : 'wool',
    repeat: 1.5,
    vertexColors: !!MODELS.sailor,
    roughness: hatType === 'hat' ? 0.52 : 0.9, // oilskin sou'wester gleams slightly when wet
  });
  const mS = mat(skin, { vertexColors: !!MODELS.sailor, roughness: 0.68 });
  const mBoot = mat('#1f1a16', { vertexColors: !!MODELS.sailor, roughness: 0.48 });
  const mMitt = mat('#2a2520', { pbr: 'wool', repeat: 1, vertexColors: !!MODELS.sailor, roughness: 0.78 });
  const mBeard = mat('#3a2a1e', { vertexColors: !!MODELS.sailor, roughness: 0.95 });
  const mScarf = scarf ? mat(scarf, { pbr: 'wool', repeat: 1.5, vertexColors: !!MODELS.sailor }) : null;
  const mPack = mat('#5b4a35', { pbr: 'canvas', repeat: 1.2, vertexColors: !!MODELS.sailor });
  const mCoil = mat('#bba878', { pbr: 'canvas', repeat: [4, 1], vertexColors: !!MODELS.sailor });

  if (MODELS.sailor) {
    // Mark GLB geometries persistent once so chapter switches never drop shared VBOs
    if (!MODELS.sailor.userData.marked) {
      MODELS.sailor.traverse(o => { if (o.geometry) o.geometry.userData.persistent = true; });
      MODELS.sailor.userData.marked = true;
    }
    const root = MODELS.sailor.clone(true);
    const byMat = {
      coat: mC, trousers: mT, boot: mBoot, mitt: mMitt,
      skin: mS, hat: mH, beard: mBeard, scarf: mScarf || mC, pack: mPack, coil: mCoil,
    };
    root.traverse(o => {
      if (o.isMesh) {
        const mn = o.material?.name;
        if (mn && byMat[mn]) o.material = byMat[mn];
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    const setVis = (n, v) => { const obj = root.getObjectByName(n); if (obj) obj.visible = v; };
    setVis('hood_balaclava', hatType === 'balaclava');
    setVis('hat_cap', hatType === 'cap');
    setVis('hat_souwester', hatType === 'hat');
    setVis('beard_full', !!beard);
    setVis('scarf_knit', !!scarf);
    setVis('pack_canvas', !!pack);
    setVis('rope_coil', !!coil);
    root.scale.setScalar(scale);
    return {
      root,
      body: root.getObjectByName('body'),
      torso: root.getObjectByName('torso'),
      head: root.getObjectByName('head'),
      legL: root.getObjectByName('legL'),
      legR: root.getObjectByName('legR'),
      armL: root.getObjectByName('armL'),
      armR: root.getObjectByName('armR'),
      phase: Math.random() * 10,
    };
  }

  // Procedural Zero-Asset fallback (smooth-shaded + procedural PBR normals)
  const root = new THREE.Group();
  const body = new THREE.Group(); body.position.y = 0.86; root.add(body);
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
  if (beard) { const b = M(G.beard, mBeard); b.position.set(0, -0.065, 0.075); head.add(b); }
  if (scarf) { const s = M(G.scarf, mScarf); s.position.y = 0.66; torso.add(s); }
  if (pack) { const p = M(G.pack, mPack); p.position.set(0, 0.38, -0.24); torso.add(p); }
  if (coil) { const c = M(G.coil, mCoil); c.position.set(0.05, 0.35, 0.2); c.rotation.set(0.3, 0, 0.8); torso.add(c); }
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
// Lofted double-ended hull: U-shaped sections along the length, open on top, with UVs + AO.
export function hullGeometry({ L = 6.9, B = 1.85, D = 0.85, sheer = 0.2, N = 32, Mx = 16, full = 2.4, colorTop = '#6b5139', colorHull = '#3a2c22', band = 0.14 }) {
  const pos = [], col = [], uv = [], idx = [];
  const cT = new THREE.Color(colorTop), cH = new THREE.Color(colorHull), tmp = new THREE.Color();
  const w = u => (B / 2) * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(u), full)), 0.55) + 0.012;
  const top = u => sheer * u * u;
  for (let i = 0; i <= N; i++) {
    const u = -1 + (2 * i) / N;
    const d = D * (0.78 + 0.22 * (1 - u * u));
    for (let j = 0; j <= Mx; j++) {
      const s = -1 + (2 * j) / Mx;
      const ab = Math.abs(s);
      const lap = ((ab * 8) % 1) * 0.008;
      const y = top(u) - d * (1 - Math.pow(ab, 1.7));
      pos.push(s * (w(u) + lap), y, (u * L) / 2);
      uv.push((u + 1) * 2.2, ab * 1.5);
      const ao = 0.68 + 0.32 * ab;
      tmp.copy(top(u) - y < band ? cT : cH).multiplyScalar(ao);
      col.push(tmp.r, tmp.g, tmp.b);
    }
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < Mx; j++) {
    const a = i * (Mx + 1) + j, b = a + Mx + 1;
    idx.push(a, b, a + 1, b, b + 1, a + 1);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return { geo, w, top, L };
}

function deckGeometry(h, u0, u1, crown = 0.065, N = 18, Mx = 12) {
  const pos = [], uv = [], idx = [];
  for (let i = 0; i <= N; i++) {
    const u = u0 + ((u1 - u0) * i) / N;
    for (let j = 0; j <= Mx; j++) {
      const s = -1 + (2 * j) / Mx;
      const x = s * h.w(u) * 0.985;
      pos.push(x, h.top(u) + crown * (1 - s * s), (u * h.L) / 2);
      uv.push(x * 1.3 + 0.5, u * h.L * 0.65);
    }
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < Mx; j++) {
    const a = i * (Mx + 1) + j, b = a + Mx + 1;
    idx.push(a, a + 1, b, b, a + 1, b + 1);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return geo;
}

function sailGeometry(w, h, belly, skew = 0) {
  const g = new THREE.PlaneGeometry(w, h, 10, 12);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i);
    const u = x / w + 0.5, v = y / h + 0.5;
    p.setZ(i, belly * Math.sin(Math.PI * u) * Math.sin(Math.PI * Math.min(1, v * 1.08)));
    p.setY(i, y + skew * u * v);
  }
  g.computeVertexNormals();
  return g;
}

function makeSailMaterial(baseColor) {
  const pbr = clonePBR('canvas', 2.2, 2.6);
  const uTime = { value: 0 };
  const m = new THREE.MeshStandardMaterial({
    color: baseColor,
    map: pbr.albedo,
    normalMap: pbr.normal,
    normalScale: new THREE.Vector2(0.85, 0.85),
    roughnessMap: pbr.orm,
    aoMap: pbr.orm,
    aoMapIntensity: 0.7,
    roughness: 0.92,
    side: THREE.DoubleSide,
  });
  m.customProgramCacheKey = () => 'sail-flutter-v1';
  m.onBeforeCompile = sh => {
    sh.uniforms.uSailTime = uTime;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uSailTime;')
      .replace(
        '#include <begin_vertex>',
        /* glsl */`#include <begin_vertex>
        float edgeFlutter = smoothstep(0.15, 0.95, uv.x) * (0.4 + 0.6 * sin(uv.y * 3.14159));
        transformed.z += (sin(uSailTime * 6.5 + uv.y * 11.0 + uv.x * 5.0) * 0.022
                        + sin(uSailTime * 13.0 - uv.y * 19.0) * 0.009) * edgeFlutter;`
      );
  };
  m.userData.uTime = uTime;
  return m;
}

// The James Caird: 22½ ft clinker whaler, decked with canvas, two lug-rigged masts.
export function makeCaird({ reef = 0 } = {}) {
  const g = new THREE.Group();
  const h = hullGeometry({});
  const H0 = -0.84, H1 = -0.6;
  const zA = (H0 * h.L) / 2, zB = (H1 * h.L) / 2, zH = (zA + zB) / 2, lenH = zB - zA;
  const wH = h.w((H0 + H1) / 2) * 2 * 0.86;
  const deckY = h.top((H0 + H1) / 2);

  const canvasBase = new THREE.Color('#cfc4ab');
  const woodPbr = clonePBR('wood', 3, 2);
  const canvasPbr = clonePBR('canvas', 2.4, 2.4);

  const hullMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    normalMap: woodPbr.normal,
    normalScale: new THREE.Vector2(1.15, 1.15),
    roughnessMap: woodPbr.orm,
    aoMap: woodPbr.orm,
    aoMapIntensity: 0.85,
    roughness: 0.58, // sea-wetted timber strakes
    side: THREE.DoubleSide,
  });
  const wood = new THREE.MeshStandardMaterial({
    color: '#765c44',
    map: woodPbr.albedo,
    normalMap: woodPbr.normal,
    roughnessMap: woodPbr.orm,
    aoMap: woodPbr.orm,
    roughness: 0.72,
    vertexColors: !!MODELS.caird,
  });
  const deckMat = new THREE.MeshStandardMaterial({
    color: canvasBase.clone(),
    map: canvasPbr.albedo,
    normalMap: canvasPbr.normal,
    roughnessMap: canvasPbr.orm,
    aoMap: canvasPbr.orm,
    aoMapIntensity: 0.8,
    roughness: 0.88,
    vertexColors: !!MODELS.caird,
    side: THREE.DoubleSide,
  });

  let tiller;
  if (MODELS.caird) {
    if (!MODELS.caird.userData.marked) {
      MODELS.caird.traverse(o => { if (o.geometry) o.geometry.userData.persistent = true; });
      MODELS.caird.userData.marked = true;
    }
    const cairdObj = MODELS.caird.clone(true);
    cairdObj.traverse(o => {
      if (o.isMesh) {
        const mn = o.material?.name;
        if (mn === 'hull') o.material = hullMat;
        else if (mn === 'canvas') o.material = deckMat;
        else o.material = wood;
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    g.add(cairdObj);
    tiller = cairdObj.getObjectByName('tiller');
  } else {
    g.add(M(h.geo, hullMat));
    g.add(M(deckGeometry(h, -1, H0), deckMat), M(deckGeometry(h, H1, 1), deckMat));
    const well = M(new THREE.BoxGeometry(wH, 0.62, lenH), mat('#2a2119', { pbr: 'wood', side: THREE.BackSide }), false);
    well.receiveShadow = true;
    well.position.set(0, deckY - 0.3, zH);
    g.add(well);
    for (const z of [zA, zB]) { const c = M(new THREE.BoxGeometry(wH + 0.1, 0.09, 0.05), wood); c.position.set(0, deckY + 0.08, z); g.add(c); }
    const railPts = s => { const pts = []; for (let i = 0; i <= 24; i++) { const u = -1 + i / 12; pts.push(new THREE.Vector3(s * h.w(u), h.top(u) + 0.02, (u * h.L) / 2)); } return pts; };
    for (const s of [-1, 1]) g.add(M(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(railPts(s)), 40, 0.035, 6), wood));
    const rud = M(new THREE.BoxGeometry(0.05, 0.95, 0.42), wood); rud.position.set(0, -0.2, -h.L / 2 - 0.15); g.add(rud);
    tiller = M(new THREE.BoxGeometry(0.05, 0.05, 1.0), wood);
    tiller.position.set(0, h.top(-1) + 0.12, -h.L / 2 + 0.38); tiller.rotation.x = 0.12;
    g.add(tiller);
  }

  // Dark sloshing bilge water in the cockpit well (catches sky environment reflections)
  const water = new THREE.Mesh(
    new THREE.PlaneGeometry(wH * 0.98, lenH * 0.96).rotateX(-Math.PI / 2),
    new THREE.MeshStandardMaterial({ color: '#1d353e', roughness: 0.08, metalness: 0.1, transparent: true, opacity: 0.88 })
  );
  water.position.set(0, deckY - 0.58, zH); water.visible = false;
  g.add(water);

  // Tapered wooden masts, gaff/boom spars, and wind-fluttering canvas sails
  const spar = mat('#856a4d', { pbr: 'wood', repeat: [1, 3], roughness: 0.68 });
  const mainZ = 0.65, mizZ = -1.15;
  const mast = M(new THREE.CylinderGeometry(0.042, 0.062, 4.45, 10), spar); mast.position.set(0, h.top(0.19) + 2.2, mainZ);
  const miz = M(new THREE.CylinderGeometry(0.032, 0.048, 2.65, 10), spar); miz.position.set(0, h.top(-0.42) + 1.3, mizZ);
  g.add(mast, miz);

  const sailCol = new THREE.Color('#dbd0b8');
  const sailMat = makeSailMaterial(sailCol.clone());
  const sh = 1 - reef * 0.45;

  const main = new THREE.Group(); main.position.set(0, 0, mainZ); main.rotation.y = -0.8; g.add(main);
  const ms = M(sailGeometry(1.75, 2.8 * sh, 0.26, 0.45), sailMat);
  ms.rotation.y = Math.PI / 2; ms.position.set(0, 0.8 + 1.4 * sh, -0.85);
  ms.onBeforeRender = () => { sailMat.userData.uTime.value = performance.now() * 0.001; };
  // Main boom & gaff yard
  const mBoom = M(new THREE.CylinderGeometry(0.025, 0.03, 1.85, 8).rotateX(Math.PI / 2), spar);
  mBoom.position.set(0, 0.78, -0.85);
  const mGaff = M(new THREE.CylinderGeometry(0.02, 0.026, 1.88, 8).rotateX(Math.PI / 2 - 0.24), spar);
  mGaff.position.set(0, 0.8 + 2.8 * sh + 0.22, -0.85);
  main.add(ms, mBoom, mGaff);

  const mizG = new THREE.Group(); mizG.position.set(0, 0, mizZ); mizG.rotation.y = -0.85; g.add(mizG);
  const zs = M(sailGeometry(0.8, 1.5 * sh, 0.1, 0.2), sailMat);
  zs.rotation.y = Math.PI / 2; zs.position.set(0, 0.75 + 0.75 * sh, -0.42);
  const zBoom = M(new THREE.CylinderGeometry(0.018, 0.022, 0.88, 7).rotateX(Math.PI / 2), spar);
  zBoom.position.set(0, 0.74, -0.42);
  const zGaff = M(new THREE.CylinderGeometry(0.016, 0.02, 0.9, 7).rotateX(Math.PI / 2 - 0.24), spar);
  zGaff.position.set(0, 0.75 + 1.5 * sh + 0.1, -0.42);
  mizG.add(zs, zBoom, zGaff);

  const jibG = new THREE.BufferGeometry();
  jibG.setAttribute('position', new THREE.Float32BufferAttribute([0, 0.75 + 3.0 * sh, mainZ + 0.05, 0, 0.5, 3.35, 0.35, 0.55, mainZ + 0.5], 3));
  jibG.setAttribute('uv', new THREE.Float32BufferAttribute([0, 1, 1, 0, 0.2, 0], 2));
  jibG.computeVertexNormals();
  g.add(M(jibG, sailMat));

  // Standing rigging shrouds & forestay (thin 3D rope cylinders so they catch storm light)
  const ropeMat = mat('#32291f', { roughness: 0.9 });
  const addStay = (a, b, r = 0.01) => {
    const va = new THREE.Vector3(...a), vb = new THREE.Vector3(...b);
    const len = va.distanceTo(vb);
    const cyl = M(new THREE.CylinderGeometry(r, r, len, 4), ropeMat, false);
    cyl.position.copy(va).add(vb).multiplyScalar(0.5);
    cyl.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), vb.clone().sub(va).normalize());
    g.add(cyl);
  };
  addStay([0, 4.3, mainZ], [0, 0.45, 3.4], 0.012);
  addStay([0, 4.3, mainZ], [0.82, 0.14, mainZ - 0.55], 0.01);
  addStay([0, 4.3, mainZ], [-0.82, 0.14, mainZ - 0.55], 0.01);
  addStay([0, 4.1, mainZ], [0.78, 0.15, mainZ + 0.35], 0.009);
  addStay([0, 4.1, mainZ], [-0.78, 0.15, mainZ + 0.35], 0.009);
  addStay([0, 2.6, mizZ], [0.68, 0.12, mizZ - 0.35], 0.008);
  addStay([0, 2.6, mizZ], [-0.68, 0.12, mizZ - 0.35], 0.008);

  // Ice crust: instanced translucent rime shards over deck, rails and spars
  const R = rng(7), shards = [];
  const tmpQ = new THREE.Quaternion(), tmpE = new THREE.Euler();
  for (let i = 0; i < 240; i++) {
    let u = -0.97 + R() * 1.94;
    if (u > H0 - 0.02 && u < H1 + 0.02) u = R() < 0.5 ? H0 - 0.06 : H1 + 0.06;
    const s = (R() * 2 - 1) * (R() < 0.45 ? 1 : 0.85);
    const p = new THREE.Vector3(s * h.w(u) * 0.97, h.top(u) + 0.065 * (1 - s * s) + 0.02, (u * h.L) / 2);
    shards.push({ p, q: tmpQ.setFromEuler(tmpE.set(R() * 3, R() * 3, R() * 3)).clone(), s: new THREE.Vector3(0.07 + R() * 0.14, 0.03 + R() * 0.05, 0.07 + R() * 0.13) });
  }
  for (let i = 0; i < 44; i++) {
    const onMain = i < 30, y = R() * (onMain ? 4.0 : 2.4);
    shards.push({
      p: new THREE.Vector3((R() - 0.5) * 0.08, (onMain ? h.top(0.19) : h.top(-0.42)) + y, onMain ? mainZ : mizZ),
      q: tmpQ.setFromEuler(tmpE.set(R() * 3, R() * 3, R() * 3)).clone(),
      s: new THREE.Vector3(0.05 + R() * 0.04, 0.06 + R() * 0.1, 0.05 + R() * 0.04),
    });
  }
  const ice = new THREE.InstancedMesh(
    new THREE.IcosahedronGeometry(1, 1),
    new THREE.MeshStandardMaterial({
      color: '#e4f1f7', normalMap: TEXTURES.snow.normal, roughness: 0.22,
      emissive: '#16303c', emissiveIntensity: 0.35,
    }),
    shards.length
  );
  ice.frustumCulled = false;
  g.add(ice);
  const iceCol = new THREE.Color('#eef5f9');
  const m4 = new THREE.Matrix4(), sc = new THREE.Vector3();
  const setIce = v => {
    shards.forEach((s, i) => { sc.copy(s.s).multiplyScalar(Math.max(0.0001, v)); m4.compose(s.p, s.q, sc); ice.setMatrixAt(i, m4); });
    ice.instanceMatrix.needsUpdate = true;
    ice.visible = v > 0.005;
    deckMat.color.copy(canvasBase).lerp(iceCol, v * 0.78);
    sailMat.color.copy(sailCol).lerp(iceCol, v * 0.65);
  };
  setIce(0);

  return {
    group: g, hull: h, deckY,
    seat: new THREE.Vector3(-0.3, deckY + 0.95, zH),
    hatch: { z: zH, w: wH, len: lenH, floor: deckY - 0.6 },
    deckAt: u => h.top(u) + 0.055,
    zAt: u => (u * h.L) / 2,
    setIce,
    setWater: v => { water.visible = v > 0.01; water.position.y = deckY - 0.58 + v * 0.42; },
    tiller,
  };
}

// Two upturned boats on low stone walls: the hut at Point Wild / Peggotty Camp.
export function makeUpturnedBoat({ L = 6.4, B = 1.8, D = 0.8 } = {}) {
  const h = hullGeometry({ L, B, D, sheer: 0.15, colorTop: '#5e4c3b', colorHull: '#725f4d' });
  const woodPbr = clonePBR('wood', 3, 2);
  const m = M(h.geo, new THREE.MeshStandardMaterial({
    vertexColors: true,
    map: woodPbr.albedo,
    normalMap: woodPbr.normal,
    roughnessMap: woodPbr.orm,
    aoMap: woodPbr.orm,
    roughness: 0.82,
    side: THREE.DoubleSide,
  }));
  m.rotation.z = Math.PI;
  return m;
}

// ---------------------------------------------------------------- ice and rock
function addSphericalUV(geo, scale = 1) {
  const p = geo.attributes.position;
  const uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    uv[i * 2] = (Math.atan2(x, z) / (Math.PI * 2) + 0.5) * scale;
    uv[i * 2 + 1] = (y * 0.5 + 0.5) * scale;
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
}

export function makeIceberg(seed, size, kind = 'tabular') {
  const N = makeNoise(seed), R = rng(seed);
  const geo = new THREE.IcosahedronGeometry(1, 4);
  const p = geo.attributes.position, v = new THREE.Vector3();
  const col = new Float32Array(p.count * 3);
  const cSnow = new THREE.Color('#f4f9fc'), cIce = new THREE.Color('#9ad0e8'), cDeep = new THREE.Color('#3b7b99'), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = N.fbm(v.x * 1.6 + 3, v.z * 1.6 + v.y * 1.2, 4);
    if (kind === 'tabular') {
      v.y = v.y > 0.1 ? 0.42 + n * 0.035 : v.y * 1.4;
      v.x *= 1.35 + n * 0.25; v.z *= 1.0 + n * 0.25;
    } else {
      v.multiplyScalar(1 + n * 0.45);
      v.y *= 1.3;
      if (v.y > 0) v.y *= 1 + N.ridged(v.x * 2, v.z * 2, 2) * 0.8;
    }
    p.setXYZ(i, v.x, v.y, v.z);
    // Glacial blue-cyan subsurface crevices & waterline band
    const wLine = 1 - clamp((v.y + 0.05) / 0.35, 0, 1);
    const crev = clamp(-n * 1.4, 0, 1);
    c.copy(cSnow).lerp(cIce, clamp(crev * 0.8 + wLine * 0.65, 0, 1)).lerp(cDeep, wLine * 0.45);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  addSphericalUV(geo, 4);
  geo.computeVertexNormals();
  const snowPbr = clonePBR('snow', 4, 4);
  const m = M(geo, new THREE.MeshStandardMaterial({
    vertexColors: true,
    normalMap: snowPbr.normal,
    normalScale: new THREE.Vector2(1.2, 1.2),
    roughness: 0.34,
    emissive: '#1e485a',
    emissiveIntensity: 0.16,
  }), false);
  m.scale.setScalar(size);
  m.rotation.y = R() * 6.28;
  return m;
}

export function makeRock(seed, size, color = '#4c4945') {
  const N = makeNoise(seed);
  const geo = new THREE.IcosahedronGeometry(1, 2);
  const p = geo.attributes.position, v = new THREE.Vector3();
  const col = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const disp = 1 + N.fbm(v.x * 1.35, v.z * 1.35 + v.y, 3) * 0.55 + N.ridged(v.x * 2.6, v.z * 2.6, 2) * 0.15;
    v.multiplyScalar(disp);
    p.setXYZ(i, v.x, v.y, v.z);
    const ao = clamp(0.45 + 0.55 * (v.y * 0.5 + 0.5), 0.38, 1);
    col[i * 3] = ao; col[i * 3 + 1] = ao; col[i * 3 + 2] = ao;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  addSphericalUV(geo, 2.2);
  geo.computeVertexNormals();
  const m = M(geo, mat(color, { pbr: 'rock', repeat: 2, vertexColors: true, roughness: 0.86 }));
  m.scale.setScalar(size);
  return m;
}

export function makeFloe(seed, r) {
  const R = rng(seed);
  const geo = new THREE.CylinderGeometry(r, r * 1.08, 0.6, 10 + Math.floor(R() * 5), 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const k = 0.78 + R() * 0.42;
    p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k);
    if (p.getY(i) > 0.1) p.setY(i, 0.28 + R() * 0.12);
  }
  geo.computeVertexNormals();
  return M(geo, mat('#e9f2f6', { pbr: 'snow', repeat: 2, roughness: 0.42, emissive: '#203c48', emissiveIntensity: 0.14 }), false);
}

// ---------------------------------------------------------------- birds
export function makeBird({ span = 3.2, body = '#f4f3ee', wing = '#3b3b3b', scale = 1 } = {}) {
  const g = new THREE.Group();
  const b = M(new THREE.CylinderGeometry(0.08, 0.15, 0.95, 8).rotateX(Math.PI / 2), mat(body, { roughness: 0.7 }), false); g.add(b);
  const head = M(new THREE.SphereGeometry(0.105, 8, 6), mat(body, { roughness: 0.7 }), false); head.position.set(0, 0.04, 0.52); g.add(head);
  const beak = M(new THREE.ConeGeometry(0.032, 0.22, 6).rotateX(Math.PI / 2), mat('#e3c27a', { roughness: 0.5 }), false); beak.position.set(0, 0.02, 0.68); g.add(beak);
  const tail = M(new THREE.BoxGeometry(0.22, 0.02, 0.22), mat(body), false); tail.position.set(0, 0, -0.55); g.add(tail);
  const wg = new THREE.BoxGeometry(span / 2, 0.022, 0.28);
  const wingL = new THREE.Group(), wingR = new THREE.Group();
  const wl = M(wg.clone().translate(span / 4, 0, 0), mat(wing, { roughness: 0.75 }), false);
  const wr = M(wg.clone().translate(-span / 4, 0, 0), mat(wing, { roughness: 0.75 }), false);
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
  const h = hullGeometry({ L: 32, B: 6.4, D: 3.6, sheer: 0.9, full: 3.2, N: 28, Mx: 12, colorTop: '#2c2d30', colorHull: '#1c1d20', band: 0.45 });
  const ironPbr = clonePBR('iron', 6, 2);
  g.add(M(h.geo, new THREE.MeshStandardMaterial({
    vertexColors: true, normalMap: ironPbr.normal, roughnessMap: ironPbr.orm, roughness: 0.52, metalness: 0.35, side: THREE.DoubleSide,
  })));
  const deck = M(new THREE.BoxGeometry(5.6, 0.2, 28), mat('#7a664e', { pbr: 'wood', repeat: [2, 8] })); deck.position.y = 0.05; g.add(deck);
  const sup = M(new THREE.BoxGeometry(4.2, 2.6, 7), mat('#e8e4da', { pbr: 'wood', repeat: 2 })); sup.position.set(0, 1.4, -2); g.add(sup);
  const wh = M(new THREE.BoxGeometry(3, 1.8, 2.6), mat('#efebe2', { pbr: 'wood', repeat: 1.5 })); wh.position.set(0, 3.6, 0.2); g.add(wh);
  const fun = M(new THREE.CylinderGeometry(0.85, 0.95, 4.2, 14), mat('#1b1b1b', { roughness: 0.5, metalness: 0.3 })); fun.position.set(0, 4.6, -3.6); fun.rotation.x = -0.1; g.add(fun);
  const band = M(new THREE.CylinderGeometry(0.88, 0.88, 0.6, 14), mat('#b8b2a2', { roughness: 0.45 })); band.position.set(0, 5.6, -3.7); band.rotation.x = -0.1; g.add(band);
  const fm = M(new THREE.CylinderGeometry(0.12, 0.16, 13, 8), mat('#5c4834', { pbr: 'wood' })); fm.position.set(0, 6.5, 6); g.add(fm);
  const am = M(new THREE.CylinderGeometry(0.1, 0.13, 9, 8), mat('#5c4834', { pbr: 'wood' })); am.position.set(0, 4.5, -9); g.add(am);
  const plat = M(new THREE.CylinderGeometry(1.1, 1.1, 0.4, 12), mat('#3a3a3a', { pbr: 'iron' })); plat.position.set(0, 1.2, 14.2); g.add(plat);
  const gun = M(new THREE.CylinderGeometry(0.16, 0.2, 1.6, 10).rotateX(Math.PI / 2), mat('#222', { roughness: 0.35, metalness: 0.6 })); gun.position.set(0, 1.8, 14.6); g.add(gun);
  return g;
}

export function gableRoof(w, d, rh) {
  const s = new THREE.Shape([new THREE.Vector2(-w / 2 - 0.35, 0), new THREE.Vector2(w / 2 + 0.35, 0), new THREE.Vector2(0, rh)]);
  const geo = new THREE.ExtrudeGeometry(s, { depth: d + 0.7, bevelEnabled: false });
  geo.translate(0, 0, -(d + 0.7) / 2);
  // Scale UVs cleanly so corrugated iron ribs run down the roof slope
  const uv = geo.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 0.35, uv.getY(i) * 0.35);
  return geo;
}

export function makeBuilding({ w = 10, d = 8, h = 5, wall = '#e2ddd0', roof = '#7d2d22', windows = true, rh = null } = {}) {
  const g = new THREE.Group();
  // Industrial sheds use corrugated iron; pale painted barracks/villa use weathered clapboard wood
  const isTimber = new THREE.Color(wall).getHSL({ h: 0, s: 0, l: 0 }).l > 0.65;
  const wallGeo = new THREE.BoxGeometry(w, h, d, 1, 3, 1);
  // Bake ground-contact ambient occlusion into lower wall vertices
  const wp = wallGeo.attributes.position, wc = new Float32Array(wp.count * 3);
  for (let i = 0; i < wp.count; i++) {
    const yn = (wp.getY(i) + h / 2) / h;
    const ao = 0.58 + 0.42 * Math.min(1, yn * 2.2);
    wc[i * 3] = ao; wc[i * 3 + 1] = ao; wc[i * 3 + 2] = ao;
  }
  wallGeo.setAttribute('color', new THREE.BufferAttribute(wc, 3));
  const wallMat = mat(wall, {
    pbr: isTimber ? 'wood' : 'iron',
    repeat: [Math.max(1, Math.round(d / 4)), Math.max(1, Math.round(h / 3))],
    vertexColors: true,
    roughness: isTimber ? 0.8 : 0.62,
    metalness: isTimber ? 0 : 0.25,
  });
  const walls = M(wallGeo, wallMat); walls.position.y = h / 2; g.add(walls);

  const roofMat = mat(roof, { pbr: 'iron', repeat: [Math.max(1, Math.round(w / 3)), Math.max(1, Math.round(d / 3))], roughness: 0.58, metalness: 0.22 });
  const r = M(gableRoof(w, d, rh ?? w * 0.32), roofMat); r.position.y = h; g.add(r);

  if (windows) {
    const cols = Math.max(1, Math.floor(d / 2.4)), rows = Math.max(1, Math.floor(h / 3));
    const glassMat = mat('#1a242c', { roughness: 0.12, metalness: 0.25 });
    const frameMat = mat('#dcd6c8', { roughness: 0.8 });
    const im = new THREE.InstancedMesh(new THREE.BoxGeometry(0.08, 1.02, 0.78), glassMat, cols * rows * 2);
    const fm = new THREE.InstancedMesh(new THREE.BoxGeometry(0.05, 1.14, 0.9), frameMat, cols * rows * 2);
    im.castShadow = false; im.receiveShadow = true;
    fm.castShadow = true; fm.receiveShadow = true;
    const m4 = new THREE.Matrix4(); let k = 0;
    for (const sx of [-1, 1]) for (let r2 = 0; r2 < rows; r2++) for (let c = 0; c < cols; c++) {
      const z = -d / 2 + (c + 0.5) * (d / cols), y = 1.6 + r2 * 3;
      m4.makeTranslation(sx * (w / 2 + 0.02), y, z); fm.setMatrixAt(k, m4);
      m4.makeTranslation(sx * (w / 2 + 0.03), y, z); im.setMatrixAt(k++, m4);
    }
    g.add(fm, im);
  }
  return g;
}

// ---------------------------------------------------------------- 3D braided rope
export function makeRope(color = '#c9b98d', n = 20, radius = 0.018) {
  const sides = 5;
  const pos = new Float32Array(n * sides * 3);
  const norm = new Float32Array(n * sides * 3);
  const idx = [];
  for (let i = 0; i < n - 1; i++) {
    for (let s = 0; s < sides; s++) {
      const s1 = (s + 1) % sides;
      const a = i * sides + s, b = i * sides + s1, c = (i + 1) * sides + s, d = (i + 1) * sides + s1;
      idx.push(a, c, b, b, c, d);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(norm, 3));
  geo.setIndex(idx);

  const spine = Array.from({ length: n }, () => new THREE.Vector3());
  const tan = new THREE.Vector3(), nrmV = new THREE.Vector3(), binV = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  const ropeMesh = new THREE.Mesh(geo, mat(color, { roughness: 0.92 }));
  ropeMesh.castShadow = true;
  ropeMesh.frustumCulled = false;

  return {
    line: ropeMesh,
    set(pts, sag = 0.4) {
      const segs = pts.length - 1;
      for (let i = 0; i < n; i++) {
        const f = (i / (n - 1)) * segs, k = Math.min(segs - 1, Math.floor(f)), t = f - k;
        const a = pts[k], b = pts[k + 1];
        spine[i].set(
          a.x + (b.x - a.x) * t,
          a.y + (b.y - a.y) * t - sag * 4 * t * (1 - t),
          a.z + (b.z - a.z) * t
        );
      }
      for (let i = 0; i < n; i++) {
        const prev = spine[Math.max(0, i - 1)], next = spine[Math.min(n - 1, i + 1)];
        tan.subVectors(next, prev);
        if (tan.lengthSq() < 1e-8) tan.set(0, 0, 1); else tan.normalize();
        nrmV.crossVectors(tan, up);
        if (nrmV.lengthSq() < 1e-6) nrmV.set(1, 0, 0); else nrmV.normalize();
        binV.crossVectors(tan, nrmV).normalize();
        for (let s = 0; s < sides; s++) {
          const ang = (s / sides) * Math.PI * 2 + i * 0.6;
          const ca = Math.cos(ang), sa = Math.sin(ang);
          const nx = nrmV.x * ca + binV.x * sa;
          const ny = nrmV.y * ca + binV.y * sa;
          const nz = nrmV.z * ca + binV.z * sa;
          const k = (i * sides + s) * 3;
          pos[k] = spine[i].x + nx * radius;
          pos[k + 1] = spine[i].y + ny * radius;
          pos[k + 2] = spine[i].z + nz * radius;
          norm[k] = nx; norm[k + 1] = ny; norm[k + 2] = nz;
        }
      }
      geo.attributes.position.needsUpdate = true;
      geo.attributes.normal.needsUpdate = true;
    },
  };
}

// Crew palette: who is who in the voyage & crossing.
export const CREW = {
  shackleton: { coat: '#8a8466', trousers: '#3b3a36', hat: '#262628', hatType: 'balaclava', beard: false, scarf: '#5b2a24' },
  crean: { coat: '#2d3442', trousers: '#2e2c2a', hat: '#6b6355', hatType: 'cap', beard: true },
  mcnish: { coat: '#5e4a36', trousers: '#353230', hat: '#3a3530', hatType: 'cap', beard: true },
  mccarthy: { coat: '#6c6e70', trousers: '#2e2c2a', hat: '#24303a', hatType: 'balaclava', beard: true },
  vincent: { coat: '#283044', trousers: '#2e2c2a', hat: '#4a4038', hatType: 'hat', beard: true },
};
