import * as THREE from 'three';
import { TEXTURES } from './assets.js';

// Shared 1x1 dummy ground texture for open-sea mist volumes
const DUMMY_GROUND = (() => {
  const d = new Uint16Array([THREE.DataUtils.toHalfFloat(0), 0, 0, THREE.DataUtils.toHalfFloat(1)]);
  const t = new THREE.DataTexture(d, 1, 1, THREE.RGBAFormat, THREE.HalfFloatType);
  t.needsUpdate = true;
  return t;
})();

function makeQuadInstancedGeo(count, fillAttrs) {
  const base = new THREE.PlaneGeometry(1, 1);
  const geo = new THREE.InstancedBufferGeometry();
  geo.index = base.index;
  geo.attributes.position = base.attributes.position;
  geo.attributes.uv = base.attributes.uv;
  geo.instanceCount = count;
  fillAttrs(geo);
  base.dispose();
  return geo;
}

// ---------------------------------------------------------------------------
// 1. Wrap-around precipitation & sea spray: instanced camera-aligned quads
//    that stretch into motion streaks under high wind / bow-slam velocity.
// ---------------------------------------------------------------------------
const wVert = /* glsl */`
uniform float uTime, uSize, uSway;
uniform vec3 uCam, uArea, uVel;
attribute vec3 aOffset;
attribute float aSeed;
varying vec2 vUv;
varying float vA;
void main(){
  vUv = uv;
  vec3 p = aOffset + uVel * uTime;
  p.x += sin(uTime * 1.5 + aSeed * 40.0) * uSway;
  p.z += cos(uTime * 1.2 + aSeed * 30.0) * uSway;
  p = mod(p - uCam + uArea * 0.5, uArea) - uArea * 0.5 + uCam;

  vec4 mv = viewMatrix * vec4(p, 1.0);
  vec3 vVel = (viewMatrix * vec4(uVel, 0.0)).xyz;
  float speed = length(uVel);
  vec2 dir2 = length(vVel.xy) > 0.001 ? normalize(vVel.xy) : vec2(0.0, -1.0);
  vec2 perp2 = vec2(-dir2.y, dir2.x);

  float rad = uSize * (0.38 + 0.65 * aSeed);
  // Stretch along velocity when fast (gale sleet / bow spray), stay round for calm snow/mist
  float stretch = 1.0 + clamp((speed - 2.2) * 0.55, 0.0, 5.0);
  float nearFade = smoothstep(0.25, 1.4, -mv.z);
  mv.xy += perp2 * (position.x * rad) + dir2 * (position.y * rad * stretch);

  gl_Position = projectionMatrix * mv;
  float edgeFade = 1.0 - smoothstep(uArea.x * 0.28, uArea.x * 0.5, length(p.xz - uCam.xz));
  vA = edgeFade * nearFade / (1.0 + (stretch - 1.0) * 0.22);
}`;

