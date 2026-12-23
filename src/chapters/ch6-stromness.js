import * as THREE from 'three';
import { createLand } from './land.js';
import { PRESETS } from '../world/env.js';
import { makeNoise, smooth, lerp, rng } from '../world/noise.js';
import { snowPalette, realGround, shoreLine } from '../world/terrain.js';
import { loadDem, makeFrame } from '../world/dem.js';
import { makeFigure, pose, makeBuilding, makeCatcher, mat } from '../world/props.js';
import { createSmoke, createWeather } from '../world/weather.js';
import { ease } from '../core/director.js';

// The route on the real map (Copernicus GLO-30 heightmap; landmark positions
// from OpenStreetMap).
//   Dawn: Breakwind Ridge, above Fortuna Bay
//   The waterfall: Shackleton Waterfall, approached down its stream from the
//     west (the line of approach is approximate). The heightmap is too coarse
//     to show the ~30 ft fall itself, so the route steps down there.
//   Stromness: the last stretch into the station. The station keeps its
//     layout but sits along the real shoreline (see `toReal` below).
const LEGS = [
  [[-54.1582, -36.8422], [-54.15794, -36.84178], [-54.15768, -36.84135]],
  [
    [-54.14939, -36.74222], [-54.14955, -36.74150], [-54.14968, -36.74085, { name: 'fallTop' }],
    [-54.14970, -36.74077, { name: 'fallFoot', drop: 10, w: 3, R: 45 }],
    [-54.1501, -36.7389], [-54.15041, -36.73746], [-54.15072, -36.73602],
  ],
];
// Station layout points walked in the last leg, in layout coordinates.
const STATION_WALK = [[-64, 370], [-42, 300], [-22, 245], [-6, 205], [6, 184]];
// Origin at the station, +z pointing inland (west-north-west), which is how
// the station layout below was drawn.
const ORIGIN = { lat: -54.1591, lon: -36.7133, bearing: 285 };

