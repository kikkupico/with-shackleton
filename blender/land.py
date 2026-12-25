"""Snow, rock, shingle, ice, haze and pale skies for the shots ashore."""
import math
import bpy
import numpy as np
from common import *


def haze(m, length, value, clear=0):
    """Fade a material into the air with distance (cheap stand-in for real fog), beyond `clear` metres."""
    t = m.node_tree; out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL"); src = out.inputs["Surface"].links[0].from_socket
    N = Nodes(t); d = N.n("CameraData").outputs["View Distance"]; d = N.math("MAXIMUM", N.math("SUBTRACT", d, clear), 0) if clear else d
    k = N.math("SUBTRACT", 1.0, N.math("EXPONENT", N.math("DIVIDE", d, -float(length))))
    e = N.n("Emission", {"Color": (value,) * 3 + (1,)})
    N.put(out.inputs["Surface"], N.n("MixShader", {0: k, 1: src, 2: e.outputs[0]}))
    return m


def valley_fog(m, base, depth, length, light, dark, toward):
    """Fog that thickens downhill: clear air on the ridge, nothing visible below.
    Paler on the side of the last light (`toward`, an x, y direction)."""
    t = m.node_tree; out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL"); src = out.inputs["Surface"].links[0].from_socket
    N = Nodes(t); g = N.n("NewGeometry"); z = N.n("SeparateXYZ", {0: g.outputs["Position"]}).outputs[2]; d = N.n("CameraData").outputs["View Distance"]
    thick = N.math("EXPONENT", N.math("MINIMUM", N.math("DIVIDE", N.math("SUBTRACT", float(base), z), float(depth)), 3.0))
    k = N.math("SUBTRACT", 1.0, N.math("EXPONENT", N.math("MULTIPLY", N.math("DIVIDE", d, -float(length)), thick)))
    i = N.n("SeparateXYZ", {0: g.outputs["Incoming"]}); u = N.math("ADD", N.math("MULTIPLY", i.outputs[0], -toward[0]), N.math("MULTIPLY", i.outputs[1], -toward[1]))
    v = N.remap(u, -.9, .9, dark, light)
    e = N.n("Emission", {"Color": N.n("CombineColor", {0: v, 1: v, 2: v})})
    N.put(out.inputs["Surface"], N.n("MixShader", {0: k, 1: src, 2: e.outputs[0]}))
    return m


def dusk_sky(sc, light, dark, toward, sun=1.0):
    """Last light on one side of the sky, night coming up on the other."""
    w = bpy.data.worlds.new("sky"); sc.world = w
    if not w.use_nodes:
        w.use_nodes = True
    N = Nodes(w.node_tree); d = N.n("SeparateXYZ", {0: N.n("TexCoord").outputs["Generated"]}); z = N.math("MAXIMUM", d.outputs[2], 0.0); h = N.math("ADD", z, .14)
    u = N.math("ADD", N.math("MULTIPLY", d.outputs[0], toward[0]), N.math("MULTIPLY", d.outputs[1], toward[1])); edge = N.remap(u, -.9, .9, dark, light)
    p = N.n("CombineXYZ", {0: N.math("DIVIDE", d.outputs[0], h), 1: N.math("DIVIDE", d.outputs[1], h), 2: 8.1}); c = N.noise(p, .55, 10, .4)
    v = N.math("MULTIPLY", edge, N.math("MULTIPLY", N.remap(z, 0, .7, 1, .32), N.n("Mix", {0: N.remap(z, .015, .16), 2: .92, 3: N.remap(c, .36, .64, .55, 1.35)}).outputs[0]))
    N.put(w.node_tree.nodes["Background"].inputs[0], N.n("CombineColor", {0: v, 1: v, 2: v}))
    s = bpy.data.lights.new("sun", "SUN"); s.energy = sun; s.angle = .12; o = link(bpy.data.objects.new("sun", s)); o.visible_glossy = False
    o.rotation_euler = (-Vector((toward[0], toward[1], .30))).to_track_quat("-Z", "Y").to_euler()


