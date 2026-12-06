import * as THREE from 'three';
import { createSea } from './sea.js';
import { PRESETS } from '../world/env.js';
import { makeNoise, smooth, lerp, rng } from '../world/noise.js';
import { snowPalette, terrace, realGround, createTerrainSet, shoreLine } from '../world/terrain.js';
import { loadDem, makeFrame } from '../world/dem.js';
import { makeRock, makeBird, mat } from '../world/props.js';
import { ease } from '../core/director.js';

// The landing on the real map (Copernicus GLO-30 heightmap): Cave Cove, on
// the south side of the mouth of King Haakon Bay (position from OpenStreetMap).
// Origin 740 m north of the cove, in the bay mouth, +z pointing south into it,
// so the boat's course (+z) runs straight in. The cove's shingle beach is finer
// than the 30 m heightmap, which has steep ground right to the water there,
// so a beach is shaped at the landing.
const ORIGIN = { lat: -54.1853 + 740 / 111132, lon: -37.4072, bearing: 180 };

export default {
  title: 'South Georgia',
  preload: () => loadDem('south-georgia'),
  date: '8–10 May 1916',
  create(ctx, dem) {
    const sea = createSea(ctx, {
      env: PRESETS.grayMorning, amp: 0.6, foam: 0.6, heading: 0, x: 0, z: 0, speed: 3.2, reef: 0.3, heel: 0.07, spray: 0.4,
      crew: [['mccarthy', 0.25, 0.62, false], ['crean', 0.42, 0.1, true], ['shackleton', 0.38, 0.28, false, 'well']],
    });
    const { scene, st, ocean, crew, env, boat } = sea;

    // ---- the south-west coast: black cliffs, glaciers, peaks behind; a cove behind a reef.
    // The procedural coast below is only the fallback if the heightmap is missing.
    const N = makeNoise(42);
    const shore = x => 700 + 62 * Math.exp(-((x / 42) ** 2)) + 14 * N.n(x * 0.008, 1) - 40 * smooth(300, 900, Math.abs(x)) * N.n(x * 0.002, 5);
    const height = (x, z) => {
      const z0 = shore(x), dz = z - z0, ax = Math.abs(x);
      if (dz < 0) return Math.max(dz * 0.4, -30) - 1.5;
      const cove = Math.exp(-((x / 34) ** 2));
      const beach = Math.min(dz * 0.12, 3) * cove;
      const cliffH = 60 + 90 * N.ridged(x * 0.004, z * 0.004 + 3, 4);
      const cliff = terrace(smooth(lerp(2, 30, cove), lerp(30, 90, cove), dz) * cliffH, 14, 0.5);
      const range = smooth(150, 900, dz) * (500 + 700 * N.ridged(x * 0.0016 + 2, z * 0.0016, 6)) * smooth(1500, 1100, ax);
      return beach + cliff + range + N.fbm(x * 0.05, z * 0.05, 3) * 1.2;
    };
    const frame = makeFrame(dem, ORIGIN, height);
    const raw = realGround(frame, N, 1.5);
    const shoreRaw = shoreLine(raw, { x0: -200, x1: 200, zFrom: 0, zTo: 1500 });
    const ground = !dem ? raw : (x, z) => {
      const g = raw(x, z), dz = z - shoreRaw(x);
      const m = (1 - smooth(35, 110, Math.abs(x))) * (1 - smooth(30, 55, dz)) * smooth(-40, -10, dz);
      if (m <= 0) return g;
      const beach = dz < 0 ? Math.max(dz * 0.5, -6) - 0.5 : Math.min(dz * 0.12, 3) + smooth(20, 45, dz) * 6;
      return lerp(g, beach, m);
    };
    const shoreAt = dem ? shoreLine(ground, { x0: -200, x1: 200, zFrom: 0, zTo: 1500 }) : shoreRaw;
    const zLand = shoreAt(0) - 22; // where the boat grounds, just short of the waterline
    const terrainSet = createTerrainSet(scene, { frame, height: ground, colorAt: snowPalette(N, { beachTop: 3.5 }), size: 3000, seg: 300 });
    terrainSet.recenter(0, shoreAt(0) + 1200);

    // reef across the cove mouth, with surf
    const R = rng(9);
    const surf = [];
    for (let i = 0; i < 26; i++) {
      let x = (R() - 0.5) * 200;
      if (Math.abs(x) < 14) x = Math.sign(x || 1) * (14 + R() * 10);
      const z = shoreAt(x) - 92 + R() * 30;
      const r = makeRock(500 + i, 2 + R() * 4, '#2a2826');
      r.position.set(x, -0.8 - R(), z);
      scene.add(r);
      const s = new THREE.Mesh(new THREE.RingGeometry(2.5, 6 + R() * 3, 12).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#e9f0f2', transparent: true, opacity: 0, depthWrite: false }));
      s.position.set(x, 0.1, z);
      scene.add(s);
      surf.push({ s, ph: R() * 6 });
    }

    // drifting kelp
    const kelp = [];
    const kMat = mat('#4a3b1c');
    for (let i = 0; i < 40; i++) {
      const g = new THREE.Group();
      for (let j = 0; j < 5; j++) {
        const b = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.04, 2.5 + R() * 3), kMat);
        b.rotation.y = R() * 3; b.position.set((R() - 0.5) * 1.5, 0, (R() - 0.5) * 1.5);
        g.add(b);
      }
      let x = (R() - 0.5) * 60;
      if (Math.abs(x) < 3) x += 5;
      g.position.set(x, 0, 60 + R() * 260);
      scene.add(g);
      kelp.push(g);
    }
    // two shags heading for land
    const shags = [makeBird({ span: 1.1, body: '#202326', wing: '#16181a', scale: 1 }), makeBird({ span: 1.1, body: '#202326', wing: '#16181a', scale: 1 })];
    shags.forEach(b => { b.group.visible = false; scene.add(b.group); });
    let shagT = -1;

    const update = (dt, t) => {
      sea.update(dt, t);
      for (const k of kelp) k.position.y = ocean.heightAt(k.position.x, k.position.z, t) + 0.02;
      for (const s of surf) s.s.material.opacity = Math.max(0, Math.sin(t * 0.9 + s.ph)) * 0.55;
      if (shagT >= 0) {
        shagT += dt;
        shags.forEach((b, i) => {
          b.group.visible = true;
          b.group.position.set(st.x + (i ? 3 : -2), st.y + 9 + i, st.z - 40 + shagT * 14 + i * 2);
          b.flap(t + i, 1);
        });
        if (shagT > 9) { shagT = -1; shags.forEach(b => { b.group.visible = false; }); }
      }
    };

    async function run() {
      const { say, wait, animate, look, audio, ui, director } = ctx;
      audio.set({ sea: 0.7, surf: 0, wind: 0.55, howl: 0.2, pad: 0.45 });
      ui.map('sea', 0.75);
      look.set(-0.2, 0.02);
      animate(60, p => ui.map('sea', lerp(0.75, 0.93, p)), ease.linear);
      await wait(1);
      await say('8 May 1916. Fourteen days out from Elephant Island.');
      await say('The water is nearly gone. One cask took in sea water during the launch, and what is left is brackish. Thirst swells their tongues.');
      await say('You have had only a few sights of the sun. If your reckoning is a little out, the boat will pass South Georgia in the murk and be lost.');
      await say('Strands of kelp drift by.');
      shagT = 0;
      await say('Then two shags fly over, heading the same way. They never stray far from land.');
      env.to(PRESETS.coast, 14, director);
      await wait(4);
      await say('Just after noon Tim McCarthy, in the bow, shouts:');
      ui.caption('<em>“Land!”</em>');
      await wait(2.5);
      await say('Through a gap in the cloud: black cliffs streaked with snow, dead ahead. South Georgia.');
      await say('It is too late in the day to look for a landing on an unknown coast with reefs. They stand off for the night.');

      // ---- the hurricane
      audio.set({ wind: 1, howl: 1, sea: 1 }, 4);
      env.to(PRESETS.storm, 6, director);
      animate(6, p => { ocean.setAmp(lerp(0.6, 1.15, p)); st.speed = lerp(3.2, 0.8, p); st.heading = lerp(0, -0.9, p); st.sprayAmt = lerp(0.4, 1, p); });
      await say('By morning the wind has risen to a hurricane, driving them towards the cliffs. For hours they claw off a lee shore.');
      await say('The <em>Caird</em> survives it. Shackleton later learned that a 500-ton steamer had foundered in the same storm.');
      await wait(3);

      // ---- landing (cut)
      await ctx.fade(1, 1.2);
      st.x = 0; st.z = zLand - 180; st.heading = 0; st.speed = 0; st.sprayAmt = 0.3;
      ocean.setAmp(0.42);
      env.apply(PRESETS.coast);
      audio.set({ wind: 0.35, howl: 0.1, sea: 0.6, surf: 0.8 }, 2);
      look.set(-0.15, 0.06);
      ui.caption('');
      await ctx.fade(0, 1.5);
      await say('10 May. The wind drops. Shackleton takes her in.');
      animate(32, p => { st.z = lerp(zLand - 180, zLand, p); ui.map('sea', lerp(0.93, 1, p)); }, ease.inOut);
      await say('Through a narrow gap in the reef, surf breaking either side, into a small cove at the mouth of King Haakon Bay.');
      await say('As they ground on the shingle, Shackleton hears a gurgling: a stream of fresh water running down the beach. They drink, lying flat on the stones.');
      await say('Eight hundred nautical miles in an open boat, in a little over two weeks.');
      await say('But this is the uninhabited side of the island. The whaling stations lie on the north coast, beyond mountains no one has ever crossed.');
      await say('McNish and Vincent are too weak to go on, and the <em>Caird</em> too battered to sail round. Three men will have to walk.');
      await wait(2);
    }

    return { scene, update, run };
  },
};
