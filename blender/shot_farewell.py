"""Point Wild, 24 April 1916, from the James Caird: rowed out through the surf,
looking back at the men left behind (references/photos/2-farewell.jpg from the
other side), then round to the others in the boat, under sail. You are Worsley, steering. Real coast.

blender -b --python blender/shot_farewell.py -- [--width 960] [--samples 48] [--t 0] [--out renders/farewell.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import film, sea as S, land as L
from act import wobble
from actors import Actor
from boat import EYE, Ride, aboard, inside
from caird import deck_z
from dem import Ground
from rig import Rig
import ocean as ocean_
from common import *

A = film.args(argparse.ArgumentParser(), "renders/farewell.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
real = Ground("elephant-island", -61.10036, -54.85913, 87, "point-wild")     # the east side of the spit, looking out as Hurley did


def shore(x): return -4 + 2.5 * np.sin(x * .07 + 1) + 3 * (fbm(x * .06 + 20, x * 0 + 4, 3, 3) - .5)


def ground(x, y):
    """The map, with the shingle spit it is too coarse to show shaped in."""
    s = shore(x) - y                                             # metres inland of the waterline
    beach = np.where(s < 0, np.maximum(s * .10, -7), np.minimum(s * .085, 1.0) + smooth(12, 22, s) * 1.5)
    k = smooth(85, 45, np.abs(x)) * smooth(60, 30, s) * smooth(-70, -35, s)
    return real(x, y) * (1 - k) + beach * k


on_beach = lambda x, y: smooth(60, 40, np.abs(x)) * smooth(40, 25, shore(x) - y)


def steep(x, y, e=5.0): return np.hypot(real(x + e, y) - real(x - e, y), real(x, y + e) - real(x, y - e)) / (2 * e)


def glacier(x, y):
    """The ice west of the headland, down to its cliffs in the bay."""
    b = math.radians(87); e, n = 338 + x * math.cos(b) + y * math.sin(b), -285 - x * math.sin(b) + y * math.cos(b)      # metres east and north, as in tools/build-point-wild.py
    return smooth(285, 235, e + (n + 700) * .12) * smooth(-520, -440, e) * smooth(-560, -610, n)


def snowy(x, y, z):
    """Snow cannot lie on the cliffs, only on their ledges and in their gullies:
    Hurley's picture of this peak (south/053) is black rock, streaked."""
    s = shore(x) - y; b = on_beach(x, y); ice = glacier(x, y); n = lambda f, k: fbm(x * f, y * f, k, 4) - .5
    hold = np.clip(smooth(1.35, .60, steep(x, y) + .5 * n(.03, 9)) + np.clip((real(x, y) - z) * .10, -.35, .45), 0, 1)
    lying = -1.5 + 1.45 * smooth(6, 12.5, s + 5 * (fbm(x * .35 + 7, y * .35 + 7, 8, 4) - .5))
    k = (.48 + .25 * smooth(10, 60, z) - 1.15 * (1 - hold)) * (1 - ice) + 1.9 * ice
    return np.where(z < 2.4 + 2.2 * n(.09, 4), np.where(ice > .5, .2, -3), k - .5 * smooth(9, 5, z) * smooth(-.05, .2, n(.12, 6))) * (1 - b) + b * lying


IN = lambda q: 1.5 + .13 * np.maximum(q, 0)                      # how fast the breakers come in, by distance out


def crest(x, tb):
    """The breaker nearest the beach that has begun to topple, at each x and moment."""
    g = np.linspace(.3, 13, 64); X = np.repeat(x[:, None], 64, 1); D = np.repeat(g[None], len(x), 0); ph = ocean_.phase(X.ravel(), D.ravel(), np.repeat(tb, 64), 5.6, IN, 5).reshape(X.shape); hit = np.diff(np.floor(ph), axis=1) != 0; i = hit.argmax(1); d = g[i] + .1
    lift, push, fresh, old = ocean_.surf(x, d - .35, tb, 5.6, IN, TALL, WHITE, 5); return shore(x) + d, fresh * hit.any(1), lift, -1.0


TALL = lambda q: .80 * smooth(36, 11, q) * smooth(-.6, 4.5, q); WHITE = lambda q: smooth(14, 5, q)


