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
        return self.crest_y + 5 * np.sin(x * .021 + .6) + 7 * (fbm(x * .03 + 13, x * 0 + 2, 61, 3) - .5)

    def stage(self, x, t):
        """How far each stretch of crest has broken: (pitching lip, collapsed), 0..1 each."""
        b = 1.7 * vnoise(x * .05 + 21.3, x * 0 + t * .12 + 9.4, 9) - .28 + .3 * np.exp(-((x + 7) / 13) ** 2)
        b = b + .25 * (vnoise(x * .23 + 4, x * 0 + t * .3, 10) - .5)
        gone = smooth(.62, 1.0, b)
        return smooth(.12, .55, b) * (1 - .75 * gone) * np.exp(-(x / 170) ** 2), gone * np.exp(-(x / 170) ** 2)

    def face(self, x, y):
        """0..1 height fraction of the giant wave."""
        d = y - self.line(x)
        lat = (.80 + .20 * np.exp(-((x + 9) / 34) ** 2)) * np.exp(-(x / 260) ** 2) * (.80 + .36 * fbm(x * .045 + 40, x * 0 + 3, 2, 3))
        prof = np.where(d < 0, 1 / np.cosh(np.clip(d / 7.5, -40, 0)) ** 1.15, np.exp(-(d / 34) ** 2))
        return prof * lat, prof, d

    def __call__(self, x, y, t, spacing=None, lip=True):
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
            pitch, gone = self.stage(x, t)
            if lip:
                # The lip: a narrow band just ahead of the crest is thrown out
                # and falls, so the surface folds over itself.
                reach = pitch * (4.6 + 5 * (fbm(x * .16 + 2, x * 0 + 5, 41, 3) - .5) + 2.2 * (vnoise(x * .9, x * 0, 42) - .5))
                j = np.exp(-(np.abs(d + 1.5) / 1.25) ** 2.4)
                Y -= reach * j + 1.6 * f ** 6
                Z -= np.maximum(reach, 0) ** 1.5 * .27 * j ** 1.5 - .5 * pitch * np.exp(-((d + .4) / 1.6) ** 2)
                Z += (lump - .5) * .9 * smooth(.5, .95, f)
            edge = np.exp(-(np.abs(d + 1.7) / .8) ** 2) * pitch * (.55 + .9 * lump)
            crown = smooth(.93, 1.0, prof) * (.3 + .7 * np.maximum(pitch, gone))
            churn = gone * smooth(-15, -8, d) * smooth(6, 1, d) * 1.1
            wx = x + 9 * (fbm(x * .11 + 3, d * .14 + 3, 71, 3) - .5)
            run = fbm(wx * .3 + 80, d * .13 + 80, 21, 5)
            tongue = smooth(.5, .82, run + .12 * smooth(.3, .95, prof)) * smooth(.04, .3, prof) * (d < 2) * .62
            back = smooth(.55, .8, fbm(x * .1 + 9, d * .12 + 9, 5) + .15) * np.exp(-np.maximum(d, 0) / 16) * (d > 0) * .7
            top = np.maximum(np.maximum(edge, crown), churn)
            brk = np.clip(np.maximum(np.maximum(top, tongue), back), 0, 1)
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
    r = np.concatenate([np.geomspace(.35, 16, 230)[:-1], np.linspace(16, 75, 640)[:-1], np.geomspace(75, 9000, 260)])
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


def lattice(n, cell, step, rng, shift=0.0):
    """3D noise on a regular grid, 0..1. Separable interpolation keeps it fast."""
    W = []
    for m in n:
        u = np.arange(m) * step / cell + shift; i = u.astype(int); f = u - i; f = f * f * f * (f * (f * 6 - 15) + 10)
        w = np.zeros((m, i[-1] + 2), "f"); w[np.arange(m), i] = 1 - f; w[np.arange(m), i + 1] = f; W.append(w)
    a = rng.random([w.shape[1] for w in W]).astype("f")
    a = np.tensordot(W[0], a, (1, 0)); a = np.tensordot(a, W[1], (1, 1)).transpose(0, 2, 1)
    return a @ W[2].T


