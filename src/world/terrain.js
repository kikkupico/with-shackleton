import * as THREE from 'three';
import { smooth, clamp } from './noise.js';
import { TEXTURES } from './assets.js';

//Compute multi-scale horizon/concavity AO on a (seg+1)x(seg+1) height grid.
function computeGridAO(posAttr, cols, rows, cellSize) {
  const count = cols * rows;
  const ao = new Float32Array(count);
  const yAt = (c, r) => {
    const cc = Math.max(0, Math.min(cols - 1, c));
    const rr = Math.max(0, Math.min(rows - 1, r));
    return posAttr.getY(rr * cols + cc);
  };
  const inv1 = 1 / Math.max(cellSize * 1.4, 1);
  const inv2 = 1 / Math.max(cellSize * 4.2, 1);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const y0 = yAt(c, r);
      const avg1 = (yAt(c - 1, r) + yAt(c + 1, r) + yAt(c, r - 1) + yAt(c, r + 1)
        + yAt(c - 1, r - 1) + yAt(c + 1, r - 1) + yAt(c - 1, r + 1) + yAt(c + 1, r + 1)) * 0.125;
      const avg2 = (yAt(c - 3, r) + yAt(c + 3, r) + yAt(c, r - 3) + yAt(c, r + 3)
        + yAt(c - 2, r - 2) + yAt(c + 2, r - 2) + yAt(c - 2, r + 2) + yAt(c + 2, r + 2)) * 0.125;
      const occ = Math.max(0, (avg1 - y0) * inv1) * 0.55 + Math.max(0, (avg2 - y0) * inv2) * 0.65;
      ao[r * cols + c] = clamp(1 - occ * 0.85, 0.38, 1);
    }
  }
  return ao;
}

