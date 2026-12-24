"""The slide, dusk, 19 May 1916: off the Trident ridge on coiled rope, into the
dark. You are Worsley, in the middle: Shackleton in front, Crean behind.
Real terrain; the actual line is not recorded, so this is the likeliest slope.

blender -b --python blender/shot_slide.py -- [--back] [--frames 0:264 --out renders/slide_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix
import film, land as L, sea as S
from act import Man, wobble
from dem import Ground
from common import *

ap = argparse.ArgumentParser(); ap.add_argument("--back", action="store_true", help="look behind instead"); A = film.args(ap, "renders/slide.exr")
A = A.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
LAT, LON = -54.17658, -37.0791; real = Ground("south-georgia", LAT, LON, 45)
LL = [(-54.17658, -37.0791), (-54.17588, -37.07889), (-54.17524, -37.07832), (-54.17465, -37.07762), (-54.17413, -37.07678), (-54.17364, -37.0759), (-54.1734, -37.07475), (-54.17303, -37.07372)]
c45 = math.sqrt(.5); E = np.array([(b - LON) * 111320 * math.cos(math.radians(LAT)) for a, b in LL]); Nn = np.array([(a - LAT) * 111132 for a, b in LL])
way = np.column_stack([(E - Nn) * c45, (E + Nn) * c45])          # x right, y ahead (north-east)
d = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]; fine = np.arange(-40, d[-1], 1.0)
line = np.column_stack([np.interp(fine, d, way[:, k]) for k in (0, 1)])
back = fine < 0; u0 = (way[1] - way[0]) / np.linalg.norm(way[1] - way[0]); line[back] = way[0] + u0 * fine[back, None]
ker = np.exp(-.5 * (np.arange(-30, 31) / 12) ** 2); ker /= ker.sum()
line = np.column_stack([np.convolve(np.pad(line[:, k], 30, "reflect", reflect_type="odd"), ker, "valid") for k in (0, 1)])


def near(x, y):
    """Distance along and from the track, for any points."""
    x, y = np.asarray(x, float), np.asarray(y, float); sh = x.shape; P = np.column_stack([x.ravel(), y.ravel()]); s = np.empty(len(P)); q = np.empty(len(P))
    for a in range(0, len(P), 40000):
        D = np.hypot(P[a:a + 40000, None, 0] - line[None, ::4, 0], P[a:a + 40000, None, 1] - line[None, ::4, 1]); k = D.argmin(1); s[a:a + 40000] = fine[::4][k]; q[a:a + 40000] = D[np.arange(len(k)), k]
    return s.reshape(sh), q.reshape(sh)


def ground(x, y):
    """The map, with wind-carved snow on it that the 30 m grid can't show."""
    u, v = x * .8 + y * .6, y * .8 - x * .6
    carve = 1 - np.abs(2 * fbm(u * .16 + 50, v * .55 + 50, 3, 4) - 1)
    return real(x, y) + .34 * (carve - .7) + 1.1 * (fbm(x * .05 + 30, y * .05 + 30, 9, 3) - .5)


# Speed: a push at 1.4 s, then gravity against snow drag.
T = np.arange(0, 20, 1 / 96); v = np.zeros_like(T)
for i in range(1, len(T)): v[i] = v[i - 1] + (0 if T[i] < 1.4 else (3.9 - .0042 * v[i - 1] ** 2 - .035 * v[i - 1]) * min(1, .25 + (T[i] - 1.4) / 2)) / 96
dist = np.cumsum(v) / 96 + .5
speed = lambda t: float(np.interp(t, T, v))
track_z = ground(line[:, 0], line[:, 1]); k = np.exp(-.5 * (np.arange(-4, 5) / 1.3) ** 2); k /= k.sum(); ride = np.convolve(np.pad(track_z, 4, "edge"), k, "valid")
def at(s): return np.array([np.interp(s, fine, line[:, 0]), np.interp(s, fine, line[:, 1]), np.interp(s, fine, ride)])
print("drop at 0/50/100/150/200 m:", [round(float(at(s)[2] - at(0)[2]), 1) for s in (0, 50, 100, 150, 200)], "distance at 4/8/11 s:", [round(float(np.interp(t, T, dist))) for t in (4, 8, 11)], flush=True)