TILE = np.random.default_rng(99).random((64, 64, 64)).astype("f")


def noise3(P):
    """Value noise at arbitrary points (n, 3), 0..1."""
    i = np.floor(P).astype(np.int32); f = (P - i).astype("f"); f = f * f * (3 - 2 * f)
    a, b = i & 63, (i + 1) & 63; out = 0
    for cx in (0, 1):
        for cy in (0, 1):
            for cz in (0, 1):
                w = (f[:, 0] if cx else 1 - f[:, 0]) * (f[:, 1] if cy else 1 - f[:, 1]) * (f[:, 2] if cz else 1 - f[:, 2])
                out = out + w * TILE[(b if cx else a)[:, 0], (b if cy else a)[:, 1], (b if cz else a)[:, 2]]
    return out


def billow(P):
    """Heaped, curling noise. Swirled and turned per octave so no grid shows."""
    P = P.astype("f")
    P = P + 1.5 * np.stack([noise3(P * .38 + k) for k in (3.1, 17.7, 31.3)], -1) + .45 * np.stack([noise3(P * 1.3 + k) for k in (5.1, 11.7, 41.3)], -1)
    r = np.random.default_rng(12); out = 0; amp = 0
    for cell, a in ((3.6, 1.0), (1.7, .6), (.85, .42), (.45, .28), (.27, .16)):
        q = np.linalg.qr(r.normal(size=(3, 3)))[0].astype("f")
        out = out + a * (1 - np.abs(2 * noise3(P @ q / cell + r.uniform(0, 60, 3).astype("f")) - 1)); amp += a
    return out / amp


