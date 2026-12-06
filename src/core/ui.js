// DOM overlay: captions, chapter cards, prompts, HUD, map, fades.

const $ = id => document.getElementById(id);
const el = {};

export const ui = {
  init() {
    for (const id of ['fade', 'card', 'cardNum', 'cardTitle', 'cardDate', 'caption', 'captionText', 'captionCite',
      'prompt', 'promptText', 'promptFill', 'promptKey', 'promptHint', 'hud', 'hudTitle', 'hudDate',
      'map', 'flash', 'reticle', 'tint', 'routeSea', 'routeLand', 'dotSea', 'dotLand']) el[id] = $(id);
  },

  caption(html, cite = '') {
    if (!html) { el.caption.classList.remove('on'); return; }
    el.captionText.innerHTML = html;
    el.captionCite.textContent = cite ? '— ' + cite : '';
    el.caption.classList.add('on');
  },

  fade(to, secs) {
    el.fade.style.transition = `opacity ${secs}s ease`;
    el.fade.style.opacity = to;
    return new Promise(r => setTimeout(r, secs * 1000));
  },

  card(num, title, date) {
    el.cardNum.textContent = num;
    el.cardTitle.textContent = title;
    el.cardDate.textContent = date;
    el.card.classList.add('on');
  },
  hideCard() { el.card.classList.remove('on'); },

  showPrompt(text, mode, hint) {
    el.promptText.textContent = text;
    el.promptKey.textContent = mode === 'hold' ? 'Hold Space' : 'Press Space';
    el.promptHint.textContent = hint || (mode === 'hold' ? 'or press and hold the button' : 'or tap the button');
    el.promptFill.style.width = '0%';
    el.prompt.classList.add('on');
  },
  promptProgress(p) { el.promptFill.style.width = (p * 100).toFixed(1) + '%'; },
  hidePrompt() { el.prompt.classList.remove('on'); },

  hud(title, date) {
    el.hudTitle.textContent = title;
    el.hudDate.textContent = date;
    el.hud.classList.add('on');
    el.map.classList.add('on');
  },

  map(route, t) {
    el.map.classList.toggle('land', route === 'land');
    const path = route === 'land' ? el.routeLand : el.routeSea;
    const dot = route === 'land' ? el.dotLand : el.dotSea;
    const L = path.getTotalLength();
    const p = path.getPointAtLength(Math.max(0, Math.min(1, t)) * L);
    dot.setAttribute('cx', p.x); dot.setAttribute('cy', p.y);
  },

  flash(secs = 1.5) {
    const f = el.flash;
    f.style.transition = 'none';
    f.style.opacity = 1;
    requestAnimationFrame(() => requestAnimationFrame(() => {
      f.style.transition = `opacity ${secs}s ease-in`;
      f.style.opacity = 0;
    }));
  },

  reticleOn(on) { el.reticle.classList.toggle('on', on); },
  tint(color, opacity) { el.tint.style.background = color; el.tint.style.opacity = opacity; },
};
