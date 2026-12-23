import * as THREE from 'three';
import { createSky } from '../world/sky.js';
import { createOcean } from '../world/ocean.js';
import { Env } from '../world/env.js';
import { createWeather, createMist } from '../world/weather.js';
import { makeCaird, makeFigure, pose, CREW, makeBird } from '../world/props.js';
import { clamp } from '../world/noise.js';

// Common base for the boat chapters: sky, ocean, the Caird, crew, spindrift mist and spray.
// The camera sits in the cockpit well at the tiller, as Worsley.
export function createSea(ctx, o) {
  const scene = new THREE.Scene();
  const sky = createSky(); scene.add(sky.mesh);
  const ocean = createOcean(); scene.add(ocean.mesh);
  scene.userData.ocean = ocean;
  ocean.setAmp(o.amp ?? 0.6);
  ocean.u.uFoam.value = o.foam ?? 0.6;
  const env = new Env(scene, ctx.renderer, { sky, ocean });
  env.apply(o.env);

  const boat = makeCaird({ reef: o.reef ?? 0 });
  const rawSetIce = boat.setIce;
  boat.setIce = v => {
    rawSetIce(v);
    ctx.post?.setFrost(v * 0.72);
  };
  scene.add(boat.group);
  ctx.attachRig(boat.group, boat.seat, Math.PI);

  const st = {
    x: o.x ?? 0, z: o.z ?? 0, heading: o.heading ?? 0, speed: o.speed ?? 0,
    motion: ctx.motion, heel: o.heel ?? 0.06,
    y: 0, pitch: 0, roll: 0, vy: 0, extraY: 0, extraPitch: 0, extraRoll: 0, sink: 0,
    slam: 0, slamCool: 0, sprayAmt: o.spray ?? 0,
  };

  // crew placement on deck: [key, x, u(along hull), facing aft?, mode]
  const crew = {};
  for (const [key, x, u, aft, mode] of o.crew ?? []) {
    const f = makeFigure(CREW[key]);
    const g = f.root;
    if (mode === 'well') {
      g.position.set(x, boat.hatch.floor - 0.05, boat.hatch.z + u);
    } else {
      g.position.set(x, boat.deckAt(u) - 0.38, boat.zAt(u));
    }
    g.rotation.y = aft ? Math.PI : 0;
    boat.group.add(g);
    f.mode = mode; f.chop = 0;
    crew[key] = f;
  }

  const spray = createWeather({ count: 750, area: [18, 9, 18], vel: [0, -3, 0], size: 0.10, color: '#e8f0f3', opacity: 0, sway: 0.4 });
  scene.add(spray.points);

  // CoD 2-style low sea-mist / gale spindrift skimming the waves and cliff bases
  const mist = createMist({
    count: 95, area: [190, 11, 190], wind: [6.5, 0, 2.5], scale: 19,
    color: '#c8d3da', opacity: 0.1, seaFloor: -0.6,
  }).registerOn(scene);

  let precip = null;
  if (o.precip) { precip = createWeather(o.precip); scene.add(precip.points); }

  const birds = [];
  const addAlbatross = (r = 22, h = 7, speed = 0.18) => {
    const b = makeBird({ span: 3.3 });
    scene.add(b.group);
    birds.push({ b, r, h, speed, a: Math.random() * 6 });
    return b;
  };

  const fwd = new THREE.Vector3();
  function update(dt, t) {
    st.x += Math.sin(st.heading) * st.speed * dt;
    st.z += Math.cos(st.heading) * st.speed * dt;
    const fx = Math.sin(st.heading), fz = Math.cos(st.heading), rx = Math.cos(st.heading), rz = -Math.sin(st.heading);
    const hb = ocean.heightAt(st.x + fx * 2.8, st.z + fz * 2.8, t), ha = ocean.heightAt(st.x - fx * 2.8, st.z - fz * 2.8, t);
    const hp = ocean.heightAt(st.x + rx * 0.9, st.z + rz * 0.9, t), hs = ocean.heightAt(st.x - rx * 0.9, st.z - rz * 0.9, t);
    const hc = (hb + ha + hp + hs) * 0.25;
    const k = 1 - Math.exp(-dt * 5);
    const prevY = st.y;
    st.y += (hc - st.y) * Math.min(1, k * 1.6);
    st.pitch += (Math.atan2(ha - hb, 5.6) - st.pitch) * k;
    st.roll += (Math.atan2(hp - hs, 1.8) * 0.75 + Math.sin(t * 0.7) * 0.025 - st.roll) * k;
    st.vy = (st.y - prevY) / Math.max(dt, 1e-4);
    st.slamCool -= dt;
    if (st.vy < -1.4 && st.slamCool <= 0 && st.sprayAmt > 0) {
      st.slam = 1; st.slamCool = 1.4;
      const hit = Math.min(1, -st.vy / 3.5) * st.sprayAmt;
      ctx.audio.splash(hit);
      ctx.post?.splash(hit * 0.85);
    }
    st.slam *= Math.exp(-dt * 2.2);
    ctx.post?.setAmbientSpray(st.sprayAmt * 0.22);

    const m = st.motion;
    boat.group.position.set(st.x, st.y + 0.42 - st.sink + st.extraY, st.z);
    boat.group.rotation.set(st.pitch * m + st.extraPitch, st.heading, (st.roll + st.heel) * m + st.extraRoll, 'YXZ');

    const cam = ctx.camPos();
    ocean.setBoat(st.x, st.z, st.heading, st.speed, st.slam);
    ocean.update(t, cam);
    sky.update(t, cam);
    env.updateFocus(cam);
    spray.update(t, cam);
    fwd.set(-fx, 0, -fz).multiplyScalar(9);
    spray.u.uVel.value.set(fwd.x, -2.5, fwd.z);
    spray.u.uOpacity.value = Math.min(1, st.slam * 1.2 + st.sprayAmt * 0.14);

    // Tint & scale sea-spindrift billboards with current fog & sea state
    mist.u.uColor.value.copy(scene.fog.color).multiplyScalar(1.06);
    mist.u.uOpacity.value = clamp(0.06 + (ocean.amp - 0.25) * 0.16 + st.sprayAmt * 0.07, 0.05, 0.26);
    mist.update(t, cam);

    precip?.update(t, cam);
    ctx.audio.swell(st.vy);

    for (const key in crew) {
      const f = crew[key];
      f.chop = Math.max(0, f.chop - dt * 2.2);
      const sway = Math.sin(t * 1.3 + f.phase) * 0.06;
      if (f.mode === 'well') pose(f, { t, lean: 0.1 + sway * 0.5, armsFwd: f.armsFwd ?? 0.5, chop: f.chop });
      else pose(f, { sit: 1, t, lean: -st.roll * 0.5 + sway, armsFwd: f.armsFwd ?? 0.3, chop: f.chop, look: f.look ?? Math.sin(t * 0.3 + f.phase) * 0.4 });
      if (f.custom) f.custom(f, t, dt);
    }
    for (const B of birds) {
      B.a += dt * B.speed;
      const g = B.b.group;
      g.position.set(st.x + Math.cos(B.a) * B.r, st.y + B.h + Math.sin(B.a * 2.3) * 2.5, st.z + Math.sin(B.a) * B.r);
      g.rotation.set(0, -B.a, 0);
      g.rotateZ(-0.35);
      B.b.flap(t, Math.max(0, Math.sin(t * 0.4 + B.r) - 0.6) * 2);
    }
    o.update?.(dt, t);
  }

  return {
    scene, sky, ocean, env, boat, st, crew, spray, mist, precip, birds, addAlbatross, update,
    dispose() { env.dispose(); },
  };
}