top = float(at(0)[2]); WEST = np.array([-math.sin(math.radians(75)), -math.cos(math.radians(75))]); LIGHT, DARK = .30, .035
fog = lambda m: L.valley_fog(m, top - 60, 75, 900, LIGHT * .9, DARK, WEST)
mid = at(60)
def relief(x, y):
    s, q = near(np.clip(x, -900, 900), np.clip(y, -900, 900)); return smooth(9, 45, q)
def snowy(x, y, z):
    s, q = near(np.clip(x, -900, 900), np.clip(y, -900, 900)); return .25 + .6 * smooth(40, 10, q)
L.terrain(ground, (mid[0], mid[1]), fog(L.ground_material(snow=.72)), snowy, None, near=.3, far=16000, rows=1300, cols=2200, rough=1.25, relief=relief)
r = np.random.default_rng(4); n = 420; s = r.uniform(-25, 260, n); side = r.choice([-1, 1], n) * np.exp(r.uniform(math.log(3.2), math.log(45), n))
P = np.array([at(q) for q in s]); D = np.array([at(q + 1) - at(q - 1) for q in s]); D /= np.linalg.norm(D[:, :2], axis=1)[:, None]
x, y = P[:, 0] + D[:, 1] * side, P[:, 1] - D[:, 0] * side
L.stones("rocks", np.column_stack([x, y, ground(x, y) - .08]), np.exp(r.uniform(math.log(.08), math.log(.9), n)) * np.clip(np.abs(side) / 9, .3, 1.6), fog(material("rock", .015, .09, .8, 3, .8, .03)), 7, 3, .7, .4)

C = L.cast(["front", "own", "rear", "mat0", "mat1", "mat2"], "sled.blend"); sled = link(bpy.data.objects.new("sled", None)); sled.rotation_mode = "QUATERNION"; crew = []
for name in ("front", "own", "rear"):
    o = L.put(C[name], (0, 0, 0)); o.parent = sled; crew.append(Man(o))
    if name == "own":                                            # you: no head, the camera is there
        for h in [q for q in o.children_recursive if any(w in q.name for w in ("balaclava", "face", "beard", "scarf"))]: h.hide_render = True
for i in range(3): m = C[f"mat{i}"]; link(m); m.parent = sled
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); sc.camera = cam; cam.data.lens = 17; cam.data.clip_start = .02; cam.data.clip_end = 40000; cam.rotation_mode = "QUATERNION"
L.dusk_sky(sc, LIGHT, DARK, WEST, .9); LIVE = []


def basis(t):
    """Where they are and how they lie on the slope."""
    s = float(np.interp(t, T, dist)); p = at(s); f = at(s + .9) - at(s - .9); f /= np.linalg.norm(f); w = speed(t)
    yaw = min(1, w / 9) * (.10 * wobble(t, 2, 1.3)); rx = np.cross(f, (0, 0, 1)); rx /= np.linalg.norm(rx); f, rx = f * math.cos(yaw) + rx * math.sin(yaw), rx * math.cos(yaw) - f * math.sin(yaw)
    up = np.cross(rx, f); bank = .05 * wobble(t, 6, 1.6) * min(1, w / 8); rx = rx * math.cos(bank) + up * math.sin(bank); up = np.cross(rx, f)
    p = p + up * (.02 + .035 * min(1, w / 14) * abs(wobble(t, 9, 5)))
    return p, rx, f, up, w


