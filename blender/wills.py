"""The Stancomb Wills: the open, double-ended boat that ferried men and stores out to the Caird
(references/south/055). 20 ft 8 in long (Worsley). Origin amidships at the waterline, bow at +Y."""
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector
from boat import Stroke
from caird import HALF, beam, hull_x, keel, sheer
from actors import Actor
from common import *

LONG, WIDE, LOW = .915, .90, .92                                 # against the Caird, whose lines she shares here
SEATS = Vector((.12, -.30, -.40))                                # the Caird's rowing places, moved in, aft and down on to a thwart


def build():
    root = link(bpy.data.objects.new("wills", None)); wood = bpy.data.materials["wood"]; cross = bpy.data.materials["wood across"]; paint = material("white paint", .42, .78, .5, 3, .5, .006, (3, .5, 3)); T = np.linspace(-1, 1, 81); n = 9
    S = np.concatenate([[k / n + 1e-4, (k + 1) / n - 1e-4] for k in range(n)]); V = []
    for side in (1, -1):
        for t in T:
            for s in S: b = float(beam(t)); V.append((side * WIDE * (b * math.sin(s * math.pi / 2) ** (.62 + .5 * abs(t)) + .022 * (1 - (s * n) % 1) * min(1, b * 4)), t * HALF * LONG, LOW * (keel(t) + (sheer(t) - keel(t)) * s ** 1.35)))
    m = len(T) * len(S); f = grid_faces(len(T), len(S)); o = mesh("wills hull", V, f + [tuple(m + i for i in q[::-1]) for q in f], paint, False, root); o.modifiers.new("s", "SOLIDIFY").thickness = .016
    q = np.linspace(-1, 1, 41); inner = lambda y, z: WIDE * hull_x(y / HALF / LONG, z / LOW)
    for side in (1, -1):
        tube("rail", [(side * (WIDE * beam(t) + .012), t * HALF * LONG, LOW * sheer(t) + .015) for t in q], .028, wood, root); tube("riser", [(side * WIDE * hull_x(t, .22) * .97, t * HALF * LONG, .20) for t in q * .86], .016, wood, root)
        for t in np.linspace(-.90, .90, 23): tube("rib", [(side * (WIDE * hull_x(t, z) - .014), t * HALF * LONG, z * LOW) for z in np.linspace(float(keel(t)) + .02, float(sheer(t)) - .02, 9)], .012, wood, root)
    for e in (1, -1): tube("post", [(0, e * (HALF * LONG - .12), -.28), (0, e * HALF * LONG, .2), (0, e * (HALF * LONG + .04), .98)], .042, wood, root)
    for y in (-2.05, -1.02, -.36, 1.05, 1.95): w = inner(y, .24); box("thwart", (0, y, .24), (2 * w, .24, .035), cross, root, bevel=.006)
    for x in np.arange(-.42, .43, .14): L = 2 * HALF * LONG * (.74 - .55 * abs(x)); box("floor", (x, 0, -.18), (.125, L, .022), wood, root)
    tube("painter", [(.16 * math.cos(a) * (1 - a / 90), 2.45 + .15 * math.sin(a) * (1 - a / 90), .30 + .003 * a) for a in np.linspace(0, 34, 160)], .010, bpy.data.materials["rope"], root); box("bow sheets", (0, 2.45, .27), (.62, .62, .03), wood, root, bevel=.004)
    return root


def inside(M):
    inv = np.array(M.inverted()); z = M.translation.z; T = np.linspace(-1, 1, 81); B = [WIDE * hull_x(t, .10) - .012 if keel(t) < .06 else 0 for t in T]      # her breadth where the water meets her

    def f(X, Y):
        x, y = (inv[k][0] * X + inv[k][1] * Y + inv[k][2] * z + inv[k][3] for k in (0, 1))
        return np.abs(x) < np.interp(y / HALF / LONG, T, B, 0, 0)
    return f


class Rowers:
    """Two men at one oar each: the landfall's, moved into this boat. They stop pulling at 4 s and sit with the oars in."""
    def __init__(self, boat):
        from boat import spot
        self.stroke = Stroke(4.0); self.men, self.oars = [], []; wood = bpy.data.materials["wood"]
        for k, name in ((-1, "row_port"), (1, "row_star")):
            e = link(bpy.data.objects.new("place", None), boat); e.location = (-k * SEATS.x, SEATS.y, SEATS.z); at, turn, lift = spot(name); self.men.append(Actor(name, at, turn, lift=lift, parent=e))
            o = link(bpy.data.objects.new("oarlock", None), e); self.oars.append((k, o)); tube("oar", [(-k * .66, 0, .30), (0, 0, 0), (k * 2.3, 0, -.80)], .024, wood, o, False); box("blade", (k * 2.45, 0, -.86), (.60, .02, .14), wood, o, (0, k * .34, 0), .004)

    def set(self, t):
        u = t if t < 12 else 10.7 + 1.3 * math.cos((t - 12) * .6)      # afterwards they only shift about
        for m in self.men: m.set(u)
        for k, e in self.oars: o = self.stroke.oar(u, k); e.location = o.lock; e.rotation_euler = o.rot
