import * as THREE from 'three';

// Gerstner ocean. The same wave table drives the GPU surface and the CPU
// sampler that floats the boat, ice and kelp, so nothing clips the water.

// [dirX, dirZ, steepness, wavelength]
const WAVES = [
  [1.0, 0.25, 0.22, 112],
  [0.8, 0.62, 0.18, 66],
  [0.3, 1.0, 0.15, 39],
  [1.0, -0.32, 0.13, 23],
  [-0.4, 0.92, 0.1, 13.5],
  [0.62, -0.78, 0.07, 7.6],
].map(([x, z, s, L]) => {
  const l = Math.hypot(x, z);
  return { dx: x / l, dz: z / l, st: s, L, k: (2 * Math.PI) / L, c: Math.sqrt(9.8 / ((2 * Math.PI) / L)) };
});

const vert = /* glsl */`
uniform float uTime, uAmp;
uniform vec4 uWaves[6];
varying vec3 vWorld; varying vec3 vN; varying float vCrest; varying float vDist;
#include <fog_pars_vertex>
void main(){
  vec3 p = (modelMatrix * vec4(position, 1.0)).xyz;
  float dist = length(p.xz - cameraPosition.xz);
  vec3 g = p; vec3 T = vec3(1.0, 0.0, 0.0); vec3 B = vec3(0.0, 0.0, 1.0);
  float crest = 0.0;
  for (int i = 0; i < 6; i++) {
    vec4 w = uWaves[i];
    float L = w.w; float k = 6.2831853 / L; float c = sqrt(9.8 / k);
    float att = 1.0 - smoothstep(L * 6.0, L * 22.0, dist);
    float st = w.z * uAmp * att;
    vec2 d = w.xy;
    float f = k * (dot(d, p.xz) - c * uTime);
    float a = st / k; float sf = sin(f), cf = cos(f);
    g.x += d.x * a * cf; g.y += a * sf; g.z += d.y * a * cf;
    T += vec3(-d.x * d.x * st * sf, d.x * st * cf, -d.x * d.y * st * sf);
    B += vec3(-d.x * d.y * st * sf, d.y * st * cf, -d.y * d.y * st * sf);
    crest += st * sf;
  }
  vN = normalize(cross(B, T));
  vWorld = g; vCrest = crest; vDist = dist;
  vec4 mvPosition = viewMatrix * vec4(g, 1.0);
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}`;

const frag = /* glsl */`
uniform vec3 uDeep, uShallow, uSkyZ, uSkyH, uSunDir, uSunCol, uFoamCol;
uniform float uFoam, uStSum, uTime, uLight, uAmp;
varying vec3 vWorld; varying vec3 vN; varying float vCrest; varying float vDist;
#include <fog_pars_fragment>
float h21(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
float vn(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y);
}
void main(){
  vec3 n = normalize(vN);
  vec2 q = vWorld.xz;
  float det = 1.0 - smoothstep(30.0, 260.0, vDist);
  vec3 dn = vec3(
    cos(q.x * 0.83 + uTime * 1.9) * 0.5 + cos(q.x * 2.1 - q.y * 1.3 + uTime * 3.1) * 0.3 + cos(q.x * 5.3 + q.y * 3.1 + uTime * 5.0) * 0.15,
    0.0,
    cos(q.y * 0.71 - uTime * 1.6) * 0.5 + cos(q.y * 1.9 + q.x * 1.1 + uTime * 2.7) * 0.3 + cos(q.y * 4.7 - q.x * 2.9 + uTime * 4.3) * 0.15);
  n = normalize(n + dn * 0.13 * det);
  vec3 v = normalize(cameraPosition - vWorld);
  float ndv = max(dot(n, v), 0.0);
  float fres = 0.02 + 0.98 * pow(1.0 - ndv, 5.0);
  vec3 r = reflect(-v, n); r.y = abs(r.y);
  vec3 sky = mix(uSkyH, uSkyZ, pow(clamp(r.y, 0.0, 1.0), 0.6));
  float sss = clamp(vWorld.y * 0.1 + 0.3, 0.0, 1.0) * (0.55 + 0.45 * max(dot(-uSunDir.xz, v.xz), 0.0));
  vec3 water = mix(uDeep, uShallow, sss) * uLight;
  vec3 col = mix(water, sky, fres * 0.85);
  float spec = pow(max(dot(r, uSunDir), 0.0), 160.0);
  col += uSunCol * spec * 3.0;
  float cr = vCrest / max(uStSum, 0.001);
  float fn = vn(q * 0.33 + uTime * 0.12) * 0.6 + vn(q * 1.4 - uTime * 0.2) * 0.4;
  float foam = smoothstep(0.45, 0.85, cr + (fn - 0.5) * 0.4) * uFoam * smoothstep(0.12, 0.8, uAmp);
  foam += smoothstep(0.8, 1.0, fn) * 0.14 * uFoam * det;
  col = mix(col, uFoamCol * uLight, clamp(foam, 0.0, 1.0) * 0.85);
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  #include <fog_fragment>
}`;

