// All sound is synthesised with WebAudio: wind, sea, surf, a low drone,
// and one-shots (steam whistle, breaking wave, ice chipping, snow steps).

const SCALE = { wind: 0.55, howl: 0.07, sea: 0.7, surf: 0.5, pad: 0.11 };

export class AudioEngine {
  constructor() {
    this.ctx = null;
    this.muted = false;
    this.levels = { wind: 0, howl: 0, sea: 0, surf: 0, pad: 0 };
    this.gust = 0.5; this.gustT = 0.5;
  }

  init() {
    if (this.ctx) { this.ctx.resume?.(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    const c = (this.ctx = new AC());
    this.master = c.createGain();
    this.master.gain.value = this.muted ? 0 : 0.9;
    const comp = c.createDynamicsCompressor();
    comp.threshold.value = -14; comp.ratio.value = 4;
    this.master.connect(comp); comp.connect(c.destination);

    // Pink-ish noise and white noise buffers.
    const len = c.sampleRate * 4;
    this.pink = c.createBuffer(1, len, c.sampleRate);
    this.white = c.createBuffer(1, len, c.sampleRate);
    const pd = this.pink.getChannelData(0), wd = this.white.getChannelData(0);
    let b0 = 0, b1 = 0, b2 = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      wd[i] = w;
      b0 = 0.99765 * b0 + w * 0.099046; b1 = 0.963 * b1 + w * 0.2965164; b2 = 0.57 * b2 + w * 1.0526913;
      pd[i] = (b0 + b1 + b2 + w * 0.1848) * 0.2;
    }

    // Reverb from a synthetic impulse.
    this.reverb = c.createConvolver();
    const ir = c.createBuffer(2, c.sampleRate * 3.2, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch);
      for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / d.length, 3.2);
    }
    this.reverb.buffer = ir;
    const rg = c.createGain(); rg.gain.value = 0.5;
    this.reverb.connect(rg); rg.connect(this.master);

    this.ch = {
      wind: this._loop('bandpass', 480, 0.6),
      howl: this._loop('bandpass', 1150, 9),
      sea: this._loop('lowpass', 360, 0.4),
      surf: this._loop('bandpass', 720, 0.5),
    };

