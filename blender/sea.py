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
        spread = np.where(self.lam > 30, .5, 1.0)
        self.th = wind + r.normal(0, 1, waves) * spread
        a = self.lam ** 1.02 * np.exp(-(self.lam / 75) ** 2) * (.35 + .65 * smooth(1, 14, self.lam))
        self.a = a * height / 4 / math.sqrt((a ** 2).sum() / 2)
        self.a = np.minimum(self.a, .032 * self.lam)
        self.w = np.sqrt(G * self.k)
        self.p = r.uniform(0, 2 * math.pi, waves)
        self.giant = 0.0
        self.y0, self.speed = 1e4, 0.0

    def rogue(self, height, start, speed):
        """One giant wave whose crest is `start` metres ahead at t=0, coming at `speed` m/s."""
        self.giant, self.y0, self.speed = height, start, speed
        return self

    def crest(self, t):
        return self.y0 - self.speed * t

    def line(self, x, t):
        return self.crest(t) + 5 * np.sin(x * .021 + .6) + 7 * (fbm(x * .03 + 13, x * 0 + 2, 61, 3) - .5)

    def stage(self, x, t):
        """How far each stretch of crest has broken: (pitching lip, collapsed), 0..1 each.
        The wave steepens as it comes: whole at 100 m, breaking by 40 m."""
        b = 1.7 * vnoise(x * .05 + 21.3, x * 0 + t * .05 + 9.8, 9) - .28 + .3 * np.exp(-((x + 7) / 13) ** 2)
        b = b + .25 * (vnoise(x * .23 + 4, x * 0 + t * .3, 10) - .5)
        b = b + np.interp(self.crest(t), [0, 12, 36, 70, 105], [.45, .3, 0, -.4, -.85])
        b = b + .22 * (vnoise(x * .7 + 4, x * 0 + t * .8, 12) - .5)
        gone = smooth(.45, 1.15, b); far = np.exp(-(x / 170) ** 2)
        return smooth(.12, .55, b) * (1 - .75 * gone) * far, gone * far

    def face(self, x, y, t):
        """0..1 height fraction of the giant wave."""
        d = y - self.line(x, t)
        lat = (.80 + .20 * np.exp(-((x + 9) / 34) ** 2)) * np.exp(-(x / 260) ** 2) * (.80 + .36 * fbm(x * .045 + 40, x * 0 + 3, 2, 3))
        prof = np.where(d < 0, 1 / np.cosh(np.clip(d / 7.5, -40, 0)) ** 1.15, np.exp(-(d / 34) ** 2))
        return prof * lat, prof, d

    def __call__(self, x, y, t, spacing=None, lip=True):
        x, y = np.asarray(x, float), np.asarray(y, float)
        sh = x.shape; x, y = x.ravel(), y.ravel()
        many = np.ndim(t) > 0  # one time per point, for spray
        X, Y, Z = x.copy(), y.copy(), np.zeros_like(x)
        jxx, jyy, jxy = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
        sp = np.zeros_like(x) if spacing is None else np.asarray(spacing).ravel()
        f, prof, d = self.face(x, y, t)
        calm = 1 - .72 * f * (self.giant > 0)
        for a, k, w, th, p, lam in zip(self.a, self.k, self.w, self.th, self.p, self.lam):
            near = np.flatnonzero(sp * 2.2 < lam)
            if not len(near):
                continue
            A = a * calm[near] * smooth(0, 1, lam / (sp[near] * 2.2 + 1e-9) - 1)
            c, s = math.cos(th), math.sin(th)
            ph = k * (x[near] * c + y[near] * s) - w * (t[near] if many else t) + p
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
            up = y - self.giant * f * np.where(d < 0, 1, .4)
            wx = x + 9 * (fbm(x * .11 + 3, up * .14 + 3, 71, 3) - .5)
            run = fbm(wx * .3 + 80, up * .13 + 80, 21, 5)
            tongue = smooth(.5, .82, run + .12 * smooth(.3, .95, prof)) * smooth(.04, .3, prof) * (d < 2) * .62 * np.interp(self.crest(t), [35, 95], [1, .45])
            back = smooth(.48, .72, fbm((x * .8 + y * .6) * .17 + 109, (y * .8 - x * .6) * .17 + 109, 5, 5) + .06) * np.exp(-np.maximum(d, 0) / 45) * (d > 0) * (.45 + .5 * np.exp(-(x / 45) ** 2))
            top = np.maximum(np.maximum(edge, crown), churn)
            brk = np.clip(np.maximum(np.maximum(top, tongue), back), 0, 1)
        # old foam drifting in streaks along the wind
        u, v = x * .88 + y * .47 + 5 * fbm(x * .06 + 7, y * .06 + 7, 35, 2), y * .88 - x * .47
        old = smooth(.5, .74, fbm(u * .22 + 131, v * .06 + 117, 33, 4)) * .42
        foam = np.clip(np.maximum(foam, np.maximum(brk, old)), 0, 1)
        return [v.reshape(sh) for v in (X, Y, Z, foam, f, y - self.giant * f * np.where(d < 0, 1, .4))]


