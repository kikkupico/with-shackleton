"""Cave Cove, South Georgia, shaped from Shackleton's own plan (references/south/058) and
Worsley's account, set into the real hills: cliffs 90 ft at the mouth and 60 ft by the
beach, boulders, the cave on the left. Shared by shot_landfall.py and shot_landing.py.
Origin in the gap; +Y runs south into the cove. Cave Cove is at 54.1853 S, 37.4072 W."""
import math
import numpy as np
import land as L
from dem import Ground
import ocean as ocean_
from common import *

BEACH, GAP = 52.0, 5.0                                           # metres to the beach, half-width of the gap
LAT, LON = -54.1853 + (740 - 733 + BEACH) / 111132, -37.4072 + 40 / (111320 * math.cos(math.radians(54.1853))); real = Ground("south-georgia", LAT, LON, 180)


def shore(x): return BEACH + 2.5 * (fbm(x * .08 + 20, x * 0 + 4, 3, 3) - .5) - .004 * x ** 2


def inland(x, y):
    """Metres in from the foot of the cliffs; negative on the water and the beach."""
    n = 9 * (fbm(x * .045 + 30, y * .045 + 30, 6, 4) - .5) + 2.6 * (fbm(x * .22 + 9, y * .22 + 30, 16, 4) - .5)
    gully = 7 * np.maximum(fbm(x * .02 + 60, y * .02 + 60, 21, 3) - .52, 0) / .2 + 2.2 * np.abs(2 * fbm(x * .07 + 60, y * .07 + 60, 22, 3) - 1)
    a, b = np.abs(x) - np.interp(y, (0, BEACH, BEACH + 60), (25, 40, 34)), y + 5 + .10 * np.abs(x); k = 16.0; h = np.maximum(k - np.abs(a - b), 0) / k      # headlands worn round, not square
    return np.minimum(a, b) - h * h * k / 4 + n - gully * smooth(-6, 10, np.minimum(a, b))


def ground(x, y):
    """Shackleton's plan of the cove near by, the map beyond it."""
    s = y - shore(x); d = inland(x, y); far = smooth(170, 420, np.hypot(x, y - 30))
    floor = np.where(s < 0, np.maximum(s * .14, -7), np.minimum(s * .13, 2.4) + 1.6 * smooth(16, 20, s) + 1.8 * smooth(30, 35, s) + 40 * smooth(38, 210, s) * (.75 + .5 * fbm(x * .02 + 7, y * .02 + 7, 12, 4))
                     + smooth(20, 34, s) * (1.9 * fbm(x * .11 + 7, y * .11 + 7, 9, 4) + .8 * fbm(x * .55 + 7, y * .55 + 7, 10, 3) - 1.3))      # two small terraces, then steep tussock
    top = np.interp(y, (-10, 0, BEACH, BEACH + 25, BEACH + 60), (29, 28, 15.5, 11, 3)) * (.82 + .36 * fbm(x * .035 + 3, y * .035 + 3, 8, 3))
    ledge = .55 * smooth(0, 2.6, d) + .12 * smooth(3.4, 4.2, d) + .33 * smooth(4.6, 7.5, d)
    cliff = np.maximum(floor, 0) * smooth(-2, 3, d) + top * ledge + 34 * smooth(8, 150, d)
    z = np.where(d > 0, np.maximum(cliff, floor), floor)
    return z * (1 - far) + real(x, y) * far


rng = np.random.default_rng(31); n = 34; side = np.where(np.arange(n) % 2, 1, -1)
rx = side * (GAP + 1.8 + 25 * np.linspace(0, 1, n) ** 1.25 + rng.uniform(0, 1.2, n)); ry = rng.normal(0, 2.6, n) - .05 * np.abs(rx); rs = rng.uniform(1.3, 3.4, n) * np.where(np.abs(rx) < 11, .8, 1.1)
PERIOD = 5.6; SPEED = lambda q: 3.4 + .05 * np.maximum(q, 0)       # seconds between breakers; metres a second


