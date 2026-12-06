import * as THREE from 'three';

// Wrap-around particle volume that follows the camera: snow, sleet, spray.
const wVert = /* glsl */`
uniform float uTime, uSize, uSway;
uniform vec3 uCam, uArea, uVel;
attribute float aSeed;
varying float vA;
void main(){
  vec3 p = position + uVel * uTime;
  p.x += sin(uTime * 1.3 + aSeed * 40.0) * uSway;
  p.z += cos(uTime * 1.1 + aSeed * 30.0) * uSway;
  p = mod(p - uCam + uArea * 0.5, uArea) - uArea * 0.5 + uCam;
  vec4 mv = viewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = uSize * (0.5 + aSeed) * (300.0 / max(-mv.z, 0.2));
  vA = 1.0 - smoothstep(uArea.x * 0.28, uArea.x * 0.5, length(p.xz - uCam.xz));
}`;
const wFrag = /* glsl */`
uniform vec3 uColor; uniform float uOpacity;
varying float vA;
void main(){
  float d = length(gl_PointCoord - 0.5);
  if (d > 0.5) discard;
  gl_FragColor = vec4(uColor, uOpacity * vA * smoothstep(0.5, 0.12, d));
}`;

export function createWeather({ count = 3000, area = [60, 30, 60], vel = [0, -1.2, 0], size = 0.15, color = '#ffffff', opacity = 0.8, sway = 0.6 } = {}) {
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(count * 3), seed = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    pos[i * 3] = (Math.random() - 0.5) * area[0];
    pos[i * 3 + 1] = (Math.random() - 0.5) * area[1];
    pos[i * 3 + 2] = (Math.random() - 0.5) * area[2];
    seed[i] = Math.random();
  }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
  const u = {
    uTime: { value: 0 }, uSize: { value: size * Math.min(devicePixelRatio, 1.5) }, uSway: { value: sway },
    uCam: { value: new THREE.Vector3() }, uArea: { value: new THREE.Vector3(...area) }, uVel: { value: new THREE.Vector3(...vel) },
    uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity },
  };
  const mat = new THREE.ShaderMaterial({ uniforms: u, vertexShader: wVert, fragmentShader: wFrag, transparent: true, depthWrite: false });
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 5;
  return { points, u, update(t, cam) { u.uTime.value = t; u.uCam.value.copy(cam); } };
}

// Chimney smoke: each particle loops its own rise-and-fade cycle on the GPU.
const sVert = /* glsl */`
uniform float uTime, uScale; uniform vec3 uWind;
attribute float aSeed;
varying float vL;
void main(){
  float life = fract(uTime * 0.05 + aSeed);
  vec3 p = position + vec3(0.0, life * 30.0, 0.0) * uScale + uWind * life * life * 45.0 * uScale
         + vec3(sin(aSeed * 50.0 + uTime * 0.5), 0.0, cos(aSeed * 31.0 + uTime * 0.4)) * life * 4.0 * uScale;
  vec4 mv = viewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  gl_PointSize = (5.0 + life * 30.0) * uScale * (300.0 / max(-mv.z, 0.2));
  vL = life;
}`;
const sFrag = /* glsl */`
uniform vec3 uColor; uniform float uOpacity;
varying float vL;
void main(){
  float d = length(gl_PointCoord - 0.5);
  if (d > 0.5) discard;
  float a = (1.0 - vL) * smoothstep(0.0, 0.08, vL) * smoothstep(0.5, 0.0, d) * uOpacity;
  gl_FragColor = vec4(uColor * (0.85 + 0.25 * (1.0 - vL)), a);
}`;

export function createSmoke(bases, { perSource = 40, color = '#9aa0a4', opacity = 0.35, wind = [1, 0, 0.3], scale = 1 } = {}) {
  const n = bases.length * perSource;
  const pos = new Float32Array(n * 3), seed = new Float32Array(n);
  bases.forEach((b, j) => {
    for (let i = 0; i < perSource; i++) {
      const k = j * perSource + i;
      pos[k * 3] = b[0]; pos[k * 3 + 1] = b[1]; pos[k * 3 + 2] = b[2];
      seed[k] = Math.random();
    }
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 1));
  const u = {
    uTime: { value: 0 }, uScale: { value: scale }, uWind: { value: new THREE.Vector3(...wind).normalize() },
    uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity },
  };
  const mat = new THREE.ShaderMaterial({ uniforms: u, vertexShader: sVert, fragmentShader: sFrag, transparent: true, depthWrite: false });
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  return { points, u, update(t) { u.uTime.value = t; } };
}
