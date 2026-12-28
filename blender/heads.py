"""Weathered heads: the MakeHuman base face (CC0, data/head), sooty skin, a real
beard of hairs, and hats grown from the skull so they fit. Built round a point
midway between the eyes, facing +Y."""
import os, math
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from common import *
from men import blob, souwester

ROWS = [l.split() for l in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "head", "head.txt"))]
D = {"v": np.array([r[1:] for r in ROWS if r[0] == "v"], "f"), "f": np.array([r[1:5] for r in ROWS if r[0] == "f"], "i"), "eye": np.array([r[5] for r in ROWS if r[0] == "f"], "b")}; EYE_X = .0293


def skin_material():
    m = bpy.data.materials.new("face"); m.use_nodes = True; N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; p = N.n("TexCoord").outputs["Object"]
    grime, pore, fine = N.noise(p, 22, 8, .5), N.noise(p, 420, 4), N.noise(p, 95, 7, .4); v = N.remap(N.math("ADD", N.math("MULTIPLY", grime, .7), N.math("MULTIPLY", fine, .3)), .36, .62, .11, .31)
    x, y, z = N.n("SeparateXYZ", {0: p}).outputs; ex = N.math("DIVIDE", N.math("SUBTRACT", N.math("ABSOLUTE", x), EYE_X), .021); ez = N.math("DIVIDE", N.math("ADD", N.math("SUBTRACT", z, .115), .004), .013)
    hollow = N.remap(N.math("SQRT", N.math("ADD", N.math("MULTIPLY", ex, ex), N.math("MULTIPLY", ez, ez))), .55, 1.5, .58, 1.0); v = N.math("MULTIPLY", v, hollow)      # sunken, sleepless eyes
    wander = N.math("MULTIPLY", N.noise(p, 30, 3), .022); lines = N.math("MULTIPLY", N.math("POWER", N.math("ABSOLUTE", N.math("SINE", N.math("MULTIPLY", N.math("ADD", z, wander), 400))), 9), N.math("MULTIPLY", N.remap(z, .142, .150, 0, 1), N.remap(N.noise(p, 55, 3), .42, .60, 0, 1))); v = N.math("MULTIPLY", v, N.math("SUBTRACT", 1.0, N.math("MULTIPLY", lines, .32)))
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); b.inputs["Roughness"].default_value = .52; b.inputs["Subsurface Weight"].default_value = .15; b.inputs["Subsurface Scale"].default_value = .006
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": N.math("SUBTRACT", N.math("ADD", N.math("MULTIPLY", pore, .5), N.math("MULTIPLY", fine, 1.5)), lines), "Strength": .8, "Distance": .0016})); return m


def eye_material():
    m = bpy.data.materials.new("eye"); m.use_nodes = True; N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; p = N.n("SeparateXYZ", {0: N.n("TexCoord").outputs["Object"]}); x = N.math("SUBTRACT", N.math("ABSOLUTE", p.outputs[0]), EYE_X); zz = N.math("SUBTRACT", p.outputs[2], .115)
    d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", zz, zz))); v = N.math("MULTIPLY", N.remap(d, .0052, .0064, .10, .42), N.remap(d, .0020, .0026, .08, 1))
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); b.inputs["Roughness"].default_value = .08; return m


