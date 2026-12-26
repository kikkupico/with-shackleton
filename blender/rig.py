"""The Caird's sails, pennant, rudder and steering lines, added to the boat from
assets.blend. Worsley: jib, standing lug, small mizzen; a little blue pennant at
the masthead; a yoke and lines instead of a tiller. Shape after the boat party's
own drawing (references/south/056). Each scene says what is set; set(t) moves it."""
import math
import bpy
import numpy as np
from act import wobble
from caird import HALF, beam, deck_z, sheer
from common import *

MAIN, MIZZEN, STERN = (0, 1.03), (0, -3.03), (0, -3.52)


def quick(name, V, F, mat, parent, **attrs):
    """A mesh from arrays: V (n, 3), F (m, 4). Quick enough to rebuild every frame."""
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype("f").ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype("i").ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype="i")); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.update()
    for k, v in attrs.items(): me.attributes.new(k, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", v.astype("f").ravel())
    me.materials.append(mat); return link(bpy.data.objects.new(name, me), parent)


def cords(name, runs, mat, parent, sides=6):
    """Ropes and spars in one mesh. runs: [(points, radius or radii)]."""
    V, F, n0 = [], [], 0; a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    for P, r in runs:
        P = np.array([tuple(p) for p in P], float); n = len(P); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
        ref = np.array([.31, .17, 1.0]) if abs(T[:, 2]).mean() < .8 else np.array([1.0, .2, .1]); A = np.cross(T, ref); A /= np.linalg.norm(A, axis=1)[:, None]; B = np.cross(T, A); r = np.broadcast_to(r, n)
        V.append((P[:, None] + r[:, None, None] * (A[:, None] * np.cos(a)[None, :, None] + B[:, None] * np.sin(a)[None, :, None])).reshape(-1, 3)); i, j = np.meshgrid(np.arange(n - 1), np.arange(sides), indexing="ij"); k = (j + 1) % sides
        F.append(n0 + np.stack([i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j], -1).reshape(-1, 4)); n0 += n * sides
    return quick(name, np.concatenate(V), np.concatenate(F), mat, parent)


def cloth():
    """Old, salt-stained sailcloth sewn from narrow strips: light shows through, except at the seams."""
    m = bpy.data.materials.new("sail"); m.use_nodes or setattr(m, "use_nodes", True); N = Nodes(m.node_tree); m.node_tree.nodes.remove(m.node_tree.nodes["Principled BSDF"])
    q = N.n("SeparateXYZ", {0: N.n("Attribute", attribute_name="cut").outputs["Vector"]}); u, v = q.outputs[0], q.outputs[1]; pos = N.n("Attribute", attribute_name="cut").outputs["Vector"]
    seam = N.remap(N.math("ABSOLUTE", N.math("SUBTRACT", N.math("FRACT", N.math("DIVIDE", u, .46)), .5)), .465, .485); edge = N.math("FRACT", N.math("DIVIDE", u, .46)); strip = N.noise(N.n("CombineXYZ", {0: N.math("MULTIPLY", N.math("FLOOR", N.math("DIVIDE", u, .46)), 7.3)}), 1.0, 0)
    stain = N.noise(pos, 1.7, 9, .6); fine = N.noise(pos, 26, 5); damp = N.remap(v, 0, .9, .74, 1.0)      # wet and dirty along the foot
    c = N.math("MULTIPLY", N.math("MULTIPLY", N.math("ADD", N.remap(stain, .3, .7, .20, .42), N.math("MULTIPLY", N.math("SUBTRACT", fine, .5), .10)), damp), N.math("ADD", .86, N.math("MULTIPLY", strip, .28))); c = N.math("MULTIPLY", c, N.math("SUBTRACT", 1.0, N.math("MULTIPLY", seam, .35)))
    col = N.n("CombineColor", {0: c, 1: c, 2: c}); h = N.math("ADD", N.math("MULTIPLY", seam, .8), N.math("ADD", N.math("MULTIPLY", fine, .4), N.noise(pos, 6, 4))); bump = N.n("Bump", {"Height": h, "Strength": .5, "Distance": .008})
    d = N.n("BsdfPrincipled", {"Base Color": col, "Roughness": .7, "Normal": bump}); tr = N.n("BsdfTranslucent", {"Color": col, "Normal": bump}); N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: N.math("SUBTRACT", .34, N.math("MULTIPLY", seam, .22)), 1: d.outputs[0], 2: tr.outputs[0]}))
    return m