def new(name):
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    return m, Nodes(m.node_tree), m.node_tree.nodes["Principled BSDF"]


def ground_material(name="ground", snow=.5, beach=0.0, rock=(.025, .13), dip=(.35, .2, 0), crag=0.0):
    """Rock and scree with snow lying on gentle slopes. The `snow` vertex
    attribute adds or removes snow; `beach` ground becomes wet shingle. dip: the tilt of the rock's layers.
    crag: broken, bedded rock in relief, for cliffs seen from afar; it also reads the `scree`
    attribute, where loose stone lies smooth, streaked downhill."""
    m, N, b = new(name)
    P = N.n("NewGeometry"); pos = P.outputs["Position"]; up = N.n("SeparateXYZ", {0: P.outputs["Normal"]}).outputs[2]
    bias = N.n("Attribute", attribute_name="snow").outputs["Fac"]; shingle = N.n("Attribute", attribute_name="beach").outputs["Fac"]
    n1, n2, n3 = N.noise(pos, .018, 9, .4), N.noise(pos, .16, 9, .3), N.noise(pos, 2.2, 8)
    strata = N.noise(N.n("Mapping", {"Vector": pos, "Rotation": dip, "Scale": (.02, .02, .5)}), 1.0, 7, .6)
    r = N.remap(N.math("ADD", N.math("MULTIPLY", strata, .5), N.math("MULTIPLY", N.math("ADD", n2, n3), .25)), .36, .62, rock[0], rock[1])
    # Shingle in two sizes, the small lying in the gaps of the large; rounded, grained, dark between.
    warp = N.n("VectorMath", {0: pos, 1: N.n("VectorMath", {0: N.n("TexNoise", {"Vector": pos, "Scale": 14, "Detail": 4}).outputs["Color"], 3: .05}, operation="SCALE").outputs[0]}, operation="ADD").outputs[0]
    def pebbles(scale):
        c = N.n("TexVoronoi", {"Vector": warp, "Scale": scale}); return N.n("SeparateColor", {0: c.outputs["Color"]}).outputs[0], N.remap(c.outputs["Distance"], .12, .62, 1, 0)
    (t1, d1), (t2, d2) = pebbles(13), pebbles(41); big = N.remap(N.math("ADD", d1, N.math("MULTIPLY", N.math("SUBTRACT", t1, .5), .7)), .38, .50); dome = N.n("Mix", {0: big, 2: N.math("MULTIPLY", d2, .35), 3: N.math("ADD", .35, d1)}).outputs[0]; ps = N.n("Mix", {0: big, 2: t2, 3: t1}).outputs[0]
    grit = N.remap(N.noise(pos, 60, 6), .3, .7, .65, 1.2); r = N.n("Mix", {0: shingle, 2: r, 3: N.math("MULTIPLY", N.math("MULTIPLY", N.remap(ps, 0, 1, .025, .13), grit), N.remap(dome, .02, .30, .25, 1))}).outputs[0]
    if crag:
        bed = N.n("Mapping", {"Vector": pos, "Rotation": dip}).outputs[0]; flat = lambda a, c: N.n("Mapping", {"Vector": bed, "Scale": (a, a, c)}).outputs[0]
        mid = lambda v: N.math("SUBTRACT", v, .5); mul = lambda a, c: N.math("MULTIPLY", a, c); add = lambda a, c: N.math("ADD", a, c)
        slab, beds, thin, mass = N.noise(flat(.005, .012), 1.0, 5, .8, .5), N.noise(flat(.012, .11), 1.0, 9, .5, .62), N.noise(flat(.07, .75), 1.0, 7, .4, .6), N.noise(bed, .022, 12, .7, .62)
        block = N.n("TexVoronoi", {"Vector": N.n("VectorMath", {0: flat(.035, .10), 1: N.n("VectorMath", {0: N.n("TexNoise", {"Vector": bed, "Scale": .05, "Detail": 5}).outputs["Color"], 3: .8}, operation="SCALE").outputs[0]}, operation="ADD").outputs[0], "Scale": 1.0}, feature="DISTANCE_TO_EDGE").outputs[0]
        joint = N.remap(block, 0, .10); loose = N.n("Attribute", attribute_name="scree").outputs["Fac"]; hard = N.math("SUBTRACT", 1.0, loose)
        cut = add(add(add(mul(mid(slab), 85), mul(mid(beds), 17)), mul(mid(thin), 3.2)), add(mul(mid(mass), 26), mul(joint, 2.2)))      # metres in and out of the face
        run = N.noise(N.n("Mapping", {"Vector": pos, "Scale": (.10, .10, .008)}).outputs[0], 1.0, 8, .3)      # what has rolled down
        shade = mul(N.remap(add(mul(slab, .35), add(mul(beds, .25), add(mul(mass, .25), mul(thin, .15)))), .40, .60, .12, 1.45), N.remap(joint, 0, 1, .45, 1))
        r = N.n("Mix", {0: loose, 2: mul(r, shade), 3: mul(N.remap(run, .3, .7, .62, 1.0), rock[1])}).outputs[0]
        ledge = N.math("ADD", mul(hard, add(mul(mid(beds), -2.2), mul(mid(thin), -1.1))), mul(loose, mul(mid(run), 1.6))); bias = N.math("ADD", bias, mul(ledge, crag)); n2 = add(mul(n2, .35), .325)
    s = N.math("ADD", N.math("MULTIPLY", up, 1.5), N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", n1, .5), 1.6), N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", n2, .5), 1.5), N.math("MULTIPLY", N.math("SUBTRACT", n3, .5), .7))))
    s = N.remap(N.math("ADD", s, bias), 1.55 - snow, 1.72 - snow)
    v = N.n("Mix", {0: s, 2: r, 3: N.remap(n3, .3, .7, .66, .84)}).outputs[0]
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); N.put(b.inputs["Roughness"], N.n("Mix", {0: s, 2: .6, 3: .9}).outputs[0])
    h = N.math("ADD", N.math("MULTIPLY", n3, .5), N.math("MULTIPLY", dome, N.math("MULTIPLY", shingle, .45)))
    h = N.math("ADD", h, N.math("MULTIPLY", s, .35))
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": h, "Strength": .8, "Distance": .07, **({"Normal": N.n("Bump", {"Height": mul(cut, mul(mul(hard, crag), N.remap(s, 0, 1, 1, .10))), "Strength": 1.0, "Distance": 1.0}).outputs[0]} if crag else {})}))
    return m


