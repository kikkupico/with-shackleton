"""Stromness, 20 May 1916: three ragged men come down off the mountains.
You are Worsley, last of the three. Real terrain; the station's layout is
approximate, set along the real shore.

blender -b --python blender/shot_stromness.py -- [--width 960] [--samples 48] [--t 0] [--out renders/stromness.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import film, sea as S, land as L, station
from act import wobble
import actors
from actors import Actor
from dem import Ground
from common import *

actors.COAT = 0.25

A = film.args(argparse.ArgumentParser(), "renders/stromness.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
real = Ground("south-georgia", -54.1591, -36.7133, 105); AIRV = .46; AIR = (7500, AIRV)

EYE = (292.0, -30.0)
fwd = np.array([-1.0, .42]); fwd /= np.linalg.norm(fwd); right = np.array([fwd[1], -fwd[0]]); face = math.atan2(-fwd[0], fwd[1])
TOP = float(real(*EYE))


def ground(x, y):
    """The map, plus an invented snowy shoulder under the walkers: the real
    hillside is so steep here that they would drop out of sight."""
    a, b = (x - EYE[0]) * fwd[0] + (y - EYE[1]) * fwd[1], (x - EYE[0]) * right[0] + (y - EYE[1]) * right[1]
    k = smooth(19, 11, a + 2.5 * np.sin(b * .35)) * smooth(22, 9, np.abs(b)) * smooth(-14, -5, a); h = real(x, y)
    return h * (1 - k) + (TOP - .13 * a - .012 * b * b * .3) * k


ys = np.arange(-60, 420, 2.0)
def shore(x):
    """First water going out from the station flat."""
    h = ground(np.full(len(ys), float(x)), ys); k = np.flatnonzero(h < .3); return float(ys[k[0]]) if len(k) else 300.0
print("shore", {x: shore(x) for x in range(-300, 101, 50)}, "eye ground", float(ground(*EYE)), flush=True)

def snowy(x, y, z): return -.45 + .5 * smooth(6, 60, z) - 2.5 * smooth(1.6, .4, z)
def scree(x, y, z):
    """Bands of bare rock stand out near level across the mountains; below and between them loose stone lies smooth."""
    e = 14.0; s = np.hypot(real(x + e, y) - real(x - e, y), real(x, y + e) - real(x, y - e)) / (2 * e)
    band = fbm(z / 34 + .004 * x, z * 0 + .004 * y, 12, 3) - .5 + .5 * (fbm(x * .02, y * .02, 13, 4) - .5)
    return smooth(.80, .66, s + 1.0 * band)
def strand(x, y): return smooth(3.0, .8, real(x, y))
ez = float(ground(*EYE)); eye = Vector((EYE[0], EYE[1], ez + 1.72))
L.terrain(ground, EYE, L.haze(L.ground_material(snow=.62, rock=(.02, .12), dip=(.10, .05, 0), crag=1.0), *AIR), snowy, strand, rows=900, cols=1600, rough=1.1, face=(250, 2200, 1100), scree=scree)
ocean = S.Sea(seed=9, height=.22, wind=2.4); L.haze(S.water_material(), *AIR)

K = station.Kit(AIR)
def on(x, back):
    """A spot `back` metres inland of the waterline."""
    y = shore(x) - back; return (x, y, max(1.2, float(ground(x, y))))
for i, (x, back, w, d, h, turn, wall, bays) in enumerate([
    (-70, 34, 34, 46, 9.5, .05, K.dark, 3), (-28, 40, 15, 26, 8, .05, K.pale, 1), (-112, 48, 14, 38, 7, 0, K.pale, 1), (4, 62, 9, 22, 6, 1.45, K.white, 1),
    (-20, 84, 8, 18, 5.5, 1.5, K.white, 1), (-60, 96, 8, 20, 5.5, 1.55, K.pale, 1), (22, 38, 10, 12, 5, .3, K.dark, 1), (-150, 40, 18, 30, 8, -.1, K.dark, 2),
    (-96, 100, 7, 13, 4.5, 1.4, K.white, 1), (32, 88, 9, 11, 6.2, .5, K.white, 1), (-185, 60, 9, 24, 5.5, .1, K.pale, 1), (-132, 98, 6, 9, 4, .2, K.dark, 1)]):
    K.shed(on(x, back), w, d, h, turn, wall, seed=i, bays=bays)
for x, b in ((-176, 26), (-196, 34), (-190, 14), (-210, 20)): K.tank(on(x, b), 6.5, 8)
STACKS = [(K.chimney(on(x, b), h), wide) for x, b, h, wide in ((-52, 60, 25, 1.0), (-84, 62, 21, .8), (-120, 72, 15, .6))]
for x, n in ((-40, 62), (-92, 44)): K.jetty((x, shore(x) - 6, 0), n, 0)
for x, out, turn in ((-34, 34, .02), (-47, 40, 3.1), (-150, 95, 1.1), (20, 150, .7)): K.catcher((x, shore(x) + out, 0), turn)
r = np.random.default_rng(2); wood = station.tin("scrap", .03, .16, AIR)
for i in range(70):                                              # barrels and timber lying about
    x, b = r.uniform(-170, 40), r.uniform(8, 105); p = on(x, b)
    if r.random() < .6: tube("barrel", [(p[0], p[1], p[2]), (p[0], p[1], p[2] + .9)], .33, wood, None, False)
    else: box("timber", (p[0], p[1], p[2] + .15), (r.uniform(2, 5), .3, .3), wood, None, (0, 0, r.uniform(0, 3)), 0)

C = L.cast(["stand"])
def along(a, b): p = np.array(EYE) + fwd * a + right * b; return (float(p[0]), float(p[1]))
def lie(x, y): return ground(x, y) + (1 - smooth(14, 60, np.hypot(x - EYE[0], y - EYE[1]))) * (fbm(x * .5, y * .5, 7, 4) - .5) * .10 - (np.hypot(x - EYE[0], y - EYE[1])) ** 2 / (2 * 6.371e6)
SINK = .085; tread = lambda x, y: lie(x, y) - SINK
pair = [Actor("shackleton_walk", along(4.7, -1.05), face + .02, tread, 1.0, .3, 1.15), Actor("crean_walk", along(7.3, .65), face - .03, tread, 1.03, .1, 1.10)]; me_ = Actor("worsley_walk", along(0, 0), face, tread, 1.0, .1, .92)
for o, _ in me_.parts: o.hide_render = True


class Snow:
    """A fine sheet of snow under the walkers that takes their footprints."""
    def __init__(self, a0=-1.0, a1=15.0, b0=-2.6, b1=2.2, step=.022):
        a, b = np.meshgrid(np.arange(a0, a1, step), np.arange(b0, b1, step), indexing="ij"); self.x = EYE[0] + fwd[0] * a + right[0] * b; self.y = EYE[1] + fwd[1] * a + right[1] * b; edge = np.minimum.reduce([a - a0, a1 - a, b - b0, b1 - b])
        self.z = lie(self.x, self.y) + .012 * (fbm(self.x * 5, self.y * 5, 3, 3) - .5) * smooth(0, .3, edge) - .03 * smooth(.12, 0, edge); self.ob = mesh("snow", np.stack([self.x, self.y, self.z], -1).reshape(-1, 3), grid_faces(*a.shape), bpy.data.materials["ground"])
        if self.ob.data.polygons[0].normal.z < 0: self.ob.data.flip_normals()
        for n, v in (("snow", 1.0), ("beach", 0.0)): self.ob.data.attributes.new(n, "FLOAT", "POINT").data.foreach_set("value", np.full(a.size, v, "f"))
        self.prints = []
        for man in pair:
            S_ = man.steps(); go = np.array(S_[-1][1:3]) - np.array(S_[0][1:3]); go = go * (1 + 1 / max(1, len(S_) - 1))
            self.prints += S_ + [(-9, x - k * go[0], y - k * go[1], h) for k in (1, 2) for _, x, y, h in S_]       # and the way they came
        land = bpy.data.objects["land"].data; P = np.empty(len(land.vertices) * 3, "f"); land.vertices.foreach_get("co", P); P = P.reshape(-1, 3); d = P[:, :2] - EYE; a, b = d @ fwd, d @ right
        P[:, 2] -= .30 * smooth(.14, .55, np.minimum.reduce([a - a0, a1 - a, b - b0, b1 - b])); land.vertices.foreach_set("co", P.ravel()); land.update()

    def set(self, t):
        z = self.z.copy()
        for t0, x, y, h in self.prints:
            k = float(smooth(-.10, .06, t - t0))
            if k <= 0: continue
            i = np.nonzero((np.abs(self.x - x) < .4) & (np.abs(self.y - y) < .4)); dx, dy = self.x[i] - x, self.y[i] - y; u, v = -math.sin(h) * dx + math.cos(h) * dy, math.cos(h) * dx + math.sin(h) * dy
            q = (np.abs((u - .02) / .175) ** 2.6 + np.abs(v / (.068 + .012 * np.sin(u * 14))) ** 2.6) ** (1 / 2.6) + .16 * (fbm(self.x[i] * 16, self.y[i] * 16, 6, 3) - .5); dig = smooth(1.12, .80, q); z[i] = np.minimum(z[i], self.z[i] - k * SINK * 1.15 * dig) + k * .022 * np.exp(-((q - 1.32) / .20) ** 2) * (dig < .05)
        self.ob.data.vertices.foreach_set("co", np.stack([self.x, self.y, z], -1).astype("f").ravel()); self.ob.data.update()


snow = Snow()
for x, b in ((-10, 72), (-14, 71), (-44, 78), (8, 50), (-100, 84)): L.put(C["stand"], on(x, b), r.uniform(0, 6))
n = 700; a = r.uniform(-1.1, 1.1, n); q = np.exp(r.uniform(math.log(2.5), math.log(120), n)); aa, bb = np.cos(a) * q, np.sin(a) * q; ok = ~((aa < 14.5) & (np.abs(bb + .2) < 1.7)); a, q = a[ok], q[ok]; n = len(q); P = np.array(EYE) + (fwd * np.cos(a)[:, None] + right * np.sin(a)[:, None]) * q[:, None]
L.stones("scree", np.column_stack([P, ground(P[:, 0], P[:, 1]) - .03]), np.exp(r.uniform(math.log(.04), math.log(.32), n)) * np.clip(q / 12, .5, 1.6), L.haze(material("scree", .02, .10, .8, 4, .7, .02), *AIR), 5, 3)

L.pale_sky(sc, .36, AIRV + .06, .11, sun=(.8, .45, .42), energy=2.2, angle=.12)
c = bpy.data.cameras.new("cam"); c.lens = 34; c.clip_end = 40000; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam
LIVE = []
z_at = lambda x, y: float(ground(x, y)) - .03


def frame(t, tmp):
    film.clear(LIVE); LIVE.append(S.surface(ocean, t, centre=EYE, detail=.5, ahead=55))
    for i, (top, wide) in enumerate(STACKS):
        LIVE.append(L.smoke(f"smoke{i}", top, f"{tmp}_{i}.vdb", wind=(.8, .45), length=95, r0=1.5 * wide, density=.8, t=t, seed=i, rise=.33, albedo=.12))
    for m in pair: m.set(t)
    snow.set(t); p, _ = me_.head(t)                               # Worsley follows, seen through the head of a third real walk
    cam.location = (p[0], p[1], p[2] + .10); cam.rotation_euler = (math.radians(79.5) + .010 * wobble(t, 2, .5), .008 * wobble(t, 5, .6), face + .025 * wobble(t, 7, .4))


film.shoot(A, frame)