class Shore(ocean_.Ocean):
    """Low swell that steepens, topples and washes up the beach."""
    def __call__(self, x, y, t, spacing=None, lip=True):
        X, Y, Z, foam, f, slope, aged = super().__call__(x, y, t, spacing, lip); d = y - shore(x); k = (np.hypot(x, y) < 150) & (d > -6) & (d < 60)
        if k.any():
            a, b = x[k], d[k]; calm = smooth(-.5, 4, np.maximum(-ground(a, y[k]), 0)); X[k] = a + (X[k] - a) * calm; Y[k] = y[k] + (Y[k] - y[k]) * calm; Z[k] *= calm
            lift, push, fresh, old = ocean_.surf(a, b, t, 5.6, IN, TALL, WHITE, 5)
            Z[k] += lift; Y[k] -= push
            c = ocean_.phase(a, 0 * b, t, 5.6, IN, 5) % 1
            run = smooth(0, .20, c) * smooth(1, .22, c) * (.6 + .8 * vnoise(a * .12, a * 0 + np.floor(ocean_.phase(a, 0 * b, t, 5.6, IN, 5)), 16)); Z[k] += .21 * run * smooth(5, .5, b)      # each wave runs up the shingle, then drains back
            foam[k] = np.maximum(foam[k], fresh); aged[k] = np.maximum(aged[k], old); self.thin = np.zeros_like(Z); Z[k], foam[k], aged[k], self.thin[k] = ocean_.swash(a, X[k], Y[k], Z[k], foam[k], aged[k], t, lambda u, v: ground(u, v) - .03, -b, -.5 + 2.3 * run, 5)
        else: self.thin = None
        return X, Y, Z, foam, f, slope, aged


AIR = .50
eye = Vector((-.8, -16.0, 0))                                   # middle of the beach: where the ground is finest
ocean = Shore(seed=4, height=.85, peak=26, wind=-math.pi / 2 - .5, white=.0008, swell=(.35, 70, .4)); BRINE = L.haze(ocean_.material_(shore=True), 2600, AIR)
gm = L.haze(L.soak(L.ground_material(snow=.42, rock=(.014, .12), dip=(.45, .62, .3), crag=1.0), .26), 4500, AIR, 700)
L.terrain(ground, (eye.x, eye.y), gm, snowy, on_beach, rows=2000, cols=2600, rough=1.25, face=(230, 1500, 1200))

r = np.random.default_rng(8)
def scatter(n, x0, x1, s0, s1, lo, hi, sink=0.0, clear=0):
    """clear: leave the middle of the beach, this far each way, to the men"""
    x = r.uniform(x0, x1, n); x = np.where(np.abs(x) < clear, np.sign(x) * (clear + np.abs(x) / clear * (x1 - clear)), x); s = r.uniform(s0, s1, n); y = shore(x) - s; z = ground(x, y)
    size = np.exp(r.uniform(math.log(lo), math.log(hi), n)); return np.stack([x, y, z - sink * size], -1), size
stone = L.stone_material("stone", .012, .13, .26); ice = L.ice_material()
L.stones("shingle", *scatter(22000, -16, 16, -1.5, 12, .012, .06), stone, 1, 2, worn=True)
L.stones("cobbles", *scatter(1400, -20, 20, -2, 14, .05, .20), stone, 2, 3, worn=True)
L.stones("boulders", *scatter(420, -120, 120, 14, 85, .18, 1.1, .25, 17), stone, 9, 4, .7, .5)
L.stones("strand", *scatter(9000, -75, 75, -1.5, 14, .06, .22, 0, 19), stone, 10, 2, worn=True)
L.stones("brash", *scatter(260, -18, 18, 1.5, 15, .05, .24), ice, 3, 2, .7)
L.stones("ice blocks", *scatter(90, -18, 18, 10, 17, .18, .55, .15), ice, 4, 4, .6, .45)
R = np.array([(12.5, 18, .1, 3.2), (17.5, 17, .25, 4.6), (14.5, 5.5, -.2, 1.5), (19, 3, -.1, 2.0), (6, 17, -.35, 1.3), (-3.5, 9, -.5, 1.1), (-15, 26, -.3, 1.9), (12, 30, -.4, 1.6), (30, 24, .2, 5.0)])
L.stones("reef", np.column_stack([R[:, 0], shore(R[:, 0]) + R[:, 1], R[:, 2]]), R[:, 3], L.ground_material("reef", snow=.12), 5, 5, .75, .5)
B = np.array([(-95, 420, 16), (-230, 900, 34), (40, 1500, 42), (-20, 700, 9)], float)
L.stones("bergs", np.column_stack([B[:, 0], B[:, 1], B[:, 2] * -.1]), B[:, 2], L.haze(L.ice_material(), 2600, AIR), 6, 4, .45, .5)

