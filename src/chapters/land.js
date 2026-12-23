import * as THREE from 'three';
import { createSky } from '../world/sky.js';
import { createOcean } from '../world/ocean.js';
import { Env } from '../world/env.js';
import { createWeather, createMist } from '../world/weather.js';
import { snowPalette, realGround, createTerrainSet } from '../world/terrain.js';
import { Path, carve } from '../world/path.js';
import { makeFigure, pose, CREW, makeRope, makeRock } from '../world/props.js';
import { lerpAngle, rng, lerp, clamp } from '../world/noise.js';

// Common base for the crossing: real terrain (o.frame, from the heightmap)
// carved along the route's legs, sky, sea in the bays, drifting mountain mist,
// and the walker (you) with Shackleton and Crean roped ahead.
export function createLand(ctx, o) {
  const scene = new THREE.Scene();
  const sky = createSky(); scene.add(sky.mesh);
  let ocean = null;
  if (o.sea !== false) {
    ocean = createOcean(); ocean.setAmp(o.seaAmp ?? 0.12); ocean.u.uFoam.value = 0.28;
    scene.add(ocean.mesh);
    scene.userData.ocean = ocean;
  }
  const env = new Env(scene, ctx.renderer, { sky, ocean });
  scene.userData.env = env;
  env.apply(o.env);

  // Soft-billboard mountain mist & snow-spindrift rolling across ridges and valleys
  const mist = createMist({
    count: 95, area: [230, 18, 230], wind: [4.5, 0, 1.8], scale: 22,
    color: '#dce4ea', opacity: 0.1, seaFloor: 0,
  }).registerOn(scene);

  const inner = o.inner ?? 5, outer = o.outer ?? 40;
  const base = realGround(o.frame, o.N, o.detail ?? 2.2);
  const path = new Path(o.legs, { height: base, reach: outer });
  const height = carve(path, base, inner, outer);
  const palette = o.palette ?? snowPalette(o.N, {});
  const ground = createTerrainSet(scene, { frame: o.frame, height, colorAt: palette, size: o.size ?? 3000, seg: o.seg ?? 360 });
  // Centre the window between s and a little way ahead along its leg.
  const recenterAt = (s, ahead = 700) => {
    const leg = path.legs.find(l => s >= l.s0 - 1 && s <= l.s1 + 1) ?? { s1: s };
    const a = path.pointAt(s), b = path.pointAt(Math.min(leg.s1, s + ahead));
    ground.recenter(lerp(a.x, b.x, 0.5), lerp(a.z, b.z, 0.5));
  };
  recenterAt(o.startS ?? 0, o.startAhead);

  // Boulders scattered near each leg for close-up detail
  const R = rng(o.seed ?? 5);
  const legLen = path.legs.reduce((t, l) => t + (l.s1 - l.s0), 0) || 1;
  for (let i = 0; i < (o.rocks ?? 75); i++) {
    let u = R() * legLen, s = 0;
    for (const l of path.legs) { const len = l.s1 - l.s0; if (u <= len) { s = l.s0 + u; break; } u -= len; }
    const p = path.pointAt(s), t = path.tangentAt(s);
    const side = (R() < 0.5 ? -1 : 1) * (5 + R() * 25);
    const x = p.x + t.z * side, z = p.z - t.x * side;
    const r = makeRock(900 + i, 0.4 + R() * 1.6, R() < 0.5 ? '#45423e' : '#56524d');
    r.position.set(x, height(x, z) - 0.2, z);
    scene.add(r);
  }

  const snow = createWeather({ count: 2500, area: [50, 24, 50], vel: [2.5, -1.2, 1], size: 0.085, color: '#f4f8fb', opacity: 0, sway: 0.8 });
  scene.add(snow.points);

  // Walker state
  const W = { s: o.startS ?? 0, eye: 1.62, phase: 0, yaw: 0, seated: 0, companions: true, extraY: 0, override: null, walking: false };
  const shack = makeFigure({ ...CREW.shackleton, pack: true });
  const crean = makeFigure({ ...CREW.crean, coil: true });
  scene.add(shack.root, crean.root);
  const rope = makeRope(); scene.add(rope.line);
  scene.add(ctx.rig);

  const P = new THREE.Vector3(), T = new THREE.Vector3(), A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3();
  let lastS = W.s, stepAcc = 0;

  function placeFig(f, s, phase, walk, sit) {
    path.pointAt(s, P); path.tangentAt(s, T);
    const y = height(P.x, P.z);
    f.root.position.set(P.x, y - (sit ? 0.42 : 0), P.z);
    f.root.rotation.y = Math.atan2(T.x, T.z);
    pose(f, { walk, phase, sit, lean: walk * 0.12 });
    return f.root.position;
  }

  function update(dt, t) {
    const ds = W.s - lastS; lastS = W.s;
    const speed = Math.abs(ds) / Math.max(dt, 1e-4);
    const walk = W.seated ? 0 : Math.min(1, speed / 1.2);
    W.phase += Math.abs(ds) / 0.8 * Math.PI;
    stepAcc += Math.abs(ds);
    if (!W.seated && stepAcc > 0.8) { stepAcc = 0; ctx.audio.step(0.8); }

    if (W.override) {
      W.override(ctx.rig, dt, t);
    } else {
      path.pointAt(W.s, P); path.tangentAt(W.s, T);
      const y = height(P.x, P.z);
      const bob = Math.abs(Math.sin(W.phase)) * 0.05 * walk * ctx.motion;
      ctx.rig.position.set(P.x, y + (W.seated ? 1.3 : W.eye) + bob + W.extraY, P.z);
      const targetYaw = Math.atan2(T.x, T.z) + Math.PI;
      W.yaw = lerpAngle(W.yaw, targetYaw, 1 - Math.exp(-dt * 2.5));
      ctx.rig.rotation.set(0, W.yaw, 0);
    }

    shack.root.visible = crean.root.visible = W.companions || !!W.fixedCompanions;
    rope.line.visible = W.companions;
    if (W.companions) {
      const gap = W.seated ? 1.1 : 1;
      const sA = placeFig(shack, W.s + (W.seated ? 1.25 : 7.5) * gap, W.phase + 1.3, walk, W.seated);
      const sC = placeFig(crean, W.s + (W.seated ? -1.05 : 3.6) * gap, W.phase + 2.6, walk, W.seated);
      A.copy(sA).y += W.seated ? 0.55 : 1.0;
      B.copy(sC).y += W.seated ? 0.55 : 1.0;
      C.copy(ctx.rig.position); C.y -= W.seated ? 0.4 : 0.7;
      path.tangentAt(W.s, T); C.addScaledVector(T, 0.4);
      rope.set([C, B, A], W.seated ? 0.05 : 0.5);
    }
    const cam = ctx.camPos();
    sky.update(t, cam);
    env.updateFocus(cam);
    ocean?.update(t, cam);
    snow.update(t, cam);

    // Scale soft mountain mist with scene fog density + blowing snow
    mist.u.uColor.value.copy(scene.fog.color).multiplyScalar(1.08);
    mist.u.uOpacity.value = clamp(0.05 + scene.fog.density * 22 + snow.u.uOpacity.value * 0.22, 0.04, 0.34);
    mist.update(t, cam);

    // Subtle high-altitude frost rim when climbing above 220 m
    ctx.post?.setFrost(clamp((cam.y - 220) / 700, 0, 0.28));

    o.update?.(dt, t);
  }

  // Walk from the current position to s1 over `secs`.
  // A newer walk or cut supersedes any walk still in progress.
  let walkId = 0;
  const walkTo = (s1, secs, ez) => {
    const s0 = W.s, id = ++walkId;
    return ctx.animate(secs, p => { if (id === walkId) W.s = s0 + (s1 - s0) * p; }, ez ?? (x => x));
  };
  // Hard cut along the route behind a fade; the detailed terrain moves too.
  const cutTo = async (s, preset, caption, ahead) => {
    await ctx.fade(1, 1.1);
    walkId++;
    recenterAt(s, ahead);
    W.s = s; lastS = s;
    path.tangentAt(s, T); W.yaw = Math.atan2(T.x, T.z) + Math.PI;
    if (preset) env.apply(preset);
    ctx.look.set(0, 0);
    if (caption) ctx.ui.caption(caption); else ctx.ui.caption('');
    await ctx.wait(0.9);
    await ctx.fade(0, 1.4);
  };

  return { scene, sky, ocean, env, path, height, ground, recenterAt, snow, mist, W, shack, crean, rope, update, walkTo, cutTo };
}