def stone_material(name, lo, hi, wet=None):
    """Beach stones: every one its own grey (the `tone` attribute from stones()), grain, veins and
    pits. wet: height above the sea, in metres, up to which they are dark and shining."""
    m, N, b = new(name); pos = N.n("NewGeometry").outputs["Position"]; tone = N.n("Attribute", attribute_name="tone").outputs["Fac"]; mid, fine, speck = N.noise(pos, 5, 10, .3), N.noise(pos, 38, 8), N.noise(pos, 170, 3)
    vein = N.math("ABSOLUTE", N.math("SUBTRACT", N.noise(pos, 3.1, 6, .8), .5)); vein = N.math("MULTIPLY", N.remap(vein, .002, .012, 1, 0), N.remap(tone, .90, .96))
    u = N.math("ADD", N.math("MULTIPLY", tone, .55), N.math("ADD", N.math("MULTIPLY", N.remap(mid, .3, .7), .22), N.math("ADD", N.math("MULTIPLY", N.remap(fine, .3, .7), .15), N.math("MULTIPLY", N.remap(speck, .35, .65), .10))))
    v = N.math("ADD", N.remap(u, .12, .88, lo, hi), N.math("MULTIPLY", vein, hi * .35)); N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); N.put(b.inputs["Roughness"], N.remap(fine, .3, .7, .55, .85))
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": N.math("ADD", mid, N.math("ADD", N.math("MULTIPLY", fine, .30), N.math("MULTIPLY", speck, .06))), "Strength": .85, "Distance": .03}))
    return soak(m, wet) if wet else m


