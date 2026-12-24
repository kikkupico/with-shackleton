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
from act import Man, wobble
from boat import EYE, Ride, bursts, inside, sway
from caird import deck_z
from dem import Ground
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
SWELL, PERIOD = 24.0, 5.2                                        # metres between breakers, seconds


class Reef(S.Sea):
    """Swell from astern that rears and breaks on the reef and washes the beach."""
    def __call__(self, x, y, t, spacing=None, lip=True):
        X, Y, Z, foam, f, slope = super().__call__(x, y, t, spacing, lip); near = np.hypot(x, y) < 130; ax = np.abs(x)
        off = smooth(GAP - .5, GAP + 4, ax) * smooth(75, 50, ax)      # not in the gap itself
        ph = y / SWELL - t / PERIOD + .5 * (fbm(x * .05 + 3, x * 0 + 3, 5, 3) - .5); c = ph - np.floor(ph); d = y + .05 * ax
        rear = np.exp(-((d + 2) / 9) ** 2) * off; crest = np.exp(-(np.minimum(c, 1 - c) / .10) ** 2)
        inner = smooth(-9, 1, d) * smooth(34, 6, d) * smooth(GAP - 2.5, GAP + 3, ax) * smooth(80, 50, ax)
        Z = Z * (1 - .45 * smooth(-4, 14, d) * near) + crest * (.30 * near * smooth(-120, -30, y) + 1.5 * rear * (.6 + .8 * vnoise(x * .12 + np.floor(ph + .5) * 7, x * 0 + 2, 6)))
        lace = smooth(.47, .80, fbm(x * .24 + 2, y * .24 - t * .10 + 8, 14, 5) + .25 * np.exp(-(((-c) % 1) / .3) ** 2))
        e = y - shore(x); wash = smooth(-3.5, .3, e + 2.5 * (fbm(x * .4 + 9, y * .2 + t * .2, 15, 4) - .5) + 1.6 * math.sin(2 * math.pi * t / PERIOD)) * smooth(30, 20, ax)
        return X, Y, Z, np.clip(np.maximum.reduce([foam * .8, near * crest * rear * .95, near * inner * lace * .72, near * wash * .85]), 0, 1), f, slope


AIR = .42; ocean = Reef(seed=9, height=1.0, wind=math.pi / 2 + .25); L.haze(S.water_material(), 2400, AIR)
at0 = -17.0; LENGTH = 12; where = lambda t: (.35 * math.sin(t * .35), at0 + WAY * t + .22 * math.sin(2 * math.pi * min(t, 5) / 2.1))
ride = Ride(ocean, where, LENGTH)
rock = L.haze(L.ground_material("cliff", snow=.30, rock=(.012, .085)), 3000, AIR)
on_beach = lambda x, y: cove(x, y) * (y - shore(x) < 17)
def snowy(x, y, z): return np.where(z < 4, -3, .10 + .45 * smooth(12, 110, z)) * (1 - on_beach(x, y)) - 2 * on_beach(x, y)
L.terrain(ground, (0, at0 + 14), rock, snowy, on_beach, near=2, far=22000, rows=1000, cols=1800, rough=1.9, relief=lambda x, y: smooth(8, 20, np.abs(x) + np.maximum(-(y - shore(x)), 0) * 0) * (1 - on_beach(x, y)))
L.stones("reef", np.column_stack([rx, ry, .30 - .38 * rs]), rs, L.ground_material("reef", snow=-2, rock=(.010, .06)), 5, 5, .85, .6)
r = np.random.default_rng(8); m = 5200; x = r.uniform(-20, 20, m); s = r.uniform(-1, 16, m); size = np.exp(r.uniform(math.log(.05), math.log(.32), m)); L.stones("shingle", np.stack([x, shore(x) + s, ground(x, shore(x) + s)], -1), size, material("stone", .012, .09, .45, 5, .6, .01), 1, 1)

boat = bpy.data.objects["caird"]; wood = bpy.data.materials["wood"]
for n_ in ("shackleton", "crean"):
    for o in [bpy.data.objects[n_], *bpy.data.objects[n_].children_recursive]: o.hide_render = True
C = L.cast(["bow", "row_port", "row_star"], "boatmen.blend"); crew = {}
for name, x, y in (("bow", .36, 2.30), ("row_port", -.50, -.42), ("row_star", .50, -.42)):
    o = L.put(C[name], (x, y, float(deck_z(x, y)) + .02)); o.parent = boat; crew[name] = Man(o)
