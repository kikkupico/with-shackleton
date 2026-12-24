"""Point Wild, 24 April 1916: the men left behind wave the boat away.
Composed after references/photos/2-farewell.jpg, on the real coast.

blender -b --python blender/shot_farewell.py -- [--width 960] [--samples 48] [--t 0] [--out renders/farewell.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import film, sea as S, land as L
from act import Man, wave_arms
from dem import Ground
from common import *

A = film.args(argparse.ArgumentParser(), "renders/farewell.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
real = Ground("elephant-island", -61.0978, -54.8654, 20)


def shore(x): return -4 + 2.5 * np.sin(x * .07 + 1) + 3 * (fbm(x * .06 + 20, x * 0 + 4, 3, 3) - .5)


def ground(x, y):
    """The map, with the shingle spit it is too coarse to show shaped in."""
    s = shore(x) - y                                             # metres inland of the waterline
    beach = np.where(s < 0, np.maximum(s * .10, -7), np.minimum(s * .085, 1.0) + smooth(12, 22, s) * 1.5)
    k = smooth(85, 45, np.abs(x)) * smooth(60, 30, s) * smooth(-70, -35, s)
    return real(x, y) * (1 - k) + beach * k


on_beach = lambda x, y: smooth(60, 40, np.abs(x)) * smooth(40, 25, shore(x) - y)


def snowy(x, y, z):
    s = shore(x) - y; b = on_beach(x, y)
    lying = -1.5 + 1.45 * smooth(6, 12.5, s + 5 * (fbm(x * .35 + 7, y * .35 + 7, 8, 4) - .5))
    return np.where(z < 2.5, -3, .48 + .25 * smooth(10, 60, z)) * (1 - b) + b * lying


class Shore(S.Sea):
    """Low swell that steepens and breaks on the beach."""
    def __call__(self, x, y, t, spacing=None, lip=True):
        X, Y, Z, foam, f, slope = super().__call__(x, y, t, spacing, lip)
        depth = np.maximum(-ground(x, y), 0); d = y - shore(x); near = np.hypot(x, y) < 160
        ph = d / 7.5 + t / 3.2 + 1.2 * fbm(x * .05 + 3, d * .02 + 3, 5, 3); c = ph - np.floor(ph)
        env = smooth(0, 4, d) * smooth(30, 9, d) * near; crest = np.exp(-((c - .5) / .11) ** 2) * (.4 + 1.1 * vnoise(x * .09 + np.floor(ph) * 7, d * 0 + 2, 6))
        Z = Z * smooth(-.5, 3.5, depth) + .42 * crest * env
        wash = smooth(1.6, -.4, d + 2.5 * (fbm(x * .4 + 9, d * .2 + t * .2, 15, 4) - .5)) * near
        trail = env * smooth(.5, .75, fbm(x * .3 + 2, d * .5 + 8, 14, 4) + .22 * np.exp(-((c - .66) / .2) ** 2)) * .5
        return X, Y, Z, np.clip(np.maximum.reduce([foam * .8, wash * .85, trail, crest * env * .85]), 0, 1), f, slope


AIR = .50
eye = Vector((1.5, float(shore(1.5)) - 21.5, 4.6))
ocean = Shore(seed=4, height=.75, wind=-math.pi / 2 - .5)
L.haze(S.water_material(), 2600, AIR)
gm = L.haze(L.ground_material(snow=.42), 3200, AIR)
L.terrain(ground, (eye.x, eye.y), gm, snowy, on_beach, rows=900, cols=1500, rough=1.7)

r = np.random.default_rng(8)
def scatter(n, x0, x1, s0, s1, lo, hi, sink=0.0):
    x = r.uniform(x0, x1, n); s = r.uniform(s0, s1, n); y = shore(x) - s; z = ground(x, y)
    size = np.exp(r.uniform(math.log(lo), math.log(hi), n)); return np.stack([x, y, z - sink * size], -1), size
stone = material("stone", .015, .10, .45, 5, .6, .01); ice = L.ice_material()
L.stones("shingle", *scatter(16000, -16, 16, -1, 12, .012, .06), stone, 1, 1)
L.stones("cobbles", *scatter(500, -20, 20, -2, 14, .06, .16), stone, 2, 2)
L.stones("brash", *scatter(260, -18, 18, 1.5, 15, .05, .24), ice, 3, 2, .7)
L.stones("ice blocks", *scatter(90, -18, 18, 10, 17, .18, .55, .15), ice, 4, 4, .6, .45)
R = np.array([(17, 9, .2, 3.4), (22, 13, .3, 4.2), (14.5, 5.5, -.2, 1.5), (19, 3, -.1, 2.0), (6, 17, -.35, 1.3), (-3.5, 9, -.5, 1.1), (-15, 26, -.3, 1.9), (12, 30, -.4, 1.6), (30, 24, .2, 5.0)])
L.stones("reef", np.column_stack([R[:, 0], shore(R[:, 0]) + R[:, 1], R[:, 2]]), R[:, 3], L.ground_material("reef", snow=.12), 5, 5, .5, .5)
B = np.array([(-95, 420, 16), (-230, 900, 34), (40, 1500, 42), (-20, 700, 9)], float)
L.stones("bergs", np.column_stack([B[:, 0], B[:, 1], B[:, 2] * -.1]), B[:, 2], L.haze(L.ice_material(), 2600, AIR), 6, 4, .45, .5)

# The men, spread along the tide line as in the photograph.
names = ["wave_high", "wave_left", "both", "stand", "wave", "lean", "brow", "wave_step"]; C = L.cast(names)
line = [(-6.9, 9.6, "wave_high", 0), (-6.0, 11.6, "brow", .1), (-4.9, 9.4, "wave", -.1), (-3.0, 9.2, "wave_high", .05), (-2.0, 11.9, "lean", .1), (-.7, 8.6, "wave_left", 0), (1.1, 8.4, "stand", 0),
        (2.7, 9.2, "wave_high", -.05), (3.5, 8.2, "wave", .1), (4.3, 8.0, "wave_step", 0), (6.6, 9.4, "both", 0), (8.4, 8.4, "wave_high", .12)]
UP = {"wave_high": "R", "wave_left": "R", "both": "LR", "stand": "", "wave": "R", "lean": "R", "brow": "", "wave_step": "LR"}
men = []
for x, s, who, turn in line:
    y = float(shore(x)) - s; o = L.put(C[who], (x, y, float(ground(x, y)) - .02), turn + r.normal(0, .06), r.uniform(.95, 1.05)); men.append((Man(o), UP[who], r.uniform(0, 9), r.uniform(.7, 1.15)))

# The Caird under oars, bow to the open sea.
boat = bpy.data.objects["caird"]; wood = bpy.data.materials["wood"]; oars = []
for k in (-1, 1):
    for y in (.1, -.6):
        e = link(bpy.data.objects.new("oarlock", None), boat); e.location = (k * 1.0, y, .88); oars.append((e, k))
        tube("oar", [(-k * .75, 0, .28), (0, 0, 0), (k * 2.4, 0, -.82)], .032, wood, e, False); box("blade", (k * 2.55, 0, -.87), (.55, .02, .15), wood, e, (0, k * .33, 0), .004)
LIVE = []


def frame(t, tmp):
    film.clear(LIVE); LIVE.append(S.surface(ocean, t, centre=(eye.x, eye.y), detail=.7, ahead=50))
    for m, up, seed, energy in men: wave_arms(m, t, seed, up, energy)
    # Four oars: a long pull, blades lifted on the way back; she surges with each stroke.
    p = t * 2 * math.pi / 2.3; bx, by = -.8, 40 + t * 1.25 + .10 * math.sin(p - 1.2)
    q = ocean(np.array([bx, bx, bx - 1, bx + 1]), np.array([by - 2, by + 2, by, by]), t, np.ones(4))[2]
    boat.location = (bx, by, float(q.mean())); boat.rotation_euler = (math.atan2(q[1] - q[0], 4) + .012 * math.sin(p), math.atan2(q[2] - q[3], 2) * .7, .06 + .02 * math.sin(t * .5))
    for n, (e, k) in enumerate(oars): e.rotation_euler = (0, -k * (.02 + .13 * max(-.5, math.cos(p + n * .06))), -k * .50 * math.sin(p + n * .06))


L.pale_sky(sc, .40, AIR + .02, .07, sun=(-.5, -.35, .6), energy=.9)
c = bpy.data.cameras.new("cam"); c.lens = 31; c.clip_end = 30000; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam
cam.location = eye; cam.rotation_euler = (math.radians(86.5), 0, 0)
film.shoot(A, frame)
