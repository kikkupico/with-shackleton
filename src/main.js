import * as THREE from 'three';
import './style.css';
import { Director, CANCEL } from './core/director.js';
import { Look } from './core/look.js';
import { AudioEngine } from './core/audio.js';
import { ui } from './core/ui.js';
import { CHAPTERS } from './chapters/index.js';
import { PHOTOS } from './chapters/photos.js';
import { PostPipeline } from './core/post.js';
import { preloadAssets, TIER } from './world/assets.js';
import { clearMatCache } from './world/props.js';

ui.init();
const assetsReady = preloadAssets();
const canvas = document.getElementById('c');
const $ = id => document.getElementById(id);

// ---------------------------------------------------------------- renderer
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
renderer.setSize(innerWidth, innerHeight, false);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.08, 30000);
const rig = new THREE.Group();     // scripted position/heading
const lookObj = new THREE.Group(); // user's view on top
rig.add(lookObj); lookObj.add(camera);

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
const post = new PostPipeline(renderer, reducedMotion);

addEventListener('resize', () => {
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  post.resize(innerWidth, innerHeight);
});

const director = new Director();
const look = new Look(canvas, lookObj, camera);
const audio = new AudioEngine();

// ---------------------------------------------------------------- input for prompts
const input = { holding: false, taps: 0, skip: false };
let promptActive = null;
addEventListener('keydown', e => {
  if (e.code === 'Space') {
    e.preventDefault();
    if (!e.repeat) input.taps++;
    input.holding = true;
  }
  if ((e.code === 'Enter' || e.code === 'NumpadEnter') && !e.repeat) input.skip = true;
});
addEventListener('keyup', e => { if (e.code === 'Space') { e.preventDefault(); input.holding = false; } });
// Keep focus off buttons so Space/Enter never re-trigger them.
addEventListener('click', e => { if (e.target.closest('button')) setTimeout(() => document.activeElement?.blur?.(), 0); });
addEventListener('blur', () => { input.holding = false; });
const pbtn = $('promptBtn');
pbtn.addEventListener('pointerdown', e => { e.preventDefault(); input.taps++; input.holding = true; try { pbtn.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ } });
for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) pbtn.addEventListener(ev, () => { input.holding = false; });
look.onTap = () => { if (promptActive === 'tap') input.taps++; };

// ---------------------------------------------------------------- context handed to chapters
const _cam = new THREE.Vector3();
let shakeAmt = 0;
const readTime = html => {
  const words = html.replace(/<[^>]+>/g, '').trim().split(/\s+/).length;
  return Math.min(12, Math.max(3.2, 1.6 + words * 0.31));
};

const ctx = {
  THREE, renderer, camera, rig, look, director, audio, ui, input, post,
  motion: reducedMotion ? 0.45 : 1,
  wait: s => director.wait(s),
  animate: (d, f, e) => director.animate(d, f, e),
  camPos: () => camera.getWorldPosition(_cam),
  attachRig(parent, pos, yaw = 0) {
    parent.add(rig);
    rig.position.copy(pos);
    rig.rotation.set(0, yaw, 0);
  },
  async say(html, secs, cite = '') {
    ui.caption(html, cite);
    input.skip = false;
    await director.wait(secs ?? readTime(html), () => input.skip && (input.skip = false, true));
  },
  clear() { ui.caption(''); },
  // In-chapter fades run on director time, so a skipped chapter can't un-fade later.
  async fade(to, secs) { ui.fade(to, secs); await director.wait(secs); },
  shake(a) { shakeAmt = Math.max(shakeAmt, a * (reducedMotion ? 0.3 : 1)); },
  // A beat the player performs. Never blocks forever: after `timeout`
  // seconds it starts completing itself.
  prompt({ text, mode = 'tap', count = 1, hold = 2.5, timeout = 30, hint, onProgress, onTap }) {
    ui.showPrompt(text, mode, hint);
    promptActive = mode;
    input.taps = 0;
    let p = 0, e = 0, lastTaps = 0;
    return director.task(dt => {
      e += dt;
      if (mode === 'hold') {
        if (input.holding) p += dt / hold;
        else p = Math.max(0, p - dt * 0.05);
      } else if (input.taps > lastTaps) {
        const n = input.taps - lastTaps;
        lastTaps = input.taps;
        p += n / count;
        onTap?.(Math.min(1, p));
      }
      if (e > timeout) {
        const before = p;
        p += dt * (mode === 'hold' ? 1 / hold : 0.6 / count);
        if (mode === 'tap' && Math.floor(before * count) !== Math.floor(p * count)) onTap?.(Math.min(1, p));
      }
      p = Math.min(1, p);
      ui.promptProgress(p);
      onProgress?.(p, input.holding && mode === 'hold', dt);
      if (p >= 1) { ui.hidePrompt(); promptActive = null; return true; }
      return false;
    });
  },
};

