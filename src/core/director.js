// Frame-driven scripting: chapters are async functions that await waits,
// tweens and prompts. Everything advances on simulation time, so pausing
// freezes the story, and cancelAll() tears a chapter's script down cleanly.

export const CANCEL = Symbol('cancel');

export const ease = {
  linear: t => t,
  inOut: t => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
  sine: t => -(Math.cos(Math.PI * t) - 1) / 2,
  out: t => 1 - Math.pow(1 - t, 3),
  in: t => t * t * t,
};

export class Director {
  constructor() {
    this.tasks = new Set();
    this.time = 0;
  }

  update(dt) {
    this.time += dt;
    for (const t of [...this.tasks]) t.step(dt);
  }

  cancelAll() {
    const all = [...this.tasks];
    this.tasks.clear();
    all.forEach(t => t.cancel());
  }

  // step(dt) returns truthy when finished.
  task(step) {
    const p = new Promise((resolve, reject) => {
      const t = {
        step: dt => {
          let done;
          try { done = step(dt); } catch (e) { this.tasks.delete(t); reject(e); return; }
          if (done) { this.tasks.delete(t); resolve(); }
        },
        cancel: () => reject(CANCEL),
      };
      this.tasks.add(t);
    });
    p.catch(() => {}); // fire-and-forget tasks must not raise unhandled rejections
    return p;
  }

  wait(s, skip) {
    let e = 0;
    return this.task(dt => (e += dt) >= s || (skip && skip()));
  }

  animate(dur, fn, ez = ease.inOut) {
    let e = 0;
    return this.task(dt => {
      e += dt;
      const p = Math.min(1, e / dur);
      fn(ez(p), p, dt);
      return p >= 1;
    });
  }

  until(cond) {
    return this.task(() => cond());
  }
}
