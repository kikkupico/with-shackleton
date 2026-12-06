import * as THREE from 'three';

// Gradient sky dome with sun, moon, stars and drifting cloud cover.
const vert = /* glsl */`
varying vec3 vDir;
void main(){
  vDir = position;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

const frag = /* glsl */`
uniform vec3 uZenith, uHorizon, uGround, uSunDir, uSunColor, uCloudColor, uMoonDir;
uniform float uSunSize, uGlow, uCloud, uStars, uMoon, uTime;
varying vec3 vDir;
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float hash3(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
float noise(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y);
}
float fbm(vec2 p){ float v = 0.0, a = 0.5; for(int i=0;i<5;i++){ v += a*noise(p); p = p*2.03 + 7.1; a *= 0.5; } return v; }
void main(){
  vec3 d = normalize(vDir);
  float h = d.y;
  vec3 col = mix(uHorizon, uZenith, pow(clamp(h, 0.0, 1.0), 0.45));
  col = mix(col, uGround, smoothstep(0.0, -0.2, h));
  float hz = smoothstep(-0.02, 0.2, h);

  vec3 q = floor(d * 420.0);
  float s = hash3(q);
  float tw = 0.55 + 0.45 * sin(uTime * 2.5 + s * 90.0);
  col += vec3(0.85, 0.9, 1.0) * step(0.9975, s) * tw * uStars * hz * 1.6;
  col += vec3(0.5, 0.55, 0.7) * smoothstep(0.75, 1.0, fbm(d.xz * 3.0 + 4.0)) * uStars * hz * 0.08;

  float sd = max(dot(d, uSunDir), 0.0);
  float md = max(dot(d, uMoonDir), 0.0);

  vec2 cp = d.xz / (max(h, 0.0) + 0.14) * 0.85 + vec2(uTime * 0.006, uTime * 0.0025);
  float c = fbm(cp);
  float cov = smoothstep(1.0 - uCloud - 0.12, 1.0 - uCloud + 0.42, c);
  float cl = cov * smoothstep(-0.04, 0.1, h);
  vec3 cc = uCloudColor * (0.62 + 0.62 * fbm(cp * 2.3 + 3.0)) + uSunColor * pow(sd, 6.0) * 0.35 * uGlow;

  vec3 glow = uSunColor * (pow(sd, 5.0) * 0.22 + pow(sd, 48.0) * 0.6) * uGlow;
  float disc = smoothstep(1.0 - uSunSize * 1.8, 1.0 - uSunSize, sd);
  col += glow * (1.0 - cl * 0.6);
  col += uSunColor * disc * 4.0 * (1.0 - cl * 0.85);
  col += vec3(0.6, 0.68, 0.85) * (pow(md, 24.0) * 0.18 + pow(md, 400.0) * 0.4) * uMoon;
  float moonDisc = smoothstep(0.99955, 0.99972, md);
  col += vec3(0.95, 0.96, 1.0) * moonDisc * uMoon * 1.4 * (1.0 - cl * 0.8);

  col = mix(col, cc, cl * 0.94);
  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export function createSky() {
  const u = {
    uZenith: { value: new THREE.Color() }, uHorizon: { value: new THREE.Color() }, uGround: { value: new THREE.Color() },
    uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uSunColor: { value: new THREE.Color() },
    uCloudColor: { value: new THREE.Color() }, uMoonDir: { value: new THREE.Vector3(0, 1, 0) },
    uSunSize: { value: 0.0006 }, uGlow: { value: 1 }, uCloud: { value: 0.5 }, uStars: { value: 0 }, uMoon: { value: 0 },
    uTime: { value: 0 },
  };
  const mat = new THREE.ShaderMaterial({ uniforms: u, vertexShader: vert, fragmentShader: frag, side: THREE.BackSide, depthWrite: false, depthTest: false });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(1500, 48, 24), mat);
  mesh.frustumCulled = false;
  mesh.renderOrder = -10;
  return {
    mesh, u,
    update(t, camPos) { u.uTime.value = t; mesh.position.copy(camPos); },
  };
}
