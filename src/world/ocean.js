import * as THREE from 'three';

// Gerstner ocean with shore-breaking surf, Kelvin boat wake, webbed windrow foam,
// and dual-lobe storm speculars. The same wave table drives the GPU surface and
// the CPU sampler that floats the boat, ice and kelp, so nothing clips the water.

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

// 1x1 fallback bathymetry texture when in open ocean (no land).
const DUMMY_BATHY = (() => {
  const d = new Uint16Array([THREE.DataUtils.toHalfFloat(-60), 0, 0, THREE.DataUtils.toHalfFloat(1)]);
  const t = new THREE.DataTexture(d, 1, 1, THREE.RGBAFormat, THREE.HalfFloatType);
  t.needsUpdate = true;
  return t;
})();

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
uniform float uFoam, uStSum, uTime, uLight, uAmp, uBoatSlam;
uniform sampler2D uBathy;
uniform vec4 uBathyBounds; // (cx, cz, size, enabled)
uniform vec4 uBoat;        // (x, z, heading, speed)
varying vec3 vWorld; varying vec3 vN; varying float vCrest; varying float vDist;
#include <fog_pars_fragment>

float h21(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
float vn(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y);
}
// Webbed cellular foam filaments for realistic Southern Ocean whitecaps & surf
float cellFoam(vec2 p) {
  float a = 1.0 - abs(vn(p) * 2.0 - 1.0);
  float b = 1.0 - abs(vn(p * 2.35 + vec2(4.7, -3.1)) * 2.0 - 1.0);
  return pow(a * 0.62 + b * 0.38, 1.7);
}

