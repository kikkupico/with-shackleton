import * as THREE from 'three';
import { createSky } from './sky.js';

// Light, sky, fog, shadow frustum, live sky PMREM reflections, and water colour
// bundled as presets that can be blended during a chapter.

export const PRESETS = {
  overcast: {
    zenith: '#7b8996', horizon: '#c4ccd2', ground: '#5a6670', sunColor: '#ffe7c8', sunDir: [-0.55, 0.2, -0.6], glow: 0.6, sunSize: 0.0006,
    cloud: 0.68, cloudColor: '#9ba4ac', fog: '#bac3ca', fogDensity: 0.0015,
    hemiSky: '#d2dbe3', hemiGround: '#4a535a', hemiInt: 1.55, light: '#ffefd9', lightInt: 1.85,
    deep: '#0c2733', shallow: '#2b5865', spec: 0.85, waterLight: 1, exposure: 1.1,
  },
  storm: {
    zenith: '#3a4652', horizon: '#7e8b95', ground: '#3c4750', sunColor: '#c9d2da', sunDir: [0.3, 0.3, 0.8], glow: 0.15, sunSize: 0.0006,
    cloud: 1.0, cloudColor: '#59636c', fog: '#77848e', fogDensity: 0.0034,
    hemiSky: '#a9b5bf', hemiGround: '#2f3a42', hemiInt: 1.35, light: '#d8e0e8', lightInt: 0.95,
    deep: '#071820', shallow: '#1d4048', spec: 0.35, waterLight: 0.85, exposure: 1.05, foam: '#e3e9ec',
  },
  sunbreak: {
    zenith: '#4f6275', horizon: '#bcc5ca', ground: '#3c4750', sunColor: '#fff0d0', sunDir: [-0.35, 0.3, 0.75], glow: 1.7, sunSize: 0.0007,
    cloud: 0.58, cloudColor: '#78828b', fog: '#9ca8b0', fogDensity: 0.0022,
    hemiSky: '#c8d2da', hemiGround: '#2f3a42', hemiInt: 1.4, light: '#fff2dc', lightInt: 2.55,
    deep: '#0a2129', shallow: '#2a5560', spec: 1.55, waterLight: 1, exposure: 1.05,
  },
  nightStorm: {
    zenith: '#0e151d', horizon: '#3b4856', ground: '#121820', sunColor: '#8796ab', sunDir: [0.2, 0.5, 0.8], glow: 0.1, sunSize: 0.0006,
    cloud: 0.95, cloudColor: '#2b3540', fog: '#2c3743', fogDensity: 0.0038,
    hemiSky: '#55677f', hemiGround: '#11171e', hemiInt: 0.58, light: '#a3b6d1', lightInt: 0.62,
    deep: '#03090d', shallow: '#0f232b', spec: 0.55, waterLight: 0.5, exposure: 1.2, foam: '#a5b5c1',
  },
  moonNight: {
    zenith: '#060c1a', horizon: '#27354e', ground: '#141c2a', sunColor: '#000000', sunDir: [0, -1, 0], glow: 0, sunSize: 0.0006,
    cloud: 0.22, cloudColor: '#2e3a4e', stars: 1, moon: 1, moonDir: [-0.35, 0.42, 0.84],
    fog: '#20304a', fogDensity: 0.0011,
    hemiSky: '#7488b2', hemiGround: '#1a2232', hemiInt: 0.95, light: '#bccbec', lightDir: [-0.35, 0.42, 0.84], lightInt: 1.3,
    deep: '#02060c', shallow: '#0b1624', spec: 0.85, waterLight: 0.42, exposure: 1.28,
  },
  fogDay: {
    zenith: '#9ea8b1', horizon: '#c9d0d5', ground: '#b8bfc5', sunColor: '#ffffff', sunDir: [0.2, 0.6, 0.3], glow: 0.25, sunSize: 0.0006,
    cloud: 1, cloudColor: '#b5bcc2', fog: '#c5ccd1', fogDensity: 0.0075,
    hemiSky: '#e3e9ee', hemiGround: '#8f979e', hemiInt: 1.75, light: '#ffffff', lightInt: 0.72,
    deep: '#1a3540', shallow: '#3e6470', spec: 0.22, waterLight: 0.9, exposure: 1.0,
  },
  grayMorning: {
    zenith: '#8a959f', horizon: '#b5bec5', ground: '#6e7a83', sunColor: '#f2eee6', sunDir: [0.3, 0.5, 0.6], glow: 0.3, sunSize: 0.0006,
    cloud: 0.95, cloudColor: '#9aa3aa', fog: '#aab4bb', fogDensity: 0.0085,
    hemiSky: '#d0d8de', hemiGround: '#46515a', hemiInt: 1.48, light: '#f4f1ea', lightInt: 1.05,
    deep: '#0b2430', shallow: '#2a5360', spec: 0.35, waterLight: 0.9, exposure: 1.0,
  },
  coast: {
    zenith: '#6f8292', horizon: '#c0c9cf', ground: '#5a6670', sunColor: '#fff0da', sunDir: [0.55, 0.3, 0.5], glow: 0.8, sunSize: 0.0006,
    cloud: 0.62, cloudColor: '#a2abb2', fog: '#b4bec5', fogDensity: 0.0011,
    hemiSky: '#d6dee4', hemiGround: '#45505a', hemiInt: 1.48, light: '#fff1de', lightInt: 2.05,
    deep: '#0b2833', shallow: '#2c5c68', spec: 1.05, waterLight: 1, exposure: 1.0,
  },
  dusk: {
    zenith: '#2c3656', horizon: '#d8916c', ground: '#4a4250', sunColor: '#ffb27e', sunDir: [0.85, 0.05, 0.5], glow: 1.5, sunSize: 0.0008,
    cloud: 0.45, cloudColor: '#7a6676', fog: '#a88b8c', fogDensity: 0.0014,
    hemiSky: '#a6a9cb', hemiGround: '#3b3442', hemiInt: 1.12, light: '#ffba8c', lightInt: 1.85,
    deep: '#0d1a2a', shallow: '#3a4d60', spec: 1.05, waterLight: 0.8, exposure: 1.05,
  },
  dawn: {
    zenith: '#3e5b86', horizon: '#eab995', ground: '#4b4a55', sunColor: '#ffd09c', sunDir: [0.75, 0.07, 0.65], glow: 1.3, sunSize: 0.0008,
    cloud: 0.35, cloudColor: '#ab9dab', fog: '#cbb9b0', fogDensity: 0.00095,
    hemiSky: '#c9d0e2', hemiGround: '#4b4a55', hemiInt: 1.25, light: '#ffd4aa', lightInt: 2.05,
    deep: '#0d2433', shallow: '#335a6c', spec: 1.15, waterLight: 0.9, exposure: 1.0,
  },
  clearDay: {
    zenith: '#4e7eb0', horizon: '#d5dfe8', ground: '#7d8890', sunColor: '#fff1da', sunDir: [0.5, 0.32, 0.6], glow: 1.0, sunSize: 0.0006,
    cloud: 0.3, cloudColor: '#eef2f6', fog: '#c9d6e2', fogDensity: 0.0009,
    hemiSky: '#dfe9f4', hemiGround: '#596066', hemiInt: 1.38, light: '#fff3df', lightInt: 2.55,
    deep: '#0c2b3c', shallow: '#2f6474', spec: 1.25, waterLight: 1, exposure: 1.0,
  },
};