helm = Man(bpy.data.objects["mcnish"]); oars = []
for k in (-1, 1):                                                # one oar a side
    e = link(bpy.data.objects.new("oarlock", None), boat); e.location = (k * .98, -.86, .84); oars.append((k, e))
    tube("oar", [(-k * .66, 0, .30), (0, 0, 0), (k * 2.3, 0, -.80)], .027, wood, e, False); box("blade", (k * 2.45, 0, -.86), (.60, .02, .14), wood, e, (0, k * .34, 0), .004)
STOP = 4.0                                                       # "In oars!"


def row(t):
    """Long tired strokes, then the oars swing in along her sides for the gap."""
    p = 2 * math.pi * t / 2.1; go = float(smooth(STOP + .9, STOP, t)); ship = float(smooth(STOP + .1, STOP + 1.7, t))
    for k, e in oars:
        phi = .46 * math.cos(p) * go - 1.22 * ship; dip = (.045 if math.sin(p) > 0 else 0) * go - .13 * max(0.0, -math.sin(p)) ** .7 * go - .16 * ship
        e.rotation_euler = Euler((0, k * dip, k * phi)); O = Matrix.Translation(e.location) @ e.rotation_euler.to_matrix().to_4x4(); m = crew["row_star" if k > 0 else "row_port"]; inv = Matrix.Translation(-Vector(m.root.location))
        reach = {}
        for j, q in (("haL", .60), ("haR", .38)) if k < 0 else (("haL", .38), ("haR", .60)): reach[j] = inv @ (O @ Vector((-k * q, 0, .30 * q / .66 + .02))) - Vector(m.target[j]["rest"])
        a = phi if ship < .01 else phi * .45; w = lambda i: wobble(t, k * 4 + i, .8)
        m.pose(hips=(0, -.03 * a, 0), hips_=(.42 * a, 0, .02 * w(1)), chest=(.40 * a, .04 * w(2), k * .10 * ship), head=(-.30 * a, 0, k * 1.0 * float(smooth(STOP + 1.2, STOP + 2.2, t)) + .10 * w(3)), reach=reach)


def direct(t, pitch, roll):
    """Shackleton, one hand on the stay, the other arm out: this way, then hold."""
    out = float(max(smooth(.5, 1.2, t) * smooth(3.0, 2.3, t), smooth(3.7, 4.2, t) * smooth(6.6, 5.8, t))); m = crew["bow"]; beat = .05 * math.sin(t * 6) * out; w = lambda i: wobble(t, 11 + i, .8)
    m.pose(hips=(.03 * w(1), 0, -.02), hips_=(-.4 * pitch, -.4 * roll, 0), chest=(-.4 * pitch - .05, -.4 * roll, -.22 * out + .05 * w(2)), head=(0, 0, .45 * float(smooth(3.2, 3.6, t) * smooth(4.8, 4.3, t)) + .12 * w(3)), reach={"haR": (.33 * out, .22 * out, (.50 + beat) * out)})


def surf():
    """Each swell bursting on each rock as it arrives."""
    ev = []
    for i in range(len(rx)):
        lag = .5 * (float(fbm(np.array(rx[i] * .05 + 3), np.array(3.0), 5, 3)) - .5)
        for c in range(-2, 5):                                   # y/SWELL - t/PERIOD + lag = -c when a crest is here
            t0 = PERIOD * ((ry[i] - .8 * rs[i]) / SWELL + lag + c); g = np.random.default_rng([i, c + 9]).random()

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
    LIVE.append(S.surface(ocean, t, inside(M), (eye.x, eye.y), .7, 58)); LIVE.append(kelp(t)); row(t); direct(t, pitch, roll); sway(helm, t, 6.0, pitch, roll)
    b = bursts("spray", t, SURF, life=2.3, puff=60, drag=.7, eye=e, keep=lambda P: (np.linalg.norm(P - e, axis=1) > 1.5) & (P[:, 2] > -.4))
    if b: LIVE.append(b)
    cam.location = eye; cam.rotation_euler = (math.radians(87) + .25 * pitch + .008 * wobble(t, 4, 1.1), .30 * roll, .05 * wobble(t, 8, .5) + .30 * float(smooth(4.8, 5.8, t) * smooth(8.0, 7.0, t)))  # a glance at the surf close to port


film.shoot(A, frame)