def whitewater(sea, t, path, step=.16, half=72):
    """Churned water and mist as a fog volume standing on the wave."""
    import openvdb
    lo = np.array([-half, sea.crest_y - 27.0, -2.0]); n = [int(2 * half / step), int(40 / step), int(25 / step)]
    x = lo[0] + np.arange(n[0]) * step; y = lo[1] + np.arange(n[1]) * step; z = lo[2] + np.arange(n[2]) * step
    X, Y = np.meshgrid(x, y, indexing="ij")
    H = sea(X, Y, t, np.full(X.shape, .6), lip=False)[2]
    d = Y - sea.line(X); pitch, gone = sea.stage(X, t)
    f = sea.face(X, Y)[0]
    fade = smooth(half, half - 14, np.abs(X))
    # Thickness: the collapsed mass tumbling down the face.
    foot = 4.5 + 6 * fbm(X * .09 + 4, X * 0 + t * .5, 81, 3)
    T = gone * (3.0 * np.exp(-((d + foot) / 3.6) ** 2) + 1.7 * np.exp(-((d + 1) / 3.0) ** 2))
    # Break the mass into separate falls and gouts rather than one bank.
    T *= .35 + 1.3 * smooth(.3, .68, fbm(X * .3 + 3, d * .22 + t * .6, 87, 4))
    T += 1.0 * np.maximum(pitch, gone) * smooth(.3, .6, fbm(X * .17 + 1, X * 0 + t * .5, 89, 3)) * np.exp(-((d + 1.2) / 1.5) ** 2)
    rng = np.random.default_rng(77)
    soft = lattice(n, 7, step, rng) * .5 + lattice(n, 2.6, step, rng) * .3 + lattice(n, 1.0, step, rng) * .2
    Hz = (z[None, None] - H[..., None]).astype("f"); T3 = (T * fade)[..., None].astype("f")
    body = np.zeros(n, "f")
    I = np.nonzero((T3 > .12) & (Hz > -.5) & (Hz < 1.5 * T3 + .4))
    px, py, pz = x[I[0]], y[I[1]], z[I[2]]
    # Falling water: stretch the pattern down the slope of the face.
    fall = (-py * .55 - pz * .83); out = -py * .83 + pz * .55
    bil = billow(np.stack([px, out, fall * .55 + t * 2.0], -1))
    lump = noise3(np.stack([px * .33 + 7, out * .33 + 9, fall * .2 + 4], -1).astype("f"))
    rise = T3[I[0], I[1], 0] * (.25 + 2.3 * (bil - .3) + .9 * (lump - .5))
    body[I] = np.clip((rise - Hz[I]) / .4, 0, 1) * np.clip((bil - .30) / .2, .04, 1) * 9
    # Mist: torn off the top and blown ahead of the wave, thinning with height.
    src = np.clip(.25 * f + np.maximum(pitch, gone) * 1.1, 0, 1.2) * smooth(-8, -1, d) * smooth(9, 1, d) * fade
    lift = 1.2 + 3.4 * fbm(X * .12 + 6, d * .1 + t * .4, 85, 3) * np.maximum(gone, .5 * pitch)
    mist = np.exp(-np.maximum(Hz, 0) / lift[..., None].astype("f")) * src[..., None].astype("f") * np.clip((soft - .43) / .22, 0, 1) ** 1.4 * .2
    D = np.where(Hz > -.5, body + mist, 0).astype("f")
    for ax in range(3):                                          # no hard box edges
        w = smooth(0, 12, np.arange(n[ax])) * smooth(0, 12, np.arange(n[ax])[::-1]); sh = [1, 1, 1]; sh[ax] = -1
        D *= w.reshape(sh).astype("f")
    g = openvdb.FloatGrid(); g.copyFromArray(D, tolerance=.004); g.name = "density"; g.gridClass = openvdb.GridClass.FOG_VOLUME
    g.transform = openvdb.createLinearTransform(voxelSize=step); g.transform.postTranslate(tuple(lo))
    openvdb.write(path, grids=[g])
    vol = bpy.data.volumes.new("whitewater"); vol.filepath = path
    m = bpy.data.materials.new("whitewater")
    if not m.use_nodes:
        m.use_nodes = True
    m.node_tree.nodes.clear(); N = Nodes(m.node_tree)
    den = N.n("Attribute", attribute_name="density").outputs["Fac"]
    v = N.n("VolumePrincipled", {"Color": (.93, .93, .93, 1), "Density": 1.0, "Anisotropy": .1})
    # A little emission stands in for the deep scattering that few bounces miss.
    N.put(v.inputs["Emission Strength"], N.math("MULTIPLY", den, .006))
    N.put(N.n("OutputMaterial").inputs["Volume"], v)
    vol.materials.append(m)
    return link(bpy.data.objects.new("whitewater", vol))


def spray(sea, t, n=2200000, seed=5):
    """Fine drops flung from the lip and the collapse. Nearly all are smaller
    than a pixel, so they read as spume, with a few larger gouts."""
    r = np.random.default_rng(seed)
    x = r.normal(0, 62, n * 4); pitch, gone = sea.stage(x, t)
    gust = fbm(x * .35 + 7, x * 0 + t * .4, 13, 4)
    keep = np.flatnonzero(r.random(n * 4) < (pitch * .5 + gone) * smooth(.25, .7, gust))[:n]
    x, gust, pitch, gone = x[keep], gust[keep], pitch[keep], gone[keep]; n = len(x)
    d = np.where(r.random(n) < .5, r.normal(-1.5, 1.2, n), r.normal(-6, 3, n)); y = sea.line(x) + d
    X, Y, Z, *_ = sea(x, y, t, lip=False)
    age = r.exponential(.5, n)
    clump = fbm(x * .9 + 5, age * 2.4 + d * .5 + 5, 17, 5)
    size = np.clip(r.lognormal(-5.35, .55, n), .0025, .022); drag = 1 / (1 + age * .6)
    up = (1 + 13 * clump ** 2 * gust * (.35 + gone) + r.normal(0, .6, n)) * age * drag - 2.6 * age ** 2 * np.clip(size / .007, .3, 1.5)
    P = np.stack([X + r.normal(0, .3, n) * (1 + age) + 2 * age * (clump - .5),
                  Y - (3 + 5 * clump + 3 * pitch) * age * drag + r.normal(0, .3, n) * (1 + age), Z + .2 + up], -1)
    return points("spray", P, size)
