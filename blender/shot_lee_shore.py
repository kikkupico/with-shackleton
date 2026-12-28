"""The lee shore: off the west side of Annenkov Island, 9 May 1916, after dark. A hurricane from
the south-west drives them on to the cliffs; one steers, one bails, one works
the plunger of the pump, and you hold its tube down.
You stand in the cockpit: the island to port, down the wind; the sea it comes from to starboard.

  blender -b --python blender/shot_lee_shore.py -- [--pano] [--t 5] [--frames a:b:step --out dir]"""
import argparse, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
import actors, film, land as L, mocap, ocean as ocean_, poses, sea as S, sky, spume
from act import wobble
from boat import Ride, aboard, bursts, spot
from caird import COCKPIT, HALF, beam, sheer
from dem import Ground
from rig import Rig
from common import *

_ap = film.args(argparse.ArgumentParser(), "renders/lee_shore.exr"); _ap.add_argument("--sound", action="store_true", help="render nothing; only write down when things happen, for tools/sound.py")
A = _ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
SECONDS = 20; EYE = Vector((.45, -2.03, 1.47)); AIR = .021       # you, leaning on the weather coaming, both hands on the tube of the pump
WIND = np.array([-.97, -.26]); _map = Ground("annenkov", -54.49708, -37.08142, 150); real = lambda x, y: _map(np.asarray(x) + 80, np.asarray(y) - 540)      # heading south-east, the gale on the starboard beam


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
    h = real(x, y); d = offshore(x, y); near = (np.abs(x) < 860) & (np.abs(y) < 860); foot = (30 + 16 * (fbm(x * .02 + 5, y * .02 + 5, 6, 4) - .5)) * smooth(-3, -24, d + 14 * (fbm(x * .03, y * .03, 3, 4) - .5)); up = np.maximum(foot - h, 0) * (foot > 0); return np.where(near, h + up - 9 * smooth(-3, 12, d), h)      # above the foot it is all the survey


def snowy(x, y, z):
    e = 6.0; steep = np.hypot(real(x + e, y) - real(x - e, y), real(x, y + e) - real(x, y - e)) / (2 * e); n = fbm(x * .02, y * .02, 9, 4) - .5
    return -.95 + 1.75 * smooth(80, 250, z + 150 * n) - .75 * smooth(.50, 1.05, steep + .7 * n) - 3 * smooth(45, 25, z + 40 * n)


# ---- the sea --------------------------------------------------------------------
PERIOD = 9.5; IN = lambda d: 5.0 + .05 * np.clip(d, 0, 160); TALL = lambda d: 8.0 * smooth(76, 40, d) * smooth(2, 32, d); WHITE = lambda d: smooth(76, 34, d)


