"""The lee shore: off the west side of Annenkov Island, 9 May 1916, after dark. A hurricane from
the south-west drives them on to the cliffs; one steers, one bails, and you are at the pump.
You stand in the cockpit: the island to port, down the wind; the sea it comes from to starboard.

  blender -b --python blender/shot_lee_shore.py -- [--pano] [--t 5] [--frames a:b:step --out dir]"""
import argparse, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
import actors, film, land as L, mocap, ocean as ocean_, poses, sea as S, sky
from act import wobble
from boat import Ride, aboard, bursts, spindrift
from caird import COCKPIT, HALF, beam, sheer
from dem import Ground
from rig import Rig
from common import *

A = film.args(argparse.ArgumentParser(), "renders/lee_shore.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
SECONDS = 20; EYE = Vector((.27, -1.88, 1.46)); AIR = .021       # you, bent over the pump, behind the man who bails
WIND = np.array([-.97, -.26]); _map = Ground("annenkov", -54.49708, -37.08142, 150); real = lambda x, y: _map(np.asarray(x) - 65, y)      # heading south-east, the gale on the starboard beam


# ---- how far the shore is ------------------------------------------------------
GX, GY = np.arange(-900, 420, 6.0), np.arange(-900, 900, 6.0); _x, _y = np.meshgrid(GX, GY, indexing="ij"); _h = real(_x, _y); _on = _h > 0
_edge = _on & ~(np.roll(_on, 1, 0) & np.roll(_on, -1, 0) & np.roll(_on, 1, 1) & np.roll(_on, -1, 1)); _E = np.column_stack([_x[_edge], _y[_edge]])
OUT = np.concatenate([np.sqrt(((np.column_stack([a, b])[:, None] - _E[None]) ** 2).sum(-1).min(1)) for a, b in zip(np.array_split(_x.ravel(), 160), np.array_split(_y.ravel(), 160))]).reshape(_x.shape) * np.where(_on, -1, 1)


def offshore(x, y):
    """Metres of water between here and the rocks; negative on land."""
    u, v = np.clip((x - GX[0]) / 6, 0, len(GX) - 1.001), np.clip((y - GY[0]) / 6, 0, len(GY) - 1.001); i, j = u.astype(int), v.astype(int); a, b = u - i, v - j
    return (OUT[i, j] * (1 - a) + OUT[i + 1, j] * a) * (1 - b) + (OUT[i, j + 1] * (1 - a) + OUT[i + 1, j + 1] * a) * b


def ground(x, y):
    """The survey is too coarse to show the foot of the cliffs: they stand straight out of the sea."""
    h = real(x, y); d = offshore(x, y); near = (np.abs(x) < 860) & (np.abs(y) < 860); return np.where(near, h + 38 * smooth(-3, -24, d + 14 * (fbm(x * .03, y * .03, 3, 4) - .5)) - 9 * smooth(-3, 12, d), h)


def snowy(x, y, z):
    e = 6.0; steep = np.hypot(real(x + e, y) - real(x - e, y), real(x, y + e) - real(x, y - e)) / (2 * e); n = fbm(x * .02, y * .02, 9, 4) - .5
    return -.95 + 1.75 * smooth(80, 250, z + 150 * n) - .75 * smooth(.50, 1.05, steep + .7 * n) - 3 * smooth(45, 25, z + 40 * n)


# ---- the sea --------------------------------------------------------------------
PERIOD = 9.5; IN = lambda d: 5.0 + .05 * np.clip(d, 0, 160); TALL = lambda d: 5.5 * smooth(130, 55, d) * smooth(2, 32, d); WHITE = lambda d: smooth(105, 40, d)


class Lee(ocean_.Ocean):
    """A hurricane sea: long grey hills with the foam drawn out in lines down the wind, going to pieces on the rocks."""
    def __call__(self, x, y, t, spacing=None, lip=True):
        X, Y, Z, foam, f, slope, aged = super().__call__(x, y, t, spacing, lip)
        if np.size(x) < 5000: return X, Y, Z, foam, f, slope, aged
        r = np.hypot(x, y); k = r < 1500; a, b = x[k], y[k]; u, v = a * WIND[0] + b * WIND[1], b * WIND[0] - a * WIND[1]
        line = fbm(u * .05 + 40, v * 1.1 + 40, 61, 5) + .7 * (fbm(u * .35 + 40, v * 3.0 + 40, 62, 4) - .5); aged[k] = np.maximum(aged[k], .40 * smooth(.56, .80, line))
        k = (x > -860) & (x < 380) & (np.abs(y) < 860); a, b = x[k], y[k]; d = offshore(a, b); m = d < 150; k = np.flatnonzero(k.ravel())[m]; a, b, d = a[m], b[m], d[m]
        if len(k):
            lift, push, fresh, old = ocean_.surf(b / 4, d / 4, t, PERIOD, lambda q: IN(q * 4) / 4, lambda q: TALL(q * 4), lambda q: WHITE(q * 4), 5, wide=1.9); z = Z.ravel(); z[k] = z[k] * smooth(-10, 90, d) + lift
            boil = smooth(46, 6, d + 26 * (fbm(a * .05, b * .05 + t * .10, 63, 4) - .5)); w = foam.ravel(); w[k] = np.maximum(w[k], np.maximum(fresh, boil * (1.15 + .7 * fbm(a * .07, b * .07 + t * .12, 64, 5)))); g = aged.ravel(); g[k] = np.maximum(g[k], np.maximum(old, .8 * smooth(100, 20, d)))
            Z, foam, aged = z.reshape(Z.shape), w.reshape(Z.shape), g.reshape(Z.shape)
        self.height = Z; return X, Y, Z, foam, f, slope, aged


ocean = Lee(seed=31, height=7.6, peak=125, wind=math.atan2(WIND[1], WIND[0]), white=.030, swell=(.25, 230, .3))
gm = L.haze(L.ground_material("lee rock", snow=.50, rock=(.010, .07), dip=(.35, .5, .2), crag=1.0), 777, AIR, 60); BRINE = L.haze(ocean_.material_(), 778, AIR, 60)
L.terrain(ground, (0, 0), gm, snowy, rows=900, cols=2400, near=60, far=6000, rough=1.1, relief=lambda x, y: 0 * x + 1, face=(120, 1300, 1300))
VEIL = [n.inputs[1] for m in (gm, BRINE) for n in m.node_tree.nodes if n.type == "MATH" and n.operation == "DIVIDE" and -779 < n.inputs[1].default_value < -776]


def seen(t):
    """How far one can see: squalls sweep across, and the peak comes and goes."""
    return 300 + 1150 * float(smooth(2.0, 5.0, t) * smooth(11.5, 8.5, t) + smooth(14.0, 16.5, t))


# ---- the boat and the men -------------------------------------------------------
actors.COAT = .17; actors.SMOCK = 1.5
boat = bpy.data.objects["caird"]
for n in ("mcnish", "crean", "shackleton"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
helm, bailer = aboard("helm", boat), aboard("bail", boat)
rig = Rig(boat, ("reefed", "jib"), lee=-1, sheet=.75, blow=1.0)
ride = Ride(ocean, lambda t: (-.55 * t, 1.5 * t), SECONDS + 1, fps=8)


def within(M):
    """Water inside the hull, reckoned at its true height: she leans too far for boat.inside(),
    and where a sea comes over the foredeck it stays."""
    m = np.array(M.inverted())
    def f(X, Y):
        P = [m[k][0] * X + m[k][1] * Y + m[k][2] * ocean.height + m[k][3] for k in (0, 1, 2)]; over = (P[2] > sheer(np.clip(P[1] / HALF, -1, 1)) + .03) & (P[1] > -.6); return ~over & (np.abs(P[1]) < HALF * .97) & (np.abs(P[0]) < .84 * beam(np.clip(P[1] / HALF, -1, 1)))
    return f


def attitude(t):
    """On every crest the wind lays her over; down in the trough she comes upright, almost becalmed."""
    M, pitch, roll = ride(t); up = np.mean([smooth(-1.8, 2.6, float(np.interp(t - q, ride.T, ride.z))) for q in (0, .2, .4, .6)]); heel = .04 + .30 * float(up) + .03 * wobble(t, 3, 1.3); return M @ Matrix.Rotation(-heel, 4, "Y"), pitch, roll - heel, float(up)


soot = material("soot", .02, .06, .6, 30)
_P, _R = poses.bail(); _X, _ = mocap.BONES.fk(_P, _R); HANDS = np.stack([_X[:, mocap.J["LeftHand"]], _X[:, mocap.J["RightHand"]]], 1); PR = poses.POT[2]; HIGH = poses.POT[1] - poses.POT[0]
ring = np.linspace(0, 2 * math.pi, 40); PROFILE = [(0, 0), (PR - .02, 0), (PR, .025), (PR, HIGH), (PR + .006, HIGH + .006), (PR - .005, HIGH), (PR - .005, .03), (0, .03)]
pot = mesh("pot", [(r * math.cos(c), r * math.sin(c), z - HIGH + .03) for r, z in PROFILE for c in ring], grid_faces(len(PROFILE), 40), soot, True, boat)


def hold(t):
    """The pot between his hands: mouth forward to scoop, upright as it comes up, tipped out over the side."""
    h = bailer.pick(HANDS, t); d, o = (float(v) for v in poses.bail_beat(t % SECONDS)); mid = bailer.R @ h.mean(0) + bailer.at + [0, 0, -.10]; a = h[1] - h[0]
    return Matrix.Translation(Vector(mid)) @ Matrix(bailer.R.tolist()).to_4x4() @ Matrix.Rotation(math.atan2(a[1], a[0]), 4, "Z") @ Matrix.Rotation(-1.0 * d - 1.75 * o, 4, "X")


def gouts(t, M):
    """What he throws goes over the lee side in one piece, and the wind takes it."""
    T = np.arange(0, SECONDS, 1 / 24); out = poses.bail_beat(T)[1]; ev = []
    for i in np.flatnonzero((out[1:-1] >= .6) & (out[:-2] < .6)):
        t0 = float(T[i]); at = M @ hold(t0).translation
        def f(r, n, at=np.array(at)): return at + r.normal(0, .07, (n, 3)), np.stack([-3.6 - 2.4 * r.random(n), r.normal(-.6, .5, n), .3 + 1.8 * r.random(n)], -1), np.exp(r.uniform(math.log(.0010), math.log(.0050), n))
        ev.append((t0, 900, 300 + int(i), f))
    return ev


def slaps(M):
    """Seas breaking against the weather side and flying across her."""
    m = np.array(M); ev = []
    for i, (t0, y) in enumerate(((.9, .6), (3.9, 1.6), (6.6, -.2), (9.7, 1.2), (12.4, 2.0), (15.2, .3), (18.1, 1.4))):
        def f(r, n, y=y):
            P = np.stack([1.0 + .25 * r.random(n), y + r.normal(0, .55, n), .75 + .3 * r.random(n)], -1); V = np.stack([-2 - 8 * r.random(n), r.normal(-2, 1.2, n), 1.2 + 4.2 * r.random(n) ** 1.6], -1); return P @ m[:3, :3].T + m[:3, 3], V, np.exp(r.uniform(math.log(.0007), math.log(.0030), n))
        ev.append((t0, 5000, 500 + i, f))
    return ev


# White water going up the cliffs: each swell bursts where the shore juts out
_r = np.random.default_rng(77); _foot = np.abs(OUT - 24) < 5; _c = np.column_stack([_x[_foot], _y[_foot]]); _c = _c[np.hypot(*_c.T) < 420]; SPOTS = _c[_r.integers(0, len(_c), 110)]      # the crags stand a little out from the surveyed shore
WHEN = _r.uniform(-4, SECONDS, 110); BIG = _r.uniform(.45, 1.0, 110) ** 1.5


def plumes(t, eye):
    P, R = [], []
    for (x, y), t0, g, i in zip(SPOTS, WHEN, BIG, range(110)):
        a = t - t0; life = 2.2 + 3.0 * g
        if not 0 < a < life: continue
        r = np.random.default_rng(900 + i); n = int(110000 * g); up = r.random(n) ** 1.25 * 34 * g; q = np.stack([x + r.normal(0, 7 * g + 2, n), y + r.normal(0, 9 * g + 2, n), r.random(n) * 3], -1); late = r.random(n) * .7; s = np.maximum(a - late, 0)
        drag = (1 - np.exp(-.7 * s)) / .7; q[:, 2] += up * drag - 3.4 * s ** 2; q[:, :2] += WIND * (9 * (s - drag))[:, None] + r.normal(0, 1, (n, 2)) * (.6 + 1.6 * s)[:, None]; on = (a > late) & (q[:, 2] > -1) & (r.random(n) > smooth(.45, 1, a / life)); 
        if not on.any(): continue
        P.append(q[on]); R.append(np.exp(r.uniform(math.log(.012), math.log(.055), n))[on])
    return S.points("plumes", np.concatenate(P), np.concatenate(R)) if P and sum(map(len, P)) else None


def bilge(t, M, pitch, roll):
    """The water he is bailing: it stays level while she tips."""
    hw, y0, y1 = COCKPIT; X, Y = np.meshgrid(np.linspace(-hw, hw, 60), np.linspace(y0, y1, 80), indexing="ij"); Z = .16 - math.tan(pitch * .7) * (Y - (y0 + y1) / 2) + math.tan(roll * .7) * X + .025 * np.sin(5.5 * t + 3 * Y) + .02 * np.sin(7.3 * t + 5 * X) + .03 * (fbm(X * 4 + t * 1.5 + 9, Y * 4 + 9, 3, 4) - .5)
    ob = S.mesh("bilge", np.stack([X, Y, np.clip(Z, -.12, .7)], -1).reshape(-1, 3), S.grid_faces(60, 80), ocean_.material_(), True); ob.matrix_world = M; f = np.clip(.8 * (fbm(X * 2.2 + 20 + .5 * t, Y * 2.2 + 20 - .8 * t, 4, 4) - .42), 0, 1)
    ob.data.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", f.astype("f").ravel()); ob.data.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([X * 4 + .6 * t, Y * 4 - .9 * t, 0 * X], -1).astype("f").ravel()); return ob


LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll, up = attitude(t); boat.matrix_world = M; at = M @ EYE; eye = np.array(at); ocean_.tick(t)
    for v in VEIL: v.default_value = -seen(t)
    rig.fill = .35 + .75 * up; helm.set(t); bailer.set(t); rig.set(t); pot.matrix_local = hold(t); wind = (WIND[0] * 21, WIND[1] * 21, -1.5)
    clear = lambda P: np.linalg.norm(P - eye, axis=1) > .8
    LIVE.extend(o for o in (S.surface(ocean, t, within(M), (at.x, at.y), 1, mat=BRINE, far=3), bilge(t, M, pitch, roll), spindrift(t, eye, int(500 + 1500 * up), wind), plumes(t, at), bursts("thrown", t, gouts(t, M), 1.3, keep=clear, eye=eye), bursts("slap", t, slaps(M), 1.5, keep=clear, eye=eye)) if o)
    cam.location = at; w = lambda i, r=1.0: wobble(t, i, r); look = float(smooth(5.0, 7.0, t) * smooth(11.5, 9.5, t))      # up at the peak, and down again
    cam.rotation_euler = (math.radians(86 + 13 * look) + .01 * w(6, 1.1), 0, math.radians(62 + 34 * look) + .04 * w(8, .5)); cam.rotation_euler.rotate_axis("Z", .35 * roll)


sky.storm(sc, sun=(.80, -.45), level=.18, energy=1.0)          # the light, what there is, comes from the open sea
c = bpy.data.cameras.new("cam"); c.lens = 18; c.clip_end = 20000; c.clip_start = .02; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam
film.shoot(A, frame)
