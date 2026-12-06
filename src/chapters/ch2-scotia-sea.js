import * as THREE from 'three';
import { createSea } from './sea.js';
import { PRESETS, mixPreset } from '../world/env.js';
import { makeIceberg } from '../world/props.js';
import { lerp } from '../world/noise.js';

export default {
  title: 'The Scotia Sea',
  date: 'Late April – early May 1916',
  create(ctx) {
    const sea = createSea(ctx, {
      env: PRESETS.storm, amp: 0.95, foam: 0.85, heading: 0.6, speed: 2.6, reef: 0.45, heel: 0.1, spray: 1,
      crew: [['crean', 0.42, 0.08, true], ['mccarthy', 0.15, 0.66, true], ['shackleton', 0.38, 0.28, false, 'well']],
      precip: { count: 2500, area: [50, 26, 50], vel: [4, -3.5, 2], size: 0.1, color: '#eef3f6', opacity: 0.0, sway: 0.3 },
    });
    const { scene, st, ocean, crew, env, boat, precip } = sea;
    sea.addAlbatross(24, 7, 0.16);

    for (const [x, z, s] of [[-500, 700, 38], [700, 1100, 55]]) {
      const b = makeIceberg(Math.abs(x) + 5, s, 'tabular'); b.position.set(x, -s * 0.15, z); scene.add(b);
    }

    crew.shackleton.armsFwd = 0.9;

    async function run() {
      const { say, wait, animate, look, audio, ui, director } = ctx;
      audio.set({ sea: 0.9, surf: 0, wind: 0.85, howl: 0.6, pad: 0.4 });
      ui.map('sea', 0.06);
      look.set(-0.2, 0.02);
      animate(170, p => ui.map('sea', lerp(0.06, 0.6, p)), t => t);
      await wait(1);
      await say('Day after day of gales out of the south-west. Great grey-backed seas, the old sailors\' Cape Horn rollers, march past the boat.');
      await say('Watches of four hours: one man at the tiller, one at the sails, one bailing. The rest crawl below the canvas into sodden reindeer-skin sleeping bags that are shedding their hair.');
      await say('Everything is wet. Hands are cracked and frostbitten. Twice a day, if the Primus will stay lit, there is hot hoosh.');
      animate(6, p => { precip.u.uOpacity.value = 0.35 * p; });
      await say('The sun rarely shows. Without it, you are navigating by guesswork.');

      // ---- the sextant sight
      const sun = mixPreset(PRESETS.storm, PRESETS.sunbreak, 1);
      env.to(sun, 6, director);
      animate(5, p => { precip.u.uOpacity.value = 0.35 * (1 - p); });
      await say('A rift opens in the cloud. For a few seconds the sun is there, low in the north.');
      const sd = env.sunDirection();
      const sunYaw = Math.atan2(sd.x, sd.z) - st.heading, sunPitch = Math.asin(sd.y);
      look.normalize();
      const y0 = look.tYaw, p0 = look.tPitch;
      await animate(2.5, p => { look.tYaw = lerp(y0, sunYaw, p); look.tPitch = lerp(p0, sunPitch, p); });
      ui.reticleOn(true);
      let steady = 0;
      await ctx.prompt({
        text: 'Steady the sextant on the sun', mode: 'hold', hold: 3.5, timeout: 25,
        hint: 'Two men brace you against the mast while you hold the sun on the horizon',
        onProgress: (p, holding, dt) => {
          steady += ((holding ? 1 : 0) - steady) * Math.min(1, dt * 3);
          st.motion = ctx.motion * lerp(1, 0.2, steady);
          look.fov = lerp(70, 32, steady * 0.4 + p * 0.6);
          look.tYaw += (sunYaw - look.tYaw) * dt * 2 * steady;
          look.tPitch += (sunPitch - look.tPitch) * dt * 2 * steady;
        },
      });
      ui.reticleOn(false);
      animate(2, p => { look.fov = lerp(look.fov, 70, p); st.motion = lerp(st.motion, ctx.motion, p); });
      await say('Got it: the sun\'s altitude, snatched from the top of a crest, the boat lurching under you.');
      await say('Worked out on soaked pages of the navigation tables, it confirms the dead reckoning. Steer north-east for South Georgia.');
      await say('In the whole voyage there will be only a handful of sights like this one.');

      // ---- night and ice
      animate(6, p => { look.tYaw = lerp(look.tYaw, 0, p * 0.3); look.tPitch = lerp(look.tPitch, 0, p * 0.3); });
      env.to(PRESETS.nightStorm, 12, director);
      animate(8, p => { precip.u.uOpacity.value = 0.6 * p; });
      audio.set({ howl: 0.9, wind: 1 }, 6);
      await say('The wind backs into the south and the temperature falls.');
      animate(10, p => { boat.setIce(p); st.sink = 0.16 * p; st.speed = lerp(2.6, 1.4, p); });
      await say('Spray freezes where it lands. Ice thickens on the canvas, the rails, the masts, until the boat wallows like a log, heavy and sluggish.');
      await say('If it keeps building she will capsize. Someone has to crawl out on deck and hack it off.');
      let ice = 1;
      await ctx.prompt({
        text: 'Chip the ice off the deck', mode: 'tap', count: 10, timeout: 30,
        hint: 'Press Space or tap repeatedly',
        onTap: p => {
          ice = 1 - p;
          boat.setIce(ice); st.sink = 0.16 * ice; st.speed = lerp(2.6, 1.4, ice);
          audio.chip();
          crew.crean.chop = 1;
          ctx.shake(0.02);
        },
      });
      boat.setIce(0); st.sink = 0;
      await say('It takes hours, crawling on the heaving, glassy deck with an axe, a few minutes at a time before the cold drives you back.');
      await say('Two of the reindeer-skin sleeping bags, frozen solid and rotting, go over the side to save weight.');
      await wait(2);
    }

    return { scene, update: sea.update, run };
  },
};
