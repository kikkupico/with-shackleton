import * as THREE from 'three';

// Light, sky, fog and water colour bundled as presets that can be blended,
// so the time of day and weather can shift during a chapter.

export const PRESETS = {
  overcast: {
    zenith: '#7b8996', horizon: '#c4ccd2', ground: '#5a6670', sunColor: '#ffe7c8', sunDir: [-0.55, 0.2, -0.6], glow: 0.6, sunSize: 0.0006,
    cloud: 0.68, cloudColor: '#9ba4ac', fog: '#bac3ca', fogDensity: 0.0015,
    hemiSky: '#d2dbe3', hemiGround: '#4a535a', hemiInt: 1.7, light: '#ffefd9', lightInt: 1.7,
    deep: '#0c2733', shallow: '#2b5865', spec: 0.8, waterLight: 1, exposure: 1.12,
  },
  storm: {
    zenith: '#3a4652', horizon: '#7e8b95', ground: '#3c4750', sunColor: '#c9d2da', sunDir: [0.3, 0.3, 0.8], glow: 0.15, sunSize: 0.0006,
    cloud: 1.0, cloudColor: '#59636c', fog: '#77848e', fogDensity: 0.0034,
    hemiSky: '#a9b5bf', hemiGround: '#2f3a42', hemiInt: 1.45, light: '#d8e0e8', lightInt: 0.8,
    deep: '#071820', shallow: '#1d4048', spec: 0.3, waterLight: 0.85, exposure: 1.05, foam: '#e3e9ec',
  },
  sunbreak: {
    zenith: '#4f6275', horizon: '#bcc5ca', ground: '#3c4750', sunColor: '#fff0d0', sunDir: [-0.35, 0.3, 0.75], glow: 1.7, sunSize: 0.0007,
    cloud: 0.58, cloudColor: '#78828b', fog: '#9ca8b0', fogDensity: 0.0022,
    hemiSky: '#c8d2da', hemiGround: '#2f3a42', hemiInt: 1.55, light: '#fff2dc', lightInt: 2.4,
    deep: '#0a2129', shallow: '#2a5560', spec: 1.5, waterLight: 1, exposure: 1.05,
  },
  nightStorm: {
    zenith: '#0e151d', horizon: '#3b4856', ground: '#121820', sunColor: '#8796ab', sunDir: [0.2, 0.5, 0.8], glow: 0.1, sunSize: 0.0006,
    cloud: 0.95, cloudColor: '#2b3540', fog: '#2c3743', fogDensity: 0.0038,
    hemiSky: '#55677f', hemiGround: '#11171e', hemiInt: 0.6, light: '#a3b6d1', lightInt: 0.5,
    deep: '#03090d', shallow: '#0f232b', spec: 0.5, waterLight: 0.5, exposure: 1.2, foam: '#a5b5c1',
  },
  moonNight: {
    zenith: '#060c1a', horizon: '#27354e', ground: '#141c2a', sunColor: '#000000', sunDir: [0, -1, 0], glow: 0, sunSize: 0.0006,
    cloud: 0.22, cloudColor: '#2e3a4e', stars: 1, moon: 1, moonDir: [-0.35, 0.42, 0.84],
    fog: '#20304a', fogDensity: 0.0011,
    hemiSky: '#7488b2', hemiGround: '#1a2232', hemiInt: 1.05, light: '#bccbec', lightDir: [-0.35, 0.42, 0.84], lightInt: 1.15,
    deep: '#02060c', shallow: '#0b1624', spec: 0.8, waterLight: 0.4, exposure: 1.3,
  },
  fogDay: {
    zenith: '#9ea8b1', horizon: '#c9d0d5', ground: '#b8bfc5', sunColor: '#ffffff', sunDir: [0.2, 0.6, 0.3], glow: 0.25, sunSize: 0.0006,
    cloud: 1, cloudColor: '#b5bcc2', fog: '#c5ccd1', fogDensity: 0.0075,
    hemiSky: '#e3e9ee', hemiGround: '#8f979e', hemiInt: 1.9, light: '#ffffff', lightInt: 0.6,
    deep: '#1a3540', shallow: '#3e6470', spec: 0.2, waterLight: 0.9, exposure: 1.0,
  },
  grayMorning: {
    zenith: '#8a959f', horizon: '#b5bec5', ground: '#6e7a83', sunColor: '#f2eee6', sunDir: [0.3, 0.5, 0.6], glow: 0.3, sunSize: 0.0006,
    cloud: 0.95, cloudColor: '#9aa3aa', fog: '#aab4bb', fogDensity: 0.0085,
    hemiSky: '#d0d8de', hemiGround: '#46515a', hemiInt: 1.6, light: '#f4f1ea', lightInt: 0.9,
    deep: '#0b2430', shallow: '#2a5360', spec: 0.3, waterLight: 0.9, exposure: 1.0,
  },
  coast: {
    zenith: '#6f8292', horizon: '#c0c9cf', ground: '#5a6670', sunColor: '#fff0da', sunDir: [0.55, 0.3, 0.5], glow: 0.8, sunSize: 0.0006,
    cloud: 0.62, cloudColor: '#a2abb2', fog: '#b4bec5', fogDensity: 0.0011,
    hemiSky: '#d6dee4', hemiGround: '#45505a', hemiInt: 1.6, light: '#fff1de', lightInt: 1.9,
    deep: '#0b2833', shallow: '#2c5c68', spec: 1, waterLight: 1, exposure: 1.0,
  },
  dusk: {
    zenith: '#2c3656', horizon: '#d8916c', ground: '#4a4250', sunColor: '#ffb27e', sunDir: [0.85, 0.05, 0.5], glow: 1.5, sunSize: 0.0008,
    cloud: 0.45, cloudColor: '#7a6676', fog: '#a88b8c', fogDensity: 0.0014,
    hemiSky: '#a6a9cb', hemiGround: '#3b3442', hemiInt: 1.2, light: '#ffba8c', lightInt: 1.7,
    deep: '#0d1a2a', shallow: '#3a4d60', spec: 1, waterLight: 0.8, exposure: 1.05,
  },
  dawn: {
    zenith: '#3e5b86', horizon: '#eab995', ground: '#4b4a55', sunColor: '#ffd09c', sunDir: [0.75, 0.07, 0.65], glow: 1.3, sunSize: 0.0008,
    cloud: 0.35, cloudColor: '#ab9dab', fog: '#cbb9b0', fogDensity: 0.00095,
    hemiSky: '#c9d0e2', hemiGround: '#4b4a55', hemiInt: 1.35, light: '#ffd4aa', lightInt: 1.9,
    deep: '#0d2433', shallow: '#335a6c', spec: 1.1, waterLight: 0.9, exposure: 1.0,
  },
  clearDay: {
    zenith: '#4e7eb0', horizon: '#d5dfe8', ground: '#7d8890', sunColor: '#fff1da', sunDir: [0.5, 0.32, 0.6], glow: 1.0, sunSize: 0.0006,
    cloud: 0.3, cloudColor: '#eef2f6', fog: '#c9d6e2', fogDensity: 0.0009,
    hemiSky: '#dfe9f4', hemiGround: '#596066', hemiInt: 1.5, light: '#fff3df', lightInt: 2.4,
    deep: '#0c2b3c', shallow: '#2f6474', spec: 1.2, waterLight: 1, exposure: 1.0,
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

export class Env {
  constructor(scene, renderer, { sky, ocean } = {}) {
    this.scene = scene; this.renderer = renderer; this.sky = sky; this.ocean = ocean;
    scene.fog = new THREE.FogExp2(0xffffff, 0.002);
    this.hemi = new THREE.HemisphereLight(0xffffff, 0x444444, 1);
    this.sun = new THREE.DirectionalLight(0xffffff, 1);
    scene.add(this.hemi, this.sun, this.sun.target);
    this.current = null;
  }

  apply(p) {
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
    this.sun.position.fromArray(p.lightDir ?? p.sunDir).normalize().multiplyScalar(100);
    this.sun.color.set(p.light); this.sun.intensity = p.lightInt;
    if (this.ocean) {
      const u = this.ocean.u;
      u.uDeep.value.set(p.deep); u.uShallow.value.set(p.shallow);
      u.uSkyZ.value.set(p.zenith); u.uSkyH.value.set(p.horizon);
      u.uSunDir.value.copy(this.sun.position).normalize();
      u.uSunCol.value.set(p.light).multiplyScalar(p.spec ?? 1);
      u.uLight.value = p.waterLight ?? 1;
      u.uFoamCol.value.set(p.foam ?? '#e8eef2');
      this.ocean.setFarColor?.(u.uDeep.value, u.uSkyH.value, p.waterLight ?? 1);
    }
    this.renderer.toneMappingExposure = p.exposure ?? 1;
  }

  blend(a, b, t) { this.apply(mixPreset(a, b, t)); }

  to(b, dur, director) {
    const a = this.current;
    return director.animate(dur, t => this.blend(a, b, t));
  }

  sunDirection() { return this.sun.position.clone().normalize(); }
}
