import * as THREE from 'three';
import { createSea } from './sea.js';
import { PRESETS, mixPreset } from '../world/env.js';
import { lerp, smooth } from '../world/noise.js';
import { TEXTURES } from '../world/assets.js';
import { ease } from '../core/director.js';

// One giant breaking wave, approaching head-on. The boat rides its profile.
const H = 20, BASE = -3;
const prof = z => (z < 0 ? Math.exp(-((z / 11) ** 2)) : Math.exp(-((z / 30) ** 2)));

function makeWave() {
  const g = new THREE.Group();
  const geo = new THREE.PlaneGeometry(760, 160, 190, 90);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position, col = new Float32Array(p.count * 3);
  const dark = new THREE.Color('#10262f'), mid = new THREE.Color('#2f5764'), foam = new THREE.Color('#d5e1e7'), streak = new THREE.Color('#7f9aa6'), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i);
    const e = 1 - smooth(200, 370, Math.abs(x));
    const f = prof(z) * e;
    const wob = Math.sin(x * 0.05) * 0.6 + Math.sin(x * 0.13 + z * 0.2) * 0.4;
    p.setXYZ(i, x, BASE + H * f + wob * f, z - 7 * Math.pow(f, 6));
    c.copy(dark).lerp(mid, smooth(0.15, 0.75, f));
    if (z < 0) c.lerp(streak, smooth(0.6, 0.95, Math.sin(x * 0.7 + Math.sin(x * 0.13) * 3) * 0.5 + 0.5) * smooth(0.3, 0.8, f) * 0.7);
    c.lerp(foam, smooth(0.8, 0.96, f + wob * 0.03));
    col.set([c.r, c.g, c.b], i * 3);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.computeVertexNormals();
  const wm = new THREE.MeshStandardMaterial({
    vertexColors: true,
    normalMap: TEXTURES.snow.normal,
    normalScale: new THREE.Vector2(0.9, 0.9),
    roughness: 0.18,
    side: THREE.DoubleSide,
  });
  // faintly self-lit, so the wall and its foam read against the night
  wm.onBeforeCompile = sh => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n totalEmissiveRadiance += vColor.rgb * 0.3;');
  };
  const m = new THREE.Mesh(geo, wm);
  g.add(m);
  // The line of white Shackleton saw: a pale ribbon along the crest.
  const rib = new THREE.PlaneGeometry(760, 6, 190, 3);
  const rp = rib.attributes.position, rc = new Float32Array(rp.count * 4);
  for (let i = 0; i < rp.count; i++) {
    const x = rp.getX(i), y = rp.getY(i), v = y / 6 + 0.5;
    const e = 1 - smooth(200, 370, Math.abs(x));
    rp.setXYZ(i, x, BASE + H * e - 4.6 * (1 - v) * e + 0.6 * e, (-7 - 2.5 * (1 - v)) * e - 1.0);
    rc.set([0.88, 0.93, 0.95, (0.15 + 0.85 * v * v) * e], i * 4);
  }
  rib.setAttribute('color', new THREE.BufferAttribute(rc, 4));
  const crest = new THREE.Mesh(rib, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, side: THREE.DoubleSide, depthWrite: false }));
  g.add(crest);
  g.visible = false;
  return g;
}