class Lee(ocean_.Ocean):
    """A hurricane sea: long grey hills with the foam drawn out in lines down the wind, going to pieces on the rocks."""
    def __init__(self, at, **k):
        super().__init__(**k); self.off = np.array(at, float); p = np.random.default_rng(3).uniform(-4000, 4000, (2, 60000)); J = self.fold(p[0], p[1], 0.0, 0 * p[0] + 3, range(4)); self.hard, self.gone = np.quantile(J, (.075, .022))

    def breaking(self, x, y, t, sp=3.0):
        """0..1: where the great seas themselves are toppling, all along their crests."""
        return smooth(self.hard, self.gone, self.fold(x + self.off[0], y + self.off[1], t, np.broadcast_to(np.asarray(sp, float), np.shape(x)), range(4)) + .16 * (fbm(x * .11 + 40, y * .11 + 40, 71, 4) - .5))

    def under(self, x, y, t, tries=14):
        """Which bits of still water are at (x, y) just now: the great seas carry them metres to and fro."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)); a, b = x.copy(), y.copy(); one = np.ones(len(x))
        T = [self.tiles(i, t, ("x", "y")) for i in range(6)]; near = lambda a, b: self.shift(T, a + self.off[0], b + self.off[1])
        for _ in range(tries): u, v = near(a, b); a, b = .4 * a + .6 * (x - self.chop * u), .4 * b + .6 * (y - self.chop * v)
        return a, b

    def level(self, x, y, t):
        """How high the sea stands at (x, y), quickly."""
        a, b = self.under(x, y, t, 6); z = 0
        for i in range(6): L, turn, F = self.tiles(i, t, ("z",)); c, s = math.cos(turn), math.sin(turn); n = F[0].shape[0]; p, q = a + self.off[0], b + self.off[1]; z = z + self.look(F, (p * c + q * s) * n / L, (q * c - p * s) * n / L)[0]
        return z

    def shift(self, T, x, y):
        u, v = 0, 0
        for L, turn, F in T: c, s = math.cos(turn), math.sin(turn); n = F[0].shape[0]; p, q = self.look(F, (x * c + y * s) * n / L, (y * c - x * s) * n / L); u, v = u + p * c - q * s, v + p * s + q * c
        return u, v

    def __call__(self, x, y, t, spacing=None, lip=True):
        x, y = np.asarray(x, float), np.asarray(y, float)
        if np.size(x) < 5000: x, y = self.under(x, y, t)          # the boat asks how high the water is here, not where this water came from
        X, Y, Z, foam, f, slope, aged = super().__call__(x + self.off[0], y + self.off[1], t, spacing, lip); X, Y, slope = X - self.off[0], Y - self.off[1], slope - self.off[1]
        if np.size(x) < 5000: return X, Y, Z, foam, f, slope, aged
        k = np.hypot(x, y) < 1500; a, b, s = x[k], y[k], spacing[k]; now = self.breaking(a, b, t, s); close = .42 + .58 * smooth(5, 20, np.hypot(a - self.boat[0], b - self.boat[1])); rough = smooth(1.2, .25, s); churn = 1 - np.abs(2 * fbm(a * 2.6 + .8 * t + 9, b * 2.6 - 1.3 * t + 9, 74, 5) - 1); foam[k] = np.maximum(foam[k], now * (1.15 - rough * .75 * smooth(.85, .35, churn)) * close)
        backs = (.7, 1.6, 3.0, 5.0, 8.0)
        for back, w in zip(backs, ocean_.POOL.map(lambda q: self.breaking(a, b, t - q, s), backs)): foam[k] = np.maximum(foam[k], w * math.exp(-back / 1.3) * close); aged[k] = np.maximum(aged[k], .95 * w * math.exp(-back / 6.0))
        near = smooth(5, 18, np.hypot(a - self.boat[0], b - self.boat[1])); Z[k] += now * near * smooth(3, 1, s) * (1.7 * (fbm(a * .45 + 9, b * .45 + t * .9, 72, 4) - .38) + .5 * (fbm(a * 1.9 + 9, b * 1.9 - t * 1.6, 73, 3) - .5) + .55 * rough * (churn - .6))
        r = np.hypot(x, y); k = r < 1500; a, b = x[k], y[k]; u, v = a * WIND[0] + b * WIND[1], b * WIND[0] - a * WIND[1]
        line = fbm(u * .05 + 40, v * 1.1 + 40, 61, 5) + .7 * (fbm(u * .35 + 40, v * 3.0 + 40, 62, 4) - .5); aged[k] = np.maximum(aged[k], .14 + .34 * smooth(.40, .85, line))
        k = (x > -860) & (x < 380) & (np.abs(y) < 860); a, b = x[k], y[k]; d = offshore(a, b); m = d < 150; k = np.flatnonzero(k.ravel())[m]; a, b, d = a[m], b[m], d[m]
        if len(k):
            lift, push, fresh, old = ocean_.surf(b / 4, d / 4, t, PERIOD, lambda q: IN(q * 4) / 4, lambda q: TALL(q * 4), lambda q: WHITE(q * 4), 5, wide=1.9, rough=.30); z = Z.ravel(); z[k] = z[k] * smooth(-10, 62, d) + lift
            boil = smooth(46, 6, d + 26 * (fbm(a * .05, b * .05 + t * .10, 63, 4) - .5)); w = foam.ravel(); w[k] = np.maximum(w[k], np.maximum(fresh, boil * (1.15 + .7 * fbm(a * .07, b * .07 + t * .12, 64, 5)))); g = aged.ravel(); g[k] = np.maximum(g[k], np.maximum(old, .8 * smooth(100, 20, d)))
            Z, foam, aged = z.reshape(Z.shape), w.reshape(Z.shape), g.reshape(Z.shape)
        m = self.hull; k = np.flatnonzero(np.hypot(X - self.boat[0], Y - self.boat[1]).ravel() < 9); z = Z.ravel(); p = [m[i][0] * X.ravel()[k] + m[i][1] * Y.ravel()[k] + m[i][2] * z[k] + m[i][3] for i in (0, 1, 2)]; v = np.clip(p[1] / HALF, -1, 1)      # beside her it never stands above the rail, or the hull would cut a hole in it
        out = np.hypot(np.maximum(np.abs(p[0]) - beam(v), 0), np.maximum(np.abs(p[1]) - HALF, 0)); over = np.maximum(p[2] - (sheer(v) - .10 + .50 * np.maximum(out - .15, 0) ** 1.25), 0); z[k] -= (over - .12 * (1 - np.exp(-over / .12))) * smooth(9, 5.5, np.hypot(X - self.boat[0], Y - self.boat[1]).ravel()[k]); Z = z.reshape(Z.shape)
        self.height = Z; return X, Y, Z, foam, f, slope, aged


ocean = Lee((-1306, -2874), seed=35, height=9.0, peak=110, wind=math.atan2(WIND[1], WIND[0]), white=.020, swell=(.20, 200, .3))
gm = L.haze(L.ground_material("lee rock", snow=.50, rock=(.006, .045), dip=(.35, .5, .2), crag=1.0), 777, AIR, 60); BRINE = L.haze(ocean_.material_(wind=tuple(WIND / np.hypot(*WIND))), 778, AIR, 60)
L.terrain(ground, (0, 0), gm, snowy, rows=900, cols=2400, near=60, far=6000, rough=1.1, relief=lambda x, y: 0 * x + 1, face=(120, 1300, 1300))
VEIL = [n.inputs[1] for m in (gm, BRINE) for n in m.node_tree.nodes if n.type == "MATH" and n.operation == "DIVIDE" and -779 < n.inputs[1].default_value < -776]


def seen(t):
    """How far one can see: squalls sweep across, and the peak comes and goes."""
    return 170 + 800 * float(smooth(4.2, 1.8, t) + smooth(9.0, 11.0, t) * smooth(14.5, 12.5, t) + smooth(16.8, 18.6, t)) + 40 * wobble(t, 4, 1.1)


# ---- the boat and the men -------------------------------------------------------
actors.COAT = .17; actors.SMOCK = 1.5
boat = bpy.data.objects["caird"]
for n in ("mcnish", "crean", "shackleton"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
helm, bailer, pumper = aboard("helm", boat), aboard("bail", boat), aboard("pump", boat)
rig = Rig(boat, ("reefed", "jib", "mizzen"), lee=-1, sheet=.75, blow=1.7)
ride = Ride(ocean, lambda t: (-.55 * t, 1.5 * t), SECONDS + 1, fps=8)


def within(M):
    """Water inside the hull, reckoned at its true height: she leans too far for boat.inside(),
    and where a sea comes over the foredeck it stays."""
    m = np.array(M.inverted())
    def f(X, Y):
        P = [m[k][0] * X + m[k][1] * Y + m[k][2] * ocean.height + m[k][3] for k in (0, 1, 2)]; over = (P[2] > sheer(np.clip(P[1] / HALF, -1, 1)) + .03) & (P[1] > -.6); return ~over & (np.abs(P[1]) < HALF * .97) & (np.abs(P[0]) < .84 * beam(np.clip(P[1] / HALF, -1, 1)))
    return f


SEAS = [(.8, .35, .8), (3.6, .5, 1.6), (6.2, .3, -.4), (10.2, 1.0, -.7), (12.6, .45, 1.4), (15.1, .75, -.6), (18.0, .5, 1.0)]      # when they come aboard, how heavy, and where along her


def attitude(t):
    """On every crest the wind lays her over; down in the trough she comes upright, almost becalmed."""
    M, pitch, roll = ride(t); up = np.mean([smooth(-1.8, 2.6, float(np.interp(t - q, ride.T, ride.z))) for q in (0, .2, .4, .6)]); heel = .05 + .36 * float(up) + .04 * wobble(t, 3, 1.3) + sum(.20 * g * float(np.exp(-(t - a) / .8) * np.sin(4.5 * (t - a))) for a, g, _ in SEAS if t > a)
    jar = sum(.05 * g * math.exp(-(t - a) / .30) * math.sin(31 * (t - a)) for a, g, _ in SEAS if t > a); return M @ Matrix.Translation((-.8 * jar, 0, jar)) @ Matrix.Rotation(-heel, 4, "Y"), pitch, roll - heel, float(up)


soot = material("soot", .02, .06, .6, 30)
_P, _R = poses.bail(); _X, _ = mocap.BONES.fk(_P, _R); HANDS = np.stack([_X[:, mocap.J["LeftHand"]], _X[:, mocap.J["RightHand"]]], 1); PR = poses.POT[2]; HIGH = poses.POT[1] - poses.POT[0]
ring = np.linspace(0, 2 * math.pi, 40); PROFILE = [(0, 0), (PR - .02, 0), (PR, .025), (PR, HIGH), (PR + .006, HIGH + .006), (PR - .005, HIGH), (PR - .005, .03), (0, .03)]
pot = mesh("pot", [(r * math.cos(c), r * math.sin(c), z - HIGH + .03) for r, z in PROFILE for c in ring], grid_faces(len(PROFILE), 40), soot, True, boat)


def hold(t):
    """The pot between his hands: mouth forward to scoop, upright as it comes up, tipped out over the side."""
    h = bailer.pick(HANDS, t); d, o = (float(v) for v in poses.bail_beat(t % SECONDS)); mid = bailer.R @ h.mean(0) + bailer.at + [0, 0, -.10]; a = h[1] - h[0]
    return Matrix.Translation(Vector(mid)) @ Matrix(bailer.R.tolist()).to_4x4() @ Matrix.Rotation(math.atan2(a[1], a[0]), 4, "Z") @ Matrix.Rotation(-1.0 * d - 1.75 * o, 4, "X")


# The pump: carpenter McNish made it from the brass case of the ship's compass bar. You hold the tube to the
# bottom boards; the other man works the plunger. The canvas hose over the side is our guess.
(_px, _py), _turn, _lift = spot("pump"); PX, PY = _px - math.sin(_turn) * poses.PUMP[0], _py + math.cos(_turn) * poses.PUMP[0]; TOP = .33; brass = material("pump brass", .10, .30, .32, 40, .4); iron = bpy.data.materials["rope"]
tube("pump tube", [(PX, PY, -.10), (PX, PY, TOP)], .030, brass, boat, False); tube("pump collar", [(PX, PY, TOP - .03), (PX, PY, TOP + .012)], .037, brass, boat, False); tube("pump spout", [(PX, PY, TOP - .07), (PX + .07, PY + .03, TOP - .05)], .018, brass, boat, False)
tube("pump hose", [(PX + .06, PY + .03, TOP - .05), (PX + .16, PY + .10, TOP + .02), (.47, PY + .40, .72), (.545, PY + .45, .965), (.62, PY + .45, .955), (.74, PY + .45, .80)], .024, bpy.data.materials["bilge"], boat)
plunger = link(bpy.data.objects.new("plunger", None), boat); plunger.location = (PX, PY, 0); plunger.rotation_euler.z = _turn + math.pi / 2; tube("pump rod", [(0, 0, -.30), (0, 0, 0)], .009, brass, plunger, False); tube("pump handle", [(0, -.13, 0), (0, .13, 0)], .014, bpy.data.materials["wood"], plunger, False)


def gouts(t, M):
    """What he throws goes over the lee side in one piece, and the wind takes it."""
    T = np.arange(0, SECONDS, 1 / 24); out = poses.bail_beat(T)[1]; ev = []
    for i in np.flatnonzero((out[1:-1] >= .6) & (out[:-2] < .6)):
        t0 = float(T[i]); at = M @ hold(t0).translation
        def f(r, n, at=np.array(at)): return at + r.normal(0, .07, (n, 3)), np.stack([-3.6 - 2.4 * r.random(n), r.normal(-.6, .5, n), .3 + 1.8 * r.random(n)], -1), np.exp(r.uniform(math.log(.0006), math.log(.0022), n))
        ev.append((t0, 2600, 300 + int(i), f))
    return ev


CREST = np.random.default_rng(41).random((60000, 8)); STEP = .25; LAST = 2.6


def torn(t):
    """Mist cut off the tops of the breaking seas and carried down the wind. Each puff starts where a crest is toppling."""
    age = (t / LAST + CREST[:, 0]) % 1 * LAST; cyc = np.floor(t / LAST + CREST[:, 0]); born = np.floor((t - age) / STEP) * STEP; turn = (CREST[:, 1] + .618 * cyc) % 1 * 2 * math.pi; r = 4 + 235 * ((CREST[:, 2] + .377 * cyc) % 1) ** .75; x, y = r * np.cos(turn), r * np.sin(turn); g = np.zeros(len(x))
    for b in np.unique(born): k = born == b; g[k] = ocean.breaking(x[k], y[k], b)
    k = np.flatnonzero(g > .35 + .62 * CREST[:, 3]); x, y, r, g, age, born, c = x[k], y[k], r[k], g[k], age[k], born[k], CREST[k]; z = np.zeros(len(k))
    for b in np.unique(born): q = born == b; F = ocean.sample(x[q] + ocean.off[0], y[q] + ocean.off[1], b, 0 * x[q] + 1, ("z", "x", "y")); z[q] = F["z"]; x[q] += ocean.chop * F["x"]; y[q] += ocean.chop * F["y"]
    size = (.7 + 1.5 * c[:, 4]) * (1 + 1.2 * age) * (1 + r / 160); go = (13 + 9 * c[:, 5]) * age; P = np.column_stack([x + WIND[0] * go, y + WIND[1] * go, z + .3 * size + (.5 + 1.6 * c[:, 6]) * age - .5 * age ** 2]); return P, size, .30 * g * smooth(260, 60, r) * smooth(0, .25, age) * smooth(LAST, .8, age), c[:, 7]


# White water going up the cliffs: each swell bursts where the shore juts out
_r = np.random.default_rng(77); _foot = np.abs(OUT - 24) < 5; _c = np.column_stack([_x[_foot], _y[_foot]]); _c = _c[np.hypot(*_c.T) < 420]; SPOTS = _c[_r.integers(0, len(_c), 110)]      # the crags stand a little out from the surveyed shore
WHEN = _r.uniform(-4, SECONDS, 110); BIG = _r.uniform(.45, 1.0, 110) ** 1.5


def plumes(t):
    """Each burst: a tower of mist, and the heavier drops falling back out of it."""
    P, R, C = [], [], []
    for (x, y), t0, g, i in zip(SPOTS, WHEN, BIG, range(110)):
        a = t - t0; life = 2.6 + 3.0 * g
        if not 0 < a < life: continue
        r = np.random.default_rng(900 + i); n = int(60000 * g)
        def fly(n, k):
            up = r.random(n) ** 1.25 * 36 * g * k; q = np.stack([x + r.normal(0, 6 * g + 2, n), y + r.normal(0, 8 * g + 2, n), r.random(n) * 3], -1); late = r.random(n) * .7; s = np.maximum(a - late, 0); drag = (1 - np.exp(-.7 * s)) / .7
            q[:, 2] += up * drag - 3.4 * k * s ** 2; q[:, :2] += WIND * (9 * (s - drag))[:, None] + r.normal(0, 1, (n, 2)) * (.6 + 1.6 * s)[:, None]; return q, (a > late) & (q[:, 2] > -1), s
        q, on, s = fly(n, 1.0); on &= r.random(n) > smooth(.4, .9, a / life); P.append(q[on]); R.append(np.exp(r.uniform(math.log(.008), math.log(.032), n))[on])
        n = int(26 + 60 * g); q, on, s = fly(n, .92); w = (1.6 + 3.2 * g) * r.uniform(.6, 1.3, n) * (1 + .45 * s); C.append((q[on], w[on], (.55 * smooth(0, .25, s) * smooth(life, life * .35, a))[on], r.random(n)[on]))
    return (S.points("plumes", np.concatenate(P), np.concatenate(R)) if P and sum(map(len, P)) else None), C


SLOP = ocean_.material_()


def bilge(t, M, pitch, roll):
    """The water he is bailing: it stays level while she tips."""
    hw, y0, y1 = COCKPIT; X, Y = np.meshgrid(np.linspace(-hw, hw, 60), np.linspace(y0, y1, 80), indexing="ij"); Z = .16 - math.tan(pitch * .7) * (Y - (y0 + y1) / 2) + math.tan(roll * .7) * X + .025 * np.sin(5.5 * t + 3 * Y) + .02 * np.sin(7.3 * t + 5 * X) + .03 * (fbm(X * 4 + t * 1.5 + 9, Y * 4 + 9, 3, 4) - .5)
    ob = S.mesh("bilge", np.stack([X, Y, np.clip(Z, -.12, .7)], -1).reshape(-1, 3), S.grid_faces(60, 80), SLOP, True); ob.matrix_world = M; f = np.clip(.8 * (fbm(X * 2.2 + 20 + .5 * t, Y * 2.2 + 20 - .8 * t, 4, 4) - .42), 0, 1)
    ob.data.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", f.astype("f").ravel()); ob.data.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([X * 4 + .6 * t, Y * 4 - .9 * t, 0 * X], -1).astype("f").ravel()); return ob


LIVE = []


CLOCKS, WASHES = spume.soak([m for m in {s.material for o in bpy.data.objects if not o.hide_render for s in o.material_slots if s.material} if m.name not in ("brine", "lee rock")])


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll, up = attitude(t); boat.matrix_world = M; at = M @ EYE; eye = np.array(at); ocean_.tick(t); ocean.boat = (M.translation.x, M.translation.y); ocean.hull = np.array(M.inverted()); sc.cycles.transparent_max_bounces = 48
    for v in VEIL: v.default_value = -seen(t)
    for c in CLOCKS: c.default_value = t
    for w in WASHES: w.default_value = min(1, .12 + sum(1.1 * g * float(smooth(.1, .45, t - a)) * math.exp(-max(t - a - .4, 0) / 1.5) for a, g, _ in SEAS))
    sky.blow(sc, WIND[0] * .10 * t, WIND[1] * .10 * t); rig.fill = .35 + .75 * up; helm.set(t); bailer.set(t); pumper.set(t); plunger.location.z = _lift + poses.PUMP[1] + poses.PUMP[2] * float(poses.pump_beat(t % SECONDS)[0]); rig.set(t); pot.matrix_local = hold(t); wind = (WIND[0] * 30, WIND[1] * 30, -5.0)
    clear = lambda P: np.linalg.norm(P - eye, axis=1) > .8; drops, towers = plumes(t); crests = torn(t); puffs = [crests, *towers, *spume.smother(t, M, SEAS)]; P, size, thick, seed = (np.concatenate([p[k] for p in puffs]) for k in range(4))
    LIVE.extend(o for o in (S.surface(ocean, t, within(M), [float(v[0]) for v in ocean.under(at.x, at.y, t)], 1, mat=BRINE, far=3), bilge(t, M, pitch, roll), spume.rain(t, eye, int(9000 + 15000 * up), wind), drops, spume.mist("spume", eye, P, size, thick, seed, WIND, water=lambda x, y: ocean.level(x, y, t)), spume.aboard(t, eye, M, SEAS), spume.grit(t, eye, *crests), bursts("thrown", t, gouts(t, M), 1.3, keep=clear, eye=eye)) if o)
    cam.location = at; w = lambda i, r=1.0: wobble(t, i, r); shore = float(smooth(4.6, 2.8, t) + smooth(12.2, 14.0, t)); jolt = sum(g * math.exp(-(t - a) / .35) * math.sin(23 * (t - a)) for a, g, _ in SEAS if t > a)      # the island; then out to windward as the sea stands up; and back to the island, closer
    cam.rotation_euler = (math.radians(99 - 1 * shore) + .012 * w(6, 1.1) + .03 * jolt, 0, math.radians(-62 + 158 * shore) + .04 * w(8, .5)); cam.rotation_euler.rotate_axis("Z", .35 * roll + .03 * jolt)


sky.storm(sc, sun=(.80, -.45), level=.18, energy=.75, scud=.75)          # the light, what there is, comes from the open sea
c = bpy.data.cameras.new("cam"); c.lens = 18; c.clip_end = 20000; c.clip_start = .02; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam; cam["ahead"] = math.radians(30)      # the sphere faces the port bow, whichever frame is rendered first; its edges meet over open sea on the starboard quarter


def heard():
    """What makes a noise, and when: how she rides, the crests toppling round her, the seas aboard, the cliffs, the two men at work."""
    T = np.arange(0, SECONDS + .01, 1 / 8); q = np.array([attitude(t)[1:] for t in T]); a = np.arange(12) * math.pi / 6; at = [(R, b) for R in (14, 24, 40, 65) for b in a]; near = np.array([(R * r * math.cos(b + d), R * r * math.sin(b + d)) for R, b in at for r in (.8, 1, 1.2) for d in (-.18, 0, .18)])
    x, y = np.interp(T, ride.T, ride.x), np.interp(T, ride.T, ride.y); B = np.array([ocean.breaking(near[:, 0] + u, near[:, 1] + v, t, 1.0).reshape(len(at), 9).mean(1) for t, u, v in zip(T, x, y)])
    F = np.arange(0, SECONDS, 1 / 24); np.savez(os.path.join(HERE, "../renders/lee_shore_heard.npz"), T=T, pitch=q[:, 0], roll=q[:, 1], up=q[:, 2], crests=np.array(at), breaking=B, seas=np.array(SEAS), spots=SPOTS, when=WHEN, big=BIG, F=F, bail=np.array(poses.bail_beat(F)), pump=np.array(poses.pump_beat(F)), ahead=cam["ahead"], eye=np.array(EYE), wind=WIND)


if A.sound: heard()
else: film.shoot(A, frame)