void main(){
  vec3 n = normalize(vN);
  vec2 q = vWorld.xz;
  float det = 1.0 - smoothstep(25.0, 280.0, vDist);
  float micro = 1.0 - smoothstep(4.0, 48.0, vDist);

  // Multi-scale capillary wave normal detail
  vec3 dn = vec3(
    cos(q.x * 0.83 + uTime * 1.9) * 0.45 + cos(q.x * 2.3 - q.y * 1.4 + uTime * 3.1) * 0.32 + cos(q.x * 6.4 + q.y * 3.8 + uTime * 5.2) * 0.22 * micro,
    0.0,
    cos(q.y * 0.71 - uTime * 1.6) * 0.45 + cos(q.y * 2.0 + q.x * 1.2 + uTime * 2.7) * 0.32 + cos(q.y * 5.8 - q.x * 3.3 + uTime * 4.6) * 0.22 * micro
  );
  // Extra choppy ripple disturbance in the boat's wake
  float wakeDisturb = 0.0;
  float boatFoam = 0.0;
  if (uBoat.w >= 0.0) {
    vec2 bd = q - uBoat.xy;
    float bLen2 = dot(bd, bd);
    if (bLen2 < 2200.0) {
      vec2 fwd = vec2(sin(uBoat.z), cos(uBoat.z));
      vec2 right = vec2(fwd.y, -fwd.x);
      float along = dot(bd, fwd);
      float across = abs(dot(bd, right));

      // Tight hull collar & bow wave around the 6.9m x 1.85m Caird
      float hullR = length(vec2(along / 3.65, across / 1.08));
      float collar = smoothstep(1.55, 1.02, hullR) * smoothstep(0.72, 0.98, hullR);
      float bowBoost = smoothstep(-0.5, 3.2, along) * (0.45 + 0.55 * clamp(uBoat.w / 2.5, 0.0, 1.3) + uBoatSlam * 0.9);
      float web = cellFoam(q * 1.9 - fwd * uTime * 2.2);
      boatFoam += collar * (0.45 + 0.75 * bowBoost) * (0.45 + 0.75 * web);

      // V-shaped Kelvin wake & aerated stern trail behind the boat
      if (along < 2.8 && along > -42.0) {
        float trail = 2.8 - along;
        float spd = clamp(uBoat.w / 2.6, 0.12, 1.25);
        float halfW = 0.82 + trail * 0.22 * (0.6 + 0.4 * spd);
        float vEdge = 1.0 - smoothstep(halfW * 0.55, halfW, across);
        float arm = exp(-pow((across - halfW * 0.78) / max(0.35, trail * 0.06), 2.0));
        float fade = exp(-trail * (0.065 / max(spd, 0.35)));
        float streak = cellFoam(vec2(across * 2.2, along * 0.65 - uTime * (1.5 + spd * 2.0)));
        boatFoam += (vEdge * 0.42 + arm * 0.78) * fade * spd * streak;
        wakeDisturb = vEdge * fade * spd;
      }
    }
  }

  dn.xz += vec2(sin(q.x * 9.0 + uTime * 7.0), cos(q.y * 9.0 - uTime * 6.5)) * 0.35 * wakeDisturb;
  n = normalize(n + dn * (0.14 * det + 0.08 * wakeDisturb));

  vec3 v = normalize(cameraPosition - vWorld);
  float ndv = max(dot(n, v), 0.0);
  float fres = 0.025 + 0.975 * pow(1.0 - ndv, 5.0);
  vec3 r = reflect(-v, n); r.y = abs(r.y);

  // Subtle cloud-modulated sky reflection so overcast seas aren't plastic-smooth
  float skyVar = vn(r.xz / (r.y + 0.25) * 1.6 + uTime * 0.015);
  vec3 sky = mix(uSkyH, uSkyZ, pow(clamp(r.y, 0.0, 1.0), 0.58)) * (0.90 + 0.18 * skyVar);

  // Sub-surface wave-crest translucency
  float sss = clamp(vWorld.y * 0.11 + 0.32, 0.0, 1.0) * (0.5 + 0.5 * max(dot(-uSunDir.xz, v.xz), 0.0));
  vec3 water = mix(uDeep, uShallow, sss);

  // Bathymetry-driven coastal shoaling & shoreward-rolling CoD 2 surf breakers
  float shoreFoam = 0.0;
  if (uBathyBounds.w > 0.5) {
    vec2 buv = (q - (uBathyBounds.xy - uBathyBounds.z * 0.5)) / uBathyBounds.z;
    if (buv.x > 0.01 && buv.x < 0.99 && buv.y > 0.01 && buv.y < 0.99) {
      float bedY = texture2D(uBathy, buv).r;
      float meanD = -bedY;
      float instD = vWorld.y - bedY;
      // Glacial coastal shallows tint
      float shallows = (1.0 - smoothstep(1.0, 14.0, meanD)) * smoothstep(-2.0, 0.5, meanD);
      water = mix(water, uShallow * 1.18, shallows * 0.55);

      // Scrolling breaker lines rolling INWARD toward meanD = 0
      if (meanD > -1.2 && meanD < 18.0) {
        float cf = cellFoam(q * 0.55 + vec2(uTime * 0.08, -uTime * 0.06));
        float cfFine = cellFoam(q * 1.85 - uTime * 0.15);
        float warp = (vn(q * 0.09 + 2.3) - 0.5) * 3.2;
        float ph = (meanD + warp) * 1.35 + uTime * 2.25;
        float brk1 = pow(max(0.0, sin(ph)), 5.0);
        float brk2 = pow(max(0.0, sin(ph * 0.55 + 1.7)), 6.0);
        float zone = (1.0 - smoothstep(4.5, 16.5, meanD)) * smoothstep(-1.0, 0.8, meanD);
        shoreFoam += (brk1 * 0.78 + brk2 * 0.55) * zone * (0.45 + 0.75 * cf);
        // Lacy swash edge right where water meets wet rock/shingle
        float swash = (1.0 - smoothstep(0.0, 0.85, abs(instD))) * (0.55 + 0.65 * cfFine);
        shoreFoam += swash * 0.92;
      }
    }
  }

  water *= uLight;
  vec3 col = mix(water, sky, fres * 0.84);

  // Dual-lobe sun/moon specular: sharp glint + broad rough-sea sheen
  float rds = max(dot(r, uSunDir), 0.0);
  float spec = pow(rds, 180.0) * 3.2 + pow(rds, 18.0) * 0.18;
  col += uSunCol * spec;

  // Open-ocean whitecaps & wind-driven foam streaks
  float cr = vCrest / max(uStSum, 0.001);
  float fn = vn(q * 0.31 + uTime * 0.11) * 0.55 + cellFoam(q * 0.85 - uTime * 0.16) * 0.45;
  float windRow = vn(vec2(q.x * 0.14 + q.y * 0.55 - uTime * 0.18, q.y * 0.08 - q.x * 0.04));
  float foam = smoothstep(0.42, 0.84, cr + (fn - 0.5) * 0.42) * uFoam * smoothstep(0.12, 0.78, uAmp);
  foam += smoothstep(0.74, 0.96, windRow * fn * 1.35) * 0.32 * uFoam * smoothstep(0.35, 1.0, uAmp) * det;
  foam = clamp(foam + shoreFoam + boatFoam, 0.0, 1.0);

  // Subtle self-shadowing inside thick foam mats so whitecaps have texture, not flat white
  float foamTex = 0.84 + 0.16 * cellFoam(q * 2.4 + uTime * 0.1);
  col = mix(col, uFoamCol * uLight * foamTex, foam * 0.88);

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
    uBathy: { value: DUMMY_BATHY },
    uBathyBounds: { value: new THREE.Vector4(0, 0, 3000, 0) },
    uBoat: { value: new THREE.Vector4(0, 0, 0, -1) },
    uBoatSlam: { value: 0 },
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
    setBathymetry(tex, bounds) {
      u.uBathy.value = tex;
      u.uBathyBounds.value.copy(bounds);
    },
    setBoat(x, z, heading, speed, slam = 0) {
      u.uBoat.value.set(x, z, heading, speed);
      u.uBoatSlam.value = slam;
    },
    get amp() { return amp; },
    update(t, camPos) {
      u.uTime.value = t;
      mesh.position.set(Math.round(camPos.x / SNAP) * SNAP, 0, Math.round(camPos.z / SNAP) * SNAP);
    },
  };
}