def shell(name, V, F, NV, keep, off, voxel, mat, relax=5, thick=.010):
    """Cloth or knit moulded over part of the skull."""
    P = V + NV * (off(V) if callable(off) else off); k = keep(V); f = [[i for i in q if i >= 0] for q in F]; f = [q for q in f if all(k[i] for i in q)]
    o = mesh(name, P, f, mat); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(o.data); bm.free()
    m = o.modifiers.new("t", "SOLIDIFY"); m.thickness = thick; m.offset = 1; r = o.modifiers.new("r", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel; r.use_smooth_shade = True; s = o.modifiers.new("s", "SMOOTH"); s.iterations = relax; bake(o); return o


def hairs(name, V, F, NV, density, length, lay, mat, seed, width=.00022, curl=.35):
    """Tapered hairs rooted on the skin. density(points) 0..1; lay: how they fall."""
    r = np.random.default_rng(seed); T = np.array([t for q in F for t in ([q[0], q[1], q[2]], [q[0], q[2], q[3]]) if min(t) >= 0]); a, b, c = (V[T[:, k]] for k in range(3)); area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * (density((a + b + c) / 3) > 0); n = int(area.sum() * 3.2e6 * .5)
    k = r.choice(len(T), n, p=area / area.sum()); u, v = r.random(n), r.random(n); q = u + v > 1; u[q], v[q] = 1 - u[q], 1 - v[q]; P = a[k] + (b[k] - a[k]) * u[:, None] + (c[k] - a[k]) * v[:, None]; d = density(P); ok = r.random(n) < d; P, k, d = P[ok], k[ok], d[ok]; n = len(P)
    nr = NV[T[k, 0]]; clump = np.stack([fbm(P[:, 0] * 160 + 50 + j * 9, P[:, 2] * 160 + 50, 4 + j, 2) - .5 for j in range(3)], 1); go = nr * .75 + np.array(lay(P)) + clump * 1.6 + r.normal(0, curl, (n, 3)) * .5; go /= np.linalg.norm(go, axis=1)[:, None]; L = length(P) * r.uniform(.45, 1.15, n) * (.4 + .6 * d)
    side = np.cross(go, r.normal(size=(n, 3))); side /= np.linalg.norm(side, axis=1)[:, None]; up = np.cross(go, side); rows = []
    for s in (0, .4, .75, 1.0):
        mid = P + go * (L * s)[:, None] + np.array([0, 0, -1]) * (L * .38 * s * s)[:, None] + clump * (L * s * s)[:, None]; w = width * (1 - .85 * s)
        for j in range(3): t = j * 2 * math.pi / 3; rows.append(mid + side * (w * math.cos(t)) + up * (w * math.sin(t)))
    W = np.stack(rows, 1).reshape(-1, 3); f = np.array([[3 * i + j, 3 * i + (j + 1) % 3, 3 * i + 3 + (j + 1) % 3, 3 * i + 3 + j] for i in range(3) for j in range(3)]); f = (f[None] + 12 * np.arange(n)[:, None, None]).reshape(-1, 4)
    me = bpy.data.meshes.new(name); me.vertices.add(len(W)); me.vertices.foreach_set("co", W.astype("f").ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype("i").ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype="i")); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool)); me.update(); me.materials.append(mat); return link(bpy.data.objects.new(name, me))