class Rig:
    """sails: any of main, reefed, jib, mizzen. lee: +1 if they fill to starboard, -1 to port.
    sheet: how far out, in radians. blow: 0 slack .. 1 gale. stowed: the main is below, not lashed on deck. helm(t): how far the lines are
    pulled across, in metres (the same number that moves the helmsman's hands). fill, set at any moment: less than 1 as the wind drops. hoist, likewise: 0 the sails lowered, 1 all the way up."""
    def __init__(self, boat, sails=(), lee=1, sheet=.55, blow=.5, helm=None, seed=3, held=True, pennant=True, stowed=False):
        self.boat, self.sails, self.lee, self.sheet, self.blow, self.seed, self.held, self.pennant = boat, set(sails), lee, sheet, blow, seed, held, pennant; self.fill = 1.0; self.hoist = 1.0; self.helm = helm or (lambda t: .055 * wobble(t, 9, .9)); self.live = []
        for o in boat.children_recursive:
            if o.name.startswith("mizzen stay"): o.hide_render = True      # led further aft, clear of the man at the helm
        for s in (1, -1): tube("aft stay", sag((s * .35, -3.12, .87), (0, -3.04, 2.5), .01), .006, bpy.data.materials["rope"], boat)
        for o in boat.children_recursive:
            if o.name.split(".")[0] == "tiller" or (stowed or self.sails & {"main", "reefed"}) and o.name.split(".")[0] in ("furled sail", "gasket"): o.hide_render = True
        self.wood, self.rope = bpy.data.materials["wood"], bpy.data.materials["rope"]; self.canvas = cloth(); self.flag = material("pennant", .03, .06, .8, 8)
        self.rudder = link(bpy.data.objects.new("rudder", None), boat); self.rudder.location = (0, -3.53, 0); w = self.wood
        P = np.array([(0, .02, 1.02), (0, -.10, 1.02), (0, -.16, .55), (0, -.40, .05), (0, -.40, -.42), (0, .03, -.42)]); s = np.array([.017, 0, 0]); n = len(P); mesh("rudder blade", np.concatenate([P - s, P + s]), [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], w, False, self.rudder)
        tube("yoke", [(-.30, .02, 1.05), (0, -.05, 1.06), (.30, .02, 1.05)], [.017, .026, .017], w, self.rudder, False)

    def sail(self, name, t, tack, throat, peak, clew, belly, seed, reefs=(), nu=44, nv=52):
        """One sail between its four corners, filling and shivering."""
        k, L = self.blow, self.lee; tack, throat, peak, clew = (np.array(p, float) for p in (tack, throat, peak, clew)); u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij"); U, W = u[..., None], v[..., None]
        P = (1 - U) * ((1 - W) * tack + W * throat) + U * ((1 - W) * clew + W * peak); n = np.cross(throat - tack, clew - tack); n /= np.linalg.norm(n); n = n * (1 if n[0] * L > 0 else -1); size = np.linalg.norm(clew - tack)
        gust = .80 + .20 * wobble(t, seed, .8) + .06 * wobble(t, seed + 3, 2.7); draught = (u ** .72) * (1 - u) ** .9 * 2.05; full = self.fill * max(self.hoist, .06) * belly * size * gust * draught * (.30 + .95 * np.sin(math.pi * np.clip(.20 + .74 * v, 0, 1)))
        shake = (.006 + .020 * k) * size * u ** 2.6 * (np.sin(9 * u - 5.2 * v - (11 + 9 * k) * t + seed) + .6 * np.sin(15 * u + 7 * v - (19 + 13 * k) * t + 2 * seed)) * (.55 + .45 * wobble(t, seed + 5, 1.6)); luff = .010 * size * np.exp(-u / .10) * np.sin(13 * v - 17 * t + seed) * k
        pull = .012 * size * np.sin(26 * (u * .75 + v * .55)) * np.exp(-((1 - u) ** 2 + v ** 2) / .10) + .010 * size * np.sin(30 * (u - .8 * v)) * np.exp(-(u ** 2 + v ** 2) / .08)      # creases running out from the corners
        P = P + (full + (shake + luff + pull) * np.sin(math.pi * np.clip(v * .97 + .03, 0, 1)) ** .4)[..., None] * n; P[..., 2] -= .10 * size * u * (1 - u) * (1 - v) ** 2; P = P - (.10 * np.sin(math.pi * v) * u ** 2)[..., None] * (clew - tack) / size * size * .5
        q = np.stack([u * size, v * np.linalg.norm(throat - tack), 0 * u + seed], -1); i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing="ij"); F = np.stack([i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j], -1).reshape(-1, 4)
        self.live.append(quick(name, P.reshape(-1, 3), F, self.canvas, self.boat, cut=q.reshape(-1, 3))); bolt = [(P[0], .009), (P[-1], .008), (P[:, 0], .009), (P[:, -1], .008)]
        for row in reefs:                                        # short cords through the cloth, hanging and blown
            b = int(row * (nv - 1))
            for a in range(3, nu - 1, 4):
                o = P[a, b]; d = np.array([.05 * L, -.03, -.15]) + .03 * np.array([math.sin(t * 7 + a), math.sin(t * 5 + a * 2), 0]); bolt += [([o + n * .01, o + n * .03 + d * .5, o + n * .03 + d], .004), ([o - n * .01, o - n * .03 + d * .45, o - n * .03 + d * .9], .004)]
        return P, bolt

    def up(self, foot, z): return foot + (z - foot) * max(self.hoist, .06)

    def swing(self, mast, r, z, a):
        """A point r metres aft of a mast at height z, the sail let out by angle a."""
        return np.array([mast[0] + self.lee * r * math.sin(a), mast[1] - r * math.cos(a), z])

    def set(self, t):
        for o in self.live:
            d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
        self.live = []; ropes, spars, L = [], [], self.lee; a = .20 + (self.sheet - .20) * self.hoist + .035 * wobble(t, self.seed + 8, .9); line = lambda p, q, d=.02, n=9: [tuple(x) for x in sag(tuple(p), tuple(q), d, n)]; rail = lambda side, y: (side * (float(beam(y / HALF)) + .03), y, float(sheer(y / HALF)) + .04)      # made fast at the gunwale
        if self.sails & {"main", "reefed"}:
            low = .95 if "reefed" in self.sails else 0; w = lambda r, z, b: self.swing(MAIN, r, z, a + b); tack, clew, throat, peak = w(-.12, 1.22, 0), w(1.86, 1.72 - .58 * (1 - self.hoist), 0), w(-.52, self.up(1.22, 3.18 - low), .10), w(1.12, self.up(1.18, 4.55 - low), .20)
            P, b = self.sail("mainsail", t, tack, throat, peak, clew, .15, self.seed, () if low else (.22, .44)); ropes += b; along = peak - throat; along /= np.linalg.norm(along); y0, y1 = throat - along * .10, peak + along * .12; spars.append((np.linspace(y0, y1, 9), np.interp(np.linspace(0, 1, 9), (0, .4, 1), (.022, .032, .018))))
            for k in np.linspace(.03, .97, 13): c = throat + (peak - throat) * k; ropes.append(([c + .035 * np.array([math.sin(q), .3 * math.sin(q), math.cos(q)]) + along * .012 * (q - 3) for q in np.linspace(0, 6.3, 9)], .005))
            sling = throat + (peak - throat) * .33; ropes += [(line(sling, (0, 1.0, 4.2 - .2 * low), .0), .008), (line((0, 1.06, 4.2 - .2 * low), (.10, 1.12, .95), .01), .008), (line(tack, (0, 1.02, .82), 0), .009)]
            if low:                                              # the reefed cloth, rolled and tied along the foot
                k = np.linspace(0, 1, 60); lump = np.abs(np.sin(k * math.pi * 7)) ** .5; roll = ((tack + (clew - tack) * k[:, None] + np.stack([L * .28 * np.sin(math.pi * k), 0 * k, -.03 - .035 * lump - .04 * np.sin(math.pi * k)], -1), .012 + .026 * lump + .006 * np.sin(k * 90))); self.live.append(cords("reef", [roll], self.canvas, self.boat, 10))
            ropes.append((line(clew, rail(L, -1.25), .04), .011))
        if "jib" in self.sails:
            tack, head, clew = np.array([0, 3.42, 1.16]), np.array([0, 1.22, self.up(1.25, 3.72)]), np.array([L * (.30 + .55 * a), 1.30, 1.42]); up = head - tack; P, b = self.sail("jib", t, tack, tack + up * .985, head, clew, .13, self.seed + 1); ropes += b + [(line(clew, rail(L, .10), .05), .010), (line(head, (0, 1.0, 4.0), 0), .007)]
        if "mizzen" in self.sails:
            w = lambda r, z, b: self.swing(MIZZEN, r, z, a * .8 + b); tack, clew, throat, peak = w(-.10, 1.52, 0), w(.98, 1.62, 0), w(-.24, self.up(1.5, 2.28), .06), w(.72, self.up(1.65, 2.98), .12)
            P, b = self.sail("mizzen sail", t, tack, throat, peak, clew, .13, self.seed + 2, nu=30, nv=30); ropes += b + [(line(clew, (L * .20, -3.42, 1.0), .02), .008), (line(tack, (0, -3.0, .95), 0), .007)]; along = (peak - throat) / np.linalg.norm(peak - throat); spars.append((np.linspace(throat - along * .06, peak + along * .08, 7), .015))
        h = self.helm(t); turn = np.clip(h / .30, -.6, .6); self.rudder.rotation_euler = (0, 0, turn); c, s = math.cos(turn), math.sin(turn)      # port line in the left hand, starboard line in the right
        for k, fair, hand in ((-1, (-.50, -2.90, .985), (-.30 + h, -2.32, 1.265)), (1, (.16, -2.95, 1.0), (-.04 + h, -2.36, 1.285))):
            e = (k * .30 * c, -3.53 + k * .30 * s, 1.05)
            if self.held: g = np.array(hand); ropes += [(line(e, fair, .015) + line(fair, hand, .02)[1:] , .0075), ([g, g + [.01 * k, .035, -.03], g + [.02 * k, .06, -.07], g + [.03 * k, .07, -.115]], .0075)]
            else: ropes.append((line(e, (k * .30, -2.52, .98), .03), .0075))
        self.live += [cords("lines", ropes, self.rope, self.boat)] + ([cords("yards", spars, self.wood, self.boat, 8)] if spars else [])
        if self.pennant:                                         # it streams out down the wind
            u, v = np.meshgrid(np.linspace(0, 1, 26), np.linspace(-1, 1, 5), indexing="ij"); d = np.array([L * math.sin(1.0), -math.cos(1.0) * .6]); d /= np.linalg.norm(d); f = u * .07 * np.sin(11 * u - (13 + 8 * self.blow) * t) + u * .03 * np.sin(19 * u - 21 * t + v)
            P = np.stack([d[0] * u * .55 - d[1] * f, 1.0 + d[1] * u * .55 + d[0] * f, 4.24 + v * .055 * (1 - .8 * u) - .10 * u ** 2 * (1.2 - self.blow)], -1); i, j = np.meshgrid(np.arange(25), np.arange(4), indexing="ij"); self.live.append(quick("pennant", P.reshape(-1, 3), np.stack([i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1, (i + 1) * 5 + j], -1).reshape(-1, 4), self.flag, self.boat))