export function createOcean() {
  const N = 400, R = 3200;
  const geo = new THREE.PlaneGeometry(2, 2, N, N);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const remap = u => Math.sign(u) * (0.12 * Math.abs(u) + 0.88 * Math.abs(u) ** 3) * R;
  for (let i = 0; i < pos.count; i++) { pos.setX(i, remap(pos.getX(i))); pos.setZ(i, remap(pos.getZ(i))); }
  const SNAP = R * 0.12 * (2 / N);

  const u = THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
    uTime: { value: 0 }, uAmp: { value: 0.6 },
    uWaves: { value: WAVES.map(w => new THREE.Vector4(w.dx, w.dz, w.st, w.L)) },
    uDeep: { value: new THREE.Color('#0b2530') }, uShallow: { value: new THREE.Color('#2b5865') },
    uSkyZ: { value: new THREE.Color() }, uSkyH: { value: new THREE.Color() },
    uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uSunCol: { value: new THREE.Color() },
    uFoamCol: { value: new THREE.Color('#e8eef2') },
    uFoam: { value: 0.6 }, uStSum: { value: 1 }, uLight: { value: 1 },
  }]);
  const mat = new THREE.ShaderMaterial({ uniforms: u, vertexShader: vert, fragmentShader: frag, fog: true });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;

  // Flat far sea beyond the detailed ocean, out to distant coastlines.
  const farMat = new THREE.MeshBasicMaterial({ color: '#2a4a58', fog: true, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 4 });
  const far = new THREE.Mesh(new THREE.RingGeometry(R * 0.85, 40000, 96, 1).rotateX(-Math.PI / 2), farMat);
  far.frustumCulled = false;
  far.position.y = -0.6; // below the troughs where the two overlap
  mesh.add(far);
  const _fc = new THREE.Color();
  const setFarColor = (deep, horizon, light = 1) => farMat.color.copy(_fc.copy(deep).lerp(horizon, 0.55)).multiplyScalar(light);

  let amp = 0.6;
  const setAmp = a => {
    amp = a; u.uAmp.value = a;
    u.uStSum.value = WAVES.reduce((s, w) => s + w.st, 0) * a;
  };
  setAmp(0.6);

  // CPU sampler (no distance attenuation: only used near the camera).
  let dx = 0, dy = 0, dz = 0;
  const disp = (x, z, t) => {
    dx = dy = dz = 0;
    for (const w of WAVES) {
      const st = w.st * amp, a = st / w.k;
      const f = w.k * (w.dx * x + w.dz * z - w.c * t);
      const cf = Math.cos(f);
      dx += w.dx * a * cf; dy += a * Math.sin(f); dz += w.dz * a * cf;
    }
  };
  const heightAt = (x, z, t) => {
    let px = x, pz = z;
    for (let i = 0; i < 3; i++) { disp(px, pz, t); px = x - dx; pz = z - dz; }
    disp(px, pz, t);
    return dy;
  };

  return {
    mesh, u, heightAt, setAmp, setFarColor,
    get amp() { return amp; },
    update(t, camPos) {
      u.uTime.value = t;
      mesh.position.set(Math.round(camPos.x / SNAP) * SNAP, 0, Math.round(camPos.z / SNAP) * SNAP);
    },
  };
}