const _a = new THREE.Color(), _b = new THREE.Color();
const DEF = { stars: 0, moon: 0, spec: 1, waterLight: 1, exposure: 1, foam: '#e8eef2' };
export function mixPreset(A, B, t) {
  const o = {};
  for (const k of new Set([...Object.keys(A), ...Object.keys(B)])) {
    const fa = k === 'lightDir' ? A.sunDir : DEF[k], fb = k === 'lightDir' ? B.sunDir : DEF[k];
    const a = A[k] ?? fa ?? B[k], b = B[k] ?? fb ?? A[k];
    if (typeof a === 'number') o[k] = a + (b - a) * t;
    else if (Array.isArray(a)) o[k] = a.map((v, i) => v + (b[i] - v) * t);
    else o[k] = new THREE.Color().copy(_a.set(a)).lerp(_b.set(b), t);
  }
  return o;
}

// Shared offscreen sky-capture rig for PMREM environment lighting
let sharedPmrem = null;
let bakeScene = null;
let bakeSky = null;

function getEnvBaker(renderer) {
  if (!sharedPmrem) {
    sharedPmrem = new THREE.PMREMGenerator(renderer);
    sharedPmrem.compileCubemapShader();
    bakeScene = new THREE.Scene();
    bakeSky = createSky();
    bakeSky.mesh.material.depthTest = false;
    bakeScene.add(bakeSky.mesh);
  }
  return { pmrem: sharedPmrem, bakeScene, bakeSky };
}

const SHADOW_HALF = 26;
const SHADOW_TEXEL = (SHADOW_HALF * 2) / 2048;

