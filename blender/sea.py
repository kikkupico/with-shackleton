"""The Southern Ocean as a function of time.

A polar grid centred on the viewer, dense nearby and out to the horizon, moved
by a sum of Gerstner waves plus one giant breaking wave. No tiling, and any
frame can be computed on its own, so frames can render in any order."""
import math
import bpy
import numpy as np
from common import *

G = 9.81


class Sea:
    def __init__(self, seed=11, waves=110, height=4.4, wind=-math.pi / 2):
        r = np.random.default_rng(seed)
        self.lam = np.geomspace(.9, 120, waves) * r.uniform(.94, 1.06, waves)
        self.k = 2 * math.pi / self.lam
        spread = np.where(self.lam > 30, .35, .85)
        self.th = wind + r.normal(0, 1, waves) * spread
        a = self.lam ** 1.02 * np.exp(-(self.lam / 75) ** 2) * (.35 + .65 * smooth(1, 14, self.lam))
        self.a = a * height / 4 / math.sqrt((a ** 2).sum() / 2)
        self.a = np.minimum(self.a, .032 * self.lam)
        self.w = np.sqrt(G * self.k)
        self.p = r.uniform(0, 2 * math.pi, waves)
        self.giant = 0.0
        self.crest_y = 1e4

    def rogue(self, height, crest_y):
        self.giant, self.crest_y = height, crest_y
        return self

    def line(self, x):
        return self.crest_y + 5 * np.sin(x * .021 + .6) + 1.6 * np.sin(x * .083)

    def face(self, x, y):
        """0..1 height fraction of the giant wave."""
        d = y - self.line(x)
        lat = (.62 + .38 * np.exp(-(x / 42) ** 2)) * np.exp(-(x / 230) ** 2) * (.93 + .14 * vnoise(x * .06 + 40, x * 0 + 3, 2))
        prof = np.where(d < 0, 1 / np.cosh(np.clip(d / 9.5, -40, 0)) ** 1.25, np.exp(-(d / 34) ** 2))
        return prof * lat, prof, d

    def __call__(self, x, y, t, spacing=None):
        x, y = np.asarray(x, float), np.asarray(y, float)
        sh = x.shape; x, y = x.ravel(), y.ravel()
        X, Y, Z = x.copy(), y.copy(), np.zeros_like(x)
        jxx, jyy, jxy = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
        sp = np.zeros_like(x) if spacing is None else np.asarray(spacing).ravel()
        f, prof, d = self.face(x, y)
        calm = 1 - .72 * f * (self.giant > 0)
        for a, k, w, th, p, lam in zip(self.a, self.k, self.w, self.th, self.p, self.lam):
            near = np.flatnonzero(sp * 2.2 < lam)
            if not len(near):
                continue
            A = a * calm[near] * smooth(0, 1, lam / (sp[near] * 2.2 + 1e-9) - 1)
            c, s = math.cos(th), math.sin(th)
            ph = k * (x[near] * c + y[near] * s) - w * t + p
            co, si = np.cos(ph), np.sin(ph)
            q = 1.15
            X[near] -= q * A * c * si; Y[near] -= q * A * s * si; Z[near] += A * co
            e = q * A * k * co
            jxx[near] += e * c * c; jyy[near] += e * s * s; jxy[near] += e * c * s
        J = (1 - jxx) * (1 - jyy) - jxy ** 2
        foam = smooth(.74, .3, J) * smooth(900, 90, np.hypot(x, y))
        brk = np.zeros_like(x)
        if self.giant:
            Z += self.giant * f - 2.2 * np.exp(-((d + 21) / 9) ** 2) * np.exp(-(x / 160) ** 2)
            lump = fbm(x * .28 + 60, y * .5 + 60, 7, 4)
            Y -= f ** 6 * (6.2 + 2.5 * (lump - .5)) * (self.giant / 14)
            power = np.clip(.25 + 1.1 * vnoise(x * .045 + 21.3, x * 0, 9) + .55 * np.exp(-(x / 22) ** 2), 0, 1.25)
            # the crest collapses into heaped, billowing white water
            bil = sum(a * np.abs(2 * fbm(x * s + 11, (y * 1.0 + d * .4) * s + 5, 50 + i, 2) - 1) for i, (s, a) in enumerate(((.22, 1.0), (.55, .5), (1.4, .2), (3.2, .08))))
            top = smooth(.74, .97, prof + .22 * (lump - .5)) * power
            Z += (1.5 * bil - .35) * top; Y -= (1.3 * bil - .2) * top
            # white water pouring down the face, thinning as it falls
            wx = x + 2.2 * (fbm(x * .15 + 3, d * .16 + 3, 71, 3) - .5) * 4
            run = fbm(wx * .42 + 80, d * .09 + 80, 21, 5)
            tongue = smooth(.42, .85, run + .36 * smooth(.2, .95, prof) * power - .12) * smooth(.06, .45, prof) * (d < 2)
            back = smooth(.55, .8, fbm(x * .1 + 9, d * .12 + 9, 5) + .15) * np.exp(-np.maximum(d, 0) / 16) * (d > 0) * .7
            brk = np.clip(np.maximum(np.maximum(top, tongue * .72), back), 0, 1)
        # old foam drifting in streaks along the wind
        old = smooth(.5, .74, fbm(x * .22 + 31, y * .045 + 17, 33, 4)) * .42
        foam = np.clip(np.maximum(foam, np.maximum(brk, old)), 0, 1)
        return [v.reshape(sh) for v in (X, Y, Z, foam, f, y - self.giant * f * np.where(d < 0, 1, .4))]


