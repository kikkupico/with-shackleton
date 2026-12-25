"""Cave Cove, South Georgia, 10 May 1916, almost dark. The Caird's bow is on the boulders.
You have McNish's place: standing in the shallows with a hand on her gunwale while the swell
tries to take her back; then up the beach to the sound of running water, down on your knees
beside Shackleton and Crean, and drink. One take of 24 s. Continues shot_landfall.py.

blender -b --python blender/shot_landing.py -- [--t 3] [--frames 0:576 --out renders/landing_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
import cove, film, land as L, poses, sea as S
from act import wobble
from actors import Actor
from boat import bursts, inside
from cove import shore
from rig import Rig
import ocean as ocean_
from common import *

A = film.args(argparse.ArgumentParser(), "renders/landing.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
SEA = float(shore(np.array([0.0]))[0])                           # the waterline, on the middle of the beach

# ---- the stream: down from the terraces at the right, through a pool, into the sea ----
POOL = np.array([5.2, SEA + 5.6]); WAY = np.array([(19, 27), (13.5, 17), (9.0, 10.5), (6.3, 7.4), (5.2, 5.6), (4.3, 3.6), (4.0, 1.2), (3.4, -1.5)]) + [0, SEA]
q = np.linspace(0, 1, 240); PATH = np.stack([np.interp(q, np.linspace(0, 1, len(WAY)), WAY[:, k]) for k in (0, 1)], -1)
for _ in range(60): PATH[1:-1] = (PATH[:-2] + PATH[2:] + 2 * PATH[1:-1]) / 4
PATH += np.stack([.35 * np.sin(q * 31), 0 * q], -1) * smooth(0, .05, q)[:, None] * smooth(4, 7, np.linalg.norm(PATH - POOL, axis=1))[:, None]
LEVEL = float(cove.ground(*POOL[:, None])[0]); WIDE = .17 + .10 * np.sin(q * 23) ** 2 + .52 * np.exp(-(np.linalg.norm(PATH - POOL, axis=1) / .75) ** 2)
BED = np.minimum.accumulate(np.where(np.linalg.norm(PATH - POOL, axis=1) < .9, LEVEL, cove.ground(PATH[:, 0], PATH[:, 1])))      # it never runs uphill
k = np.exp(-.5 * (np.arange(-15, 16) / 5) ** 2); BED = np.convolve(np.pad(BED, 15, 'edge'), k / k.sum(), 'valid')


def stream(x, y):
    """Distance to the nearest point of the stream, its half-width there, and its level."""
    s = np.shape(x); x, y = np.ravel(x), np.ravel(y); d, w, z = np.full(len(x), 99.), np.ones(len(x)), np.zeros(len(x)); k = np.flatnonzero((np.abs(x - 11) < 11) & (y > SEA - 4) & (y < SEA + 30))
    for c in np.array_split(k, len(k) // 40000 + 1): e = np.hypot(x[c, None] - PATH[None, :, 0], y[c, None] - PATH[None, :, 1]); i = e.argmin(1); d[c], w[c], z[c] = e[np.arange(len(c)), i], WIDE[i], BED[i]
    return d.reshape(s), w.reshape(s), z.reshape(s)


def ground(x, y):
    """The cove, with a level place to kneel round the pool and the bed the water has cut."""
    x, y = np.asarray(x, float), np.asarray(y, float); z = cove.ground(x, y); k = smooth(2.6, 1.3, np.hypot(x - POOL[0], y - POOL[1])); z = z * (1 - k) + LEVEL * k; d, w, b = stream(x, y); return z - (z - b + .15) * smooth(w + .12, w * .55, d) * (d < 2)


lie = lambda x, y: ground(x, y) + (fbm(np.asarray(x, float) * .5, np.asarray(y, float) * .5, 7, 4) - .5) * .10 - .01      # as land.terrain() leaves it on the beach
face = lambda at, to: math.atan2(-(to[0] - at[0]), to[1] - at[1])

# ---- where everybody is -------------------------------------------------------
STAND = np.array([1.12, SEA - 2.35]); KNEEL = POOL + [-.98, -.66]; TURN = np.array([2.9, SEA + 1.6])
place = {"drink_boss": POOL + [.98, .62], "drink_crean": POOL + [-.82, .60], "haul": np.array([-.62, SEA + 1.55]), "slump": np.array([-3.3, SEA + 4.4]), "still": np.array([-5.6, SEA + 9.6])}


def clear(x, y, size, near_you=False):
    """No stone where a man stands, kneels or walks, nor in the running water."""
    r = np.full(len(x), 9.); walk = np.concatenate([np.linspace(STAND, TURN, 20), np.linspace(TURN, KNEEL, 20)])
    ahead = [place[k] + .5 * (to - place[k]) / np.linalg.norm(to - place[k]) for k, to in (("drink_boss", POOL), ("drink_crean", POOL), ("slump", POOL + [1, 1.5]))]      # their hands, his boots
    for p in [*place.values(), *ahead]: r = np.minimum(r, np.hypot(x - p[0], y - p[1]) - .42)
    r = np.minimum(r, np.hypot(x[:, None] - walk[None, :, 0], y[:, None] - walk[None, :, 1]).min(1) - .10 - .6 * (size > .3)); d, w, _ = stream(x, y); return (r > size * .9) & ((size < .22) | near_you | (np.hypot(x - 1.5, y - SEA - 3) > 10)) & ((d > w + size * .8) | (size < .14) & (d > w * .6))


AIR = .11; ocean = cove.Reef(seed=9, height=.85, peak=32, wind=math.pi / 2 + .25, white=.004, swell=(.35, 80, -.3)); BRINE = L.haze(ocean_.material_(shore=True), 2400, AIR); cove.Reef.land = staticmethod(ground)
cove.build(AIR, (3.4, SEA + 3.0), clear, .5, ground)
HARD = bpy.data.materials["stone"]; r = np.random.default_rng(57); n = 230; x = r.uniform(-9, 12, n); y = SEA + r.uniform(-3.5, 13, n); s = np.exp(r.normal(math.log(.27), .38, n)).clip(.15, .72); k = clear(x, y, s, True); x, y, s = x[k], y[k], s[k]
L.stones("near boulders", np.column_stack([x, y, ground(x, y) - .22 * s]), s, HARD, 12, 5, .78, .20, True)      # those close to you, worn but broken-faced
r = np.random.default_rng(41); i = r.integers(40, 225, 420); a = r.uniform(0, 2 * math.pi, 420); k = WIDE[i] + r.uniform(-.02, .22, 420); P = PATH[i] + np.stack([np.cos(a), np.sin(a)], -1) * k[:, None]; s = np.exp(r.uniform(math.log(.035), math.log(.13), 420)); ok = np.min([np.hypot(*(P - p).T) for p in (KNEEL, *place.values())], 0) > .50
L.stones("bank", np.column_stack([P, ground(P[:, 0], P[:, 1]) - .2 * s])[ok], s[ok], bpy.data.materials["stone"], 9, 3, .8, .12, True)
i = r.integers(0, 80, 420); k = r.choice([-1, 1], 420) * (WIDE[i] + r.exponential(.45, 420)); P = PATH[i] + np.stack([k, r.uniform(-.3, .3, 420)], -1); s = np.exp(r.uniform(math.log(.08), math.log(.42), 420)); L.stones("upper bank", np.column_stack([P, ground(P[:, 0], P[:, 1]) - .25 * s]), s, HARD, 14, 4, .78, .15, True)      # it comes down between stones, not over bare slope
n = 15000; a = r.uniform(0, 2 * math.pi, n); d = 9 * r.random(n) ** .75; x, y = 3.2 + d * np.sin(a), SEA + 2.5 + d * np.cos(a); s = np.exp(r.uniform(math.log(.022), math.log(.085), n)); L.stones("pebbles", np.column_stack([x, y, ground(x, y) - .25 * s]), s, HARD, 10, 3, .62, .10, True)


def water():
    """The stream's surface: a clear dark skin, ruffled as it runs, white where it drops."""
    m = bpy.data.materials.new("stream"); m.use_nodes = True; N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; att = lambda k, o="Fac": N.n("Attribute", attribute_name=k).outputs[o]; clock = N.n("Value"); clock.name = "clock"; flow = N.n("VectorMath", {0: att("run", "Vector"), 1: N.n("CombineXYZ", {0: N.math("MULTIPLY", clock.outputs[0], -1.0)})}, operation="ADD").outputs[0]
    ruffle = N.math("ADD", N.noise(flow, 7, 4), N.math("MULTIPLY", N.noise(flow, 24, 3), .4)); long = N.n("Mapping", {"Vector": flow, "Scale": (.35, 1.6, 1)}).outputs[0]; froth = N.math("ADD", N.math("MULTIPLY", N.noise(long, 5, 8, .5), .65), N.math("MULTIPLY", N.noise(long, 21, 6), .35)); white = N.remap(N.math("ADD", froth, N.math("MULTIPLY", att("steep"), .13)), .57, .78, 0, .8)      # threads drawn out along the current, thicker where it falls
    white = N.math("MULTIPLY", white, N.remap(att("steep"), .10, .5, .03, 1)); v = N.n("Mix", {0: white, 2: .010, 3: .45}).outputs[0]
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); N.put(b.inputs["Roughness"], N.n("Mix", {0: white, 2: .05, 3: .7}).outputs[0]); b.inputs["IOR"].default_value = 1.33; N.put(b.inputs["Normal"], N.n("Bump", {"Height": ruffle, "Strength": .55, "Distance": .02}))
    m2 = 13; T = np.gradient(PATH, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; side = np.stack([-T[:, 1], T[:, 0]], -1); u = np.linspace(-1, 1, m2); W = (WIDE + .10)[:, None] * u[None]; run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(PATH, axis=0), axis=1))]; z = np.maximum(BED - .055, -.35); fall = np.clip(-np.gradient(z) / np.maximum(np.gradient(run), 1e-3) * 4, 0, 1)
    V = np.concatenate([PATH[:, None] + side[:, None] * W[..., None], np.repeat(z[:, None, None], m2, 1)], -1).reshape(-1, 3); o = mesh("stream", V, grid_faces(len(PATH), m2), m, True)
    o.data.attributes.new("run", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([np.repeat(run[:, None], m2, 1), W, 0 * W], -1).astype("f").ravel()); o.data.attributes.new("steep", "FLOAT", "POINT").data.foreach_set("value", np.repeat(fall, m2).astype("f")); return clock