// Triplanar PBR shader patch for close-up basalt cliffs, snow sastrugi, cobbles & wet shoreline.
function makeTerrainMaterial({ overview = false } = {}) {
  const mat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.9,
    metalness: 0,
    ...(overview ? { polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 4 } : {}),
  });

  const u = {
    tRockAlb: { value: TEXTURES.rock.albedo },
    tRockNrm: { value: TEXTURES.rock.normal },
    tRockOrm: { value: TEXTURES.rock.orm },
    tSnowAlb: { value: TEXTURES.snow.albedo },
    tSnowNrm: { value: TEXTURES.snow.normal },
    tSnowOrm: { value: TEXTURES.snow.orm },
    tShinAlb: { value: TEXTURES.shingle.albedo },
    tShinNrm: { value: TEXTURES.shingle.normal },
    tShinOrm: { value: TEXTURES.shingle.orm },
    uOverview: { value: overview ? 1 : 0 },
  };

  mat.customProgramCacheKey = () => (overview ? 'terrain-pbr-overview-v1' : 'terrain-pbr-detail-v1');
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, u);

    sh.vertexShader = sh.vertexShader
      .replace(
        '#include <common>',
        /* glsl */`#include <common>
        attribute float aAO;
        varying vec3 vTerrainWorld;
        varying vec3 vTerrainWNorm;
        varying float vTerrainAO;`
      )
      .replace(
        '#include <worldpos_vertex>',
        /* glsl */`#include <worldpos_vertex>
        vTerrainWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;
        vTerrainWNorm = normalize(mat3(modelMatrix) * objectNormal);
        vTerrainAO = aAO;`
      );

    sh.fragmentShader = sh.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */`#include <common>
        uniform sampler2D tRockAlb, tRockNrm, tRockOrm;
        uniform sampler2D tSnowAlb, tSnowNrm, tSnowOrm;
        uniform sampler2D tShinAlb, tShinNrm, tShinOrm;
        uniform float uOverview;
        varying vec3 vTerrainWorld;
        varying vec3 vTerrainWNorm;
        varying float vTerrainAO;

        // Triplanar sample helper for steep cliffs & boulders
        vec3 triSample(sampler2D tex, vec3 wp, vec3 bw, float sc) {
          return texture2D(tex, wp.zy * sc).rgb * bw.x
               + texture2D(tex, wp.xz * sc).rgb * bw.y
               + texture2D(tex, wp.xy * sc).rgb * bw.z;
        }
        // Whiteout-style world-normal perturbation from triplanar tangent normals
        vec3 triWorldNormal(sampler2D ntex, vec3 wp, vec3 wn, vec3 bw, float sc, float strength) {
          vec3 tx = texture2D(ntex, wp.zy * sc).xyz * 2.0 - 1.0;
          vec3 ty = texture2D(ntex, wp.xz * sc).xyz * 2.0 - 1.0;
          vec3 tz = texture2D(ntex, wp.xy * sc).xyz * 2.0 - 1.0;
          tx.xy *= strength; ty.xy *= strength; tz.xy *= strength;
          vec3 nx = vec3(0.0, tx.y, tx.x) * sign(wn.x);
          vec3 ny = vec3(ty.x, 0.0, ty.y) * sign(wn.y);
          vec3 nz = vec3(tz.x, tz.y, 0.0) * sign(wn.z);
          return normalize(wn + nx * bw.x + ny * bw.y + nz * bw.z);
        }`
      )
      .replace(
        '#include <color_fragment>',
        /* glsl */`#include <color_fragment>
        vec3 tWn = normalize(vTerrainWNorm);
        vec3 tBw = pow(abs(tWn), vec3(4.0));
        tBw /= max(tBw.x + tBw.y + tBw.z, 1e-4);

        float tDist = length(vViewPosition);
        float tNear = (1.0 - smoothstep(45.0, 420.0, tDist)) * (1.0 - uOverview * 0.65);
        float tMid = 1.0 - smoothstep(180.0, 1800.0, tDist);

        float tSlope = 1.0 - clamp(tWn.y, 0.0, 1.0);
        float wBeach = (1.0 - smoothstep(1.2, 4.4, vTerrainWorld.y)) * (1.0 - smoothstep(0.28, 0.55, tSlope));
        float wRock = clamp(smoothstep(0.30, 0.56, tSlope) + (1.0 - smoothstep(0.35, 0.65, dot(diffuseColor.rgb, vec3(0.333)))) * 0.65, 0.0, 1.0) * (1.0 - wBeach * 0.7);
        float wSnow = max(0.0, 1.0 - wRock - wBeach);
        float wSum = max(wRock + wBeach + wSnow, 1e-4);
        wRock /= wSum; wBeach /= wSum; wSnow /= wSum;

        // Dual-scale albedo detail modulation (preserves palette colours while adding crags & cobbles)
        vec3 rAlb = mix(triSample(tRockAlb, vTerrainWorld, tBw, 0.022), triSample(tRockAlb, vTerrainWorld, tBw, 0.11), tNear);
        vec3 sAlb = mix(texture2D(tSnowAlb, vTerrainWorld.xz * 0.018).rgb, texture2D(tSnowAlb, vTerrainWorld.xz * 0.12).rgb, tNear);
        vec3 bAlb = texture2D(tShinAlb, vTerrainWorld.xz * 0.24).rgb;

        // Normalize detail around neutral grey per material so vertex palette luminance stays faithful
        vec3 rMod = clamp(rAlb / 0.24, 0.42, 1.65);
        vec3 sMod = clamp(sAlb / 0.93, 0.80, 1.12);
        vec3 bMod = clamp(bAlb / 0.26, 0.45, 1.55);
        vec3 detMod = rMod * wRock + sMod * wSnow + bMod * wBeach;
        diffuseColor.rgb *= mix(vec3(1.0), detMod, tMid * 0.88);

        // Wave-slicked wet dark shoreline band (0 .. 2.3 m above sea level)
        float tWet = (1.0 - smoothstep(-0.6, 2.35, vTerrainWorld.y)) * smoothstep(-4.5, -0.4, vTerrainWorld.y);
        tWet *= (1.0 - wSnow * 0.85);
        diffuseColor.rgb *= mix(1.0, 0.44, tWet);`
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */`#include <roughnessmap_fragment>
        vec3 rOrm = triSample(tRockOrm, vTerrainWorld, tBw, 0.085);
        vec3 sOrm = texture2D(tSnowOrm, vTerrainWorld.xz * 0.10).rgb;
        vec3 bOrm = texture2D(tShinOrm, vTerrainWorld.xz * 0.22).rgb;
        vec3 tOrm = rOrm * wRock + sOrm * wSnow + bOrm * wBeach;
        roughnessFactor = mix(roughnessFactor, tOrm.g, tMid * 0.85);
        roughnessFactor = mix(roughnessFactor, 0.16, tWet * 0.88);
        float tMicroAO = mix(1.0, tOrm.r, tMid * 0.75) * vTerrainAO;`
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */`#include <normal_fragment_maps>
        if (tMid > 0.01) {
          vec3 wnRock = triWorldNormal(tRockNrm, vTerrainWorld, tWn, tBw, 0.10, 1.45 * tNear + 0.55 * tMid);
          vec3 wnRockMacro = triWorldNormal(tRockNrm, vTerrainWorld, tWn, tBw, 0.021, 0.95 * tMid);
          wnRock = normalize(wnRock + (wnRockMacro - tWn));
          vec3 wnSnow = triWorldNormal(tSnowNrm, vTerrainWorld, tWn, tBw, 0.11, 0.65 * tNear + 0.25 * tMid);
          vec3 wnShin = triWorldNormal(tShinNrm, vTerrainWorld, tWn, tBw, 0.24, 1.25 * tNear);
          vec3 wnFinal = normalize(wnRock * wRock + wnSnow * wSnow + wnShin * wBeach);
          vec3 viewPerturbed = normalize((viewMatrix * vec4(wnFinal, 0.0)).xyz);
          normal = normalize(mix(normal, viewPerturbed, tMid));
        }`
      )
      .replace(
        '#include <aomap_fragment>',
        /* glsl */`#include <aomap_fragment>
        reflectedLight.indirectDiffuse *= tMicroAO;
        reflectedLight.directDiffuse *= mix(1.0, tMicroAO, 0.35);
        reflectedLight.indirectSpecular *= clamp(tMicroAO * (1.0 + tWet * 0.5), 0.2, 1.0);`
      );
  };
  return mat;
}

