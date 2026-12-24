"""Stromness, 20 May 1916: three ragged men come down off the mountains.
You are Worsley, last of the three. Real terrain; the station's layout is
approximate, set along the real shore.

blender -b --python blender/shot_stromness.py -- [--width 960] [--samples 48] [--t 0] [--out renders/stromness.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import render, sea as S, land as L, station
from dem import Ground
from common import *

ap = argparse.ArgumentParser(); ap.add_argument("--width", type=int, default=960); ap.add_argument("--samples", type=int, default=48)
ap.add_argument("--t", type=float, default=0); ap.add_argument("--out", default="renders/stromness.exr")
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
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
def strand(x, y): return smooth(3.0, .8, real(x, y))
ez = float(ground(*EYE)); eye = Vector((EYE[0], EYE[1], ez + 1.72))
L.terrain(ground, EYE, L.haze(L.ground_material(snow=.62), *AIR), snowy, strand, rows=900, cols=1600, rough=1.1)
ocean = S.Sea(seed=9, height=.22, wind=2.4); S.surface(ocean, A.t, centre=EYE, detail=.5, ahead=55); L.haze(bpy.data.materials["water"], *AIR)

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
R = os.path.dirname(os.path.abspath(A.out))
for i, (x, b, h, wide) in enumerate(((-52, 60, 25, 1.0), (-84, 62, 21, .8), (-120, 72, 15, .6))):
    L.smoke(f"smoke{i}", K.chimney(on(x, b), h), f"{R}/smoke{i}.vdb", wind=(.8, .45), length=95, r0=1.1 * wide, density=.42, t=A.t, seed=i, rise=.33)
for x, n in ((-40, 62), (-92, 44)): K.jetty((x, shore(x) - 6, 0), n, 0)
for x, out, turn in ((-34, 34, .02), (-47, 40, 3.1), (-150, 95, 1.1), (20, 150, .7)): K.catcher((x, shore(x) + out, 0), turn)
r = np.random.default_rng(2); wood = station.tin("scrap", .03, .16, AIR)
for i in range(70):                                              # barrels and timber lying about
    x, b = r.uniform(-170, 40), r.uniform(8, 105); p = on(x, b)
    if r.random() < .6: tube("barrel", [(p[0], p[1], p[2]), (p[0], p[1], p[2] + .9)], .33, wood, None, False)
    else: box("timber", (p[0], p[1], p[2] + .15), (r.uniform(2, 5), .3, .3), wood, None, (0, 0, r.uniform(0, 3)), 0)

C = L.cast(["walk_a", "walk_b", "stand", "walk_c"])
def step(ahead, side): p = np.array(EYE) + fwd * ahead + right * side; return (float(p[0]), float(p[1]), float(ground(*p)) - .04)
L.put(C["walk_a"], step(5.2, -1.15), face + .05); L.put(C["walk_b"], step(8.6, .55), face - .04, 1.02)
for x, b in ((-10, 72), (-14, 71), (-44, 78), (8, 50), (-100, 84)): L.put(C["stand"], on(x, b), r.uniform(0, 6))
n = 700; a = r.uniform(-1.1, 1.1, n); q = np.exp(r.uniform(math.log(2.5), math.log(120), n)); P = np.array(EYE) + (fwd * np.cos(a)[:, None] + right * np.sin(a)[:, None]) * q[:, None]
L.stones("scree", np.column_stack([P, ground(P[:, 0], P[:, 1]) - .03]), np.exp(r.uniform(math.log(.04), math.log(.32), n)) * np.clip(q / 12, .5, 1.6), L.haze(material("scree", .02, .10, .8, 4, .7, .02), *AIR), 5, 3)

L.pale_sky(sc, .36, AIRV + .06, .11, sun=(.8, .45, .42), energy=2.2, angle=.12)
c = bpy.data.cameras.new("cam"); c.lens = 34; c.clip_end = 40000; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam
cam.location = eye; cam.rotation_euler = (math.radians(79.5), 0, face)
render.setup(sc, A.samples); sc.render.resolution_x, sc.render.resolution_y = A.width, A.width * 9 // 16
sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.filepath = os.path.abspath(A.out); t1 = time.time()
bpy.ops.render.render(write_still=True); print(f"stromness setup {t1 - t0:.1f} render {time.time() - t1:.1f}", flush=True)
