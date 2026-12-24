"""Point Wild, 24 April 1916, from the James Caird: rowed out through the surf,
looking back at the men left behind (references/photos/2-farewell.jpg from the
other side), then round to the open sea. You are Worsley, steering. Real coast.

blender -b --python blender/shot_farewell.py -- [--width 960] [--samples 48] [--t 0] [--out renders/farewell.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import film, sea as S, land as L
from act import Man, wobble
from actors import Actor
from boat import EYE, Oars, Ride, inside
from caird import deck_z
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
eye = Vector((-.8, -16.0, 0))                                   # middle of the beach: where the ground is finest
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

# The men, strung along the tide line as in the photograph, facing the boat.
def lie(x, y): return ground(x, y) + (1 - smooth(14, 60, np.hypot(x - eye.x, y - eye.y)) * (1 - on_beach(x, y))) * (fbm(x * .5, y * .5, 7, 4) - .5) * .10 - .015
men = [Actor(who, (x, float(shore(x)) - s), turn, lie, size, start, rate) for x, s, who, turn, size, start, rate in (
    (-8.6, 6.4, "wave_b", -.25, 1.00, 0, .95), (-7.3, 8.6, "still", -.2, .97, 1.0, 1), (-6.1, 6.0, "wave_a", -.18, 1.03, 1.2, 1), (-4.2, 7.4, "wave_d", -.1, .99, .3, .92), (-3.1, 5.6, "wave_c", -.05, 1.0, 0, 1), (-1.5, 5.2, "still", 0, 1.04, 4.0, .9),
    (-.3, 7.2, "wave_b", .02, .98, 2.6, 1.04), (.9, 10.4, "step_down", .05, 1.02, 0, 1.05), (2.1, 5.6, "wave_d", .1, 1.02, 5.0, 1), (3.1, 6.3, "wave_a", .1, .96, 6.4, .93), (5.2, 5.9, "wave_c", .2, 1.03, 3.1, .95), (6.9, 7.8, "step_down", .2, .97, 1.5, .9), (8.3, 6.2, "wave_b", .25, 1.01, 5.2, .9))]

boat = bpy.data.objects["caird"]; C = L.cast(["row_port", "row_star", "bow"], "boatmen.blend")
for n in ("mcnish", "crean"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
rowers = Oars(boat, C, L.put, Man, deck_z); boss = Man(bpy.data.objects["shackleton"])
ride = Ride(ocean, lambda t: (-.8 + .02 * t, 11.0 + 1.25 * t + rowers.surge(t)), 13); LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; turn = float(smooth(8.0, 10.6, t)); at = M @ (EYE + Vector((-.26 * (1 - turn), .10, .10)))   # leaning out past the mizzen to see them
    LIVE.append(S.surface(ocean, t, inside(M), (at.x, at.y), .8)); rowers.set(t)
    for m in men: m.set(t)
    w = lambda i, r=1.0: wobble(t, i, r); back = float(smooth(1.0, 2.0, t) * smooth(6.5, 5.6, t))      # Shackleton looks round once at the beach
    boss.pose(hips=(.02 * w(1), .015 * w(2), 0), hips_=(-.3 * pitch, -.3 * roll, -.35 * back), chest=(-.3 * pitch, -.35 * roll, -.45 * back + .05 * w(3)), head=(.04 * w(4), -.2 * roll, -.85 * back + .10 * w(5, .7)))
    cam.location = at
    cam.rotation_euler = (math.radians(87.5 - 3.5 * turn) + (.25 * pitch) * (1.6 * turn - 1) + .008 * w(6, 1.1), .30 * roll * (1.6 * turn - 1), math.pi - 2.25 * turn + .035 * w(8, .5))


L.pale_sky(sc, .40, AIR + .02, .07, sun=(-.5, .55, .5), energy=1.3)
c = bpy.data.cameras.new("cam"); c.lens = 26; c.clip_end = 30000; c.clip_start = .02; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam
film.shoot(A, frame)