export default {
  title: 'The Great Wave',
  date: 'Early May 1916 · around midnight',
  create(ctx) {
    const sea = createSea(ctx, {
      env: PRESETS.nightStorm, amp: 0.78, foam: 0.75, heading: 0.4, speed: 2.2, reef: 0.5, heel: 0.08, spray: 0.8,
      crew: [['shackleton', 0.38, 0.25, false, 'well'], ['crean', 0.42, 0.1, true], ['vincent', 0.15, 0.66, true]],
      precip: { count: 1800, area: [50, 26, 50], vel: [3, -3, 2], size: 0.09, color: '#d9e3ea', opacity: 0.25, sway: 0.3 },
    });
    const { scene, st, crew, boat } = sea;
    const wave = makeWave();
    scene.add(wave);
    let D = 600;
    const OFF = -0.3; // the wave comes in from ahead and a little to starboard
    const fx = () => Math.sin(st.heading + OFF), fz = () => Math.cos(st.heading + OFF);
    crew.shackleton.armsFwd = 1.0;
    crew.shackleton.custom = (f, t) => { f.head.rotation.y = 0.15 + Math.sin(t * 0.4) * 0.1; };

    const update = (dt, t) => {
      if (wave.visible) {
        // boat sits at wave-local z = -D
        const z = -D, y = BASE + H * prof(z);
        const slope = (H * (prof(z + 1) - prof(z - 1))) / 2;
        st.extraY = Math.max(0, y) * 0.95;
        st.extraPitch = Math.max(-0.7, Math.min(0.6, -Math.atan(slope) * 0.9));
      }
      sea.update(dt, t);
      wave.position.set(st.x + fx() * D, 0, st.z + fz() * D);
      wave.rotation.y = st.heading + OFF;
    };

    async function run() {
      const { say, wait, animate, look, audio, ui, director } = ctx;
      audio.set({ sea: 0.9, surf: 0, wind: 0.8, howl: 0.5, pad: 0.35 });
      ui.map('sea', 0.6);
      look.set(-0.7, 0.05); // glance at Shackleton at the tiller
      await wait(1);
      await say('Around midnight, eleven days out. Shackleton has the tiller; you are wedged beside him in the cockpit.');
      look.normalize();
      animate(5, p => { look.tYaw = lerp(look.tYaw, OFF, p * 0.4); look.tPitch = lerp(look.tPitch, 0.04, p * 0.4); });
      wave.visible = true;
      animate(14, p => { D = lerp(600, 150, p); ui.map('sea', lerp(0.6, 0.7, p)); }, ease.linear);
      await say('Away to the south-west, a line of white along the sky.');
      await say('“I called to the other men that the sky was clearing, and then a moment later I realized that what I had seen was not a rift in the clouds but the white crest of an enormous wave.”', 9, 'Shackleton, South');
      audio.set({ howl: 1, wind: 1 }, 2);
      const crestPitch = () => Math.min(0.85, Math.atan2(BASE + H - 2.2, Math.max(D, 6)));
      animate(2, p => { look.tYaw = lerp(look.tYaw, OFF, p); look.tPitch = lerp(look.tPitch, crestPitch(), p); });
      ui.caption('<em>“For God\'s sake, hold on! It\'s got us!”</em>', 'Shackleton');
      await animate(6.5, (p, raw) => { D = lerp(150, 4, p); ctx.shake(0.02 + raw * 0.08); look.tYaw = lerp(look.tYaw, OFF, 0.1); look.tPitch = lerp(look.tPitch, crestPitch(), 0.15); }, t => t * t * 0.45 + t * 0.55);
      ui.flash(2.6);
      audio.crash();
      ctx.post?.splash(1.0);
      ctx.shake(0.6);
      boat.setWater(1); st.sink = 0.28;
      ui.tint('#5f7f8c', 0.35);
      animate(4, p => { D = lerp(4, -140, p); look.tPitch = lerp(look.tPitch, -0.3, p * 0.3); }, ease.out).then(() => { wave.visible = false; st.extraY = 0; st.extraPitch = 0; });
      await say('“We felt our boat lifted and flung forward like a cork in breaking surf.”', 6, 'Shackleton, South');
      ui.tint('#5f7f8c', 0);
      await say('She is half full of water, sagging, but still afloat. Bail, with anything that will hold water.');
      crew.vincent.armsFwd = 1.2;
      let lastSplash = 0;
      await ctx.prompt({
        text: 'Bail for your lives', mode: 'hold', hold: 6, timeout: 25,
        hint: 'Hold Space, or press and hold the button',
        onProgress: (p, holding, dt) => {
          boat.setWater(1 - p); st.sink = 0.28 * (1 - p);
          lastSplash -= dt;
          if (holding && lastSplash <= 0) { audio.splash(0.4); lastSplash = 0.7; crew.shackleton.chop = 1; crew.vincent.chop = 1; }
        },
      });
      boat.setWater(0); st.sink = 0;
      await say('They bail until the boat floats free again, then, somehow, get the Primus going for hot milk.');
      const grey = mixPreset(PRESETS.nightStorm, PRESETS.storm, 0.7);
      env().to(grey, 10, director);
      await say('Shackleton later wrote that in twenty-six years at sea he had never met a wave so gigantic.');
      await say('Dawn comes up grey. The <em>Caird</em> sails on towards South Georgia.');
      await wait(2);
    }
    const env = () => sea.env;

    return { scene, update, run };
  },
};