def water_material():
    m = bpy.data.materials.new("water")
    if not m.use_nodes:
        m.use_nodes = True
    N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
    att = lambda n, o="Fac": N.n("Attribute", attribute_name=n).outputs[o]
    rest = att("rest", "Vector")
    foam = att("foam")
    # Lace: thin walls between bubbles of open water, at two sizes.
    warp = N.n("TexNoise", {"Vector": rest, "Scale": .9, "Detail": 5}).outputs["Color"]
    vec = N.n("VectorMath", {0: rest, 1: N.n("VectorMath", {0: warp, 3: 1.3}, operation="SCALE").outputs[0]}, operation="ADD").outputs[0]
    cells = [N.n("TexVoronoi", {"Vector": vec, "Scale": s}, feature="DISTANCE_TO_EDGE").outputs["Distance"] for s in (.75, 2.6)]
    lace = N.math("ADD", N.math("MULTIPLY", N.remap(cells[0], 0, .28, 1, 0), .6), N.math("MULTIPLY", N.remap(cells[1], 0, .3, 1, 0), .4))
    grit = N.noise(rest, 5, 8)
    s = N.math("ADD", N.math("MULTIPLY", foam, 1.25), N.math("ADD", N.math("MULTIPLY", lace, .62), N.math("MULTIPLY", N.math("SUBTRACT", grit, .5), .7)))
    solid = N.remap(s, .8, 1.25)
    milk = N.math("MULTIPLY", N.remap(s, .4, 1.0), .22)
    mask = N.math("MULTIPLY", N.math("MAXIMUM", solid, milk), N.remap(foam, .04, .3))
    ripple = N.math("ADD", N.noise(rest, 1.6, 9, .3), N.math("MULTIPLY", N.noise(rest, 7, 6), .3))
    N.put(b.inputs["Base Color"], N.n("CombineColor", {i: N.math("ADD", .011, N.math("MULTIPLY", foam, .035)) for i in range(3)}))
    b.inputs["Roughness"].default_value = .13; b.inputs["IOR"].default_value = 1.33
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": ripple, "Strength": .5, "Distance": .16}))
    white = N.n("BsdfDiffuse", {"Color": (.82, .82, .82, 1)})
    N.put(white.inputs["Normal"], N.n("Bump", {"Height": N.math("ADD", s, grit), "Strength": .8, "Distance": .14}))
    N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: mask, 1: b.outputs[0], 2: white.outputs[0]}))
    return m