// A heightfield mesh from a height(x, z) function, coloured per vertex + horizon AO.
export function buildTerrain({ size = 2000, seg = 256, cx = 0, cz = 0, height, colorAt }) {
  const geo = new THREE.PlaneGeometry(size, size, seg, seg);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i) + cx, z = p.getZ(i) + cz;
    p.setXYZ(i, x, height(x, z), z);
  }
  geo.computeVertexNormals();
  const n = geo.attributes.normal;
  const col = new Float32Array(p.count * 3);
  const c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    colorAt(c, p.getX(i), p.getY(i), p.getZ(i), n.getY(i));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const ao = computeGridAO(p, seg + 1, seg + 1, size / seg);
  geo.setAttribute('aAO', new THREE.BufferAttribute(ao, 1));
  geo.computeBoundingSphere();
  const mesh = new THREE.Mesh(geo, makeTerrainMaterial({ overview: false }));
  mesh.receiveShadow = true;
  mesh.castShadow = true;
  return mesh;
}

const SNOW = new THREE.Color('#f1f5f9'), SNOW_B = new THREE.Color('#c9d8ea');
const ROCK = new THREE.Color('#2b2d2f'), ROCK2 = new THREE.Color('#4d4c4a');
const SHINGLE = new THREE.Color('#4b4740'), ICE = new THREE.Color('#bfe0ee'), ICE_B = new THREE.Color('#6fa8c6');
const _t = new THREE.Color();

// Terraces: flat ledges that hold snow, steep risers of bare rock.
export function terrace(h, step = 18, mix = 0.6) {
  const t = h / step, f = t - Math.floor(t);
  const k = Math.min(1, Math.max(0, (f - 0.25) / 0.5));
  return h + ((Math.floor(t) + k * k * (3 - 2 * k)) * step - h) * mix;
}