CLOCK = water()

# ---- the men -------------------------------------------------------------------
from build_actors import boulder
sat = lie(*place["slump"][:, None])[0]; look = {"drink_boss": POOL, "drink_crean": POOL, "haul": (-.05, SEA - 3), "slump": POOL + [1, 1.5], "still": (-36, SEA + 2)}
import actors; actors.COAT, actors.SMOCK = .16, 2.6      # salt-bleached cloth, paler than the wet stones
men = {k: Actor(k, tuple(p), face(p, look[k]), lie) for k, p in place.items()}
men["slump"] = Actor("slump", tuple(place["slump"]), face(place["slump"], look["slump"]), lambda x, y: 0 * x + sat)
V, F = boulder(); a = face(place["slump"], look["slump"]); c, s = math.cos(a), math.sin(a); mesh("seat", V @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + [*place["slump"], sat], F, bpy.data.materials["stone"])

boat = bpy.data.objects["caird"]; rope = bpy.data.materials["rope"]
for n_ in ("shackleton", "crean", "mcnish"):
    for o in [bpy.data.objects[n_], *bpy.data.objects[n_].children_recursive]: o.hide_render = True
rig = Rig(boat, (), blow=.25, held=False)


def aground(t):
    """She lies with her forefoot on the stones: each swell lifts her and drives her up, the backwash drags at her."""
    g = float(poses.surge(t)); lift = float(poses.surge(t + .5)); return Matrix.Translation((.10 * wobble(t, 3, .4), SEA - 5.55 + .34 * g, .10 + .11 * lift)) @ Euler((.045 - .030 * lift + .008 * wobble(t, 5, 1.2), .050 * wobble(t, 7, .8) + .05 * float(poses.surge(t + 1.6)), .02 * wobble(t, 9, .4))).to_matrix().to_4x4()