def water_material():
    if "water" in bpy.data.materials:
        return bpy.data.materials["water"]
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


def surface(sea, t, inside=None, centre=(0, 0), detail=1.0, ahead=None, mat=None):
    """Build the mesh at time t, centred on the viewer. inside(x, y) marks
    points under the hull. ahead: half-angle (degrees) that needs full detail."""
    r = np.concatenate([np.geomspace(.35, 16, int(230 * detail))[:-1], np.linspace(16, 75, int(640 * detail))[:-1], np.geomspace(75, 9000, int(260 * detail))])
    if ahead:
        h = math.radians(ahead); a = np.concatenate([np.linspace(-h, h, int(1500 * detail * ahead / 180 * 1.6), endpoint=False), np.linspace(h, 2 * math.pi - h, 110, endpoint=False)])
    else:
        a = np.linspace(0, 2 * math.pi, int(1500 * detail), endpoint=False)
    na = len(a); da = np.diff(np.append(a, a[0] + 2 * math.pi))
    R, A = np.meshgrid(r, a, indexing="ij")
    x, y = centre[0] + R * np.sin(A), centre[1] + R * np.cos(A)
    sp = np.gradient(r)[:, None] * np.ones_like(A)
    sp = np.maximum(sp, R * da[None] * .7)
    X, Y, Z, foam, f, slope, *aged = sea(x, y, t, sp)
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
    if aged: me.attributes.new("aged", "FLOAT", "POINT").data.foreach_set("value", aged[0].astype("f").ravel())
    me.materials.append(mat or water_material())
    if me.polygons[na * 5].normal.z < 0:
        me.flip_normals()
    return link(bpy.data.objects.new("sea", me))


def points(name, P, radius, albedo=.9):
    pc = bpy.data.pointclouds.new(name); pc.resize(len(P))
    pc.attributes["position"].data.foreach_set("vector", P.astype("f").ravel())
    at = pc.attributes.get("radius") or pc.attributes.new("radius", "FLOAT", "POINT")
    at.data.foreach_set("value", radius.astype("f"))
    if name in bpy.data.materials:
        pc.materials.append(bpy.data.materials[name])
        return link(bpy.data.objects.new(name, pc))
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    N = Nodes(m.node_tree)
    # Translucent too, so backlit spray glows rather than going black.
    d = N.n("BsdfDiffuse", {"Color": (albedo,) * 3 + (1,)}); tr = N.n("BsdfTranslucent", {"Color": (albedo,) * 3 + (1,)})
    N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: .5, 1: d.outputs[0], 2: tr.outputs[0]}))
    pc.materials.append(m)
    return link(bpy.data.objects.new(name, pc))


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


def billow(P, step, t=0.0):
    """Heaped, curling noise. Swirled and turned per octave so no grid shows."""
    P = P.astype("f")
    P = P + 1.5 * np.stack([noise3(P * .38 + k + t * .9) for k in (3.1, 17.7, 31.3)], -1) + .45 * np.stack([noise3(P * 1.3 + k - t * 1.6) for k in (5.1, 11.7, 41.3)], -1)
    r = np.random.default_rng(12); out = 0; amp = 0
    for cell, a in ((3.6, 1.0), (1.7, .6), (.85, .42), (.45, .28), (.27, .16)):
        if cell < 1.6 * step:
            continue
        q = np.linalg.qr(r.normal(size=(3, 3)))[0].astype("f")
        out = out + a * (1 - np.abs(2 * noise3(P @ q / cell + r.uniform(0, 60, 3).astype("f")) - 1)); amp += a
    return out / amp


