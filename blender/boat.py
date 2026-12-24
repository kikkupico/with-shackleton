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
