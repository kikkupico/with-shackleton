// Drag-to-look (mouse, touch, pen), arrow keys and wheel zoom, layered on top
// of whatever the scripted camera rig is doing.

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

export class Look {
  constructor(dom, obj, camera) {
    this.obj = obj;
    this.camera = camera;
    this.yaw = 0; this.pitch = 0;
    this.tYaw = 0; this.tPitch = 0;
    this.minPitch = -1.25; this.maxPitch = 1.3;
    this.fov = 70; this.zoom = 0;
    this.keys = {};
    this.drag = null;
    this.onTap = null;
    this.lastInput = 0;

    dom.addEventListener('pointerdown', e => {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      try { dom.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
      this.drag = { id: e.pointerId, x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, t: performance.now() };
      dom.classList.add('dragging');
    });
    dom.addEventListener('pointermove', e => {
      const d = this.drag;
      if (!d || e.pointerId !== d.id) return;
      const dx = e.clientX - d.x, dy = e.clientY - d.y;
      d.x = e.clientX; d.y = e.clientY;
      const k = 0.0045 * (this.camera.fov / 70);
      this.tYaw += dx * k;
      this.tPitch += dy * k;
      this.tPitch = clamp(this.tPitch, this.minPitch, this.maxPitch);
      this.lastInput = performance.now();
    });
    const end = e => {
      const d = this.drag;
      if (!d || e.pointerId !== d.id) return;
      const moved = Math.hypot(e.clientX - d.sx, e.clientY - d.sy);
      if (e.type === 'pointerup' && moved < 7 && performance.now() - d.t < 380) this.onTap?.();
      this.drag = null;
      dom.classList.remove('dragging');
    };
    dom.addEventListener('pointerup', end);
    dom.addEventListener('pointercancel', end);
    dom.addEventListener('wheel', e => {
      e.preventDefault();
      this.zoom = clamp(this.zoom + e.deltaY * 0.02, -8, 32);
    }, { passive: false });
    addEventListener('keydown', e => { this.keys[e.code] = true; });
    addEventListener('keyup', e => { this.keys[e.code] = false; });
    addEventListener('blur', () => { this.keys = {}; });
  }

  set(yaw, pitch = 0) {
    this.yaw = this.tYaw = yaw;
    this.pitch = this.tPitch = pitch;
    this.zoom = 0;
  }

  // Wrap the target yaw into [-PI, PI] so a scripted recentre never spins a full turn.
  normalize() {
    const TAU = Math.PI * 2;
    const w = Math.round(this.tYaw / TAU) * TAU;
    this.tYaw -= w; this.yaw -= w;
  }

  update(dt) {
    const K = this.keys, sp = 1.6 * dt;
    if (K.ArrowLeft) this.tYaw += sp;
    if (K.ArrowRight) this.tYaw -= sp;
    if (K.ArrowUp) this.tPitch += sp;
    if (K.ArrowDown) this.tPitch -= sp;
    this.tPitch = clamp(this.tPitch, this.minPitch, this.maxPitch);
    const a = 1 - Math.exp(-dt * 12);
    this.yaw += (this.tYaw - this.yaw) * a;
    this.pitch += (this.tPitch - this.pitch) * a;
    this.obj.rotation.set(this.pitch, this.yaw, 0, 'YXZ');
    const fov = clamp(this.fov + this.zoom, 25, 90);
    if (Math.abs(this.camera.fov - fov) > 0.01) {
      this.camera.fov += (fov - this.camera.fov) * (1 - Math.exp(-dt * 6));
      this.camera.updateProjectionMatrix();
    }
  }
}
