"""South Georgia, 10 May 1916, dusk: in through the gap in the reef to Cave Cove.
Shackleton stands in the bows directing. The gap is so narrow the oars come in.
You are Worsley, in the cockpit. Real coast; the reef, and the beach the 30 m map
is too coarse to show, are shaped in.

blender -b --python blender/shot_landfall.py -- [--t 3] [--frames 0:288 --out renders/landfall_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix
import film, land as L, sea as S
from act import wobble
from actors import Actor
from boat import EYE, Oars, Ride, bursts, inside
from caird import deck_z
from dem import Ground
import ocean as ocean_
from common import *

A = film.args(argparse.ArgumentParser(), "renders/landfall.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
# Origin in the gap; +Y runs south into the cove. Cave Cove is at 54.1853 S, 37.4072 W.
BEACH, GAP, WAY = 52.0, 5.0, 2.7                                 # metres to the beach, half-width of the gap, speed
LAT, LON = -54.1853 + (740 - 733 + BEACH) / 111132, -37.4072 + 40 / (111320 * math.cos(math.radians(54.1853))); real = Ground("south-georgia", LAT, LON, 180)


def shore(x): return BEACH + 2.5 * (fbm(x * .08 + 20, x * 0 + 4, 3, 3) - .5) - .012 * x ** 2


def cove(x, y): return smooth(30, 15, np.abs(x)) * smooth(44, 24, y - shore(x)) * smooth(-34, -16, y - shore(x))


def ground(x, y):
    """The map with sea cliffs sharpened, and a pocket of shingle at the head of the cove."""
    z = real(x, y); near = smooth(700, 300, np.hypot(x, y)); z = z + near * (11 + 10 * (fbm(x * .03 + 9, y * .03 + 9, 4, 3) - .5)) * smooth(.3, 4.5, z)
    s = y - shore(x); b = np.where(s < 0, np.maximum(s * .14, -6), np.minimum(s * .12, 2.2) + smooth(14, 40, s) * 14); k = cove(x, y)
    lane = smooth(26, 10, np.abs(x)) * smooth(-90, -50, y) * (s < 0); z = np.where(lane > 0, np.minimum(z, z * (1 - lane) - 3 * lane), z)
    return z * (1 - k) + b * k


rng = np.random.default_rng(31); n = 34; side = np.where(np.arange(n) % 2, 1, -1)
rx = side * (GAP + 1.8 + 46 * np.linspace(0, 1, n) ** 1.25 + rng.uniform(0, 1.2, n)); ry = rng.normal(0, 2.6, n) - .05 * np.abs(rx); rs = rng.uniform(1.3, 3.4, n) * np.where(np.abs(rx) < 11, .8, 1.1)
PERIOD = 5.6; SPEED = lambda q: 3.4 + .05 * np.maximum(q, 0)       # seconds between breakers; metres a second


class Reef(ocean_.Ocean):
    """Swell from astern that rears and breaks on the reef and washes the beach."""
    def __call__(self, x, y, t, spacing=None, lip=True):
        X, Y, Z, foam, f, slope, aged = super().__call__(x, y, t, spacing, lip); k = (np.hypot(x, y) < 130) & (y > -95)
        if k.any():
            a, b = x[k], y[k]; ax = np.abs(a); off = smooth(GAP - .5, GAP + 4, ax) * smooth(80, 50, ax); d = -b - .05 * ax; calm = 1 - .5 * smooth(-4, 14, b); X[k] = a + (X[k] - a) * calm; Y[k] = b + (Y[k] - b) * calm; Z[k] *= calm      # the gap itself stays green
            tall = lambda q: .34 * smooth(95, 35, q) * smooth(-45, -20, q) + 1.55 * off * np.where(q > 1, np.exp(-((q - 1) / 9) ** 2), np.exp(-((q - 1) / 13) ** 2)); white = lambda q: off * smooth(6.5, 0, q) * smooth(-32, -14, q)
            lift, push, fresh, old = ocean_.surf(a, d, t, PERIOD, SPEED, tall, white, 14, 3.6); Z[k] += lift; Y[k] += push
            e = b - shore(a); wash = smooth(-3.5, .3, e + 2.5 * (fbm(a * .4 + 9, b * .2 + t * .2, 15, 4) - .5) + 1.6 * math.sin(2 * math.pi * t / PERIOD)) * smooth(30, 20, ax)
            foam[k] = np.maximum(foam[k], np.maximum(fresh, .7 * wash)); aged[k] = np.maximum(aged[k], np.maximum(old, .8 * wash))
        return X, Y, Z, foam, f, slope, aged


AIR = .42; ocean = Reef(seed=9, height=1.05, peak=32, wind=math.pi / 2 + .25, white=.006, swell=(.35, 80, -.3)); BRINE = L.haze(ocean_.material_(), 2400, AIR)
at0 = -17.0; LENGTH = 12; where = lambda t: (.35 * math.sin(t * .35), at0 + WAY * t)
ride = Ride(ocean, where, LENGTH)
rock = L.haze(L.ground_material("cliff", snow=.30, rock=(.012, .085)), 3000, AIR)
on_beach = lambda x, y: cove(x, y) * (y - shore(x) < 17)
def snowy(x, y, z): return np.where(z < 4, -3, .10 + .45 * smooth(12, 110, z)) * (1 - on_beach(x, y)) - 2 * on_beach(x, y)
L.terrain(ground, (0, at0 + 14), rock, snowy, on_beach, near=2, far=22000, rows=1000, cols=1800, rough=1.9, relief=lambda x, y: smooth(8, 20, np.abs(x) + np.maximum(-(y - shore(x)), 0) * 0) * (1 - on_beach(x, y)))
L.stones("reef", np.column_stack([rx, ry, .30 - .38 * rs]), rs, L.ground_material("reef", snow=-2, rock=(.010, .06)), 5, 5, .85, .6)
r = np.random.default_rng(8); m = 5200; x = r.uniform(-20, 20, m); s = r.uniform(-1, 16, m); size = np.exp(r.uniform(math.log(.05), math.log(.32), m)); L.stones("shingle", np.stack([x, shore(x) + s, ground(x, shore(x) + s)], -1), size, material("stone", .012, .09, .45, 5, .6, .01), 1, 1)

boat = bpy.data.objects["caird"]; wood = bpy.data.materials["wood"]
for n_ in ("shackleton", "crean", "mcnish"):
    for o in [bpy.data.objects[n_], *bpy.data.objects[n_].children_recursive]: o.hide_render = True
STOP = 4.0; rowers = Oars(boat, STOP); helm = Actor("helm", (-.2, -2.78), 0, lift=.80, parent=boat)      # "In oars!"
boss = Actor("bow", (.36, 2.30), 0, lift=float(deck_z(.36, 2.30)) + .01, parent=boat)


def surf():
    """Each swell bursting on each rock as it arrives."""
    ev = []
    for i in range(len(rx)):
        T = np.arange(-3, 14, .05); o = np.ones(len(T)); n_ = np.floor(ocean_.phase(rx[i] * o, (.8 * rs[i] - ry[i] - .05 * abs(rx[i])) * o, T, PERIOD, SPEED, 14))
        for c, t0 in enumerate(T[1:][np.diff(n_) > 0]):          # each time a crest gets here
            g = np.random.default_rng([i, c + 9]).random()

            def f(r, n, i=i, g=g):
                P = np.stack([rx[i] + r.normal(0, .55, n) * rs[i], ry[i] - .5 * rs[i] + r.normal(0, .3, n) * rs[i], .2 + .5 * r.random(n)], -1)
                return P, np.stack([r.normal(0, 1.5, n), 1.6 + r.normal(0, 1.3, n), (2.0 + 6.2 * r.random(n) ** 1.6) * (.45 + .75 * g)], -1), np.exp(r.uniform(-6.9, -5.6, n))
            ev.append((t0, int(420 * rs[i]), i * 20 + c + 9, f))
    return ev


SURF = surf(); g = np.random.default_rng(77); K = 90; kx = np.where(g.random(K) < .5, -1, 1) * g.uniform(1.9, 17, K); ky = g.uniform(-22, 30, K); ka = g.uniform(-.7, .7, K); kl = g.uniform(1.2, 3.6, K); kp = g.uniform(0, 6, K)
kelp_mat = material("kelp", .008, .035, .22, 9, .5, .004, coat=.6)


def kelp(t):
    """Ribbons of kelp lying on the swell, streaming with it."""
    u = np.linspace(0, 1, 16); d = u[None] * kl[:, None]; bend = .22 * np.sin(d * 2.6 + kp[:, None] + .5 * t) * u; X = kx[:, None] + np.sin(ka)[:, None] * d + bend; Y = ky[:, None] + np.cos(ka)[:, None] * d + .35 * np.sin(2 * math.pi * t / PERIOD + kp[:, None] * .1)
    x_, y_, z_ = ocean(X, Y, t, np.full(X.shape, .4))[:3]; w = .055 * (1 - u ** 3)[None] * (1 + .4 * np.sin(d * 7 + kp[:, None])) + .006; P = np.stack([np.stack([x_ - w, y_, z_ + .012], -1), np.stack([x_, y_, z_ + .035], -1), np.stack([x_ + w, y_, z_ + .012], -1)], 2)
    F = [(b + q[0], b + q[1], b + q[2], b + q[3]) for b in range(0, K * 48, 48) for q in grid_faces(16, 3)]; return mesh("kelp", P.reshape(-1, 3), F, kelp_mat)


L.pale_sky(sc, .24, AIR + .06, .09, sun=(.75, -.45, .35), energy=2.0)      # last light, low over the open sea to the west
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); sc.camera = cam; cam.data.lens = 18; cam.data.clip_start = .02; cam.data.clip_end = 40000; LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; eye = M @ (EYE + Vector((0, 0, .16))); e = np.array(eye)
    LIVE.append(S.surface(ocean, t, inside(M), (eye.x, eye.y), .7, None if A.pano else 58, BRINE)); ocean_.tick(t); LIVE.append(kelp(t)); rowers.set(t); boss.set(t); helm.set(t)
    b = bursts("spray", t, SURF, life=2.3, puff=60, drag=.7, eye=e, keep=lambda P: (np.linalg.norm(P - e, axis=1) > 1.5) & (P[:, 2] > -.4))
    if b: LIVE.append(b)
    cam.location = eye; cam.rotation_euler = (math.radians(82) + .25 * pitch + .008 * wobble(t, 4, 1.1), .30 * roll, .05 * wobble(t, 8, .5) + .30 * float(smooth(4.8, 5.8, t) * smooth(8.0, 7.0, t)))  # a glance at the surf close to port


film.shoot(A, frame)