def surface(sea, t, na=1500, inside=None):
    """Build the mesh at time t. inside(x, y) marks points under the hull."""
    r = np.concatenate([np.geomspace(.35, 16, 230)[:-1], np.linspace(16, 75, 330)[:-1], np.geomspace(75, 9000, 260)])
    a = np.linspace(0, 2 * math.pi, na, endpoint=False)
    R, A = np.meshgrid(r, a, indexing="ij")
    x, y = R * np.sin(A), R * np.cos(A)
    sp = np.gradient(r)[:, None] * np.ones_like(A)
    sp = np.maximum(sp, R * (a[1] - a[0]) * .7)
    X, Y, Z, foam, f, slope = sea(x, y, t, sp)
    Z -= R ** 2 / (2 * 6.371e6)
    if inside is not None:
        Z = np.where(inside(X, Y), np.minimum(Z, -9), Z)
    nr = len(r); n = nr * na
    i = np.arange(nr - 1)[:, None]; j = np.arange(na)[None]; k = (j + 1) % na
    q = np.stack([i * na + j, (i + 1) * na + j, (i + 1) * na + k, i * na + k], -1)[..., ::-1].reshape(-1, 4)
    me = bpy.data.meshes.new("sea")
    me.vertices.add(n); me.vertices.foreach_set("co", np.stack([X, Y, Z], -1).astype("f").ravel())
    me.loops.add(q.size); me.loops.foreach_set("vertex_index", q.astype("i").ravel())
    me.polygons.add(len(q)); me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype="i"))
    me.polygons.foreach_set("use_smooth", np.ones(len(q), bool))
    me.update()
    me.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", foam.astype("f").ravel())
    me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([x, slope, 0 * x], -1).astype("f").ravel())
    me.materials.append(water_material())
    if me.polygons[na * 5].normal.z < 0:
        me.flip_normals()
    return link(bpy.data.objects.new("sea", me))


def points(name, P, radius, albedo=.9):
    pc = bpy.data.pointclouds.new(name); pc.resize(len(P))
    pc.attributes["position"].data.foreach_set("vector", P.astype("f").ravel())
    at = pc.attributes.get("radius") or pc.attributes.new("radius", "FLOAT", "POINT")
    at.data.foreach_set("value", radius.astype("f"))
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    N = Nodes(m.node_tree)
    # Translucent too, so backlit spray glows rather than going black.
    d = N.n("BsdfDiffuse", {"Color": (albedo,) * 3 + (1,)}); tr = N.n("BsdfTranslucent", {"Color": (albedo,) * 3 + (1,)})
    N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: .5, 1: d.outputs[0], 2: tr.outputs[0]}))
    pc.materials.append(m)
    return link(bpy.data.objects.new(name, pc))


def spray(sea, t, n=1600000, seed=5):
    """Spume torn off the crest: thrown forward and up, fine drops hang longest."""
    r = np.random.default_rng(seed)
    x = r.normal(0, 60, n * 3)
    power = np.clip(1.3 * vnoise(x * .045 + 21.3, x * 0, 9) + .55 * np.exp(-(x / 22) ** 2), 0, 1.3)
    gust = fbm(x * .22 + 7, x * 0 + t * .4, 13, 4)
    keep = np.flatnonzero(r.random(n * 3) < (power * smooth(.2, .65, gust)) ** 1.1 * .95)[:n]
    x, gust = x[keep], gust[keep]; n = len(x)
    y = sea.line(x) + r.normal(-.6, 1.6, n)
    X, Y, Z, *_ = sea(x, y, t)
    age = r.exponential(.55, n)
    clump = fbm(x * .7 + 5, age * 2.4 + 5, 17, 5)
    size = np.clip(r.lognormal(-4.35, .55, n), .005, .06)
    drag = 1 / (1 + age * .5)
    up = (1.2 + 9.5 * clump ** 1.4 * gust * 1.7 + r.normal(0, .5, n)) * age * drag - .5 * 5.5 * age ** 2 * np.clip(size / .016, .25, 1.4)
    P = np.stack([X + r.normal(0, .35, n) * (1 + age) + 1.2 * age * (clump - .5),
                  Y - (3.4 + 4 * clump) * age * drag + r.normal(0, .35, n) * (1 + age), Z + up + r.normal(0, .12, n)], -1)
    return points("spray", P, size * (1 + .8 * np.exp(-age * 3)))