def soak(m, height):
    """Darken and polish whatever lies lower than `height`: stones the last wave has wetted."""
    N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; pos = N.n("NewGeometry").outputs["Position"]; z = N.math("ADD", N.n("SeparateXYZ", {0: pos}).outputs[2], N.math("MULTIPLY", N.math("SUBTRACT", N.noise(pos, 1.3, 5), .5), height * .9)); w = N.remap(z, height * .8, height * 1.15, 1, 0)
    base, rough = b.inputs["Base Color"].links[0].from_socket, b.inputs["Roughness"].links[0].from_socket; N.put(b.inputs["Base Color"], N.n("VectorMath", {0: base, 3: N.math("SUBTRACT", 1.0, N.math("MULTIPLY", w, .52))}, operation="SCALE").outputs[0]); N.put(b.inputs["Roughness"], N.n("Mix", {0: w, 2: rough, 3: .16}).outputs[0]); return m


def ice_material():
    m, N, b = new("ice"); pos = N.n("NewGeometry").outputs["Position"]
    v = N.remap(N.noise(pos, 3, 8), .3, .7, .62, .88)
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); b.inputs["Roughness"].default_value = .5
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": N.noise(pos, 7, 9), "Strength": .6, "Distance": .05}))
    return m


def terrain(height, centre, material, snow=None, beach=None, near=.4, far=14000, rows=620, cols=1100, rough=1.0, relief=None, face=None, scree=None):
    """Polar mesh round the camera, so detail follows the eye. Adds craggy
    relief finer than the 30 m map, stronger on steep ground. face: (from, to, rows)
    adds evenly spaced rings across cliffs at that distance, or they show as bands."""
    r = np.geomspace(near, far, rows); r = np.r_[r[r < face[0]], np.linspace(*face, endpoint=False), r[r >= face[1]]] if face else r; rows = len(r); a = np.linspace(0, 2 * math.pi, cols, endpoint=False)
    R, A = np.meshgrid(r, a, indexing="ij"); x, y = centre[0] + R * np.sin(A), centre[1] + R * np.cos(A)
    z = height(x, y); e = 12.0
    slope = np.clip(np.hypot(height(x + e, y) - height(x - e, y), height(x, y + e) - height(x, y - e)) / (2 * e), 0, 1.5)
    ridg = lambda s, k: 1 - np.abs(2 * fbm(x / s + 50, y / s + 50, k, 4) - 1)
    cell = np.maximum(R * 2 * math.pi / cols, .05)
    bz = beach(x, y) if beach else np.zeros_like(x)
    calm = relief(x, y) if relief else smooth(14, 60, R) * (1 - bz)                         # true ground underfoot, where men stand
    for s, amp in ((85, 30), (28, 12), (9, 4.5), (3, 1.4)):
        z = z + (ridg(s, int(s)) - .72) * amp * slope * rough * calm * smooth(0, 1, s / (cell * 2.5) - 1)
    z = z + (1 - calm) * (fbm(x * .5, y * .5, 7, 4) - .5) * .10
    z = z - R ** 2 / (2 * 6.371e6)
    n = z.size; i = np.arange(rows - 1)[:, None]; j = np.arange(cols)[None]; k = (j + 1) % cols
    q = np.stack([i * cols + j, i * cols + k, (i + 1) * cols + k, (i + 1) * cols + j], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("land"); me.vertices.add(n); me.vertices.foreach_set("co", np.stack([x, y, z], -1).astype("f").ravel())
    me.loops.add(q.size); me.loops.foreach_set("vertex_index", q.astype("i").ravel())
    me.polygons.add(len(q)); me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype="i")); me.polygons.foreach_set("use_smooth", np.ones(len(q), bool)); me.update()
    if me.polygons[cols * 3].normal.z < 0:
        me.flip_normals()
    for name, v in (("snow", snow(x, y, z) if snow else 0 * x), ("beach", bz), *([("scree", scree(x, y, z))] if scree else [])):
        me.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", v.astype("f").ravel())
    me.materials.append(material)
    return link(bpy.data.objects.new("land", me))


