import * as THREE from 'three';

// Lightweight CoD 2-inspired HDR post-processing pipeline:
//   1. Multisampled (4x MSAA) HalfFloat scene render target
//   2. Quarter-res soft overcast HDR bloom
//   3. Single-pass composite: refractive sea-spray droplets on lens, corner rime frost,
//      ACES Filmic tone mapping, subtle silver-retention ("bleach bypass") grade & 35mm grain.

const quadVert = /* glsl */`
varying vec2 vUv;
void main() {
  vUv = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

const bloomDownFrag = /* glsl */`
uniform sampler2D tSrc;
uniform vec2 uTexel;
varying vec2 vUv;
void main() {
  // 5-tap downsample + soft HDR threshold
  vec3 c = texture2D(tSrc, vUv).rgb * 0.4;
  c += texture2D(tSrc, vUv + vec2(uTexel.x, uTexel.y)).rgb * 0.15;
  c += texture2D(tSrc, vUv + vec2(-uTexel.x, uTexel.y)).rgb * 0.15;
  c += texture2D(tSrc, vUv + vec2(uTexel.x, -uTexel.y)).rgb * 0.15;
  c += texture2D(tSrc, vUv + vec2(-uTexel.x, -uTexel.y)).rgb * 0.15;
  float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
  float knee = smoothstep(0.55, 1.65, lum);
  gl_FragColor = vec4(min(c, vec3(12.0)) * knee, 1.0);
}`;

const bloomBlurFrag = /* glsl */`
uniform sampler2D tSrc;
uniform vec2 uDir;
varying vec2 vUv;
void main() {
  vec3 c = texture2D(tSrc, vUv).rgb * 0.294;
  c += texture2D(tSrc, vUv + uDir * 1.35).rgb * 0.235;
  c += texture2D(tSrc, vUv - uDir * 1.35).rgb * 0.235;
  c += texture2D(tSrc, vUv + uDir * 3.15).rgb * 0.118;
  c += texture2D(tSrc, vUv - uDir * 3.15).rgb * 0.118;
  gl_FragColor = vec4(c, 1.0);
}`;

const compositeFrag = /* glsl */`
uniform sampler2D tScene, tBloom;
uniform float uTime, uSpray, uFrost, uGrade, uAspect;
varying vec2 vUv;

float h21(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}
vec2 h22(vec2 p) {
  float n = h21(p);
  return vec2(n, h21(p + n + 17.3));
}
float vnoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x),
             mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

// Procedural lens water droplets: returns vec3(refractX, refractY, rimSpec)
vec3 dropLayer(vec2 uv, float scale, float slideSpeed, float seed) {
  vec2 st = vec2(uv.x * uAspect, uv.y) * scale;
  st.y += uTime * slideSpeed;
  vec2 id = floor(st);
  vec2 f = fract(st) - 0.5;
  vec2 rnd = h22(id + seed);
  // Only populate a subset of cells so drops look organic
  if (rnd.x < 0.42) return vec3(0.0);
  vec2 center = (rnd - 0.5) * 0.52;
  center.y += sin(uTime * (0.7 + rnd.x) + rnd.y * 6.28) * 0.08;
  vec2 d = f - center;
  d.y *= 0.78; // slightly teardrop-elongated vertically
  float r = length(d);
  float rad = 0.14 + rnd.y * 0.14;
  float mask = smoothstep(rad, rad * 0.35, r);
  float rim = smoothstep(rad, rad * 0.7, r) * smoothstep(rad * 0.35, rad * 0.75, r);
  return vec3((d / max(rad, 0.01)) * mask, rim);
}