class Reef(ocean_.Ocean):
    """Swell from astern that rears and breaks on the reef and washes the beach."""
    land = staticmethod(lambda x, y: ground(x, y))               # a scene that reshapes the beach puts its own here

    def __call__(self, x, y, t, spacing=None, lip=True):
        X, Y, Z, foam, f, slope, aged = super().__call__(x, y, t, spacing, lip); k = (np.hypot(x, y) < 130) & (y > -95)
        if k.any():
            a, b = x[k], y[k]; ax = np.abs(a); off = smooth(GAP, GAP + 9, ax) * smooth(80, 50, ax); d = -b - .05 * ax; calm = 1 - .5 * smooth(-4, 14, b); X[k] = a + (X[k] - a) * calm; Y[k] = b + (Y[k] - b) * calm; Z[k] *= calm      # the gap itself stays green
            tall = lambda q: .34 * smooth(95, 35, q) * smooth(-45, -20, q) + 1.2 * off * np.where(q > 1, np.exp(-((q - 1) / 9) ** 2), np.exp(-((q - 1) / 13) ** 2)); white = lambda q: off * smooth(6.5, 0, q) * smooth(-32, -14, q)
            lift, push, fresh, old = ocean_.surf(a, d, t, PERIOD, SPEED, tall, white, 14, 3.6); Z[k] += lift; Y[k] += push
            foam[k] = np.maximum(foam[k], fresh); aged[k] = np.maximum(aged[k], old)
        self.thin = np.zeros_like(Z); k = (np.abs(x) < 46) & (np.abs(y - shore(x)) < 9)
        if k.any(): a = x[k]; Z[k], foam[k], aged[k], self.thin[k] = ocean_.swash(a, X[k], Y[k], Z[k], foam[k], aged[k], t, self.land, y[k] - shore(a), -.35 + 1.25 * math.sin(2 * math.pi * t / PERIOD), 5)
        return X, Y, Z, foam, f, slope, aged


on_beach = lambda x, y: smooth(1, -1, inland(x, y)) * smooth(-30, -20, y - shore(x)) * smooth(20, 15, y - shore(x))
def snowy(x, y, z): return np.where(z < 5, -3, .02 + .62 * smooth(9, 26, z) - .55 * smooth(3, -3, inland(x, y)) * smooth(60, 25, z)) * (1 - on_beach(x, y)) - 2 * on_beach(x, y)       # black faces, snow lying along the tops


def cave(rock):
    """The hollow under the cliff on the left, behind its row of icicles."""
    g = np.random.default_rng(15); y = BEACH + np.linspace(-9, 5, 15); x = np.linspace(-46, -30, 161); x = np.array([x[np.argmax(inland(x, x * 0 + b) < .3)] for b in y])
    L.stones("brow", np.stack([x - .6, y, 5.0 + g.normal(0, .25, 15)], -1), g.uniform(1.5, 2.3, 15), rock, 6, 4, .75, .4)
    m = 46; b = np.sort(g.uniform(y[0], y[-1], m)); a = np.interp(b, y, x) + g.uniform(.5, 1.3, m); h = np.clip(g.lognormal(.75, .45, m), .7, 4.4); w = .05 + .035 * h; V, F = [], []
    u = np.linspace(0, 1, 9); c = np.linspace(0, 2 * math.pi, 7, endpoint=False)
    for i in range(m):
        q = w[i] * (1 - u) ** .8 * (1 + .25 * np.sin(u * 17 + i)) + .004; n = len(V) * 63
        V.append(np.stack([a[i] + np.outer(q, np.cos(c)), b[i] + np.outer(q, np.sin(c)), 5.3 - np.repeat(u[:, None] * h[i], 7, 1)], -1).reshape(-1, 3))
        F += [(n + j * 7 + k, n + j * 7 + (k + 1) % 7, n + (j + 1) * 7 + (k + 1) % 7, n + (j + 1) * 7 + k) for j in range(8) for k in range(7)]
    mesh("icicles", np.concatenate(V), F, L.ice_material(), True)