def stones(name, P, size, mat, seed=0, detail=2, flat=.65, jag=.35, worn=False):
    """Many lumps merged into one mesh. P: (n, 3) resting points; size: (n,)."""
    import bmesh
    r = np.random.default_rng(seed); shapes = []
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1); bm.verts.ensure_lookup_table()
    V = np.array([v.co for v in bm.verts]); F = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
    for k in range(9):
        planes = r.normal(size=(16, 3)); planes /= np.linalg.norm(planes, axis=1)[:, None]; W = V.copy()
        for p in planes:                                         # broken faces
            c = r.uniform(.86 - jag, .92); o = W @ p - c; W -= np.maximum(o, 0)[:, None] * p
        crag = 1 - np.abs(2 * fbm(V[:, 0] * 2.2 + V[:, 2] * 1.3 + k * 9 + 20, V[:, 1] * 2.2 + V[:, 2] * 2.6 + 20, k, 5) - 1)
        shapes.append(W * (1 + (.12 + jag * .9) * (crag - .7))[:, None])
    n = len(P); A = r.uniform(0, 2 * math.pi, n); S = np.stack([r.uniform(.75, 1.3, n), r.uniform(.75, 1.3, n), r.uniform(.6, 1.15, n) * flat], -1) * size[:, None]
    B = np.stack([shapes[k] for k in r.integers(0, 9, n)]) * S[:, None]
    c, s = np.cos(A)[:, None], np.sin(A)[:, None]
    B = np.stack([B[..., 0] * c - B[..., 1] * s, B[..., 0] * s + B[..., 1] * c, B[..., 2] + .35 * S[:, 2:3]], -1) + P[:, None]
    faces = (F[None] + np.arange(n)[:, None, None] * len(V)).reshape(-1, 3)
    me = bpy.data.meshes.new(name); me.vertices.add(n * len(V)); me.vertices.foreach_set("co", B.astype("f").ravel())
    me.loops.add(faces.size); me.loops.foreach_set("vertex_index", faces.astype("i").ravel())
    me.polygons.add(len(faces)); me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 3, dtype="i")); me.polygons.foreach_set("use_smooth", np.full(len(faces), worn)); me.update()
    me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", np.repeat(np.random.default_rng(seed + 900).random(n), len(V)).astype("f"))
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def pale_sky(sc, top=.42, horizon=.62, mottle=.10, sun=(-.6, .3, .55), energy=1.2, angle=.4):
    """The blank bright sky of a blue-sensitive plate, faintly clouded."""
    w = bpy.data.worlds.new("sky"); sc.world = w
    if not w.use_nodes:
        w.use_nodes = True
    N = Nodes(w.node_tree); d = N.n("SeparateXYZ", {0: N.n("TexCoord").outputs["Generated"]}); z = N.math("MAXIMUM", d.outputs[2], 0.0); h = N.math("ADD", z, .22)
    p = N.n("CombineXYZ", {0: N.math("DIVIDE", d.outputs[0], h), 1: N.math("DIVIDE", d.outputs[1], h), 2: 1.3})
    v = N.math("ADD", N.remap(z, 0, .55, horizon, top), N.math("MULTIPLY", N.math("SUBTRACT", N.noise(p, .8, 9, .3), .5), mottle * 4))
    N.put(w.node_tree.nodes["Background"].inputs[0], N.n("CombineColor", {0: v, 1: v, 2: v}))
    s = bpy.data.lights.new("sun", "SUN"); s.energy = energy; s.angle = angle; o = link(bpy.data.objects.new("sun", s)); o.visible_glossy = False
    o.rotation_euler = (-Vector(sun)).to_track_quat("-Z", "Y").to_euler()


