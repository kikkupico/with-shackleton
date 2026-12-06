import * as THREE from 'three';
import { createSea } from './sea.js';
import { PRESETS } from '../world/env.js';
import { makeNoise, smooth, lerp, rng } from '../world/noise.js';
import { snowPalette, terrace, realGround, createTerrainSet, shoreLine } from '../world/terrain.js';
import { loadDem, makeFrame } from '../world/dem.js';
import { makeFigure, pose, makeUpturnedBoat, makeIceberg, makeRock, makeFloe } from '../world/props.js';
import { createSmoke } from '../world/weather.js';

// Point Wild on the real map (Copernicus GLO-30 heightmap; position from
// OpenStreetMap): the north coast of Elephant Island, on the cove just west of
// the cape. Origin 75 m off the shore, +z pointing south at the beach, so
// casting off (-z) heads north into open water. The spit itself, a few metres
// high and some 40 m wide, is finer than the 30 m heightmap, which has steep
// ground right to the water there; a shingle beach is shaped around the camp.
const ORIGIN = { lat: -61.0978 + 75 / 111132, lon: -54.8654, bearing: 180 };

export default {
  title: 'Point Wild',
  // Also start fetching South Georgia (chapters 4–6) in the background.
  preload: () => { loadDem('south-georgia').catch(() => {}); return loadDem('elephant-island'); },
  date: 'Elephant Island · 24 April 1916',
  create(ctx, dem) {
    const sea = createSea(ctx, {
      env: PRESETS.overcast, amp: 0.3, foam: 0.3, heading: Math.PI, x: 0, z: -8, speed: 0, reef: 0, heel: 0.02,
      crew: [['shackleton', 0.4, -0.42, false], ['crean', 0.42, 0.1, true], ['mccarthy', 0.3, 0.5, true], ['mcnish', 0.15, 0.74, true], ['vincent', 0.1, -0.15, true]],
    });
    const { scene, st, ocean, crew } = sea;

    // ---- Elephant Island: shingle spit under black cliffs.
    // The procedural island below is only the fallback if the heightmap is missing.
    const N = makeNoise(11);
    const shore = x => 35 - 60 * smooth(80, 170, Math.abs(x)) + N.n(x * 0.012, 3) * 6;
    const glacierK = (x, z) => smooth(-380, -320, x) * smooth(-150, -210, x) * smooth(-30, 10, z - shore(x));
    const height = (x, z) => {
      const ax = Math.abs(x), z0 = shore(x), dz = z - z0;
      const edge = smooth(640, 430, ax) * smooth(1180, 950, z);
      if (dz < 0) return Math.max(dz * 0.5, -25) - 1.5;
      const cliffStart = lerp(80, 3, smooth(90, 170, ax));
      const beach = Math.min(dz * 0.09, 2.8);
      const ridge = 70 + 170 * N.ridged(x * 0.003 + 5, z * 0.004, 5) + 60 * N.fbm(x * 0.009, z * 0.012, 3);
      const cliff = terrace(smooth(cliffStart, cliffStart + 130 + 50 * N.n(x * 0.01, 9), dz) * ridge, 16 + 6 * N.n(x * 0.02, 4), 0.65);
      const inland = Math.max(0, smooth(80, 500, dz) * 260 * N.fbm(x * 0.002 + 1, z * 0.002, 4));
      let h = beach + cliff + inland + N.fbm(x * 0.06, z * 0.06, 3) * 1.4;
      const gk = glacierK(x, z);
      if (gk > 0) {
        const gh = Math.min(dz * 0.7, 24) + smooth(0, 420, dz) * 240 + N.fbm(x * 0.02, z * 0.02, 2) * 3;
        h = lerp(h, gh, gk);
      }
      return h * edge - (1 - edge) * 20;
    };
    const frame = makeFrame(dem, ORIGIN, height);
    const raw = realGround(frame, N, 1.2);
    const coastRaw = shoreLine(raw, { x0: -400, x1: 400, zFrom: -150, zTo: 400 });
    const ground = !dem ? raw : (x, z) => {
      const g = raw(x, z), dz = z - coastRaw(x);
      const m = (1 - smooth(50, 140, Math.abs(x + 4))) * (1 - smooth(26, 50, dz)) * smooth(-40, -10, dz);
      if (m <= 0) return g;
      const beach = dz < 0 ? Math.max(dz * 0.5, -6) - 0.5 : Math.min(dz * 0.09, 2.8) + smooth(18, 40, dz) * 6;
      return lerp(g, beach, m);
    };
    const coast = dem ? shoreLine(ground, { x0: -400, x1: 400, zFrom: -150, zTo: 400 }) : coastRaw;
    const terrainSet = createTerrainSet(scene, {
      frame, height: ground, colorAt: snowPalette(N, { glacier: dem ? null : glacierK, beachTop: 4 }), size: 3000, seg: 360,
    });
    terrainSet.recenter(0, 700);

    // ---- the camp: two upturned boats on stone walls, a thread of blubber smoke
    const hutX = -28, hutZ = coast(-28) + (dem ? 21 : 34), hutY = ground(hutX, hutZ);
    const hut = new THREE.Group();
    hut.position.set(hutX, hutY, hutZ);
    for (const dx of [-1.0, 1.0]) { const b = makeUpturnedBoat(); b.position.set(dx, 1.35, 0); hut.add(b); }
    const R = rng(3);
    for (let i = 0; i < 26; i++) {
      const a = (i / 26) * Math.PI * 2;
      const r = makeRock(100 + i, 0.35 + R() * 0.2, '#47433f');
      r.position.set(Math.cos(a) * 2.3, 0.3, Math.sin(a) * 3.6);
      hut.add(r);
    }
    scene.add(hut);
    const smoke = createSmoke([[hutX + 0.5, hutY + 2.4, hutZ - 1.5]], { perSource: 30, color: '#6e6a66', opacity: 0.28, wind: [1, 0, -0.4], scale: 0.35 });
    scene.add(smoke.points);

    // ---- the twenty-two on the beach
    const coats = ['#7a7258', '#5d5647', '#3f4552', '#6b5f4a', '#4e4a44', '#7b745f', '#3a3f48', '#655a48'];
    const men = [];
    for (let i = 0; i < 22; i++) {
      const x = -20 + R() * 46 + (i % 2 ? 4 : 0), z = coast(x) + 4 + R() * 12;
      const f = makeFigure({ coat: coats[i % coats.length], hat: R() < 0.5 ? '#2a2a2e' : '#4b4237', hatType: R() < 0.6 ? 'balaclava' : 'cap', beard: R() < 0.8 });
      f.root.position.set(x, ground(x, z), z);
      f.root.rotation.y = Math.PI + (R() - 0.5) * 0.6; // facing the sea (-z)
      f.waves = R() < 0.75; f.wavePhase = R() * 6;
      scene.add(f.root);
      men.push(f);
    }

    // ---- sea stacks, icebergs and loose pack ice
    const stacks = [[48, -4, 9], [-62, 18, 7], [95, -40, 14], [-130, -55, 12]];
    for (const [x, z, s] of stacks) {
      if (ground(x, z) > -2) continue; // on the real coast, skip any that land ashore
      const r = makeRock(x * 7 + z, s, '#2e2b29'); r.position.set(x, -s * 0.2, z); r.scale.y *= 1.8; scene.add(r);
    }
    const bergs = [[-220, -260, 26, 'tabular'], [320, -520, 40, 'tabular'], [-540, -820, 60, 'tabular'], [130, -900, 30, 'pinnacle'], [-70, -430, 12, 'pinnacle'], [600, -200, 34, 'tabular']];
    for (const [x, z, s, k] of bergs) {
      if (ground(x, z) > -2) continue;
      const b = makeIceberg(Math.abs(x + z) + 1, s, k); b.position.set(x, -s * 0.15, z); scene.add(b);
    }
    const floes = [];
    for (let i = 0; i < 46; i++) {
      let x = (R() - 0.5) * 420, z = -30 - R() * 520;
      if (Math.abs(x) < 9) x += Math.sign(x || 1) * 12;
      if (ground(x, z) > -1) continue;
      const f = makeFloe(200 + i, 1.5 + R() * 5);
      f.position.set(x, 0, z);
      f.rotation.y = R() * 6;
      scene.add(f);
      floes.push(f);
    }

    const baseUpdate = sea.update;
    const update = (dt, t) => {
      baseUpdate(dt, t);
      smoke.update(t);
      for (const f of men) pose(f, { wave: f.waves ? 1 : 0, t: t + f.wavePhase, look: Math.sin(t * 0.2 + f.wavePhase) * 0.2 });
      for (const f of floes) {
        f.position.y = ocean.heightAt(f.position.x, f.position.z, t) - 0.05;
      }
    };

    crew.crean.look = 0.4;

    async function run() {
      const { say, wait, animate, look, audio, ui } = ctx;
      audio.set({ sea: 0.4, surf: 0.7, wind: 0.28, howl: 0, pad: 0.55 });
      ui.map('sea', 0);
      look.set(Math.PI, 0.06); // looking back over the stern at the beach
      await wait(1.2);
      await say('Point Wild, Elephant Island. Monday, 24 April 1916.');
      await say('Five months ago the <em>Endurance</em> was crushed in the Weddell Sea ice. Twenty-eight men reached this spit of shingle, their first solid ground in 497 days.');
      await say('Twenty-two of them will stay here, sheltering under two upturned boats, with Frank Wild in command.');
      await say('Six will sail for help: Shackleton, Crean, McNish, McCarthy, Vincent, and you, Frank Worsley, the navigator.');
      await say('<em>Drag to look around.</em> The men on the beach are waving you off.', 5);
      await ctx.prompt({ text: 'Cast off from Point Wild', mode: 'tap', count: 1, timeout: 25 });
      ctx.clear();
      animate(10, p => { st.speed = 3.0 * p; });
      audio.set({ surf: 0.25 }, 8);
      await say('The <em>James Caird</em> is a 22½-foot whaler. McNish has decked her over with canvas, box lids and sledge runners, and she rides low with a ballast of beach stones.');
      await say('Cheers carry thinly across the water, then only the wind.');
      look.normalize();
      animate(7, p => { look.tYaw = lerp(look.tYaw, -0.2, p * 0.25); look.tPitch = lerp(look.tPitch, 0, p * 0.2); });
      animate(30, p => ui.map('sea', p * 0.04), t => t);
      await say('Ahead lies some 800 nautical miles of the Southern Ocean, the stormiest water on Earth.');
      await say('Beyond it, South Georgia, where Norwegian whalers work. Miss the island, and there is nothing past it but the open Atlantic.');
      animate(6, p => { ocean.setAmp(0.3 + p * 0.25); });
      await say('You will steer by dead reckoning, and by the sun, whenever it shows.');
      await wait(3);
    }

    return { scene, update, run };
  },
};