// ---------------------------------------------------------------- chapters
let current = null, currentIndex = -1, navToken = 0, paused = false, simTime = 0;

function disposeScene(scene) {
  scene.userData.env?.dispose?.();
  scene.traverse(o => {
    if (o.geometry && !o.geometry.userData?.persistent) o.geometry.dispose?.();
    const m = o.material;
    if (m) (Array.isArray(m) ? m : [m]).forEach(mm => mm.dispose?.());
  });
  clearMatCache();
}

function buildMenu() {
  const list = $('menuList');
  list.innerHTML = CHAPTERS.map((c, i) =>
    `<li><button data-i="${i}" class="${i === currentIndex ? 'cur' : ''}">${i + 1}. ${c.title}<span>${c.date}</span></button></li>`).join('');
}
$('menuList').addEventListener('click', e => {
  const b = e.target.closest('button[data-i]');
  if (!b) return;
  $('menu').hidden = true;
  goTo(+b.dataset.i);
});

async function goTo(i) {
  if (i >= CHAPTERS.length) return showEnd();
  const my = ++navToken;
  director.cancelAll();
  ui.hidePrompt(); promptActive = null;
  ui.caption('');
  ui.reticleOn(false);
  ui.tint('#000', 0);
  post.reset();
  audio.slide(0);
  setPaused(false);
  $('end').hidden = true;
  hidePhoto();
  await ui.fade(1, current ? 1.0 : 0.01);
  if (my !== navToken) return;

  if (current) { rig.removeFromParent(); disposeScene(current.scene); current.dispose?.(); current = null; }
  const ch = CHAPTERS[i];
  currentIndex = i;
  ui.card(`Chapter ${i + 1} of ${CHAPTERS.length}`, ch.title, ch.date);
  ui.hud(ch.title, ch.date);
  buildMenu();
  if (PHOTOS[i]) new Image().src = PHOTOS[i].src; // ready for the chapter's end
  look.set(0, 0); look.fov = 70; camera.fov = 70; camera.updateProjectionMatrix();
  const t0 = performance.now();
  // Heightmaps load behind the chapter card; without one the chapter falls
  // back to procedural ground rather than failing.
  let data = null;
  await assetsReady;
  if (ch.preload) {
    try { data = await ch.preload(); } catch (e) { console.warn('Real terrain unavailable, using procedural ground:', e); }
    if (my !== navToken) return;
  }
  await new Promise(r => setTimeout(r, 60)); // let the card paint before the heavy build
  try {
    current = ch.create(ctx, data);
  } catch (e) {
    console.error(e);
    ui.card('Something went wrong', ch.title, String(e.message || e));
    return;
  }
  current.update(0.016, simTime);
  post.compile(current.scene, camera);
  const wait = Math.max(0, 2800 - (performance.now() - t0));
  await new Promise(r => setTimeout(r, wait));
  if (my !== navToken) return;
  ui.hideCard();
  ui.fade(0, 1.6);
  current.run().then(async () => {
    if (my !== navToken) return;
    await showPhoto(PHOTOS[i], my);
    if (my === navToken) goTo(i + 1);
  }).catch(e => { if (e !== CANCEL) console.error(e); });
}

// ---------------------------------------------------------------- Hurley photograph between chapters
let photoDone = null;
function hidePhoto() {
  $('photo').classList.remove('on'); $('photo').hidden = true;
  photoDone?.(); photoDone = null;
}
async function showPhoto(p, my) {
  if (!p) return;
  director.cancelAll();
  ui.hidePrompt(); promptActive = null;
  ui.caption(''); ui.reticleOn(false);
  await ui.fade(1, 1.2);
  if (my !== navToken) return;
  $('photoImg').src = p.src;
  $('photoKicker').textContent = p.kicker || 'Photograph by Frank Hurley';
  $('photoCap').innerHTML = p.caption;
  $('photoImg').alt = $('photoCap').textContent;
  $('photoCredit').innerHTML = p.credit;
  $('photo').hidden = false;
  requestAnimationFrame(() => requestAnimationFrame(() => $('photo').classList.add('on')));
  const shownAt = performance.now();
  await new Promise(resolve => {
    let t;
    const skip = e => {
      if (performance.now() - shownAt < 1200) return; // a key held from the chapter shouldn't skip it
      if (e.type === 'keydown' && !['Space', 'Enter', 'NumpadEnter'].includes(e.code)) return;
      finish();
    };
    const finish = () => {
      clearTimeout(t);
      removeEventListener('keydown', skip);
      $('photo').removeEventListener('click', skip);
      photoDone = null;
      input.skip = false; input.taps = 0; // the key that closed the photo isn't meant for the next chapter
      resolve();
    };
    t = setTimeout(finish, 11000);
    addEventListener('keydown', skip);
    $('photo').addEventListener('click', skip);
    photoDone = finish;
  });
  if (my !== navToken) return;
  $('photo').classList.remove('on');
  await new Promise(r => setTimeout(r, 1200));
  if (my === navToken) $('photo').hidden = true;
}