def snow_spray(t):
    """Snow ploughed up by boots and rope, left hanging behind them."""
    life = 1.1; n = 15000; ph = np.random.default_rng(3).random(n); cyc = np.floor(t / life + ph); tb = (cyc - ph) * life; g = np.zeros((n, 6))
    for c in np.unique(cyc): m = cyc == c; g[m] = np.random.default_rng([3, int(c) + 50]).random((n, 6))[m]
    w = np.interp(tb, T, v) * (tb > 0); keep = np.flatnonzero(g[:, 5] < np.clip(w / 13, 0, 1))
    if not len(keep): return
    g, tb, w = g[keep], tb[keep], w[keep]; age = t - tb; s = np.interp(tb, T, dist); s0 = s + np.where(g[:, 0] < .6, 1.15, .1) + .2 * g[:, 1]
    P = np.column_stack([np.interp(s0, fine, line[:, 0]), np.interp(s0, fine, line[:, 1]), np.interp(s0, fine, ride)]); F = np.column_stack([np.interp(s0 + 1, fine, line[:, 0]), np.interp(s0 + 1, fine, line[:, 1]), np.interp(s0 + 1, fine, ride)]) - P
    F /= np.linalg.norm(F, axis=1)[:, None]; R = np.cross(F, (0, 0, 1)); sd = np.where(g[:, 2] < .5, -1, 1)
    V = F * (w * (.80 + .45 * g[:, 1]))[:, None] + R * (sd * (.8 + w * .20 * g[:, 3]))[:, None]; V[:, 2] += 1.0 + w * .30 * g[:, 4]
    drag = (1 - np.exp(-1.5 * age)) / 1.5; Q = P + R * (sd * .28)[:, None] + V * drag[:, None]; Q[:, 2] -= 3.2 * age ** 2; now = V * np.exp(-1.5 * age)[:, None]; now[:, 2] -= 6.4 * age
    eye = np.array(cam.location); ok = np.linalg.norm(Q - eye, axis=1) > .55; big = g[:, 0] < .35
    size = np.exp(-6.3 + 1.1 * g[:, 3])
    if (ok & big).any(): LIVE.append(S.streaks("clods", Q[ok & big], now[ok & big], 3.2 * size[ok & big], 1 / 50))
    fine_ = ok & ~big                                             # each fine drop stands for a puff of powder
    if fine_.any():
        k = 40; j = np.random.default_rng(8).normal(size=(fine_.sum(), k, 3)) * (.03 + .22 * age[fine_])[:, None, None]
        G = (Q[fine_][:, None] + j).reshape(-1, 3); far = np.linalg.norm(G - eye, axis=1); rad = np.repeat(size[fine_], k) * np.clip(far / 2.2, .25, 2.2); see = far > .7
        LIVE.append(S.points("powder", G[see], rad[see]))


def frame(t, tmp):
    film.clear(LIVE); p, rx, f, up, w = basis(t); M = Matrix([list(a) + [b] for a, b in zip(np.column_stack([rx, f, up]), p)] + [[0, 0, 0, 1]]); sled.matrix_world = M
    g = min(1, w / 14); push = float(smooth(.7, 1.3, t) * smooth(2.0, 1.5, t)); shake = lambda k, q: g * wobble(t, k, q)
    for i, m in enumerate(crew):
        z = i * 3.1; look = -.35 * float(smooth(.1, .5, t) * smooth(1.2, .8, t)) if i == 0 else 0      # a last glance back
        m.pose(hips=(.012 * shake(z, 4), .05 * push, .014 * abs(shake(z + 1, 6))), hips_=(.10 * g - .22 * push, .05 * shake(z + 2, 2), 0),
               chest=(.10 * g + .05 * shake(z + 3, 3), .07 * shake(z + 4, 2.2), .04 * shake(z + 5, 2)), head=(-.12 * g + .08 * shake(z + 6, 4), .06 * shake(z + 7, 3), look + .05 * wobble(t, z, .8)))
    # The eye rides with the sled but steadier than it, as a head does.
    q, rx2, f2, up2, _ = basis(max(0, t - .05)); eye = p + up * 1.08 + rx * .20 + f * (-.05) + up * .012 * shake(20, 7); cam.location = eye
    aim = np.array(f2) * 1.0; aim[2] = aim[2] * .45 - .30; aim += rx2 * (-.10)  # nearer level than the slope, so it falls away below
    if A.back: aim = -aim; aim[2] = .02
    cam.rotation_quaternion = Vector(aim).to_track_quat("-Z", "Y") @ Euler((.010 * shake(21, 6), .010 * shake(22, 5), .02 * shake(23, 2.5))).to_quaternion()
    snow_spray(t)


film.shoot(A, frame)
