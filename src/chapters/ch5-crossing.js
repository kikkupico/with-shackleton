import * as THREE from 'three';
import { createLand } from './land.js';
import { PRESETS, mixPreset } from '../world/env.js';
import { makeNoise, lerp } from '../world/noise.js';
import { snowPalette } from '../world/terrain.js';
import { loadDem, makeFrame } from '../world/dem.js';
import { makeUpturnedBoat, makeFigure, pose, CREW } from '../world/props.js';
import { ease } from '../core/director.js';

// The route on the real map (Copernicus GLO-30 heightmap; landmark positions
// from OpenStreetMap). Each leg is a stretch the chapter walks; the story cuts
// across the kilometres between them.
//   Peggotty Camp: the beach just east of Peggotty Bluff, head of King Haakon Bay
//   Fog: setting out east from Shackleton Gap, above Possession Bay
//   Dusk and the slide: a traverse to a point just below the crest of the
//     Trident, then the fall line north-east, which the heightmap gives as a
//     steady 25–35° slope dropping about 330 m (~1,100 ft): the actual line
//     of the slide is not recorded, so this is the likeliest slope there
//   Night: on down the snowfield towards the Crean Glacier
const LEGS = [
  [[-54.1466, -37.2829, { name: 'camp' }], [-54.14566, -37.28198], [-54.14473, -37.28106], [-54.14348, -37.27983]],
  [[-54.1325, -37.1971], [-54.13261, -37.19496], [-54.13274, -37.19252]],
  [
    [-54.17627, -37.08054], [-54.17643, -37.07982], [-54.17658, -37.0791, { name: 'top' }],
    [-54.17588, -37.07889], [-54.17524, -37.07832], [-54.17465, -37.07762], [-54.17413, -37.07678],
    [-54.17364, -37.0759], [-54.1734, -37.07475], [-54.17303, -37.07372, { name: 'bottom' }],
    [-54.1726, -37.07273], [-54.17235, -37.0716], [-54.17236, -37.07037], [-54.17236, -37.06915],
    [-54.17233, -37.06792], [-54.17201, -37.06684], [-54.17148, -37.06604],
  ],
];
const ORIGIN = { lat: -54.17658, lon: -37.0791 }; // the top of the slide

