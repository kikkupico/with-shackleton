import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { makeNoise, clamp } from './noise.js';

// Unified PBR texture & GLB model registry supporting BOTH tiers:
//   - Zero-Asset Pass (?tier=procedural, or instant fallback before/without files):
//     synthesizes seamless 128x128 albedo + normal + ORM CanvasTextures + puff sprite.
//   - Hybrid Pass (default): upgrades textures in-place from public/textures/*.webp
//     and loads sculpted low-poly public/models/{sailor,caird}.glb.

export const TIER = new URLSearchParams(location.search).get('tier') === 'procedural' ? 'procedural' : 'hybrid';

export const TEXTURES = {};
export const MODELS = { sailor: null, caird: null };

// Seamless torus-mapped 2D noise so procedural fallback tiles without seams.
function makeTileSampler(seed, scale = 1.4) {
  const NA = makeNoise(seed), NB = makeNoise(seed + 97);
  return (u, v, freq = 1) => {
    const ax = u * Math.PI * 2, ay = v * Math.PI * 2;
    const x1 = Math.cos(ax) * scale * freq, y1 = Math.sin(ax) * scale * freq;
    const x2 = Math.cos(ay) * scale * freq, y2 = Math.sin(ay) * scale * freq;
    return NA.n(x1 + x2 * 0.7, y1 + y2 * 0.7) * 0.65 + NB.n(x1 * 1.9 - y2, y1 * 1.9 + x2) * 0.35;
  };
}

function canvasFromBytes(w, h, bytes) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const ctx = cv.getContext('2d');
  const img = ctx.createImageData(w, h);
  img.data.set(bytes);
  ctx.putImageData(img, 0, 0);
  return cv;
}

function makeTex(canvas, srgb = false, repeat = true) {
  const t = new THREE.CanvasTexture(canvas);
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  if (repeat) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
  } else {
    t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  }
  t.anisotropy = 4;
  return t;
}