async function showEnd() {
  const my = ++navToken;
  hidePhoto();
  director.cancelAll();
  ui.hidePrompt(); promptActive = null;
  ui.reticleOn(false);
  audio.slide(0);
  audio.set({ wind: 0.15, howl: 0, sea: 0, surf: 0, pad: 0.5 }, 3);
  ui.caption('');
  await ui.fade(1, 2.5);
  if (my !== navToken) return;
  $('end').hidden = false;
  $('hud').classList.remove('on');
  $('map').classList.remove('on');
}

function setPaused(p) {
  paused = p;
  $('pausedBadge').hidden = !p;
  $('btnPause').textContent = p ? 'Resume' : 'Pause';
  audio.setPaused(p);
}

// ---------------------------------------------------------------- controls
$('btnPause').addEventListener('click', () => setPaused(!paused));
$('btnMute').addEventListener('click', () => toggleMute());
$('btnMenu').addEventListener('click', () => { buildMenu(); $('menu').hidden = !$('menu').hidden; });
$('menuClose').addEventListener('click', () => { $('menu').hidden = true; });
$('btnTier').textContent = `Visuals: ${TIER === 'procedural' ? 'Zero-Asset' : 'Hybrid'}`;
$('btnTier').addEventListener('click', () => {
  const u = new URL(location.href);
  if (TIER === 'procedural') u.searchParams.delete('tier');
  else u.searchParams.set('tier', 'procedural');
  if (currentIndex >= 0) u.searchParams.set('ch', String(currentIndex + 1));
  location.href = u.toString();
});
$('btnAgain').addEventListener('click', () => { $('end').hidden = true; goTo(0); });
function toggleMute() {
  audio.setMuted(!audio.muted);
  $('btnMute').textContent = audio.muted ? 'Sound off' : 'Sound on';
}
addEventListener('keydown', e => {
  if (!$('start').hidden) return;
  if (e.code === 'KeyP' || e.code === 'Escape') { if (!$('menu').hidden) $('menu').hidden = true; else setPaused(!paused); }
  if (e.code === 'KeyM') toggleMute();
  if (e.code === 'KeyN') goTo(currentIndex + 1);
  const d = /^Digit([1-9])$/.exec(e.code);
  if (d && +d[1] <= CHAPTERS.length) goTo(+d[1] - 1);
});
addEventListener('pointerdown', () => audio.ctx?.state === 'suspended' && audio.ctx.resume(), { capture: true });

const startBtn = $('btnStart');
startBtn.disabled = false;
startBtn.textContent = 'Begin the journey';
startBtn.addEventListener('click', () => {
  audio.init();
  $('start').hidden = true;
  goTo(0);
});

// Deep link for testing: ?ch=3 skips the start screen.
const qp = new URLSearchParams(location.search);
if (qp.has('ch')) {
  audio.init();
  $('start').hidden = true;
  goTo(Math.max(0, Math.min(CHAPTERS.length - 1, (+qp.get('ch') || 1) - 1)));
}

// ---------------------------------------------------------------- loop
let last = performance.now();
const timeScale = Math.max(0.1, Math.min(20, +new URLSearchParams(location.search).get('speed') || 1));
function frame(now) {
  requestAnimationFrame(frame);
  const rdt = Math.min(0.05, (now - last) / 1000);
  const dt = rdt * timeScale;
  last = now;
  if (current && !paused) {
    simTime += dt;
    director.update(dt);
    current.update(dt, simTime);
  }
  look.update(rdt);
  audio.update(rdt);
  post.update(rdt, simTime);
  if (shakeAmt > 0.001) {
    camera.position.set((Math.random() - 0.5) * shakeAmt, (Math.random() - 0.5) * shakeAmt, 0);
    shakeAmt *= Math.exp(-dt * 3);
  } else camera.position.set(0, 0, 0);
  if (current) post.render(current.scene, camera);
}
requestAnimationFrame(frame);

window.__journey = { goTo, ctx, get current() { return current; } };
