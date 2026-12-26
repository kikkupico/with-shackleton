"""The Caird at sea, for shots without the great wave: how she rides, the crew's
sway, spindrift, and the hole the hull makes in the water."""
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler
import sea as S
from act import wobble
from caird import HALF, beam
from common import *

EYE = Vector((-.14, -1.95, 1.62))                                # Worsley, standing in the cockpit


class Ride:
    """Her motion for a whole shot, worked out once. at(t) -> x, y of the boat.
    heavy: 0 lively, 1 loaded with ice (slow, deep, late to rise)."""
    def __init__(self, ocean, at, seconds, heavy=0.0, sink=0.0, fps=24):
        T = self.T = np.arange(-24, int(seconds * fps) + 25) / fps; q = np.array([(0, 2.6), (0, -2.6), (-.9, 0), (.9, 0), (0, 0)])
        P = np.array([at(t) for t in T]); h = np.array([ocean(q[:, 0] + p[0], q[:, 1] + p[1], t, np.full(5, 1.5))[2] for t, p in zip(T, P)])

        def ease(v, sec, late=0.0):
            k = np.exp(-.5 * (np.arange(-36, 37) / fps / sec) ** 2); k /= k.sum(); v = np.convolve(np.pad(v, 36, "edge"), k, "valid")
            return np.interp(T - late, T, v)
        self.x, self.y = P.T; self.water = h[:, 0]
        self.z = ease((h[:, :4].sum(1) + 2 * h[:, 4]) / 6, .12 + .15 * heavy, .12 * heavy) - sink
        self.pitch = ease(np.arctan2(h[:, 0] - h[:, 1], 5.2), .22 + .2 * heavy, .2 * heavy) * .85
        self.roll = ease(np.arctan2(h[:, 2] - h[:, 3], 1.8), .25 + .3 * heavy, .25 * heavy) * (.55 + .25 * heavy)

    def __call__(self, t):
        x, y, z, p, r = (float(np.interp(t, self.T, v)) for v in (self.x, self.y, self.z, self.pitch, self.roll))
        return Matrix.Translation((x, y, z)) @ Euler((p, r, 0)).to_matrix().to_4x4(), p, r

    def plunges(self, gap=1.6, least=.25):
        """Moments when the bow buries: [(time, how hard 0..1)]."""
        dip = self.water - (self.z + 2.6 * np.sin(self.pitch)); out = []
        for i in np.argsort(-dip):
            if dip[i] < least: break
            if all(abs(self.T[i] - t) > gap for t, _ in out): out.append((float(self.T[i]), float(min(1, dip[i] / .9))))
        return sorted(out)


def inside(M):
    """Which water lies within the hull, for sea.surface()."""
    inv = np.array(M.inverted()); z = M.translation.z

    def f(X, Y):
        x, y = (inv[k][0] * X + inv[k][1] * Y + inv[k][2] * z + inv[k][3] for k in (0, 1))
        return (np.abs(y) < HALF * .97) & (np.abs(x) < .86 * beam(np.clip(y / HALF, -1, 1)))
    return f


def sway(m, t, seed, pitch, roll, lean=0.0, look=0.0, nod=0.0):
    """A man keeping his balance: the body stays upright as the boat tips."""
    w = lambda i, r=1.0: wobble(t, seed + i * 1.7, r)
    m.pose(hips=(.025 * w(2), .015 * w(3), .01 * w(4, 1.4)), hips_=(-pitch * .35 + lean * .4, -.25 * roll, 0), chest=(-pitch * .3 + lean * .6 + .015 * math.sin(t * 1.7 + seed), -.35 * roll + .03 * w(1), .05 * w(5) + look * .3),
           head=(nod + .05 * w(6), -.25 * roll, look * .7 + .12 * w(7, .7)))


def spindrift(t, eye, n, wind, name="drops"):
    """Fine spray or snow blown past on the wind, wrapping round a box."""
    r = np.random.default_rng(1); box = np.array([18.0, 21, 6]); v = np.array(wind, float); eye = np.array(eye)
    P = (r.random((n, 3)) * box + v * t + .15 * np.sin(t * 5 + r.random((n, 3)) * 9)) % box + eye + np.array([-9, -5, -1.7])
    far = np.linalg.norm(P - eye, axis=1) > 1.6; k = np.random.default_rng(2)
    return S.streaks(name, P[far], (np.tile(v, (n, 1)) + k.normal(0, 1, (n, 3)))[far], np.clip(k.lognormal(-5.9, .5, n), .0012, .006)[far])


def bursts(name, t, events, life=1.9, puff=14, drag=1.1, keep=None, eye=None):
    """Water or ice thrown up at given moments. events: (time, n, seed, sampler)
    with sampler(rng, n) -> start points, velocities, radii."""
    A, B = [], []
    for t0, n, seed, sampler in events:
        a = t - t0
        if not 0 < a < life: continue
        r = np.random.default_rng(seed); P, V, R = sampler(r, n); late = r.random(n) * .35; age = np.maximum(a - late, 0)[:, None]; on = (a > late) & (r.random(n) > smooth(.55, 1, a / life))
        d = (1 - np.exp(-drag * age)) / drag; Q = P + V * d; Q[:, 2] -= (4.6 * age ** 2)[:, 0]
        j = r.normal(size=(n, puff, 3)) * (.03 + .26 * age)[:, None]; A.append((Q[:, None] + j)[on].reshape(-1, 3)); B.append(np.repeat(R[on], puff))
    if not A: return None
    P, R = np.concatenate(A), np.concatenate(B)
    if keep is not None:
        k = keep(P); P, R = P[k], R[k]
    if eye is not None: R = R * np.clip(np.linalg.norm(P - np.array(eye), axis=1) / 5, .3, 2.5)   # finer close by, so drops never read as beads
    return S.points(name, P, R) if len(P) else None