function buildProceduralPBR(kind, seed) {
  const S = 128;
  const alb = new Uint8ClampedArray(S * S * 4);
  const hgt = new Float32Array(S * S);
  const orm = new Uint8ClampedArray(S * S * 4);
  const nrm = new Uint8ClampedArray(S * S * 4);
  const tn = makeTileSampler(seed, 1.35);
  let strength = 3.5;

  for (let y = 0; y < S; y++) {
    const v = y / S;
    for (let x = 0; x < S; x++) {
      const u = x / S, i = y * S + x, k = i * 4;
      const n1 = tn(u, v, 2) * 0.5 + 0.5;
      const n2 = tn(u, v, 5) * 0.5 + 0.5;
      const n3 = tn(u, v, 11) * 0.5 + 0.5;
      let r = 180, g = 180, b = 180, h = 0.5, ao = 1, rough = 0.85, metal = 0;

      if (kind === 'rock') {
        strength = 5.5;
        const strata = Math.sin((v * 6 + u * 1.5 + (n1 - 0.5) * 0.6) * Math.PI * 2) * 0.5 + 0.5;
        const ridge = 1 - Math.abs(tn(u, v, 4));
        h = ridge * 0.55 + strata * 0.25 + n3 * 0.2;
        ao = clamp(0.38 + h * 0.68, 0.22, 1);
        const c = (46 + strata * 30 + n2 * 22) * ao;
        r = c * 0.96; g = c * 0.99; b = c * 1.05;
        rough = clamp(0.92 - ridge * 0.2, 0.5, 0.98);
      } else if (kind === 'snow') {
        strength = 2.6;
        const rip = Math.sin((v * 5 + u + (n1 - 0.5) * 0.8) * Math.PI * 2) * 0.5 + 0.5;
        h = rip * 0.55 + n2 * 0.3 + n3 * 0.15;
        ao = clamp(0.78 + h * 0.22, 0.68, 1);
        r = 232 + h * 18; g = 240 + h * 13; b = 250 + h * 5;
        rough = clamp(0.78 - n3 * 0.25, 0.42, 0.92);
      } else if (kind === 'shingle') {
        strength = 4.8;
        const cx = Math.sin(u * Math.PI * 24) * Math.sin(v * Math.PI * 24);
        const cob = Math.abs(cx) * 0.6 + n3 * 0.4;
        h = cob;
        ao = clamp(0.32 + cob * 0.72, 0.25, 1);
        const c = (52 + n2 * 38) * ao;
        r = c * 1.04; g = c * 0.99; b = c * 0.93;
        rough = clamp(0.7 - cob * 0.25, 0.38, 0.9);
      } else if (kind === 'wood') {
        strength = 4.0;
        const py = (v * 8) % 1;
        const seam = clamp(Math.min(py, 1 - py) * 14, 0, 1);
        const grain = Math.sin((v * 48 + (n1 - 0.5) * 3) * Math.PI * 2) * 0.5 + 0.5;
        h = seam * (0.7 - py * 0.22 + grain * 0.2 + n3 * 0.1);
        ao = clamp(0.36 + seam * 0.64, 0.25, 1);
        r = (128 + grain * 26 - n2 * 18) * ao;
        g = (102 + grain * 20 - n2 * 12) * ao;
        b = (76 + grain * 14) * ao;
        rough = clamp(0.72 + n3 * 0.16, 0.48, 0.94);
      } else if (kind === 'canvas') {
        strength = 2.6;
        const wv = ((x + y) & 1) ? 0.65 : 0.35;
        h = wv * 0.35 + n1 * 0.5 + n2 * 0.15;
        ao = clamp(0.72 + h * 0.28, 0.5, 1);
        const c = 186 - n1 * 32 + wv * 14;
        r = c * 1.03; g = c * 0.98; b = c * 0.86;
        rough = 0.9;
      } else if (kind === 'iron') {
        strength = 4.6;
        const rib = Math.sin(u * Math.PI * 2 * 20) * 0.5 + 0.5;
        const rust = clamp((n2 - 0.48) * 2.5, 0, 1);
        h = rib * 0.78 + rust * 0.22;
        ao = clamp(0.55 + rib * 0.45, 0.4, 1);
        r = 172 * (1 - rust) + 122 * rust;
        g = 176 * (1 - rust) + 64 * rust;
        b = 182 * (1 - rust) + 44 * rust;
        rough = 0.46 + rust * 0.44;
        metal = 0.5 * (1 - rust);
      } else {
        // wool
        strength = 3.0;
        const tw = ((x + y * 2) % 3) / 3;
        h = n1 * 0.6 + tw * 0.25 + n3 * 0.15;
        ao = clamp(0.64 + n1 * 0.36, 0.48, 1);
        const c = 192 - n2 * 34 + tw * 12;
        r = c; g = c * 0.99; b = c * 0.96;
        rough = 0.9;
      }

      hgt[i] = h;
      alb[k] = r; alb[k + 1] = g; alb[k + 2] = b; alb[k + 3] = 255;
      orm[k] = ao * 255; orm[k + 1] = rough * 255; orm[k + 2] = metal * 255; orm[k + 3] = 255;
    }
  }

  for (let y = 0; y < S; y++) {
    const ym = ((y - 1 + S) % S) * S, yp = ((y + 1) % S) * S, yc = y * S;
    for (let x = 0; x < S; x++) {
      const xm = (x - 1 + S) % S, xp = (x + 1) % S;
      const dx = (hgt[yc + xp] - hgt[yc + xm]) * 0.5 * strength;
      const dy = (hgt[yp + x] - hgt[ym + x]) * 0.5 * strength;
      const nx = -dx, ny = dy, nz = 1;
      const inv = 1 / Math.hypot(nx, ny, nz);
      const k = (yc + x) * 4;
      nrm[k] = (nx * inv * 0.5 + 0.5) * 255;
      nrm[k + 1] = (ny * inv * 0.5 + 0.5) * 255;
      nrm[k + 2] = (nz * inv * 0.5 + 0.5) * 255;
      nrm[k + 3] = 255;
    }
  }

  return {
    albedo: makeTex(canvasFromBytes(S, S, alb), true, true),
    normal: makeTex(canvasFromBytes(S, S, nrm), false, true),
    orm: makeTex(canvasFromBytes(S, S, orm), false, true),
  };
}