def whitewater(sea, t, path, step=.16, half=60, engulf=0.0, at=(0, 0, 0)):
    """Churned water and mist as a fog volume riding on the wave."""
    import openvdb
    lo = np.array([-half, sea.crest(t) - 30.0, -3.0]); n = [int(2 * half / step), int(44 / step), int(26 / step)]
    x = lo[0] + np.arange(n[0]) * step; y = lo[1] + np.arange(n[1]) * step; z = lo[2] + np.arange(n[2]) * step
    X, Y = np.meshgrid(x, y, indexing="ij")
    H = sea(X, Y, t, np.full(X.shape, max(.6, step)), lip=False)[2]
    d = Y - sea.line(X, t); pitch, gone = sea.stage(X, t); f = sea.face(X, Y, t)[0]
    fade = smooth(half, half - 14, np.abs(X))
    # The mass pours down the face: the further gone, the further its toe has
    # run, thick at the toe and thinning back up to the crest.
    toe = 1.5 + 10 * gone * (.3 + .8 * fbm(X * .09 + 4, X * 0 + t * .4, 81, 3) + 1.1 * (fbm(X * .55 + 4, X * 0 + t * 1.8, 82, 5) - .32))
    u = np.clip(-d / toe, -1, 2)
    T = gone * (.9 + 2.0 * smooth(0, .6, u)) * smooth(1.2, .55, u) * smooth(-.45, .05, u)
    T *= .45 + 1.05 * smooth(.3, .68, fbm(X * .3 + 3, d * .22 + t * .8, 87, 4))
    T += .9 * np.maximum(pitch, gone) * smooth(.3, .6, fbm(X * .17 + 1, X * 0 + t * .5, 89, 3)) * np.exp(-((d + 1.2) / 1.5) ** 2)
    T += engulf * np.exp(-((X - at[0]) / 9) ** 2 - ((Y - at[1]) / 7) ** 2)
    T *= fade
    body = np.zeros(n, "f")
    top = 1.6 * T + .4
    I = np.nonzero((T > .1)[..., None] & (z[None, None] > (H - .5)[..., None]) & (z[None, None] < (H + top)[..., None]))
    if len(I[0]):
        c = (I[0], I[1]); hz = z[I[2]] - H[c]; px, pd, pz = x[I[0]], d[c], z[I[2]]
        # The pattern tumbles forward and down relative to the wave, and boils.
        fall = -pd * .6 - pz * .8 - 8.5 * t; out = -pd * .8 + pz * .6 + 1.5 * t
        bil = billow(np.stack([px, out, fall * .8], -1), step, t)
        lump = noise3(np.stack([px * .33 + 7, out * .33 + 9, fall * .2 + 4], -1).astype("f"))
        rise = T[c] * (.30 + 2.3 * (bil - .3) + 1.0 * (lump - .5))
        body[I] = np.clip((rise - hz) / max(.5, 2.2 * step), 0, 1) * np.clip((bil - .30) / .2, .04, 1) * 9
    # Mist torn off the top, streaming with the wind and thinning with height.
    src = np.clip(.12 * f + np.maximum(pitch, gone) * 1.1, 0, 1.2) * smooth(-9, -1, d) * smooth(9, 1, d) * fade * smooth(.2, .6, f)
    lift = 1.2 + 3.4 * fbm(X * .12 + 6, d * .1 + t * .4, 85, 3) * np.maximum(gone, .5 * pitch)
    I = np.nonzero((src > .03)[..., None] & (z[None, None] > (H - .3)[..., None]) & (z[None, None] < (H + 3.5 * lift)[..., None]))
    if len(I[0]):
        c = (I[0], I[1]); q = np.stack([x[I[0]], d[c] - 2.5 * t, z[I[2]] - .8 * t], -1).astype("f")
        soft = .55 * noise3(q / 5) + .3 * noise3(q / 2.1 + 9) + .15 * noise3(q / 1.0 + 21)
        body[I] += np.exp(-np.maximum(z[I[2]] - H[c], 0) / lift[c]) * src[c] * np.clip((soft - .43) / .22, 0, 1) ** 1.4 * .2
    if engulf > .01:
        # Thin the foam around the viewer: light must reach them, or a few
        # metres of solid white water renders black.
        near = np.sqrt((x - at[0])[:, None, None] ** 2 + (y - at[1])[None, :, None] ** 2 + ((z - at[2])[None, None] * .6) ** 2)
        hot = np.nonzero((near < 9) & (body > .01))
        q = np.stack([x[hot[0]], y[hot[1]] * .3 + 5.5 * t, z[hot[2]] + 1.2 * t], -1).astype("f")
        rush = .6 * noise3(q * .9 + 3) + .28 * noise3(q * 2.2 + 13) + .12 * noise3(q * 5 + 29); g = near[hot]
        body[hot] *= .008 + .20 * smooth(.47, .66, rush) * smooth(.9, 3, g) + .8 * smooth(3.5, 9, g)
    e = max(4, int(2 / step))                                    # no hard box edges
    for ax in range(3):
        k = np.arange(n[ax]); w = smooth(0, e, k) * smooth(0, e, k[::-1]); sh = [1, 1, 1]; sh[ax] = -1
        body *= w.reshape(sh).astype("f")
    g = openvdb.FloatGrid(); g.copyFromArray(body, tolerance=.004); g.name = "density"; g.gridClass = openvdb.GridClass.FOG_VOLUME
    g.transform = openvdb.createLinearTransform(voxelSize=step); g.transform.postTranslate(tuple(lo))
    openvdb.write(path, grids=[g])
    vol = bpy.data.volumes.new("whitewater"); vol.filepath = path
    m = bpy.data.materials.get("whitewater")
    if not m:
        m = bpy.data.materials.new("whitewater")
        if not m.use_nodes:
            m.use_nodes = True
        m.node_tree.nodes.clear(); N = Nodes(m.node_tree)
        den = N.n("Attribute", attribute_name="density").outputs["Fac"]
        v = N.n("VolumePrincipled", {"Color": (.93, .93, .93, 1), "Density": 1.0, "Anisotropy": .1})
        # A little emission stands in for the deep scattering that few bounces miss.
        N.put(v.inputs["Emission Strength"], N.math("MULTIPLY", den, .006))
        N.put(N.n("OutputMaterial").inputs["Volume"], v)
    m.cycles.volume_interpolation = "CUBIC"
    vol.materials.append(m)
    return link(bpy.data.objects.new("whitewater", vol))