M_ = [o for o in men["haul"].parts if o[0].name.startswith("mitts")][0][0]; R_ = np.empty(len(M_.data.vertices) * 3, "f"); M_.data.attributes["rest"].data.foreach_get("vector", R_); LEFT = R_.reshape(-1, 3)[:, 0] < 0


def line(M):
    """The painter: from her stem through both his hands, the end trailing on the stones."""
    P = np.empty(len(LEFT) * 3, "f"); M_.data.vertices.foreach_get("co", P); P = P.reshape(-1, 3); a, b = P[LEFT].mean(0), P[~LEFT].mean(0); s = np.array(M @ Vector((0, 3.50, .78))); L_ = np.linalg.norm(a - s); u = np.linspace(0, 1, 9)[:, None]; slack = .05 + 1.1 * max(0, 3.42 - L_)
    run = s * (1 - u) + a * u - np.array([0, 0, 1]) * (4 * u * (1 - u) * min(slack, .45)); d = b - a; x, y = b[0] + .10, b[1] + .28; e = [(b[0] + .05, b[1] + .10, b[2] - .25), (x, y, float(lie(x, y)) + .25), (x + .05, y + .10, float(lie(x + .05, y + .1)) + .03), (x + .5, y + .25, float(lie(x + .5, y + .25)) + .03), (x + .7, y - .1, float(lie(x + .7, y - .1)) + .03)]
    return tube("painter", [*map(tuple, run), tuple(b), *e], .013, rope)