# The men, strung along the tide line as in the photograph, facing the boat.
def lie(x, y): return ground(x, y) + (1 - smooth(14, 60, np.hypot(x - eye.x, y - eye.y)) * (1 - on_beach(x, y))) * (fbm(x * .5, y * .5, 7, 4) - .5) * .10 - .015
men = [Actor(who, (x, float(shore(x)) - s), turn, lie, size, start, rate) for x, s, who, turn, size, start, rate in (      # x along the beach, metres up from the water, turn; in knots, as Hurley caught them
    (-6.7, 6.6, "hail_a", -.22, 1.00, 0, .95), (-5.9, 8.4, "wave_d", -.20, .97, 5.0, 1), (-5.2, 6.3, "hail_b", -.16, 1.03, 1.2, 1), (-3.7, 6.2, "wave_a", -.12, .98, 6.4, .93), (-3.0, 8.0, "hail_a", -.10, 1.02, 6.3, 1.05), (-1.9, 5.9, "hail_b", -.06, .99, 5.4, .94),
    (-.6, 6.1, "still", 0, 1.04, 4.0, .9), (.5, 6.5, "hail_a", .02, 1.05, 3.2, .97), (1.2, 5.6, "wave_b", .04, .96, 2.6, 1.04), (1.9, 6.2, "hail_b", .07, 1.0, 8.3, 1.03), (3.7, 7.6, "hail_c", .12, 1.02, 0, .95), (5.1, 6.0, "wave_c", .18, 1.01, 3.1, .95), (6.0, 6.9, "hail_a", .20, .98, 9.4, 1))]

boat = bpy.data.objects["caird"]
for n in ("mcnish", "crean", "shackleton"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
crew = [aboard(n, boat) for n in ("sit_port", "sit_star")]; boss = aboard("boss_off", boat)
for k in (-1, 1):                                                # the oars are in, laid along the deck
    P = [(k * .20, y, float(deck_z(k * .20, y)) + .045) for y in np.linspace(-.45, 2.45, 12)]; tube("oar", P, .024, bpy.data.materials["wood"], boat, False); box("blade", (k * .20, 2.75, float(deck_z(k * .2, 2.75)) + .05), (.13, .62, .02), bpy.data.materials["wood"], boat, bevel=.004)
rig = Rig(boat, ("main", "jib", "mizzen"), lee=1, sheet=.62, blow=.45, held=False)      # a fresh west wind on the port beam
ride = Ride(ocean, lambda t: (-.8 + .02 * t, 11.0 + 1.25 * t), 13); LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; turn = float(smooth(4.9, 7.5, t)); at = M @ (EYE + Vector((-.26 * (1 - turn), .10, .10)))   # leaning out past the mizzen to see them
    LIVE.append(S.surface(ocean, t, inside(M), (at.x, at.y), .8, mat=BRINE)); ocean_.tick(t); LIVE.extend(o for o in [ocean_.spatter(ocean, t, crest, 5.6, -26, 26, at)] if o); [m.set(t) for m in crew]
    for m in men: m.set(t)
    boss.set(t); rig.set(t); w = lambda i, r=1.0: wobble(t, i, r)
    cam.location = at
    cam.rotation_euler = (math.radians(87.5 - 3.5 * turn) + (.25 * pitch) * (1.6 * turn - 1) + .008 * w(6, 1.1), .30 * roll * (1.6 * turn - 1), math.pi - 3.22 * turn + .035 * w(8, .5))


L.pale_sky(sc, .40, AIR + .02, .07, sun=(-.5, .55, .5), energy=1.3)
c = bpy.data.cameras.new("cam"); c.lens = 26; c.clip_end = 30000; c.clip_start = .02; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam
film.shoot(A, frame)