export default {
  title: 'The Crossing',
  date: '19–20 May 1916',
  preload: () => loadDem('south-georgia'),
  create(ctx, dem) {
    const N = makeNoise(77);
    // Without the heightmap: generic mountains, so the chapter still plays.
    const frame = makeFrame(dem, ORIGIN, (x, z) => 60 + N.ridged(x * 0.0015, z * 0.0015, 5) * 500);
    // Thinner air than the presets' coastal haze, so the real peaks show.
    const NIGHT = { ...PRESETS.moonNight, fogDensity: 0.00045 };
    const DUSK = { ...PRESETS.dusk, fogDensity: 0.0005 };
    const land = createLand(ctx, {
      env: NIGHT, frame, legs: LEGS.map(l => frame.points(l)), N, seed: 55,
      palette: snowPalette(N, { beachTop: 3 }), seaAmp: 0.15, inner: 5, outer: 40,
    });
    const { scene, W, path, height, env, snow } = land;

    // Peggotty Camp: the Caird upturned above the beach, three men left behind.
    // The beach here is barely above the tide line, so each is put on the
    // nearest ground at least `minH` metres up (searching outward in rings).
    const dryNear = (x, z, minH, maxR = 80) => {
      if (height(x, z) >= minH) return [x, z];
      for (let r = 3; r <= maxR; r += 3) {
        for (let a = 0; a < 12; a++) {
          const px = x + Math.cos(a / 12 * Math.PI * 2) * r, pz = z + Math.sin(a / 12 * Math.PI * 2) * r;
          if (height(px, pz) >= minH) return [px, pz];
        }
      }
      return [x, z];
    };
    const camp = new THREE.Group();
    let cx, cz;
    {
      const p0 = path.pointAt(0), t0 = path.tangentAt(0);
      [cx, cz] = dryNear(p0.x + t0.z * -9 - t0.x * 8, p0.z + t0.x * 9 - t0.z * 8, 2);
    }
    camp.position.set(cx, height(cx, cz), cz);
    const hull = makeUpturnedBoat({ L: 6.9, B: 1.85, D: 0.85 });
    hull.position.y = 0.95; hull.rotation.y = 0.4;
    camp.add(hull);
    scene.add(camp);
    const stay = ['mcnish', 'mccarthy', 'vincent'].map((k, i) => {
      const f = makeFigure(CREW[k]);
      const [x, z] = dryNear(cx + 4 + i * 1.6, cz + 3 + (i % 2), 1.5, 30);
      f.root.position.set(x, height(x, z), z);
      f.root.rotation.y = 0.6;
      scene.add(f.root);
      return f;
    });

    const update = (dt, t) => {
      land.update(dt, t);
      stay.forEach((f, i) => pose(f, { wave: i !== 1 ? 1 : 0, t: t + i * 2 }));
    };

    const sTop = path.named.top, sBot = path.named.bottom;

    async function run() {
      const { say, wait, animate, look, audio, ui, director } = ctx;
      audio.set({ sea: 0, surf: 0.35, wind: 0.35, howl: 0.15, pad: 0.6 });
      ui.map('land', 0);
      W.s = 0;
      { // turn to look back at the camp and the three men staying behind
        const t0 = path.tangentAt(0), p0 = path.pointAt(0);
        W.yaw = Math.atan2(t0.x, t0.z) + Math.PI;
        look.set(Math.atan2(cx + 3 - p0.x, cz - p0.z) - Math.atan2(t0.x, t0.z), 0.02);
      }
      await wait(1);
      await say('Peggotty Camp, King Haakon Bay. 19 May 1916, three in the morning, under a full moon.');
      await say('McNish, McCarthy and Vincent will wait here under the upturned <em>Caird</em>.');
      await say('Three will go: Shackleton, Crean, and you. No tent, no sleeping bags. Three days\' food, a Primus, about fifty feet of rope and a carpenter\'s adze for an ice axe.');
      await say('McNish has driven brass screws from the boat through the soles of your boots, for grip.');
      await say('No one has ever crossed the interior of South Georgia. There is no map of it.');
      await ctx.prompt({ text: 'Set out across the island', mode: 'tap', timeout: 20 });
      look.normalize();
      animate(6, p => { look.tYaw = lerp(look.tYaw, 0, p * 0.4); });
      audio.set({ surf: 0 }, 10);
      walkAndMap(0, 120, 46, 0, 0.12);
      await say('Across the flats at the head of the bay and up towards the snow, which crunches under the screws. Behind you the bay lies silver in the moonlight.');
      await say('Shackleton leads. Crean is roped between you. Navigation is yours: a compass, and a few rough outlines of the coast.');
      await wait(10);

      // ---- day, fog
      await land.cutTo(path.legs[1].s0 + 10, PRESETS.fogDay, 'Morning · the fog comes in');
      audio.set({ wind: 0.4, howl: 0.05, pad: 0.4 }, 2);
      snow.u.uOpacity.value = 0.25;
      walkAndMap(W.s, W.s + 110, 45, 0.18, 0.32);
      await say('Fog boils up from the sea and swallows everything. You rope up and walk on by compass, Shackleton breaking trail.');
      await say('A great frozen lake opens below them, and they head down to cross it. It turns out to be an inlet of the sea. They climb back up.');
      await say('Twice more they toil up to a gap in the ridge, only to look down a sheer drop, and turn back.');
      await wait(8);

      // ---- dusk on the ridge
      await land.cutTo(sTop - 70, DUSK, 'Late afternoon · high on the third ridge');
      snow.u.uOpacity.value = 0.1;
      audio.set({ wind: 0.75, howl: 0.5, pad: 0.55 }, 3);
      walkAndMap(W.s, sTop, 26, 0.4, 0.45, ease.out);
      await say('Night is coming. Fog is filling the valley behind. Up here, without shelter, they would freeze.');
      await say('Below, a long slope falls away into darkness. Nobody knows how far it goes, or what is at the bottom.');
      await say('Shackleton decides. They coil the rope into mats, sit one behind another, each man locking his arms round the man in front.');
      land.walkTo(W.s, 0.01); // stop any walk still in progress
      W.seated = 1;
      look.set(0, -0.08);
      await say('Shackleton in front. You behind him. Crean behind you.', 4);
      let sp = 0, ps = sTop;
      await ctx.prompt({
        text: 'Push off, and slide', mode: 'hold', hold: 14, timeout: 26,
        hint: 'Hold to keep sliding',
        onProgress: (p, holding, dt) => {
          const target = lerp(sTop, sBot, ease.inOut(p));
          W.s += (target - W.s) * Math.min(1, dt * 3);
          sp = Math.abs(W.s - ps) / Math.max(dt, 1e-4); ps = W.s;
          const v = Math.min(1, sp / 45);
          audio.slide(v);
          look.fov = 70 + v * 18;
          ctx.shake(v * 0.03);
          snow.u.uOpacity.value = 0.1 + v * 0.5;
          ui.map('land', lerp(0.45, 0.55, p));
        },
      });
      await animate(1.2, p => { W.s = lerp(W.s, sBot + 4, p); });
      audio.slide(0); look.fov = 70; snow.u.uOpacity.value = 0.05;
      ctx.shake(0.15);
      audio.splash(0.6);
      await say('You hurtle down into the dark and come to rest in a soft bank of snow, far below. By their own reckoning, about 1,500 feet in two or three minutes.');
      W.seated = 0;
      await say('You stand up, all three of you, and shake hands.');

      // ---- night walk
      await land.cutTo(sBot + 20, NIGHT, 'Night · the moon rises');
      audio.set({ wind: 0.3, howl: 0.1, pad: 0.6 }, 2);
      walkAndMap(W.s, W.s + 110, 40, 0.55, 0.62);
      await say('The moon comes up and lights the way. On through the night, with only short halts for hoosh.');
      await say('Somewhere past midnight, huddled in the snow for a rest, Crean and you fall asleep.');
      await ctx.fade(1, 2.5);
      await say('Shackleton stays awake. After five minutes he shakes you both awake, and tells you that you have slept for half an hour.', 7);
      await ctx.fade(0, 2);
      await say('He feared that out here, sleep could slide into death.');
      await wait(3);
    }

    function walkAndMap(s0, s1, secs, m0, m1, ez) {
      W.s = s0;
      ctx.animate(secs, p => ctx.ui.map('land', lerp(m0, m1, p)), x => x);
      return land.walkTo(s1, secs, ez);
    }

    return { scene, update, run };
  },
};