def spot(name):
    """Where each man aboard sits or stands: (x, y), heading, height of his own zero. The
    shots, the cloth simulation and the collision check all read it from here."""
    from caird import deck_z
    d = lambda x, y, up=0.0: ((x, y), float(deck_z(x, y)) + up)
    if name.startswith("helm"): return (-.2, -2.72), 0.0, .88
    if name == "pump": return (-.10, -1.75), -math.pi / 2 - .262, -.10
    if name == "bail": return (.045, -1.24), math.pi / 2, -.10
    if name.startswith("boss"): return (.26, -1.34), 0.0, -.10
    if name.startswith(("row", "sit")): at, z = d((-1 if "port" in name else 1) * Stroke.SEAT[0], Stroke.SEAT[1]); return at, math.pi, z
    if name == "bow": at, z = d(.36, 2.30, .024); return at, 0.0, z
    if name == "beside": return (.27, -2.70), 0.0, .88
    if name == "hoist": at, z = d(-.42, 1.20); return at, -math.pi / 2, z
    if name == "axe": at, z = d(-.24, 2.0, .12); return at, .90, z


def aboard(name, boat):
    from actors import Actor
    at, turn, lift = spot(name)
    if name.startswith("helm") and not any(o.name.startswith("case") for o in boat.children_recursive): box("case", (-.2, -2.21, .30), (.46, .26, .60), bpy.data.materials["wood"], boat, bevel=.006)      # a case of stores under his feet
    return Actor(name, at, turn, lift=lift, parent=boat)


class Stroke:
    """When and how the oars move. oar(t, k) also gives the rower's hands, in his
    own frame (at his seat, facing aft as +Y)."""
    LOCK = Vector((.98, -.54, .94)); SEAT = (.50, -.10)

    def __init__(self, stop=None):
        r = np.random.default_rng(5); self.stop = stop; self.at = np.cumsum(r.uniform(2.35, 2.95, 40)) - 6; self.hard = r.uniform(.86, 1.08, 40)

    def cycle(self, t):
        """(swing: 1 at the catch, -1 at the finish; depth in the water; back: 1 bent
        forward, -1 laid back; effort). Quick catch, hard drive, slow recovery."""
        i = int(np.searchsorted(self.at, t, "right") - 1); u = (t - self.at[i]) / (self.at[i + 1] - self.at[i]); h = self.hard[i]; h2 = self.hard[i + 1]
        if u < .36: s = u / .36; g = s ** 1.35 * (1.35 - .35 * s ** 3); swing = h - (h + .92) * g; back = 1 - 2 * smooth(0, .78, s)
        else: s = (u - .36) / .64; g = smooth(.10, 1, s); swing = -.92 + (h2 + .92) * g; back = -1 + 2 * smooth(.16, .90, s)
        wet = smooth(.0, .035, u) * smooth(.385, .345, u); return float(swing), float(wet), float(back), float(smooth(.0, .07, u) * smooth(.36, .22, u))

    def surge(self, t): return sum(.10 * float(smooth(0, .9, t - a) - (t - a) / 2.65 * (0 < t - a < 2.65)) for a in self.at if 0 < t - a < 2.65)

    def oar(self, t, k):
        from types import SimpleNamespace
        from caird import deck_z
        go, ship = (1.0, 0.0) if self.stop is None else (float(smooth(self.stop + .9, self.stop, t)), float(smooth(self.stop + .1, self.stop + 1.7, t)))
        swing, wet, back, pull = self.cycle(t - .05 * (k > 0)); phi = .47 * swing * go - 1.22 * ship; dip = (.050 * wet - .085 * (1 - wet) * (1 - .5 * abs(swing)) + .042) * go - .16 * ship
        lock = Vector((k * self.LOCK.x, self.LOCK.y, self.LOCK.z)); rot = Euler((0, k * dip, k * phi)); O = Matrix.Translation(lock) @ rot.to_matrix().to_4x4(); seat = Vector((k * self.SEAT[0], self.SEAT[1], float(deck_z(k * self.SEAT[0], self.SEAT[1])))); hands = {}
        for q, name in ((.60, "outer"), (.38, "inner")):         # outer: the end of the loom; facing aft, his right hand is to port
            p = O @ Vector((-k * q, 0, .30 * q / .66)) - seat; hands[name] = np.array([-p.x, -p.y - .035, p.z + .035])
        return SimpleNamespace(rot=rot, lock=lock, swing=swing, back=back, pull=pull, go=go, ship=ship, hands={"Left": hands["inner"], "Right": hands["outer"]} if k > 0 else {"Left": hands["outer"], "Right": hands["inner"]})


class Oars:
    """Two men at one oar each, sitting ahead of the cockpit and facing aft."""
    def __init__(self, boat, stop=None, men=("row_port", "row_star")):
        self.stroke = Stroke(stop); self.surge = self.stroke.surge; self.oars = []; wood = bpy.data.materials["wood"]; self.men = []
        for k, name in ((-1, men[0]), (1, men[1])):
            self.men.append(aboard(name, boat)); e = link(bpy.data.objects.new("oarlock", None), boat); self.oars.append((k, e))
            tube("oar", [(-k * .66, 0, .30), (0, 0, 0), (k * 2.3, 0, -.80)], .024, wood, e, False); box("blade", (k * 2.45, 0, -.86), (.60, .02, .14), wood, e, (0, k * .34, 0), .004)

    def set(self, t):
        for m in self.men: m.set(t)
        for k, e in self.oars: o = self.stroke.oar(t, k); e.location = o.lock; e.rotation_euler = o.rot
