"""Point Wild, Elephant Island, 24 April 1916: the real coast, the shingle spit, its stones and ice, and the
surf on it. Shared by shot_beach.py and shot_farewell.py. The east side of the spit, looking out as Hurley did:
+Y is out to sea, X along the beach."""
import math
import bpy
import numpy as np
from mathutils import Vector
import sea as S, land as L
from dem import Ground
import ocean as ocean_
from common import *

AIR = .50; BRINE = None; MIDDLE = Vector((-.8, -16.0, 0))         # the middle of the beach
real = Ground("elephant-island", -61.10036, -54.85913, 87, "point-wild")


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


def build(eye=MIDDLE, near=None, clear=None):
    """The place itself, finest round `eye`. near: (x, y, x, y), a path you walk, with small stones laid close along
    it; clear(x, y, size) -> which of the bigger ones may stay. Returns the sea."""
    global BRINE; ocean = Shore(seed=4, height=.85, peak=26, wind=-math.pi / 2 - .5, white=.0008, swell=(.35, 70, .4)); BRINE = L.haze(ocean_.material_(shore=True), 2600, AIR)
    gm = L.haze(L.soak(L.ground_material(snow=.42, rock=(.014, .12), dip=(.45, .62, .3), crag=1.0), .26), 4500, AIR, 700)
    L.terrain(ground, (eye.x, eye.y), gm, snowy, on_beach, rows=2000, cols=2600, rough=1.25, face=(230, 1500, 1200))
    r = np.random.default_rng(8)
    def scatter(n, x0, x1, s0, s1, lo, hi, sink=0.0, clear=0):
        """clear: leave the middle of the beach, this far each way, to the men"""
        x = r.uniform(x0, x1, n); x = np.where(np.abs(x) < clear, np.sign(x) * (clear + np.abs(x) / clear * (x1 - clear)), x); s = r.uniform(s0, s1, n); y = shore(x) - s; z = ground(x, y)
        size = np.exp(r.uniform(math.log(lo), math.log(hi), n)); return np.stack([x, y, z - sink * size], -1), size
    stone = L.stone_material("stone", .012, .13, .26); ice = L.ice_material()
    if clear:
        every = scatter
        def scatter(*a, **k): P, s = every(*a, **k); ok = clear(P[:, 0], P[:, 1], s); return P[ok], s[ok]
    if near:
        q = np.random.default_rng(31); n = 26000; u = q.uniform(-.08, 1.12, n); x = near[0] + (near[2] - near[0]) * u + q.normal(0, 1.5, n); y = near[1] + (near[3] - near[1]) * u + q.normal(0, .8, n)
        s = np.exp(q.uniform(math.log(.014), math.log(.062), n)); L.stones("underfoot", np.column_stack([x, y, ground(x, y) - .25 * s]), s, stone, 10, 3, .62, .10, True)
    L.stones("shingle", *scatter(22000, -16, 16, -1.5, 12, .012, .06), stone, 1, 2, worn=True)
    L.stones("cobbles", *scatter(1400, -20, 20, -2, 14, .05, .20), stone, 2, 3, worn=True)
    L.stones("boulders", *scatter(420, -120, 120, 14, 85, .18, 1.1, .25, 17), stone, 9, 4, .7, .5)
    L.stones("strand", *scatter(9000, -75, 75, -1.5, 14, .06, .22, 0, 19), stone, 10, 2, worn=True)
    L.stones("brash", *scatter(260, -18, 18, 1.5, 15, .05, .24), ice, 3, 2, .7)
    L.stones("ice blocks", *scatter(90, -18, 18, 10, 17, .18, .55, .15), ice, 4, 4, .6, .45)
    R = np.array([(12.5, 18, .1, 3.2), (17.5, 17, .25, 4.6), (14.5, 5.5, -.2, 1.5), (19, 3, -.1, 2.0), (6, 17, -.35, 1.3), (-15, 26, -.3, 1.9), (12, 30, -.4, 1.6), (30, 24, .2, 5.0)])
    L.stones("reef", np.column_stack([R[:, 0], shore(R[:, 0]) + R[:, 1], R[:, 2]]), R[:, 3], L.ground_material("reef", snow=.12), 5, 5, .75, .5)
    B = np.array([(-95, 420, 16), (-230, 900, 34), (40, 1500, 42), (-20, 700, 9)], float)
    L.stones("bergs", np.column_stack([B[:, 0], B[:, 1], B[:, 2] * -.1]), B[:, 2], L.haze(L.ice_material(), 2600, AIR), 6, 4, .45, .5)
    return ocean


def lie(x, y, eye=MIDDLE):
    """Where the ground really is, as land.terrain() leaves it round `eye`."""
    return ground(x, y) + (1 - smooth(14, 60, np.hypot(x - eye.x, y - eye.y)) * (1 - on_beach(x, y))) * (fbm(x * .5, y * .5, 7, 4) - .5) * .10 - .015