def build(air, centre, clear=None, near=2, lie=ground):
    """Terrain, reef, stones, tussock and cave. centre: where detail is finest. clear(x, y,
    size): False where a stone would be in the way. lie: the ground, if a scene reshapes it."""
    rock = L.haze(L.soak(L.ground_material("cliff", snow=.30, rock=(.012, .085)), .30), 3000, air)
    L.terrain(lie, centre, rock, snowy, on_beach, near=near, far=22000, rows=1500, cols=2000, rough=1.9, relief=lambda x, y: (.16 + .84 * smooth(170, 500, np.hypot(x, y))) * (1 - on_beach(x, y)) * smooth(-3, 1, inland(x, y)))
    L.stones("reef", np.column_stack([rx, ry, .30 - .38 * rs]), rs, L.ground_material("reef", snow=-2, rock=(.010, .06)), 5, 5, .85, .6)
    r = np.random.default_rng(8); STONE = L.stone_material("stone", .018, .17, .30)

    def strew(name, m, lo, hi, s0, s1, detail):
        x = r.uniform(-44, 44, m); s = r.uniform(s0, s1, m); size = np.exp(r.uniform(math.log(lo), math.log(hi), m)); y = shore(x) + s; k = inland(x, y) < .5
        if clear: k &= clear(x, y, size)
        L.stones(name, np.stack([x, y, lie(x, y) - .15 * size], -1)[k], size[k], STONE, 1 + detail, detail, .8, .12, True)

    r2 = np.random.default_rng(12); m = 5200; x = r2.uniform(-46, 46, m); s = 17 + 120 * r2.random(m) ** 1.3; y = shore(x) + s; k = (fbm(x * .09, y * .09, 14, 3) > .44) & (inland(x, y) < -2)      # clumps of tussock grass
    L.stones("tussock", np.stack([x, y, lie(x, y) - .3], -1)[k], np.exp(r2.uniform(math.log(.22), math.log(.62), m))[k], material("tussock", .018, .07, .9, 14, .9, .02), 3, 2, 1.15, .1)
    strew("cobbles", 9000, .08, .30, -1, 15, 2); strew("boulders", 1500, .28, .95, -3, 14, 4)
    cave(rock)


def surf(until=14):
    """Each swell bursting on each rock as it arrives."""
    ev = []
    for i in range(len(rx)):
        T = np.arange(-3, until, .05); o = np.ones(len(T)); n_ = np.floor(ocean_.phase(rx[i] * o, (.8 * rs[i] - ry[i] - .05 * abs(rx[i])) * o, T, PERIOD, SPEED, 14))
        for c, t0 in enumerate(T[1:][np.diff(n_) > 0]):          # each time a crest gets here
            g = np.random.default_rng([i, c + 9]).random()

            def f(r, n, i=i, g=g):
                P = np.stack([rx[i] + r.normal(0, .55, n) * rs[i], ry[i] - .5 * rs[i] + r.normal(0, .3, n) * rs[i], .2 + .5 * r.random(n)], -1)
                return P, np.stack([r.normal(0, 1.5, n), 1.6 + r.normal(0, 1.3, n), (2.0 + 6.2 * r.random(n) ** 1.6) * (.45 + .75 * g)], -1), np.exp(r.uniform(-6.9, -5.6, n))
            ev.append((t0, int(420 * rs[i]), i * 20 + c + 9, f))
    return ev


g = np.random.default_rng(77); K = 90; kx = np.where(g.random(K) < .5, -1, 1) * g.uniform(1.9, 17, K); ky = g.uniform(-22, 30, K); ka = g.uniform(-.7, .7, K); kl = g.uniform(1.2, 3.6, K); kp = g.uniform(0, 6, K)


def kelp(t, ocean):
    """Ribbons of kelp lying on the swell, streaming with it."""
    u = np.linspace(0, 1, 16); d = u[None] * kl[:, None]; bend = .22 * np.sin(d * 2.6 + kp[:, None] + .5 * t) * u; X = kx[:, None] + np.sin(ka)[:, None] * d + bend; Y = ky[:, None] + np.cos(ka)[:, None] * d + .35 * np.sin(2 * math.pi * t / PERIOD + kp[:, None] * .1)
    x_, y_, z_ = ocean(X, Y, t, np.full(X.shape, .4))[:3]; w = .055 * (1 - u ** 3)[None] * (1 + .4 * np.sin(d * 7 + kp[:, None])) + .006; P = np.stack([np.stack([x_ - w, y_, z_ + .012], -1), np.stack([x_, y_, z_ + .035], -1), np.stack([x_ + w, y_, z_ + .012], -1)], 2)
    F = [(b + q[0], b + q[1], b + q[2], b + q[3]) for b in range(0, K * 48, 48) for q in grid_faces(16, 3)]; return mesh("kelp", P.reshape(-1, 3), F, bpy.data.materials.get("kelp") or material("kelp", .008, .035, .22, 9, .5, .004, coat=.6))