    // A slow, cold drone: open fifths that drift.
    const padF = c.createBiquadFilter(); padF.type = 'lowpass'; padF.frequency.value = 520;
    this.padG = c.createGain(); this.padG.gain.value = 0;
    padF.connect(this.padG); this.padG.connect(this.master);
    const send = c.createGain(); send.gain.value = 0.6; this.padG.connect(send); send.connect(this.reverb);
    this.padOsc = [73.42, 110, 146.83, 164.81].map((f, i) => {
      const o = c.createOscillator(); o.type = i % 2 ? 'triangle' : 'sine'; o.frequency.value = f;
      const g = c.createGain(); g.gain.value = [0.5, 0.35, 0.22, 0.12][i];
      const lfo = c.createOscillator(); lfo.frequency.value = 0.05 + i * 0.031;
      const lg = c.createGain(); lg.gain.value = g.gain.value * 0.6;
      lfo.connect(lg); lg.connect(g.gain); lfo.start();
      o.connect(g); g.connect(padF); o.start();
      return o;
    });
    this.set(this.levels, 0.1);
  }

  _loop(type, freq, Q) {
    const c = this.ctx;
    const s = c.createBufferSource(); s.buffer = this.pink; s.loop = true;
    const f = c.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = Q;
    const g = c.createGain(); g.gain.value = 0;
    const m = c.createGain(); m.gain.value = 1;
    s.connect(f); f.connect(g); g.connect(m); m.connect(this.master);
    s.start(0, Math.random() * 3);
    return { s, f, g, m, base: freq };
  }

  set(o, ramp = 2) {
    Object.assign(this.levels, o);
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    for (const k in o) {
      const v = o[k] * (SCALE[k] ?? 1);
      if (k === 'pad') this.padG.gain.setTargetAtTime(v, t, ramp / 3);
      else if (this.ch[k]) this.ch[k].g.gain.setTargetAtTime(v, t, ramp / 3);
    }
  }

  // Sea loudness follows the boat's heave.
  swell(v) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.ch.sea.m.gain.setTargetAtTime(0.6 + Math.min(1.4, Math.abs(v) * 0.5), t, 0.25);
    this.ch.sea.f.frequency.setTargetAtTime(300 + Math.min(500, Math.abs(v) * 160), t, 0.3);
  }

  update(dt) {
    if (!this.ctx) return;
    if (Math.random() < dt * 0.4) this.gustT = Math.random();
    this.gust += (this.gustT - this.gust) * Math.min(1, dt * 0.8);
    const t = this.ctx.currentTime, g = this.gust;
    this.ch.wind.f.frequency.setTargetAtTime(this.ch.wind.base * (0.65 + g * 0.9), t, 0.4);
    this.ch.wind.m.gain.setTargetAtTime(0.55 + g * 0.8, t, 0.4);
    this.ch.howl.f.frequency.setTargetAtTime(900 + g * 700, t, 0.5);
    this.ch.surf.m.gain.setTargetAtTime(0.6 + 0.4 * Math.sin(t * 0.45) + 0.3 * Math.sin(t * 0.17), t, 0.5);
  }

  setMuted(m) {
    this.muted = m;
    if (this.ctx) this.master.gain.setTargetAtTime(m ? 0 : 0.9, this.ctx.currentTime, 0.1);
  }

  setPaused(p) {
    if (this.ctx) this.master.gain.setTargetAtTime(p || this.muted ? 0 : 0.9, this.ctx.currentTime, 0.2);
  }

  _burst(buf, dur, filterType, freq, Q, gain, dest = this.master, at = 0) {
    const c = this.ctx, t = c.currentTime + at;
    const s = c.createBufferSource(); s.buffer = buf;
    const f = c.createBiquadFilter(); f.type = filterType; f.frequency.value = freq; f.Q.value = Q;
    const g = c.createGain();
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(gain, t + Math.min(0.02, dur * 0.2));
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(f); f.connect(g); g.connect(dest);
    s.start(t, Math.random() * 3, dur + 0.05);
    return { s, f, g, t };
  }

  splash(v = 1) {
    if (!this.ctx) return;
    const b = this._burst(this.pink, 0.9, 'bandpass', 650 + Math.random() * 300, 0.6, 0.35 * v);
    b.f.frequency.exponentialRampToValueAtTime(260, b.t + 0.9);
  }

  chip() {
    if (!this.ctx) return;
    this._burst(this.white, 0.08, 'highpass', 2600, 0.7, 0.4);
    const c = this.ctx, t = c.currentTime;
    const o = c.createOscillator(); o.type = 'triangle';
    o.frequency.setValueAtTime(1400, t); o.frequency.exponentialRampToValueAtTime(500, t + 0.06);
    const g = c.createGain(); g.gain.setValueAtTime(0.18, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.09);
    o.connect(g); g.connect(this.master); o.start(t); o.stop(t + 0.1);
    this._burst(this.white, 0.4, 'highpass', 4000, 0.5, 0.05, this.reverb, 0.01);
  }

  step(v = 1) {
    if (!this.ctx) return;
    this._burst(this.pink, 0.16, 'bandpass', 1300 + Math.random() * 900, 0.9, 0.22 * v);
  }

  slide(on) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    if (on && !this.slideSrc) {
      const s = this.ctx.createBufferSource(); s.buffer = this.pink; s.loop = true;
      const f = this.ctx.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 1600; f.Q.value = 0.5;
      const g = this.ctx.createGain(); g.gain.value = 0;
      s.connect(f); f.connect(g); g.connect(this.master); s.start();
      this.slideSrc = { s, f, g };
    }
    if (this.slideSrc) {
      this.slideSrc.g.gain.setTargetAtTime(on ? 0.35 * on : 0, t, 0.15);
      this.slideSrc.f.frequency.setTargetAtTime(900 + 1600 * (on || 0), t, 0.2);
    }
  }

  crash() {
    if (!this.ctx) return;
    const c = this.ctx, t = c.currentTime;
    const b = this._burst(this.white, 3.6, 'lowpass', 5000, 0.4, 1.1);
    b.f.frequency.exponentialRampToValueAtTime(220, t + 3.2);
    this._burst(this.white, 3.6, 'lowpass', 3000, 0.4, 0.5, this.reverb);
    const o = c.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(70, t); o.frequency.exponentialRampToValueAtTime(28, t + 1.2);
    const g = c.createGain(); g.gain.setValueAtTime(0.9, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 1.6);
    o.connect(g); g.connect(this.master); o.start(t); o.stop(t + 1.7);
  }

  // A distant steam whistle, echoing off the mountains.
  whistle() {
    if (!this.ctx) return;
    const c = this.ctx, t = c.currentTime + 0.05;
    const env = c.createGain();
    env.gain.setValueAtTime(0.0001, t);
    env.gain.exponentialRampToValueAtTime(0.25, t + 0.35);
    env.gain.setValueAtTime(0.25, t + 2.8);
    env.gain.exponentialRampToValueAtTime(0.0001, t + 4.2);
    const lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 1500;
    [[293.7, 0], [370, 4], [440, -5]].forEach(([f, d]) => {
      const o = c.createOscillator(); o.type = 'sawtooth';
      o.frequency.setValueAtTime(f * 0.94, t); o.frequency.exponentialRampToValueAtTime(f, t + 0.4);
      o.frequency.setValueAtTime(f, t + 2.8); o.frequency.exponentialRampToValueAtTime(f * 0.97, t + 4.2);
      o.detune.value = d;
      const g = c.createGain(); g.gain.value = 0.28;
      o.connect(g); g.connect(lp); o.start(t); o.stop(t + 4.4);
    });
    const breath = this._burst(this.white, 4.2, 'bandpass', 950, 2, 0.12, lp);
    breath.g.gain.cancelScheduledValues(t);
    breath.g.gain.setValueAtTime(0.12, t);
    lp.connect(env);
    const dist = c.createBiquadFilter(); dist.type = 'lowpass'; dist.frequency.value = 1100;
    env.connect(dist);
    const dry = c.createGain(); dry.gain.value = 0.55; dist.connect(dry); dry.connect(this.master);
    const wet = c.createGain(); wet.gain.value = 1.0; dist.connect(wet); wet.connect(this.reverb);
    const delay = c.createDelay(2); delay.delayTime.value = 1.1;
    const fb = c.createGain(); fb.gain.value = 0.32;
    dist.connect(delay); delay.connect(fb); fb.connect(delay);
    const dg = c.createGain(); dg.gain.value = 0.35; delay.connect(dg); dg.connect(this.master);
  }
}