// Snow on the flats, rock on the steeps, shingle at the waterline, glacier where told.
export function snowPalette(N, { glacier = null, beachTop = 3.5, snowLine = 0 } = {}) {
  return (c, x, y, z, ny) => {
    const slope = 1 - ny;
    const nn = N.fbm(x * 0.03, z * 0.03, 3);
    const rock = smooth(0.36, 0.58, slope + nn * 0.14);
    c.copy(SNOW).lerp(SNOW_B, clamp(smooth(0.05, 0.3, slope) * 0.8 + nn * 0.2, 0, 1));
    _t.copy(ROCK).lerp(ROCK2, clamp(0.5 + N.n(x * 0.02, z * 0.02) * 0.6, 0, 1));
    c.lerp(_t, rock);
    if (snowLine > 0) c.lerp(_t, smooth(snowLine, snowLine * 0.4, y) * 0.75);
    if (glacier) {
      const g = glacier(x, z);
      if (g > 0) {
        _t.copy(ICE).lerp(ICE_B, smooth(0.2, 0.6, slope));
        _t.lerp(SNOW, clamp(0.4 + nn, 0, 1) * (1 - smooth(0.25, 0.5, slope)));
        c.lerp(_t, g);
      }
    }
    if (y < beachTop) c.lerp(SHINGLE, smooth(beachTop, beachTop - 2, y));
  };
}

// The whole heightmap at coarse resolution, for distant mountains and coast.
// setHole() sinks it under the detailed window so the two never fight.
export function buildOverview(frame, { step = 3, colorAt, sink = 40 }) {
  const dem = frame.dem;
  const cols = Math.floor((dem.w - 1) / step) + 1, rows = Math.floor((dem.h - 1) / step) + 1;
  const pos = new Float32Array(cols * rows * 3);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const gc = c * step, gr = r * step;
      const lat = dem.meta.north - (gr + 0.5) * dem.dLat, lon = dem.meta.west + (gc + 0.5) * dem.dLon;
      const [x, z] = frame.toLocal(lat, lon);
      const i = (r * cols + c) * 3;
      pos[i] = x; pos[i + 1] = dem.v(gc, gr); pos[i + 2] = z;
    }
  }
  const idx = [];
  for (let r = 0; r < rows - 1; r++) {
    for (let c = 0; c < cols - 1; c++) {
      const a = r * cols + c, b = a + 1, d = a + cols, e = d + 1;
      idx.push(a, d, b, b, d, e);
    }
  }
  const geo = new THREE.BufferGeometry();
  const posAttr = new THREE.BufferAttribute(pos, 3);
  geo.setAttribute('position', posAttr);
  geo.setIndex(idx);
  // Winding depends on the frame's bearing; make normals point up either way.
  geo.computeVertexNormals();
  if (geo.attributes.normal.getY(Math.floor(cols * rows / 2)) < 0) {
    const ix = geo.index.array;
    for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; }
    geo.computeVertexNormals();
  }
  const n = geo.attributes.normal, col = new Float32Array(cols * rows * 3), c = new THREE.Color();
  for (let i = 0; i < cols * rows; i++) {
    colorAt(c, pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2], n.getY(i));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const ao = computeGridAO(posAttr, cols, rows, 30 * step);
  geo.setAttribute('aAO', new THREE.BufferAttribute(ao, 1));
  geo.computeBoundingSphere();
  const mesh = new THREE.Mesh(geo, makeTerrainMaterial({ overview: true }));
  const orig = pos.slice();
  const cell = 30 * step;
  function setHole(cx, cz, half) {
    const p = geo.attributes.position.array, m = half - cell * 1.5;
    for (let i = 0; i < cols * rows; i++) {
      const inside = Math.abs(orig[i * 3] - cx) < m && Math.abs(orig[i * 3 + 2] - cz) < m;
      p[i * 3 + 1] = orig[i * 3 + 1] - (inside ? sink : 0);
    }
    geo.attributes.position.needsUpdate = true;
  }
  return { mesh, setHole };
}

// Real ground: the heightmap plus a few metres of noise for close-up texture,
// faded out at the waterline so coastlines stay where the map puts them.
export function realGround(frame, N, detail = 2.2) {
  return (x, z) => {
    const h = frame.height(x, z);
    if (h < 0.5) return h;
    const k = smooth(0.5, 12, h);
    return h + k * detail * (N.fbm(x * 0.018, z * 0.018, 4) + 0.3 * N.fbm(x * 0.09, z * 0.09, 2));
  };
}

