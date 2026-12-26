"""Point Wild, 24 April 1916, about noon: the beach, before the farewell. You are Shackleton. You have said
your last words to Wild; you walk down the shingle between the men, wade out to the Stancomb Wills
(references/south/055) and climb in over her bow. One take; the film uses it from 5.5 s, as you set off, so it runs 22.5 s. Goes on in shot_farewell.py.

blender -b --python blender/shot_beach.py -- [--t 3] [--frames 0:672 --out renders/beach_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
import film, sea as S, land as L, pointwild as P, wills as W
from act import wobble
from actors import Actor, wait
from rig import cords
import ocean as ocean_
import poses
from common import *

A = film.args(argparse.ArgumentParser(), "renders/beach.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
sh = lambda x: float(P.shore(np.array([float(x)]))[0]); X0 = -1.0; SEA = sh(X0)
STAND = np.array([-1.5, SEA - 9.0]); EDGE = np.array([-1.0, SEA - .4]); BOW = np.array([X0, SEA + 3.55])      # where you begin; the waterline; her stem
LAST = BOW + [-.42, .30]; MID = Vector((X0, SEA - 4.0, 0)); FLOAT = 23.5      # beside her bow, a hand on her; the sea takes her
face = lambda at, to: math.atan2(-(to[0] - at[0]), to[1] - at[1])
# who, where (x, metres up from the water), what he looks at, size, his idle stretch, when he starts to wave
MEN = [("still", (-.9, 12.8), STAND, 1.03, (1, 9), 99), ("wave_a", (-3.3, 7.3), None, .98, (.1, 1.4), 21.6), ("still", (-3.9, 5.9), None, 1.0, (4, 10), 99), ("wave_c", (2.0, 6.6), None, 1.01, (.1, 1.4), 22.6), ("wave_b", (3.1, 5.2), None, .97, (9.4, 10.9), 22.2),
       ("still", (3.6, 6.9), None, 1.04, (0, 5), 99), ("wave_d", (-5.6, 7.8), None, .99, (3.9, 5.7), 21.4), ("wave_a", (4.6, 7.0), None, 1.02, (.2, 1.4), 23.2), ("still", (-6.4, 6.0), None, .98, (2, 8), 99), ("haul", (.55, -1.7), BOW + [0, 2], 1.0, None, 0)]
at = {i: np.array([x, sh(x) - s]) for i, (_, (x, s), *_) in enumerate(MEN)}


def clear(x, y, size):
    """No big stone where a man stands or you walk."""
    d = np.full(len(x), 9.)
    for p in at.values(): d = np.minimum(d, np.hypot(x - p[0], y - p[1]) - .30)
    u = np.linspace(0, 1, 30)[:, None]; w = np.concatenate([STAND + (EDGE - STAND) * u, EDGE + (LAST - EDGE) * u]); d = np.minimum(d, np.hypot(x[:, None] - w[None, :, 0], y[:, None] - w[None, :, 1]).min(1) - .16); return (d > size) | (size < .05)


TALL = P.TALL; P.TALL = lambda q: .30 * TALL(q)               # "only a moderate surge in the eastern bay" (Worsley)
ocean = P.build(MID, (STAND[0], STAND[1], X0, SEA + .8), clear); AIR = P.AIR; lie = lambda x, y: P.lie(x, y, MID); gz = lambda p: float(lie(np.array([p[0]]), np.array([p[1]]))[0])
men = [(Actor(who, tuple(at[i]), face(at[i], (X0, SEA + 1.5) if to is None else to), lie, size), idle, cue) for i, (who, _, to, size, idle, cue) in enumerate(MEN)]
for n in ("mcnish", "crean", "shackleton", "caird"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
wills = W.build(); rowers = W.Rowers(wills); mate = Actor("still", (0, -1.55), 0, lift=-.16, parent=wills)
hauler = men[-1][0]; M_ = next(o[0] for o in hauler.parts if o[0].name.startswith("mitts")); R_ = np.empty(len(M_.data.vertices) * 3, "f"); M_.data.attributes["rest"].data.foreach_get("vector", R_); LEFT = R_.reshape(-1, 3)[:, 0] < 0
LIVE = []; TIP = 3.22                                            # from her middle to her stem


def afloat(t):
    """Her forefoot on the stones, stern to sea: each swell lifts her; at last one takes her off."""
    g, lift = float(poses.surge(t)), float(poses.surge(t + .5)); away = max(0, t - FLOAT); off = .30 * away ** 2 / (1 + .5 * away); q = 1 + .8 * float(smooth(0, 3, away))
    return Matrix.Translation((X0 + .06 * wobble(t, 3, .4), BOW[1] + TIP - .22 * g + off, .06 + .09 * lift * q)) @ Euler(((.030 * lift - .015 + .008 * wobble(t, 5, 1.2)) * -q, .040 * q * wobble(t, 7, .8), math.pi + .02 * wobble(t, 9, .4))).to_matrix().to_4x4()


GO, WET, CLIMB, IN = 6.0, 13.6, 17.6, 20.8                        # you set off; the water; a hand on her stem; sitting in her bow


def you(t, M):
    u, v = float(smooth(GO - .4, WET + .6, t)), float(smooth(WET - .4, CLIMB, t)); p = STAND + (EDGE - STAND) * u + (LAST - EDGE) * v; going = float(smooth(GO, GO + 1.2, t) * smooth(CLIMB, CLIMB - 1.0, t)); step = math.pi * (1.75 * min(t, WET) + 1.25 * max(0, t - WET) - 1.75 * GO)
    foot = float(np.interp(math.hypot(*(p - STAND)), DIST, FLOOR)); z = foot + 1.62 - .028 * going * abs(math.sin(step)) + .008 * wobble(t, 3, .8); eye = Vector((p[0] + .024 * math.cos(step) * going + .015 * wobble(t, 1, .7), p[1], z))
    up, sit = float(smooth(CLIMB, CLIMB + 2.0, t)), float(smooth(CLIMB + 1.6, IN + .6, t)); return eye.lerp((M @ Vector((0, 2.05, 1.60))).lerp(M @ Vector((0, 1.72, 1.04)), sit), up)


u = np.linspace(0, 1, 60)[:, None]; W_ = np.concatenate([STAND + (EDGE - STAND) * u, EDGE + (LAST - EDGE) * u]); DIST = np.hypot(*(W_ - STAND).T); FLOOR = np.convolve(np.pad(lie(W_[:, 0], W_[:, 1]), 6, "edge"), np.ones(13) / 13, "valid")


def painter(M, t):
    Q = np.empty(len(LEFT) * 3, "f"); M_.data.vertices.foreach_get("co", Q); Q = Q.reshape(-1, 3); a, b = Q[LEFT].mean(0), Q[~LEFT].mean(0); s = np.array(M @ Vector((0, TIP, .72))); k = np.linspace(0, 1, 9)[:, None]
    run = s * (1 - k) + a * k - np.array([0, 0, 1]) * (4 * k * (1 - k) * .10); end = [(b[0] + .05, b[1] - .10, b[2] - .3), (b[0] + .1, b[1] - .3, -.02), (b[0] + .5, b[1] - .6, .0)]; return cords("painter", [([*map(tuple, run), tuple(b), *end], .012)], bpy.data.materials["rope"], None)


LOOK = [(0, "bow", .9), (7.0, "bow", .9), (8.6, 4, 1.2), (9.8, 4, 1.2), (12, "bow", .9), (16.5, "bow", .7), (18.6, "bow2", .9), (20.5, "bow2", 1.1), (23.2, 1, 1.2), (28, 2, 1.4)]      # what the flat test looks at: a man (his number) or her bow, and how high


def frame(t, tmp):
    film.clear(LIVE); M = afloat(t); wills.matrix_world = M; eye = you(t, M); LIVE.append(S.surface(ocean, t, W.inside(M), (eye.x, eye.y), .7, None, P.BRINE)); ocean_.tick(t); LIVE.extend(o for o in [ocean_.spatter(ocean, t, P.crest, 5.6, -26, 26, eye)] if o)
    for m, idle, cue in men: m.set(wait(t, *idle, cue) if idle else t)
    rowers.set(12 + t); mate.set(t); LIVE.append(painter(M, t)); cam.location = eye

    def mark(k, h): return M @ Vector((0, -1.6 if k == "bow2" else 2.6, h)) if isinstance(k, str) else Vector((*at[k], gz(at[k]) + h))
    T = [m[0] for m in LOOK]; k = int(np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2)); f = float(smooth(T[k], T[k + 1], t)); to = [(mark(*m[1:]) - eye).normalized() for m in LOOK[k:k + 2]]; d = to[0].lerp(to[1], f); cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


L.pale_sky(sc, .40, AIR + .02, .07, sun=(-.5, .55, .5), energy=1.3)
c = bpy.data.cameras.new("cam"); c.lens = 20; c.clip_end = 30000; c.clip_start = .02; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam; cam["ahead"] = 0.0
film.shoot(A, frame)