def spray(sea, t, n=2200000, seed=5, life=2.4, eye=None):
    """Fine drops flung from the lip and the collapse. Each has its own birth
    time and is thrown from where the crest was then, so it flies free of the
    wave. Nearly all are smaller than a pixel and read as spume."""
    big = math.sqrt(2200000 / n)
    phase = np.random.default_rng(seed).random(n); cyc = np.floor(t / life + phase); tb = (cyc - phase) * life
    A = np.zeros((n, 9))
    for c in np.unique(cyc):                                     # reborn elsewhere each cycle
        g = np.random.default_rng([seed, int(c) + 1000]); m = cyc == c
        A[m] = np.column_stack([g.normal(size=(n, 7)), g.random((n, 2))])[m]
    x = A[:, 0] * 55; pitch, gone = sea.stage(x, tb); gust = fbm(x * .35 + 7, tb * .9, 13, 4)
    k = np.flatnonzero(A[:, 7] < 2 * (pitch * .5 + gone) * smooth(.25, .7, gust))
    if not len(k):
        k = np.arange(1)
    x, tb, gust, pitch, gone, A = x[k], tb[k], gust[k], pitch[k], gone[k], A[k]
    age = t - tb
    d = np.where(A[:, 8] < .55, -1.5 + 1.2 * A[:, 1], -2 - (6 + 3 * A[:, 1]) * gone); y = sea.line(x, tb) + d
    X, Y, Z, *_ = sea(x, y, tb, lip=False)
    clump = fbm(x * .9 + 5, tb * 2.4 + d * .5 + 5, 17, 5)
    size = np.clip(np.exp(-5.35 + .55 * A[:, 2]), .0025, .022)
    s = (1 - np.exp(-.7 * age)) / .7                             # distance under air drag
    up = (1 + 13 * clump ** 2 * gust * (.35 + gone) + .6 * A[:, 3]) * s - 2.6 * age ** 2 * np.clip(size / .007, .3, 1.5)
    P = np.stack([X + A[:, 4] * .3 * (1 + age) + 2 * s * (clump - .5),
                  Y - (sea.speed * .95 + 4 * clump + 2 * pitch) * s + A[:, 5] * .3 * (1 + age), Z + .2 + up], -1)
    size = size * big * smooth(life, life * .5, age)
    if eye is not None:                                          # none so close that it reads as a ball
        far = np.linalg.norm(P - np.array(eye), axis=1) > 3.5; far[0] = True; P, size = P[far], size[far]
    return points("spray", P, size)


