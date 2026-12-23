"""Shared helpers for the Blender scenes. +Y is the bow, +Z up, metres."""
import math
import bpy
import numpy as np
from mathutils import Vector


def link(ob, parent=None):
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def mesh(name, verts, faces, mat=None, smooth=True, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat:
        me.materials.append(mat)
    return link(bpy.data.objects.new(name, me), parent)


def grid_faces(nu, nv, wrap=False):
    f = []
    for i in range(nu - 1):
        for j in range(nv if wrap else nv - 1):
            k = (j + 1) % nv
            f.append((i * nv + j, i * nv + k, (i + 1) * nv + k, (i + 1) * nv + j))
    return f


def box(name, centre, size, mat, parent=None, rot=(0, 0, 0), bevel=0.008):
    x, y, z = (s / 2 for s in size)
    v = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = mesh(name, v, f, mat, False, parent)
    ob.location, ob.rotation_euler = centre, rot
    if bevel:
        m = ob.modifiers.new("b", "BEVEL"); m.width = bevel; m.segments = 2
    return ob


def tube(name, pts, radius, mat, parent=None, smooth=True):
    """A rope or spar through points. radius: one number or one per point."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"; cu.bevel_depth = 1; cu.bevel_resolution = 4; cu.use_fill_caps = True
    s = cu.splines.new("NURBS" if smooth and len(pts) > 3 else "POLY")
    s.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        s.points[i].co = (*p, 1)
        s.points[i].radius = radius if np.isscalar(radius) else radius[i]
    if s.type == "NURBS":
        s.use_endpoint_u = True; s.order_u = 4; s.resolution_u = 6
    cu.materials.append(mat)
    return link(bpy.data.objects.new(name, cu), parent)


def sag(a, b, drop, n=9):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / (n - 1)) - Vector((0, 0, drop * 4 * (i / (n - 1)) * (1 - i / (n - 1)))) for i in range(n)]


class Nodes:
    """Thin wrapper to write shader trees in a few lines."""

    def __init__(self, tree):
        self.t = tree

    def n(self, kind, inputs=None, **props):
        nd = self.t.nodes.new("ShaderNode" + kind)
        for k, v in props.items():
            setattr(nd, k, v)
        for k, v in (inputs or {}).items():
            self.put(nd.inputs[k], v)
        return nd

    def put(self, sock, v):
        if hasattr(v, "outputs"):
            v = v.outputs[0]
        if hasattr(v, "is_output"):
            self.t.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, *a, clamp=False):
        return self.n("Math", dict(enumerate(a)), operation=op, use_clamp=clamp).outputs[0]

    def remap(self, v, a, b, c=0.0, d=1.0):
        return self.n("MapRange", {0: v, 1: a, 2: b, 3: c, 4: d}, interpolation_type="SMOOTHSTEP").outputs[0]

    def noise(self, vec, scale, detail=6, distort=0.0, rough=0.55):
        return self.n("TexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Distortion": distort, "Roughness": rough}).outputs[0]


def material(name, lo, hi, rough, scale=6.0, bump=0.3, bump_dist=0.004, stretch=(1, 1, 1), coat=0.0, weave=0.0, frost=0.0):
    """Grey material: albedo varies lo..hi with grime; optional weave and frost on upward faces."""
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    N = Nodes(m.node_tree)
    b = m.node_tree.nodes["Principled BSDF"]
    vec = N.n("Mapping", {"Vector": N.n("TexCoord").outputs["Object"], "Scale": stretch})
    big = N.noise(vec, scale, 8)
    fine = N.noise(vec, scale * 14, 5)
    v = N.remap(N.math("ADD", N.math("MULTIPLY", big, 0.75), N.math("MULTIPLY", fine, 0.25)), 0.35, 0.65, lo, hi)
    r = N.remap(big, 0.35, 0.65, rough * 0.7, min(1, rough * 1.3))
    h = N.math("ADD", big, N.math("MULTIPLY", fine, 0.35))
    if weave:
        w1 = N.n("TexWave", {"Vector": vec, "Scale": weave}, bands_direction="X").outputs["Fac"]
        w2 = N.n("TexWave", {"Vector": vec, "Scale": weave}, bands_direction="Y").outputs["Fac"]
        h = N.math("ADD", h, N.math("MULTIPLY", N.math("ADD", w1, w2), 0.12))
    if frost:
        up = N.n("SeparateXYZ", {0: N.n("NewGeometry").outputs["Normal"]}).outputs[2]
        f = N.math("MULTIPLY", N.remap(up, 0.35, 0.95), N.remap(N.noise(vec, 9, 9), 0.62 - 0.2 * frost, 0.72 - 0.2 * frost))
        v = N.math("ADD", N.math("MULTIPLY", v, N.math("SUBTRACT", 1.0, f)), N.math("MULTIPLY", f, 0.75))
        r = N.math("MAXIMUM", r, N.math("MULTIPLY", f, 0.6))
    c = N.n("CombineColor", {0: v, 1: v, 2: v})
    N.put(b.inputs["Base Color"], c)
    N.put(b.inputs["Roughness"], r)
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.18
    bp = N.n("Bump", {"Height": h, "Strength": bump, "Distance": bump_dist})
    N.put(b.inputs["Normal"], bp)
    return m


def bake(ob):
    """Apply modifiers (including simulated cloth at the current frame)."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    ob.modifiers.clear()
    ob.data = me
    return ob


def simulate(frames):
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)


# ---- noise for numpy arrays -------------------------------------------------
def vnoise(x, y, seed=0):
    """Smooth value noise in 0..1."""
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

    def h(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    a = h(xi, yi) * (1 - fx) + h(xi + 1, yi) * fx
    b = h(xi, yi + 1) * (1 - fx) + h(xi + 1, yi + 1) * fx
    return a * (1 - fy) + b * fy


def fbm(x, y, seed=0, octaves=4):
    s = np.zeros_like(x, dtype=float); a = 0.5; t = 0
    for i in range(octaves):
        s += a * vnoise(x * 2 ** i, y * 2 ** i, seed + i); t += a; a *= 0.5
    return s / t


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