function buildProceduralPuff() {
  const S = 128;
  const data = new Uint8ClampedArray(S * S * 4);
  const N = makeNoise(701);
  for (let y = 0; y < S; y++) {
    const py = (y / (S - 1)) * 2 - 1;
    for (let x = 0; x < S; x++) {
      const px = (x / (S - 1)) * 2 - 1;
      const r = Math.hypot(px, py);
      const b = N.fbm(px * 2.1 + 3, py * 2.1 - 2, 4) * 0.5 + 0.5;
      const m = clamp(1 - r, 0, 1);
      const sm = m * m * (3 - 2 * m);
      const a = clamp(sm * (0.48 + 0.72 * b) * clamp((1 - r) * 3.2, 0, 1), 0, 1);
      const sh = clamp(0.8 + 0.14 * (-py) + 0.14 * (b - 0.5), 0.58, 1) * 255;
      const k = (y * S + x) * 4;
      data[k] = sh; data[k + 1] = sh; data[k + 2] = Math.min(255, sh * 1.02); data[k + 3] = a * 255;
    }
  }
  return makeTex(canvasFromBytes(S, S, data), true, false);
}

const PBR_KINDS = ['rock', 'snow', 'shingle', 'wood', 'canvas', 'iron', 'wool'];
PBR_KINDS.forEach((k, idx) => { TEXTURES[k] = buildProceduralPBR(k, 17 + idx * 41); });
TEXTURES.puff = buildProceduralPuff();

// Clone a PBR texture set with independent UV repeat scale if needed.
export function clonePBR(kind, repeatX = 1, repeatY = repeatX) {
  const src = TEXTURES[kind];
  if (repeatX === 1 && repeatY === 1) return src;
  const wrap = srcTex => {
    const c = srcTex.clone();
    c.repeat.set(repeatX, repeatY);
    c.needsUpdate = true;
    srcTex._clones = srcTex._clones || [];
    srcTex._clones.push(c);
    return c;
  };
  return { albedo: wrap(src.albedo), normal: wrap(src.normal), orm: wrap(src.orm) };
}

function loadImageInto(url, targetTex) {
  return new Promise(resolve => {
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => {
      targetTex.image = img;
      targetTex.needsUpdate = true;
      if (targetTex._clones) {
        for (const c of targetTex._clones) { c.image = img; c.needsUpdate = true; }
      }
      resolve(true);
    };
    img.onerror = () => resolve(false);
    img.src = url;
  });
}

let loadPromise = null;
export function preloadAssets() {
  if (TIER === 'procedural') return Promise.resolve();
  if (loadPromise) return loadPromise;

  const base = import.meta.env.BASE_URL;
  const jobs = [];
  for (const k of PBR_KINDS) {
    jobs.push(loadImageInto(`${base}textures/${k}_albedo.webp`, TEXTURES[k].albedo));
    jobs.push(loadImageInto(`${base}textures/${k}_normal.webp`, TEXTURES[k].normal));
    jobs.push(loadImageInto(`${base}textures/${k}_orm.webp`, TEXTURES[k].orm));
  }
  jobs.push(loadImageInto(`${base}textures/fx_puff.webp`, TEXTURES.puff));

  const gltf = new GLTFLoader();
  const loadGlb = (name, key) => new Promise(resolve => {
    gltf.load(`${base}models/${name}.glb`, res => { MODELS[key] = res.scene; resolve(true); }, undefined, () => resolve(false));
  });
  jobs.push(loadGlb('sailor', 'sailor'), loadGlb('caird', 'caird'));

  loadPromise = Promise.all(jobs).then(() => {});
  return loadPromise;
}