// Bake a 256x256 HalfFloat RGBA ground-height DataTexture over [cx-size/2, cx+size/2] x [cz-size/2, cz+size/2]
// so ocean shaders (shore surf/shoaling) and soft-billboard mist shaders can sample terrain elevation directly.
export function createHeightFieldTex(res = 256) {
  const data = new Uint16Array(res * res * 4);
  const tex = new THREE.DataTexture(data, res, res, THREE.RGBAFormat, THREE.HalfFloatType);
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  const bounds = new THREE.Vector4(0, 0, 3000, 0); // (cx, cz, size, enabled)
  return {
    tex,
    bounds,
    bake(height, cx, cz, size) {
      const half = size * 0.5;
      for (let j = 0; j < res; j++) {
        const z = cz - half + (j / (res - 1)) * size;
        for (let i = 0; i < res; i++) {
          const x = cx - half + (i / (res - 1)) * size;
          const h = height(x, z);
          const k = (j * res + i) * 4;
          data[k] = THREE.DataUtils.toHalfFloat(h);
          data[k + 1] = 0; data[k + 2] = 0; data[k + 3] = THREE.DataUtils.toHalfFloat(1);
        }
      }
      bounds.set(cx, cz, size, 1);
      tex.needsUpdate = true;
    },
  };
}

// A detailed window that can be moved (behind a fade) plus, with a heightmap,
// the coarse overview of the whole area around it, and an auto-synced GPU heightfield texture.
export function createTerrainSet(scene, { frame, height, colorAt, size = 3000, seg = 360, overviewStep = 3, ocean = null, mist = null }) {
  const overview = frame?.dem ? buildOverview(frame, { step: overviewStep, colorAt }) : null;
  if (overview) scene.add(overview.mesh);
  const heightField = createHeightFieldTex(256);
  // Auto-discover ocean / mist on scene.userData if attached
  const syncConsumers = () => {
    const oc = ocean ?? scene.userData.ocean;
    oc?.setBathymetry?.(heightField.tex, heightField.bounds);
    const ms = mist ?? scene.userData.mistList;
    if (Array.isArray(ms)) ms.forEach(m => m.setGround?.(heightField.tex, heightField.bounds));
    else ms?.setGround?.(heightField.tex, heightField.bounds);
    scene.userData.heightField = heightField;
  };
  let mesh = null;
  return {
    overview,
    heightField,
    get mesh() { return mesh; },
    recenter(cx, cz) {
      if (mesh) { scene.remove(mesh); mesh.geometry.dispose(); mesh.material.dispose(); }
      mesh = buildTerrain({ size, seg, cx, cz, height, colorAt });
      scene.add(mesh);
      overview?.setHole(cx, cz, size / 2);
      heightField.bake(height, cx, cz, size);
      syncConsumers();
      return mesh;
    },
  };
}

// The real coastline as a function z = shore(x): for each x in [x0, x1], the
// first z, scanning from zFrom towards zTo, where land meets sea (from sea to
// land or land to sea, whichever zFrom is on). Sampled every `step` metres and
// lightly smoothed.
export function shoreLine(height, { x0 = -300, x1 = 300, step = 10, zFrom = 0, zTo = 1500, dz = 2 } = {}) {
  const xs = [], zs = [], dir = Math.sign(zTo - zFrom);
  for (let x = x0; x <= x1; x += step) {
    let z = zFrom;
    const startLand = height(x, z) >= 0.3;
    while ((z - zTo) * dir < 0 && (height(x, z) >= 0.3) === startLand) z += dz * dir;
    xs.push(x); zs.push(z);
  }
  const sm = zs.map((_, i) => (zs[Math.max(0, i - 1)] + 2 * zs[i] + zs[Math.min(zs.length - 1, i + 1)]) / 4);
  return x => {
    const f = clamp((x - x0) / step, 0, xs.length - 1), i = Math.min(xs.length - 2, Math.floor(f));
    return sm[i] + (sm[i + 1] - sm[i]) * (f - i);
  };
}