# ---- you -----------------------------------------------------------------------
GO, DOWN, SIP, RISE = 5.6, 12.6, 14.6, 19.0                      # let go of the boat; on your knees; at the water; up again


def you(t):
    """Your eyes: along a bent path, stiff-legged; then down to the pool."""
    u = float(smooth(GO, DOWN - .5, t)); a, b = STAND * (1 - u) + TURN * u, TURN * (1 - u) + KNEEL * u; p = a * (1 - u) + b * u; going = float(smooth(GO + .3, GO + 1.4, t) * smooth(DOWN - .4, DOWN - 1.6, t)); step = 2 * math.pi * 1.55 * (t - GO)
    kneel = float(smooth(DOWN - .9, DOWN + .9, t)); sip = float(smooth(SIP - 1.0, SIP + .5, t) * smooth(RISE + 1.5, RISE, t)); d = (POOL - KNEEL) / np.linalg.norm(POOL - KNEEL); p = p + d * (.12 * kneel + .52 * sip); side = np.array([-d[1], d[0]]) * .022 * math.sin(step / 2) * going
    z = float(lie(*STAND[:, None])[0]) * (1 - u) + float(lie(*KNEEL[:, None])[0]) * u; h = 1.60 - .58 * kneel - .64 * sip - .022 * going * abs(math.sin(step / 2)) + .008 * wobble(t, 3, .8) + .012 * sip * math.sin(6.6 * t)
    return Vector((p[0] + side[0] + .015 * wobble(t, 1, .7), p[1] + side[1], z + h)), u, kneel, sip


L.pale_sky(sc, .17, AIR + .10, .07, sun=(.35, -.9, .35), energy=2.1, angle=1.2)      # half an hour later than the landfall
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); sc.camera = cam; cam.data.lens = 18; cam.data.clip_start = .02; cam.data.clip_end = 40000; LIVE = []; SURF = cove.surf(26)
HEAD = 0.0                                                       # the 360 picture faces straight up the beach


def frame(t, tmp):
    cords = [o for o in LIVE if o.type == "CURVE"]; film.clear([o for o in LIVE if o.type != "CURVE"])
    for o in cords: q = o.data; bpy.data.objects.remove(o); bpy.data.curves.remove(q)
    LIVE.clear(); M = aground(t); boat.matrix_world = M; eye, u, kneel, sip = you(t); e = np.array(eye); LIVE.append(S.surface(ocean, t, inside(M), (eye.x, eye.y), .7, None, BRINE)); ocean_.tick(t); CLOCK.outputs[0].default_value = t; LIVE.append(cove.kelp(t, ocean)); rig.set(t)
    for m in men.values(): m.set(t)
    LIVE.append(line(M)); b = bursts("spray", t, SURF, life=2.3, puff=60, drag=.7, eye=e, keep=lambda P: P[:, 2] > -.4)
    if b: LIVE.append(b)
    cam.location = eye
    if A.pano: cam.rotation_euler = (math.pi / 2, 0, HEAD); return
    at = lambda p, h: Vector((p[0], p[1], float(lie(np.array([p[0]]), np.array([p[1]]))[0]) + h)); marks = [(0, at(place["haul"], 1.2)), (3.4, at(place["haul"], 1.1)), (5.4, at(POOL, .7)), (11.5, at(POOL + [.1, .3], .45)), (14.0, at(POOL, .1)), (18.8, at(POOL + [.1, .25], .05)), (21.0, at(place["drink_boss"], .9)), (24, at(place["drink_crean"] + [-2, 6], 3.0))]
    T = [m[0] for m in marks]; k = int(np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2)); f = float(smooth(T[k], T[k + 1], t)); to = marks[k][1].lerp(marks[k + 1][1], f); cam.rotation_euler = (to - eye).to_track_quat("-Z", "Y").to_euler()


film.shoot(A, frame)