def make(name, hat, knit, cloth, seed=0, grey=.05, long=1.0):
    """Parts of one head. knit, cloth: materials for woollen and canvas hats."""
    V, F = D["v"].astype(float), D["f"]; r = np.random.default_rng(seed); wide = 1 + r.uniform(-.035, .035); V = V * [wide, 1, 1]; V[:, 1] += .004 * smooth(.02, 0, np.abs(V[:, 0])) * smooth(-.05, -.03, V[:, 2]) * smooth(.0, -.02, V[:, 2]) * r.uniform(-1, 1.6)      # no two alike
    k = smooth(-.085, -.150, V[:, 2]) * smooth(-.06, -.10, V[:, 1]); V[:, 1] += (-.075 - V[:, 1]) * .6 * k; V[:, 0] *= 1 - .3 * smooth(-.10, -.16, V[:, 2])      # a slim nape, so nothing leaves the collar when he bows
    low = (V[:, 2] < -.165) | (V[:, 2] < -.12) & (np.abs(V[:, 0]) > .072); fine = np.array([not any(low[i] for i in q if i >= 0) for q in F]); F = F[fine]; E_ = D["eye"][fine]; skin = F[E_ == 0]; o = mesh("face", V, [[i for i in q if i >= 0] for q in F], skin_material()); o.data.materials.append(eye_material()); o.data.polygons.foreach_set("material_index", E_.astype("i")); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); NV = np.array([v.normal for v in bm.verts]); bm.free()
    sub = o.modifiers.new("s", "SUBSURF"); sub.levels = sub.render_levels = 1; bake(o); out = [o]; x_, y_, z_ = (lambda P: np.abs(P[:, 0])), (lambda P: P[:, 1]), (lambda P: P[:, 2])
    hair = material("hair", .035 + grey * .8, .09 + grey * 2.2, .55, 60, .2, .001)
    lips = lambda P: np.hypot(P[:, 0] / .023, (P[:, 2] + .0665) / .0062) < 1
    beard = lambda P: smooth(-.028, -.048, z_(P) - .55 * np.maximum(0, x_(P) - .030)) * smooth(-.075, -.045, y_(P)) * smooth(-.128, -.112, z_(P)) * ~lips(P) * (1 - smooth(.017, .010, x_(P)) * smooth(-.048, -.042, z_(P)))
    out.append(hairs("beard", V, skin, NV, beard, lambda P: long * (.009 + .024 * smooth(-.075, -.11, z_(P))), lambda P: np.stack([.2 * np.sign(P[:, 0]) * smooth(.03, 0, x_(P)) * (P[:, 2] > -.062), 0 * P[:, 0] + .1, 0 * P[:, 0] - .9], 1), hair, seed))
    brow = lambda P: .75 * smooth(.0050, .001, np.abs(z_(P) - .0195 - .10 * np.minimum(x_(P) - .012, .022) + .35 * np.maximum(0, x_(P) - .036))) * smooth(.010, .014, x_(P)) * smooth(.052, .044, x_(P)) * (y_(P) > -.02)
    out.append(hairs("brows", V, skin, NV, brow, lambda P: .0062 + 0 * P[:, 0], lambda P: np.stack([np.sign(P[:, 0]) * 1.4, 0 * P[:, 0], 0 * P[:, 0] + .1], 1), hair, seed + 1))
    oval = lambda P, w, h, c=-.026: (np.hypot(P[:, 0] / w, (P[:, 2] - c) / h) < 1) & (P[:, 1] > -.055)
    if hat in (None, "hood"): out.append(shell("balaclava", V, skin, NV, lambda P: ~oval(P, .056, .066) & (P[:, 2] > -.20), .004, .0045, knit, 9, .009))
    if hat == "helmet":                                          # the knitted helmet most of them wear in Hurley's pictures, its edge rolled round the face
        out.append(shell("balaclava", V, skin, NV, lambda P: ~oval(P, .060, .072, -.022) & (P[:, 2] > -.20), lambda P: (.004 + .010 * smooth(.05, .11, P[:, 2]))[:, None], .0038, knit, 9, .012))
    if hat == "cap":
        edge = lambda P: P[:, 2] > .034 - .035 * smooth(.02, -.06, P[:, 1]) - .02 * smooth(-.08, -.14, P[:, 1]); out.append(shell("cap", V, skin, NV, edge, lambda P: (.005 + .020 * smooth(.06, .11, P[:, 2]))[:, None], .005, knit, 8, .010))
        a = np.linspace(0, 2 * math.pi, 27); c = np.array([0, -.082]); ring = []
        for t in a:
            d = np.array([math.sin(t), math.cos(t)]); z = .040 - .035 * float(smooth(.02, -.06, np.array(c[1] + .1 * d[1]))) - .02 * float(smooth(-.08, -.14, np.array(c[1] + .1 * d[1]))); s = np.abs(V[:, 2] - z) < .012; q = (V[s][:, :2] - c); rad = (q @ d).max(); ring.append((d[0] * (rad + .006), c[1] + d[1] * (rad + .006), z + .008))
        out.append(blob([(ring[i], ring[i + 1], .0150, .0150) for i in range(26)], "brim", .005, 3)); out[-1].data.materials.append(knit)
    if hat == "hood": out.append(shell("hood", V, skin, NV, lambda P: ~oval(P, .068, .088, -.018), lambda P: (.010 + .020 * fbm(P[:, 0] * 14 + 9, P[:, 2] * 14 + P[:, 1] * 9 + 9, 3, 3) + .022 * np.abs(fbm(P[:, 0] * 11 + P[:, 2] * 22 + 5, P[:, 1] * 30 + 9, 8, 3) - .5) * 2 + .020 * smooth(-.10, -.16, P[:, 1]) * smooth(.06, -.02, P[:, 2]))[:, None] * (1 - .8 * smooth(1.35, 1.05, np.hypot(P[:, 0] / .068, (P[:, 2] + .018) / .088)) * (P[:, 1] > -.09))[:, None] + .006 + .010 * smooth(-.07, -.13, P[:, 2])[:, None], .0050, cloth, 6, .011))
    if hat == "souwester":
        out.append(shell("balaclava", V, skin, NV, lambda P: ~oval(P, .060, .075) & (P[:, 2] > -.20), .003, .0045, knit, 9, .008)); h = souwester(cloth); h.location = (0, -.088, .050); h.rotation_euler = (-.10, 0, 0); bake(h); bpy.context.view_layer.update(); mw = np.array(h.matrix_world); P = np.array([v.co for v in h.data.vertices]) @ mw[:3, :3].T + mw[:3, 3]; h.data.vertices.foreach_set("co", P.astype("f").ravel()); h.location = (0, 0, 0); h.rotation_euler = (0, 0, 0); out.append(h)
    for q in out: q.data.polygons.foreach_set("use_smooth", np.ones(len(q.data.polygons), bool))
    return out