const wFrag = /* glsl */`
uniform vec3 uColor;
uniform float uOpacity;
varying vec2 vUv;
varying float vA;
void main(){
  vec2 q = vUv - 0.5;
  float d = length(q) * 2.0;
  if (d > 1.0) discard;
  float core = smoothstep(1.0, 0.08, d);
  gl_FragColor = vec4(uColor, uOpacity * vA * core * core);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export function createWeather({ count = 3000, area = [60, 30, 60], vel = [0, -1.2, 0], size = 0.15, color = '#ffffff', opacity = 0.8, sway = 0.6 } = {}) {
  const geo = makeQuadInstancedGeo(count, g => {
    const off = new Float32Array(count * 3), seed = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      off[i * 3] = (Math.random() - 0.5) * area[0];
      off[i * 3 + 1] = (Math.random() - 0.5) * area[1];
      off[i * 3 + 2] = (Math.random() - 0.5) * area[2];
      seed[i] = Math.random();
    }
    g.setAttribute('aOffset', new THREE.InstancedBufferAttribute(off, 3));
    g.setAttribute('aSeed', new THREE.InstancedBufferAttribute(seed, 1));
  });
  const u = {
    uTime: { value: 0 }, uSize: { value: size * 0.9 }, uSway: { value: sway },
    uCam: { value: new THREE.Vector3() }, uArea: { value: new THREE.Vector3(...area) }, uVel: { value: new THREE.Vector3(...vel) },
    uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity },
  };
  const mat = new THREE.ShaderMaterial({
    uniforms: u, vertexShader: wVert, fragmentShader: wFrag,
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
  });
  const points = new THREE.Mesh(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 5;
  return { points, u, update(t, cam) { u.uTime.value = t; u.uCam.value.copy(cam); } };
}

// ---------------------------------------------------------------------------
// 2. CoD 2-style soft-billboard volumetric mist / spindrift / sea-fog sheets:
//    drifting textured cloud quads that hug terrain or wave tops and fade
//    smoothly against ground & camera so there are never hard clipping seams.
// ---------------------------------------------------------------------------
const mVert = /* glsl */`
uniform float uTime, uScale;
uniform vec3 uCam, uArea, uWind;
uniform sampler2D uGround;
uniform vec4 uGroundBounds; // (cx, cz, size, enabled)
uniform float uSeaFloor;
attribute vec3 aOffset;
attribute float aSeed;
varying vec2 vUv;
varying float vFade;
#include <fog_pars_vertex>
void main(){
  vUv = uv;
  vec3 p = aOffset + uWind * uTime;
  p.xz = mod(p.xz - uCam.xz + uArea.xz * 0.5, uArea.xz) - uArea.xz * 0.5 + uCam.xz;

  // Follow ground elevation if terrain heightfield is bound, else hug sea surface
  float baseH = uSeaFloor;
  if (uGroundBounds.w > 0.5) {
    vec2 guv = (p.xz - (uGroundBounds.xy - uGroundBounds.z * 0.5)) / uGroundBounds.z;
    if (guv.x > 0.01 && guv.x < 0.99 && guv.y > 0.01 && guv.y < 0.99) {
      baseH = max(uSeaFloor, texture2D(uGround, guv).r);
    }
  }
  float hOff = mod(aOffset.y + sin(uTime * 0.25 + aSeed * 19.0) * 1.2, uArea.y);
  p.y = baseH + hOff + uScale * 0.28;

  vec4 mvPosition = viewMatrix * vec4(p, 1.0);
  float dist = length(mvPosition.xyz);
  float rot = aSeed * 6.2831 + uTime * (0.06 + 0.08 * (aSeed - 0.5));
  float cs = cos(rot), sn = sin(rot);
  vec2 corner = vec2(position.x * cs - position.y * sn, position.x * sn + position.y * cs);
  float sz = uScale * (0.7 + 0.75 * aSeed);
  mvPosition.xy += corner * sz;

  gl_Position = projectionMatrix * mvPosition;
  float radFade = 1.0 - smoothstep(uArea.x * 0.26, uArea.x * 0.49, length(p.xz - uCam.xz));
  float camFade = smoothstep(2.5, 13.0, dist);
  float groundSoft = smoothstep(-0.35 * sz, 0.42 * sz, p.y - baseH);
  vFade = radFade * camFade * groundSoft;
  #include <fog_vertex>
}`;

const mFrag = /* glsl */`
uniform sampler2D uPuff;
uniform vec3 uColor;
uniform float uOpacity;
varying vec2 vUv;
varying float vFade;
#include <fog_pars_fragment>
void main(){
  vec4 tx = texture2D(uPuff, vUv);
  float a = tx.a * vFade * uOpacity;
  if (a < 0.003) discard;
  vec3 col = uColor * tx.rgb;
  gl_FragColor = vec4(col, a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`;

export function createMist({
  count = 110, area = [180, 14, 180], wind = [5.5, 0, 2.2], scale = 18,
  color = '#cfd8de', opacity = 0.16, seaFloor = -1.0,
} = {}) {
  const geo = makeQuadInstancedGeo(count, g => {
    const off = new Float32Array(count * 3), seed = new Float32Array(count);
    for (let i = 0; i < count; i++) {
      off[i * 3] = (Math.random() - 0.5) * area[0];
      off[i * 3 + 1] = Math.random() * area[1];
      off[i * 3 + 2] = (Math.random() - 0.5) * area[2];
      seed[i] = Math.random();
    }
    g.setAttribute('aOffset', new THREE.InstancedBufferAttribute(off, 3));
    g.setAttribute('aSeed', new THREE.InstancedBufferAttribute(seed, 1));
  });
  const u = THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
    uTime: { value: 0 }, uScale: { value: scale },
    uCam: { value: new THREE.Vector3() }, uArea: { value: new THREE.Vector3(...area) }, uWind: { value: new THREE.Vector3(...wind) },
    uPuff: { value: TEXTURES.puff },
    uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity },
    uGround: { value: DUMMY_GROUND }, uGroundBounds: { value: new THREE.Vector4(0, 0, 3000, 0) },
    uSeaFloor: { value: seaFloor },
  }]);
  const mat = new THREE.ShaderMaterial({
    uniforms: u, vertexShader: mVert, fragmentShader: mFrag,
    transparent: true, depthWrite: false, fog: true,
  });
  const points = new THREE.Mesh(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 3;
  return {
    points, u,
    setGround(tex, bounds) {
      u.uGround.value = tex;
      u.uGroundBounds.value.copy(bounds);
    },
    registerOn(scene) {
      scene.userData.mistList = scene.userData.mistList || [];
      scene.userData.mistList.push(this);
      if (scene.userData.heightField) this.setGround(scene.userData.heightField.tex, scene.userData.heightField.bounds);
      scene.add(points);
      return this;
    },
    update(t, cam) { u.uTime.value = t; u.uCam.value.copy(cam); },
  };
}

// ---------------------------------------------------------------------------
// 3. Billowing textured smoke plumes (blubber stove & Stromness chimneys)
// ---------------------------------------------------------------------------
const sVert = /* glsl */`
uniform float uTime, uScale;
uniform vec3 uWind;
attribute vec3 aBase;
attribute float aSeed;
varying vec2 vUv;
varying float vL;
#include <fog_pars_vertex>
void main(){
  vUv = uv;
  float life = fract(uTime * 0.055 + aSeed);
  vec3 p = aBase + vec3(0.0, life * 32.0, 0.0) * uScale + uWind * life * life * 48.0 * uScale
         + vec3(sin(aSeed * 50.0 + uTime * 0.55), 0.0, cos(aSeed * 31.0 + uTime * 0.45)) * life * 4.5 * uScale;
  vec4 mvPosition = viewMatrix * vec4(p, 1.0);
  float rot = aSeed * 6.2831 + life * 2.4 * (aSeed > 0.5 ? 1.0 : -1.0);
  float cs = cos(rot), sn = sin(rot);
  vec2 corner = vec2(position.x * cs - position.y * sn, position.x * sn + position.y * cs);
  float sz = (1.6 + life * 11.5) * uScale;
  mvPosition.xy += corner * sz;
  gl_Position = projectionMatrix * mvPosition;
  vL = life;
  #include <fog_vertex>
}`;

const sFrag = /* glsl */`
uniform sampler2D uPuff;
uniform vec3 uColor;
uniform float uOpacity;
varying vec2 vUv;
varying float vL;
#include <fog_pars_fragment>
void main(){
  vec4 tx = texture2D(uPuff, vUv);
  float a = (1.0 - vL) * smoothstep(0.0, 0.1, vL) * tx.a * uOpacity;
  if (a < 0.003) discard;
  vec3 col = uColor * tx.rgb * (0.76 + 0.30 * (1.0 - vL));
  gl_FragColor = vec4(col, a);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`;

export function createSmoke(bases, { perSource = 40, color = '#9aa0a4', opacity = 0.35, wind = [1, 0, 0.3], scale = 1 } = {}) {
  const n = bases.length * perSource;
  const geo = makeQuadInstancedGeo(n, g => {
    const pos = new Float32Array(n * 3), seed = new Float32Array(n);
    bases.forEach((b, j) => {
      for (let i = 0; i < perSource; i++) {
        const k = j * perSource + i;
        pos[k * 3] = b[0]; pos[k * 3 + 1] = b[1]; pos[k * 3 + 2] = b[2];
        seed[k] = Math.random();
      }
    });
    g.setAttribute('aBase', new THREE.InstancedBufferAttribute(pos, 3));
    g.setAttribute('aSeed', new THREE.InstancedBufferAttribute(seed, 1));
  });
  const u = THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
    uTime: { value: 0 }, uScale: { value: scale }, uWind: { value: new THREE.Vector3(...wind).normalize() },
    uPuff: { value: TEXTURES.puff },
    uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity },
  }]);
  const mat = new THREE.ShaderMaterial({
    uniforms: u, vertexShader: sVert, fragmentShader: sFrag,
    transparent: true, depthWrite: false, fog: true,
  });
  const points = new THREE.Mesh(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 4;
  return { points, u, update(t) { u.uTime.value = t; } };
}
