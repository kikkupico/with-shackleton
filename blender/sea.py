"""The Southern Ocean as a function of time.

A polar grid centred on the viewer, dense nearby and out to the horizon, moved
by a sum of Gerstner waves (small, quiet water; ocean.py is the open sea and
great.py the giant wave). Any frame can be computed on its own."""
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

    def __call__(self, x, y, t, spacing=None, lip=True):
        x, y = np.asarray(x, float), np.asarray(y, float)
        sh = x.shape; x, y = x.ravel(), y.ravel()
        X, Y, Z = x.copy(), y.copy(), np.zeros_like(x)
        jxx, jyy, jxy = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
        sp = np.zeros_like(x) if spacing is None else np.asarray(spacing).ravel()
        for a, k, w, th, p, lam in zip(self.a, self.k, self.w, self.th, self.p, self.lam):
            near = np.flatnonzero(sp * 2.2 < lam)
            if not len(near):
                continue
            A = a * smooth(0, 1, lam / (sp[near] * 2.2 + 1e-9) - 1)
            c, s = math.cos(th), math.sin(th)
            ph = k * (x[near] * c + y[near] * s) - w * t + p
            co, si = np.cos(ph), np.sin(ph)
            q = 1.15
            X[near] -= q * A * c * si; Y[near] -= q * A * s * si; Z[near] += A * co
            e = q * A * k * co
            jxx[near] += e * c * c; jyy[near] += e * s * s; jxy[near] += e * c * s
        J = (1 - jxx) * (1 - jyy) - jxy ** 2
        foam = smooth(.74, .3, J) * smooth(900, 90, np.hypot(x, y))
        # old foam drifting in streaks along the wind
        u, v = x * .88 + y * .47 + 5 * fbm(x * .06 + 7, y * .06 + 7, 35, 2), y * .88 - x * .47
        old = smooth(.5, .74, fbm(u * .22 + 131, v * .06 + 117, 33, 4)) * .42
        foam = np.clip(np.maximum(foam, old), 0, 1)
        return [v.reshape(sh) for v in (X, Y, Z, foam, 0 * x, y)]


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


def surface(sea, t, inside=None, centre=(0, 0), detail=1.0, ahead=None, mat=None, far=1.0):
    """Build the mesh at time t, centred on the viewer. inside(x, y) marks
    points under the hull. far: extra rows beyond 75 m. ahead: half-angle (degrees) that needs full detail."""
    r = np.concatenate([np.geomspace(.35, 16, int(230 * detail))[:-1], np.linspace(16, 75, int(640 * detail))[:-1], np.geomspace(75, 9000, int(260 * detail * far))])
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
    if getattr(sea, "thin", None) is not None and np.size(sea.thin) == n: me.attributes.new("thin", "FLOAT", "POINT").data.foreach_set("value", np.ravel(sea.thin).astype("f"))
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


def streaks(name, P, V, radius, shutter=1 / 55, soft=None):
    """Drops drawn as thin tapered slivers along their flight: what an open
    shutter records, and much faster than true motion blur. shutter may differ
    per drop. soft: how solid each drop is, 0..1; its ends then fade away."""
    if np.ndim(shutter): shutter = shutter[:, None]
    waist = .45 if soft is None else .22
    n = len(P); sp = np.linalg.norm(V, axis=1)[:, None]; D = V / sp; A = np.cross(D, [0.3, 0.2, 1.0]); A /= np.linalg.norm(A, axis=1)[:, None]; B = np.cross(D, A)
    half = D * np.maximum(sp * shutter / 2, radius[:, None] * 1.5); r = radius[:, None]
    ring = [P + half * k + (A * math.cos(a) + B * math.sin(a)) * r * w for k, w in ((-waist, .75), (waist, .75)) for a in (0, 2.094, 4.189)]
    Q = np.stack([P - half, *ring, P + half], 1).reshape(-1, 3)
    F = np.array([(0, 2, 1), (0, 3, 2), (0, 1, 3), (1, 2, 5), (1, 5, 4), (2, 3, 6), (2, 6, 5), (3, 1, 4), (3, 4, 6), (7, 4, 5), (7, 5, 6), (7, 6, 4)])
    F = (F[None] + 8 * np.arange(n)[:, None, None]).reshape(-1, 3)
    me = bpy.data.meshes.new(name); me.vertices.add(len(Q)); me.vertices.foreach_set("co", Q.astype("f").ravel())
    me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype("i").ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype="i"))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.update()
    kind = "sliver" if soft is None else "soft sliver"
    if soft is not None:
        me.attributes.new("solid", "FLOAT", "POINT").data.foreach_set("value", (soft[:, None] * np.array([0, 1, 1, 1, 1, 1, 1, 0])).astype("f").ravel())
    m = bpy.data.materials.get(kind)
    if not m:
        m = bpy.data.materials.new(kind)
        if not m.use_nodes:
            m.use_nodes = True
        N = Nodes(m.node_tree); w = N.n("MixShader", {0: .5, 1: N.n("BsdfDiffuse", {"Color": (.9, .9, .9, 1)}).outputs[0], 2: N.n("BsdfTranslucent", {"Color": (.9, .9, .9, 1)}).outputs[0]})
        N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: .42 if soft is None else N.n("Attribute", attribute_name="solid").outputs["Fac"], 1: N.n("BsdfTransparent").outputs[0], 2: w.outputs[0]}))
    me.materials.append(m)
    return link(bpy.data.objects.new(name, me))