def gouts(sea, t, eye, n=420, each=260, life=1.7, seed=21, big=1.0):
    """Lumps of water breaking off the front of the collapse, each a cluster
    of drops that spreads and strings out as it flies."""
    ph = np.random.default_rng(seed).random(n); cyc = np.floor(t / life + ph); tb = (cyc - ph) * life; A = np.zeros((n, 8))
    for c in np.unique(cyc):
        m = cyc == c; A[m] = np.random.default_rng([seed, int(c) + 1000]).random((n, 8))[m]
    x = (A[:, 0] - .5) * 90; pitch, gone = sea.stage(x, tb); k = np.flatnonzero(A[:, 7] < .25 * pitch + 1.4 * gone)
    if not len(k):
        return None
    A, x, tb, pitch, gone = A[k], x[k], tb[k], pitch[k], gone[k]; age = t - tb
    d = np.where(A[:, 1] < .5, -1 - 2 * A[:, 2], -3 - 8 * gone * A[:, 2]); X, Y, Z, *_ = sea(x, sea.line(x, tb) + d, tb, lip=False)
    v = np.stack([(A[:, 3] - .5) * 5, -(sea.speed + 1 + 6 * A[:, 4]), 1.5 + 6 * A[:, 5] ** 2], -1)
    c = np.stack([X, Y, Z + .8], -1) + v * age[:, None]; c[:, 2] -= 4.9 * age ** 2; v = v.copy(); v[:, 2] -= 9.8 * age
    r = np.random.default_rng(seed + 1); G = r.normal(size=(len(k), each, 3)); s = (.10 + .30 * A[:, 6]) * (1 + 2.6 * age)
    P = c[:, None] + G * s[:, None, None] * (.35 + .65 * np.abs(r.normal(size=(len(k), each, 1)))) + v[:, None] * r.normal(0, .045, (len(k), each, 1)) * (1 + age[:, None, None])
    R = np.exp(r.normal(-4.7, .5, (len(k), each))) * big * smooth(life, life * .6, age)[:, None]
    P, R = P.reshape(-1, 3), R.ravel(); far = np.linalg.norm(P - np.array(eye), axis=1) > 3; far[0] = True
    return points("spray", P[far], np.clip(R[far], .003, .05))


def streaks(name, P, V, radius, shutter=1 / 55):
    """Drops drawn as thin tapered slivers along their flight: what an open
    shutter records, and much faster than true motion blur."""
    n = len(P); sp = np.linalg.norm(V, axis=1)[:, None]; D = V / sp; A = np.cross(D, [0.3, 0.2, 1.0]); A /= np.linalg.norm(A, axis=1)[:, None]; B = np.cross(D, A)
    half = D * np.maximum(sp * shutter / 2, radius[:, None] * 1.5); r = radius[:, None]
    ring = [P + half * k + (A * math.cos(a) + B * math.sin(a)) * r * w for k, w in ((-.45, .75), (.45, .75)) for a in (0, 2.094, 4.189)]
    Q = np.stack([P - half, *ring, P + half], 1).reshape(-1, 3)
    F = np.array([(0, 2, 1), (0, 3, 2), (0, 1, 3), (1, 2, 5), (1, 5, 4), (2, 3, 6), (2, 6, 5), (3, 1, 4), (3, 4, 6), (7, 4, 5), (7, 5, 6), (7, 6, 4)])
    F = (F[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 3)
    me = bpy.data.meshes.new(name); me.vertices.add(len(Q)); me.vertices.foreach_set("co", Q.astype("f").ravel())
    me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype("i").ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype="i"))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.update()
    m = bpy.data.materials.get("sliver")
    if not m:
        m = bpy.data.materials.new("sliver")
        if not m.use_nodes:
            m.use_nodes = True
        N = Nodes(m.node_tree); w = N.n("MixShader", {0: .5, 1: N.n("BsdfDiffuse", {"Color": (.9, .9, .9, 1)}).outputs[0], 2: N.n("BsdfTranslucent", {"Color": (.9, .9, .9, 1)}).outputs[0]})
        N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: .42, 1: N.n("BsdfTransparent").outputs[0], 2: w.outputs[0]}))
    me.materials.append(m)
    return link(bpy.data.objects.new(name, me))