def smoke(name, base, path, wind=(1, 0), rise=.5, length=70, r0=.9, density=.35, step=.7, t=0.0, albedo=.35, seed=0):
    """A chimney plume bending over on the wind, as a fog volume."""
    import openvdb
    from great import noise3
    w = np.array([wind[0], wind[1], 0.0]); w /= np.linalg.norm(w); side = np.array([-w[1], w[0], 0])
    n = (int((length + 8) / step), int(26 / step), int((length * rise + 22) / step))
    a = np.arange(n[0]) * step - 4; b = (np.arange(n[1]) - n[1] / 2) * step; c = np.arange(n[2]) * step - 8
    A, B, C = np.meshgrid(a, b, c, indexing="ij"); u = np.clip(A / length, 0, 1)
    q = np.stack([(A - 4 * t) / 4 + seed * 7, B / 4 + 9, C / 4 + 5], -1).reshape(-1, 3).astype("f")
    nz = (.6 * noise3(q) + .28 * noise3(q * 2.3 + 11) + .12 * noise3(q * 5.1 + 23)).reshape(A.shape)
    mid = length * rise * np.sqrt(u) * .8 + 2.5 * np.sin(u * 9 + seed) * u; R = r0 + 6.5 * u ** .75
    D = np.clip(1.25 - np.hypot(B - 2 * np.sin(u * 7 + 2 * seed) * u, C - mid) / R - 2.3 * (nz - .38) * smooth(0, .12, u), 0, 1) * (A > -.3) * smooth(1, .5, u) * density / (1 + 5 * u)
    g = openvdb.FloatGrid(); g.copyFromArray(D.astype("f"), tolerance=.002); g.name = "density"; g.gridClass = openvdb.GridClass.FOG_VOLUME
    o = np.array(base) + w * a[0] + side * b[0] + np.array([0, 0, c[0]])
    M = [list(w * step) + [0], list(side * step) + [0], [0, 0, step, 0], list(o) + [1]]
    g.transform = openvdb.createLinearTransform([[float(v) for v in r] for r in M]); openvdb.write(path, grids=[g])
    vol = bpy.data.volumes.new(name); vol.filepath = path; m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    m.node_tree.nodes.clear(); N = Nodes(m.node_tree)
    N.put(N.n("OutputMaterial").inputs["Volume"], N.n("VolumePrincipled", {"Color": (albedo,) * 3 + (1,), "Density": 1.0}))
    vol.materials.append(m)
    return link(bpy.data.objects.new(name, vol))


def cast(names, file="cast.blend"):
    """Load posed men from renders/cast.blend; returns {name: root object}."""
    import os
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders", file)
    with bpy.data.libraries.load(p) as (src, dst):
        dst.objects = list(src.objects)
    return {o.name: o for o in dst.objects if o and o.name in names}


def put(root, at, turn=0.0, scale=1.0):
    """Place a copy of a cast member (meshes are shared, so crowds are cheap)."""
    twin = {}

    def copy(o, parent):
        c = twin[o] = o.copy(); link(c)
        if parent:
            c.parent = parent; c.matrix_parent_inverse = o.matrix_parent_inverse
        for k in o.children:
            copy(k, c)
        return c
    r = copy(root, None)
    for c in twin.values():                                      # point the copy's rig at its own bones and targets
        for m in c.modifiers:
            if m.type == "ARMATURE": m.object = twin[m.object]
        if c.type == "ARMATURE":
            for b in c.pose.bones:
                for k in b.constraints: k.target = twin[k.target]
    r.rotation_mode = "XYZ"; r.location = at; r.rotation_euler = (0, 0, turn); r.scale = (scale,) * 3
    return r