export class Env {
  constructor(scene, renderer, { sky, ocean } = {}) {
    this.scene = scene; this.renderer = renderer; this.sky = sky; this.ocean = ocean;
    scene.userData.env = this;
    scene.fog = new THREE.FogExp2(0xffffff, 0.002);
    this.hemi = new THREE.HemisphereLight(0xffffff, 0x444444, 1);
    this.sun = new THREE.DirectionalLight(0xffffff, 1);

    // Tight camera-following directional shadow map for crisp boat, crew & terrain shadows
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    const sc = this.sun.shadow.camera;
    sc.left = -SHADOW_HALF; sc.right = SHADOW_HALF;
    sc.top = SHADOW_HALF; sc.bottom = -SHADOW_HALF;
    sc.near = 1; sc.far = 170;
    this.sun.shadow.bias = -0.0005;
    this.sun.shadow.normalBias = 0.035;

    scene.add(this.hemi, this.sun, this.sun.target);
    this._lightDir = new THREE.Vector3(0, 1, 0);
    this._focus = new THREE.Vector3();
    this._envRT = null;
    this._lastBake = -1e9;
    this.current = null;
  }

  _syncSunTransform() {
    // Snap shadow frustum centre to world shadow-texel grid so shadow edges never swim
    const sx = Math.round(this._focus.x / SHADOW_TEXEL) * SHADOW_TEXEL;
    const sy = Math.round(this._focus.y / 0.5) * 0.5;
    const sz = Math.round(this._focus.z / SHADOW_TEXEL) * SHADOW_TEXEL;
    this.sun.target.position.set(sx, sy, sz);
    // Keep shadow caster high enough at dawn/dusk grazing sun angles
    const lx = this._lightDir.x, ly = Math.max(0.18, this._lightDir.y), lz = this._lightDir.z;
    const inv = 75 / Math.hypot(lx, ly, lz);
    this.sun.position.set(sx + lx * inv, sy + ly * inv, sz + lz * inv);
  }

  _bakeEnv(force = false) {
    const now = performance.now();
    if (!force && now - this._lastBake < 450) return;
    this._lastBake = now;
    const { pmrem, bakeScene: bs, bakeSky: bsky } = getEnvBaker(this.renderer);
    if (this.sky?.u) {
      for (const k in this.sky.u) {
        const src = this.sky.u[k].value, dst = bsky.u[k]?.value;
        if (dst?.copy) dst.copy(src);
        else if (bsky.u[k]) bsky.u[k].value = src;
      }
    }
    const prevTarget = this.renderer.getRenderTarget();
    const rt = pmrem.fromScene(bs, 0.04);
    this.renderer.setRenderTarget(prevTarget);
    if (this._envRT) this._envRT.dispose();
    this._envRT = rt;
    this.scene.environment = rt.texture;
    this.scene.environmentIntensity = 0.52;
  }

  apply(p, forceBake = true) {
    this.current = p;
    const s = this.sky?.u;
    if (s) {
      s.uZenith.value.set(p.zenith); s.uHorizon.value.set(p.horizon); s.uGround.value.set(p.ground ?? p.fog);
      s.uSunColor.value.set(p.sunColor); s.uSunDir.value.fromArray(p.sunDir).normalize();
      s.uGlow.value = p.glow; s.uSunSize.value = p.sunSize ?? 0.0006;
      s.uCloud.value = p.cloud; s.uCloudColor.value.set(p.cloudColor);
      s.uStars.value = p.stars ?? 0; s.uMoon.value = p.moon ?? 0;
      s.uMoonDir.value.fromArray(p.moonDir ?? [0, 1, 0]).normalize();
    }
    this.scene.fog.color.set(p.fog);
    this.scene.fog.density = p.fogDensity;
    this.hemi.color.set(p.hemiSky); this.hemi.groundColor.set(p.hemiGround); this.hemi.intensity = p.hemiInt;
    this._lightDir.fromArray(p.lightDir ?? p.sunDir).normalize();
    this._syncSunTransform();
    this.sun.color.set(p.light); this.sun.intensity = p.lightInt;
    if (this.ocean) {
      const u = this.ocean.u;
      u.uDeep.value.set(p.deep); u.uShallow.value.set(p.shallow);
      u.uSkyZ.value.set(p.zenith); u.uSkyH.value.set(p.horizon);
      u.uSunDir.value.copy(this._lightDir);
      u.uSunCol.value.set(p.light).multiplyScalar(p.spec ?? 1);
      u.uLight.value = p.waterLight ?? 1;
      u.uFoamCol.value.set(p.foam ?? '#e8eef2');
      this.ocean.setFarColor?.(u.uDeep.value, u.uSkyH.value, p.waterLight ?? 1);
    }
    this.renderer.toneMappingExposure = p.exposure ?? 1;
    this._bakeEnv(forceBake);
  }

  updateFocus(pos) {
    this._focus.copy(pos);
    this._syncSunTransform();
  }

  blend(a, b, t) { this.apply(mixPreset(a, b, t), t >= 0.999); }

  to(b, dur, director) {
    const a = this.current;
    return director.animate(dur, t => this.blend(a, b, t));
  }

  sunDirection() { return this._lightDir.clone(); }

  dispose() {
    if (this._envRT) { this._envRT.dispose(); this._envRT = null; }
  }
}