void main() {
  vec2 uv = vUv;
  float rimLight = 0.0;

  // Sea-spray / waterfall lens droplets (refract HDR scene behind drops)
  if (uSpray > 0.004) {
    vec3 d1 = dropLayer(uv, 9.5, 0.18, 3.1);
    vec3 d2 = dropLayer(uv, 21.0, 0.07, 19.7);
    // Concentrate spray slightly more toward outer/lower lens so captions & centre stay readable
    float edgeBias = 0.55 + 0.65 * length((uv - 0.5) * vec2(1.1, 1.0));
    float amt = uSpray * edgeBias;
    vec2 refr = (d1.xy * 0.024 + d2.xy * 0.011) * amt;
    uv = clamp(uv + refr, 0.002, 0.998);
    rimLight = (d1.z * 0.12 + d2.z * 0.07) * amt;
  }

  vec3 col = texture2D(tScene, uv).rgb;
  vec3 bloom = texture2D(tBloom, uv).rgb;
  col += bloom * 0.24;
  col += vec3(0.75, 0.82, 0.88) * rimLight;

  // Corner rime-frost creep during freezing gales / night mountain crossing
  if (uFrost > 0.005) {
    float distEdge = length((vUv - 0.5) * vec2(1.15, 1.0));
    float fn = vnoise(vUv * vec2(uAspect, 1.0) * 28.0) * 0.6 + vnoise(vUv * 72.0) * 0.4;
    float frostMask = smoothstep(0.68 - uFrost * 0.24, 0.92, distEdge + (fn - 0.5) * 0.22) * uFrost;
    col = mix(col, col * 0.55 + vec3(0.62, 0.72, 0.82) * (0.45 + 0.35 * fn), clamp(frostMask, 0.0, 0.75));
  }

  gl_FragColor = vec4(col, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>

  // CoD 2 Normandy subtle "bleach bypass" (silver retention) + 35mm film grain in display space
  if (uGrade > 0.001) {
    vec3 tc = gl_FragColor.rgb;
    float lum = dot(tc, vec3(0.299, 0.587, 0.114));
    vec3 desat = mix(tc, vec3(lum), 0.18);
    vec3 overlay = mix(
      2.0 * desat * lum,
      1.0 - 2.0 * (1.0 - desat) * (1.0 - lum),
      step(0.5, vec3(lum))
    );
    vec3 graded = mix(tc, clamp(overlay, 0.0, 1.0), 0.20 * uGrade);
    graded *= mix(vec3(0.96, 0.99, 1.03), vec3(1.02, 1.01, 0.98), clamp(lum, 0.0, 1.0));
    float grain = (h21(vUv * vec2(512.0 * uAspect, 512.0) + fract(uTime * 13.7) * 97.0) - 0.5) * 0.024;
    graded = clamp(graded + grain * (0.35 + 0.65 * sin(lum * 3.14159)) * uGrade, 0.0, 1.0);
    gl_FragColor.rgb = graded;
  }
}`;

export class PostPipeline {
  constructor(renderer, reducedMotion = false) {
    this.renderer = renderer;
    this.reducedMotion = reducedMotion;
    const gradeParam = new URLSearchParams(location.search).get('grade');
    this.grade = gradeParam === '0' ? 0 : 1;

    this.spray = 0;
    this.sprayFloor = 0;
    this.frost = 0;
    this.frostTarget = 0;

    const geo = new THREE.PlaneGeometry(2, 2);
    this.quadScene = new THREE.Scene();
    this.quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

    this.downMat = new THREE.ShaderMaterial({
      uniforms: { tSrc: { value: null }, uTexel: { value: new THREE.Vector2() } },
      vertexShader: quadVert, fragmentShader: bloomDownFrag,
      depthTest: false, depthWrite: false, toneMapped: false,
    });
    this.blurMat = new THREE.ShaderMaterial({
      uniforms: { tSrc: { value: null }, uDir: { value: new THREE.Vector2() } },
      vertexShader: quadVert, fragmentShader: bloomBlurFrag,
      depthTest: false, depthWrite: false, toneMapped: false,
    });
    this.compMat = new THREE.ShaderMaterial({
      uniforms: {
        tScene: { value: null }, tBloom: { value: null },
        uTime: { value: 0 }, uSpray: { value: 0 }, uFrost: { value: 0 },
        uGrade: { value: this.grade }, uAspect: { value: 1 },
      },
      vertexShader: quadVert, fragmentShader: compositeFrag,
      depthTest: false, depthWrite: false, toneMapped: true,
    });

    this.quad = new THREE.Mesh(geo, this.compMat);
    this.quad.frustumCulled = false;
    this.quadScene.add(this.quad);

    this.sceneRT = null;
    this.bloomA = null;
    this.bloomB = null;
    this.resize(innerWidth, innerHeight);
  }

  resize(w, h) {
    const pr = this.renderer.getPixelRatio();
    const pw = Math.max(2, Math.floor(w * pr));
    const ph = Math.max(2, Math.floor(h * pr));
    const bw = Math.max(2, pw >> 2);
    const bh = Math.max(2, ph >> 2);

    this.sceneRT?.dispose();
    this.bloomA?.dispose();
    this.bloomB?.dispose();

    this.sceneRT = new THREE.WebGLRenderTarget(pw, ph, {
      type: THREE.HalfFloatType,
      samples: 4,
      depthBuffer: true,
    });
    const bOpts = { type: THREE.HalfFloatType, depthBuffer: false };
    this.bloomA = new THREE.WebGLRenderTarget(bw, bh, bOpts);
    this.bloomB = new THREE.WebGLRenderTarget(bw, bh, bOpts);

    this.downMat.uniforms.uTexel.value.set(1 / pw, 1 / ph);
    this.compMat.uniforms.uAspect.value = w / Math.max(1, h);
  }

  splash(amount = 0.5) {
    if (this.reducedMotion) amount *= 0.35;
    this.spray = Math.min(1, Math.max(this.spray, amount));
  }

  setAmbientSpray(v) {
    this.sprayFloor = this.reducedMotion ? v * 0.3 : v;
  }

  setFrost(v) {
    this.frostTarget = Math.max(0, Math.min(1, v));
  }

  reset() {
    this.spray = 0;
    this.sprayFloor = 0;
    this.frost = 0;
    this.frostTarget = 0;
  }

  // Precompile scene materials against sceneRT so first frame has zero shader-compile stutter
  compile(scene, camera) {
    this.renderer.setRenderTarget(this.sceneRT);
    this.renderer.compile(scene, camera);
    this.renderer.setRenderTarget(null);
  }

  update(dt, t) {
    this.spray = Math.max(this.sprayFloor, this.spray * Math.exp(-dt * 0.42));
    this.frost += (this.frostTarget - this.frost) * Math.min(1, dt * 1.5);
    this.compMat.uniforms.uTime.value = t;
    this.compMat.uniforms.uSpray.value = this.spray;
    this.compMat.uniforms.uFrost.value = this.frost;
    this.compMat.uniforms.uGrade.value = this.grade;
  }

  render(scene, camera) {
    const r = this.renderer;
    // 1. Render 3D scene into 4x MSAA HDR target
    r.setRenderTarget(this.sceneRT);
    r.render(scene, camera);

    // 2. Quarter-res threshold + separable Gaussian bloom
    this.quad.material = this.downMat;
    this.downMat.uniforms.tSrc.value = this.sceneRT.texture;
    r.setRenderTarget(this.bloomA);
    r.render(this.quadScene, this.quadCam);

    const bw = this.bloomA.width, bh = this.bloomA.height;
    this.quad.material = this.blurMat;
    this.blurMat.uniforms.tSrc.value = this.bloomA.texture;
    this.blurMat.uniforms.uDir.value.set(1 / bw, 0);
    r.setRenderTarget(this.bloomB);
    r.render(this.quadScene, this.quadCam);

    this.blurMat.uniforms.tSrc.value = this.bloomB.texture;
    this.blurMat.uniforms.uDir.value.set(0, 1 / bh);
    r.setRenderTarget(this.bloomA);
    r.render(this.quadScene, this.quadCam);

    // 3. Final composite to screen (refraction + frost + bloom + ACES + CoD2 bleach-bypass + grain)
    this.quad.material = this.compMat;
    this.compMat.uniforms.tScene.value = this.sceneRT.texture;
    this.compMat.uniforms.tBloom.value = this.bloomA.texture;
    r.setRenderTarget(null);
    r.render(this.quadScene, this.quadCam);
  }
}