const waterVert = /* glsl */`
varying vec2 vUv; varying float vFog;
void main(){ vUv = uv; vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv; }`;
const waterFrag = /* glsl */`
uniform float uTime; varying vec2 vUv;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
void main(){
  float s = n(vec2(vUv.x * 18.0, vUv.y * 3.0 + uTime * 2.6)) * 0.6 + n(vec2(vUv.x * 40.0, vUv.y * 8.0 + uTime * 4.0)) * 0.4;
  float edge = smoothstep(0.0, 0.25, vUv.x) * smoothstep(1.0, 0.75, vUv.x);
  vec3 c = mix(vec3(0.55, 0.66, 0.72), vec3(0.95, 0.98, 1.0), smoothstep(0.35, 0.8, s));
  gl_FragColor = vec4(c, edge * (0.55 + 0.4 * s));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export default {
  title: 'Stromness',
  date: '20 May 1916',
  preload: () => loadDem('south-georgia'),
  create(ctx, dem) {
    const N = makeNoise(303);
    // The station was laid out against this made-up shoreline (sea at z < shore).
    const layoutShore = x => 118 + 14 * Math.sin(x * 0.012) + 6 * N.n(x * 0.02, 2);
    // Without the heightmap: that shoreline with mountains behind, as before.
    const frame = makeFrame(dem, ORIGIN, (x, z) => {
      const dz = z - layoutShore(x);
      if (dz < 0) return Math.max(dz * 0.35, -30) - 1.5;
      return Math.min(3 + dz * 0.04, 8) + Math.min(1, Math.max(0, (dz - 110) / 300)) * (180 + 400 * N.ridged(x * 0.0025 + 7, z * 0.0025, 5));
    });
    // The real shoreline in front of the station, and the map from layout
    // coordinates to real ones: each point keeps its distance from the shore.
    const realShore = shoreLine(realGround(frame, N, 0), { x0: -220, x1: 220, zFrom: 400, zTo: -600 });
    const toReal = (x, z) => [x, z - layoutShore(x) + realShore(x)];
    const shore = x => toReal(x, layoutShore(x))[1];
    const legs = LEGS.map(l => frame.points(l));
    legs.push(STATION_WALK.map(([x, z]) => { const [rx, rz] = toReal(x, z); return { x: rx, z: rz }; }));
    const DAWN = { ...PRESETS.dawn, fogDensity: 0.0003 };
    const CLEAR = { ...PRESETS.clearDay, fogDensity: 0.00025 };
    const land = createLand(ctx, {
      env: DAWN, frame, legs, N, seed: 66,
      palette: snowPalette(N, { beachTop: 3.2, snowLine: 40 }), seaAmp: 0.08, rocks: 50, inner: 5, outer: 40,
    });
    const { scene, W, path, height, env } = land;
    const H = (x, z) => height(x, z);
    const HL = (x, z) => { const [rx, rz] = toReal(x, z); return height(rx, rz); };

    // ---- the whaling station
    const R = rng(12);
    const place = (obj, x, z, ry = 0, dy = 0) => { const [rx, rz] = toReal(x, z); obj.position.set(rx, H(rx, rz) + dy, rz); obj.rotation.y = ry; scene.add(obj); return obj; };
    place(makeBuilding({ w: 22, d: 46, h: 12, wall: '#8a8172', roof: '#4a4541' }), 80, 152);
    place(makeBuilding({ w: 14, d: 12, h: 8, wall: '#7a6a58', roof: '#3d3936' }), 42, 176);
    place(makeBuilding({ w: 8, d: 24, h: 7, wall: '#e3ddd0', roof: '#8a2f24' }), -32, 222);
    place(makeBuilding({ w: 8, d: 20, h: 7, wall: '#ddd6c6', roof: '#8a2f24' }), -52, 196);
    place(makeBuilding({ w: 9, d: 20, h: 7, wall: '#e3ddd0', roof: '#6d2a22' }), 28, 228);
    place(makeBuilding({ w: 12, d: 10, h: 6, wall: '#b08a52', roof: '#433c35' }), -12, 146);
    place(makeBuilding({ w: 7, d: 14, h: 5, wall: '#9a6b45', roof: '#3a3532' }), 120, 190);
    const villa = place(makeBuilding({ w: 11, d: 9, h: 6.5, wall: '#f0ece2', roof: '#8a2f24' }), 9, 170);
    const door = new THREE.Mesh(new THREE.BoxGeometry(1.2, 2.2, 0.1), mat('#3b2a1e')); door.position.set(0, 1.1, 4.55); villa.add(door);
    const tankMat = mat('#7a4a35');
    for (const [x, z] of [[-92, 150], [-72, 138], [-112, 170], [-64, 164]]) {
      const t = new THREE.Mesh(new THREE.CylinderGeometry(7, 7, 9, 18), tankMat); place(t, x, z, 0, 4.5);
      const top = new THREE.Mesh(new THREE.ConeGeometry(7.2, 1.5, 18), tankMat); top.position.y = 5.2; t.add(top);
    }
    const chim = [];
    for (const [x, z, hgt] of [[42, 183, 26], [92, 170, 30], [64, 128, 20]]) {
      const c = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 1.3, hgt, 10), mat('#6e3b2c'));
      place(c, x, z, 0, hgt / 2);
      const [rx, rz] = toReal(x, z);
      chim.push([rx, HL(x, z) + hgt, rz]);
    }
    const smoke = createSmoke(chim, { perSource: 45, color: '#8c8f92', opacity: 0.32, wind: [1, 0.05, -0.5], scale: 1 });
    scene.add(smoke.points);
    // jetty, flensing plan, catchers: positioned off the real shore
    const jx = 40, jz0 = shore(jx);
    const jetty = new THREE.Mesh(new THREE.BoxGeometry(6, 0.5, 64), mat('#5c4a38')); jetty.position.set(jx, 1.7, jz0 - 30); scene.add(jetty);
    for (let i = 0; i < 12; i++) for (const s of [-1, 1]) {
      const p = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 6, 6), mat('#3e3226')); p.position.set(jx + s * 2.7, -1, jz0 - 2 - i * 5.4); scene.add(p);
    }
    const plan = new THREE.Mesh(new THREE.BoxGeometry(40, 1.2, 24), mat('#6a553f')); plan.position.set(112, 1.0, shore(112) + 8); scene.add(plan);
    for (const [x, z, ry] of [[49, jz0 - 34, 0.02], [31, jz0 - 40, -0.04], [-130, shore(-130) - 108, 1.1]]) {
      const c = makeCatcher(); c.position.set(x, -1.9, z); c.rotation.y = ry; scene.add(c);
    }

    // ---- people: workers, two boys, the foreman and the manager
    const workers = [];
    for (let i = 0; i < 9; i++) {
      const f = makeFigure({ coat: ['#2f2b28', '#3d3a36', '#4a3a2a', '#2a3038'][i % 4], hatType: R() < 0.5 ? 'cap' : 'hat', hat: '#1e1e1e', beard: R() < 0.6 });
      const x = -60 + R() * 170, z = layoutShore(x) + 12 + R() * 70;
      place(f.root, x, z, R() * 6);
      f.walkDir = R() < 0.5 ? 0 : R() * 6; f.speed = f.walkDir ? 0.8 + R() * 0.6 : 0; f.home = [x, z];
      workers.push(f);
    }
    const boys = [0, 1].map(i => {
      const f = makeFigure({ coat: i ? '#4a3a2e' : '#33302c', hatType: 'cap', hat: '#2a2622', beard: false, scale: 0.68 });
      place(f.root, -36 + i * 2.5, 252 + i, Math.PI * 0.2);
      return f;
    });
    let boysRun = -1;
    const foreman = makeFigure({ coat: '#2c2a28', hatType: 'hat', hat: '#1b1b1b', beard: true });
    place(foreman.root, -14, 214, 0.4);
    const sorlle = makeFigure({ coat: '#22252a', trousers: '#22252a', hatType: 'none', beard: false, skin: '#d4a98a' });
    place(sorlle.root, 9, 175.3, 0);
    sorlle.root.visible = false;

    // ---- the waterfall: wet rock over the step in the route, water and mist
    const s5 = path.named.fallTop, s6 = path.named.fallFoot;
    const mid = path.pointAt((s5 + s6) / 2), tan = path.tangentAt((s5 + s6) / 2);
    const across = new THREE.Vector3(tan.z, 0, -tan.x).normalize();
    const along = new THREE.Vector3(tan.x, 0, tan.z).normalize();
    const rockG = new THREE.PlaneGeometry(26, 26, 40, 40); rockG.rotateX(-Math.PI / 2);
    const rp = rockG.attributes.position;
    for (let i = 0; i < rp.count; i++) {
      const a = rp.getX(i), b = rp.getZ(i);
      const x = mid.x + across.x * a + along.x * b, z = mid.z + across.z * a + along.z * b;
      rp.setXYZ(i, x, H(x, z) + 0.35 + Math.abs(N.fbm(x * 0.4, z * 0.4, 3)) * 1.1, z);
    }
    rockG.computeVertexNormals();
    const wfRock = new THREE.Mesh(rockG, mat('#333638', { pbr: 'rock', repeat: 4, roughness: 0.22 }));
    wfRock.castShadow = true; wfRock.receiveShadow = true;
    scene.add(wfRock);
    const fallG = new THREE.PlaneGeometry(3, 1, 4, 30);
    const fp = fallG.attributes.position;
    for (let i = 0; i < fp.count; i++) {
      const a = fp.getX(i), v = fp.getY(i) + 0.5; // v: 0 bottom .. 1 top
      const s = lerp(s6 + 5, s5 - 4, v), p = path.pointAt(s);
      const x = p.x + across.x * (a + 2.4), z = p.z + across.z * (a + 2.4);
      fp.setXYZ(i, x, H(x, z) + 1.6, z);
    }
    const waterU = { uTime: { value: 0 } };
    const fall = new THREE.Mesh(fallG, new THREE.ShaderMaterial({ uniforms: waterU, vertexShader: waterVert, fragmentShader: waterFrag, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
    scene.add(fall);
    const mist = createWeather({ count: 500, area: [10, 8, 10], vel: [0, 0.8, 0], size: 0.25, color: '#e9f2f6', opacity: 0, sway: 1.2 });
    scene.add(mist.points);
    const mistAt = path.pointAt(s6 + 2).add(across.clone().multiplyScalar(2.4));
    mistAt.y = H(mistAt.x, mistAt.z) + 2;

    const update = (dt, t) => {
      land.update(dt, t);
      smoke.update(t);
      waterU.uTime.value = t;
      mist.update(t, mistAt);
      const dWater = ctx.rig.position.distanceTo(mistAt);
      mist.u.uOpacity.value = 0.35 * (1 - smooth(10, 40, dWater));
      for (const f of workers) {
        if (f.speed) {
          const k = Math.sin(t * 0.08 + f.walkDir) * 20;
          const [x, z] = toReal(f.home[0] + Math.cos(f.walkDir) * k, f.home[1] + Math.sin(f.walkDir) * k);
          f.root.position.set(x, H(x, z), z);
          f.root.rotation.y = Math.atan2(Math.cos(f.walkDir), Math.sin(f.walkDir)) + (Math.cos(t * 0.08 + f.walkDir) < 0 ? Math.PI : 0);
          pose(f, { walk: 1, phase: t * 5 + f.phase });
        } else pose(f, { t, look: Math.sin(t * 0.3 + f.phase) * 0.5 });
      }
      boys.forEach((b, i) => {
        if (boysRun >= 0) {
          const p = Math.min(1, boysRun / 5);
          const [x, z] = toReal(lerp(-36 + i * 2.5, -60 + i * 3, p), lerp(252 + i, 196 + i * 2, p));
          b.root.position.set(x, H(x, z), z);
          b.root.rotation.y = Math.atan2(-24, -56);
          pose(b, { walk: p < 1 ? 1.4 : 0, phase: t * 11 + i });
        } else pose(b, { t, look: Math.sin(t + i) * 0.4 });
      });
      if (boysRun >= 0) boysRun += dt;
      pose(foreman, { t, look: 0.3 });
      pose(sorlle, { t });
      audio_update(dWater);
    };
    let lastWaterLevel = -1;
    const audio_update = d => {
      const v = 0.9 * (1 - smooth(15, 80, d));
      if (Math.abs(v - lastWaterLevel) > 0.03) { ctx.audio.set({ surf: v }, 0.5); lastWaterLevel = v; }
    };

    async function run() {
      const { say, wait, animate, look, audio, ui } = ctx;
      audio.set({ sea: 0, wind: 0.4, howl: 0.15, pad: 0.55 });
      ui.map('land', 0.65);
      W.s = 0;
      look.set(0, -0.18);
      await wait(1);
      await say('20 May 1916, a little before seven in the morning. Twenty-eight hours on the move.');
      await say('Far below, a bay. Shackleton reckons it must be Husvik or Stromness. If it is, the whistle that calls the men to work blows at seven.');
      await ctx.prompt({
        text: 'Stand still, and listen', mode: 'hold', hold: 3, timeout: 18,
        hint: 'Hold Space, or press and hold the button',
        onProgress: (p, holding) => { if (holding) audio.set({ wind: 0.4 * (1 - p), howl: 0.15 * (1 - p), pad: 0.55 * (1 - p) }, 0.6); },
      });
      audio.set({ wind: 0.05, howl: 0, pad: 0.1 }, 1);
      await wait(1.2);
      audio.whistle();
      ui.caption('');
      await wait(2.5);
      await say('Faint and clear across the snow: the steam whistle at Stromness.');
      await say('It is the first sound made by other men that they have heard since December 1914, when the <em>Endurance</em> sailed from South Georgia.');
      audio.set({ wind: 0.35, howl: 0.1, pad: 0.6 }, 4);
      await say('There are a few more hours of ice and rock between them and the station.');

      // ---- the waterfall
      await land.cutTo(s5 - 60, CLEAR, 'Early afternoon · the last descent');
      ui.map('land', 0.82);
      audio.set({ wind: 0.25, howl: 0, pad: 0.5 }, 2);
      await land.walkTo(s5 - 1.5, 14, ease.out);
      await say('The stream they are following drops over a cliff. The only way down is through the waterfall, about thirty feet of it.');
      await say('You tie the rope round a boulder. Shackleton goes first; then you, through ice-cold water.');
      const top = path.pointAt(s5 - 1.5), bottom = path.pointAt(s6 + 3);
      W.companions = false;
      W.override = rig => { rig.rotation.set(0, W.yaw, 0); };
      const setDown = p => {
        const x = lerp(top.x, bottom.x, p) + along.x * 1.4 * Math.sin(p * Math.PI), z = lerp(top.z, bottom.z, p) + along.z * 1.4 * Math.sin(p * Math.PI);
        const g = Math.max(H(x, z), lerp(H(top.x, top.z), H(bottom.x, bottom.z), p));
        ctx.rig.position.set(x, g + 1.55, z);
      };
      setDown(0);
      look.set(0, -0.3);
      let lp = 0;
      await ctx.prompt({
        text: 'Lower yourself down the rope', mode: 'hold', hold: 7, timeout: 20,
        hint: 'Hold to pay out the rope hand over hand',
        onProgress: (p, holding, dt) => {
          lp += (p - lp) * Math.min(1, dt * 4);
          setDown(lp);
          ctx.post?.splash(0.35 + Math.sin(lp * Math.PI) * 0.55);
          if (holding) ctx.shake(0.008);
        },
      });
      W.s = s6 + 3;
      W.override = null; W.companions = true;
      look.set(0, -0.05);
      await say('Soaked and freezing, you leave the rope hanging from the rock. It is the last of your gear.');

      // ---- into the station (cut: the valley runs on for a mile or so)
      await land.cutTo(path.legs[2].s0, CLEAR, 'Stromness whaling station');

      // ---- into the station
      animate(48, p => ui.map('land', lerp(0.85, 1, p)), x => x);
      const walkIn = land.walkTo(path.ctrl[path.ctrl.length - 2], 40);
      await say('Their beards are long and matted, faces black with soot from the blubber stove, clothes worn to rags. They have not washed in months.');
      await wait(2);
      boysRun = 0;
      await say('Two small boys see them coming and run.');
      await say('An old man stares at them and hurries off. A foreman agrees to take them to the manager, Thoralf Sørlle, who knew Shackleton when the <em>Endurance</em> called here in 1914.');
      await wait(3);
      await walkIn;
      sorlle.root.visible = true;
      await land.walkTo(path.length - 2, 6, ease.out);
      { // Shackleton and Crean step up either side of you, facing the door
        const p = path.pointAt(W.s), t = path.tangentAt(W.s), side = new THREE.Vector3(t.z, 0, -t.x).normalize();
        W.companions = false; W.fixedCompanions = true;
        [[land.shack, 1.0, 0.6], [land.crean, -1.1, 0.2]].forEach(([f, k, fw]) => {
          const x = p.x + side.x * k + t.x * fw, z = p.z + side.z * k + t.z * fw;
          f.root.position.set(x, H(x, z), z);
          f.root.rotation.y = Math.atan2(t.x, t.z);
          pose(f, {});
        });
      }
      await say('The door of the villa opens.');
      await say('As the story is usually told, Sørlle stared at the three of them and said: <em>“Who the hell are you?”</em>', 6);
      await say('<em>“My name is Shackleton.”</em>', 5);
      await say('In one old whaler\'s telling, Sørlle turned away and wept.', 6);
      await wait(2);
    }

    return { scene, update, run };
  },
};
