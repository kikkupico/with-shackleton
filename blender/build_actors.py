"""blender -b --python blender/build_actors.py -- NAME   One man moved by motion
capture, his clothes simulated as cloth -> renders/actors/NAME.blend and .npz
(every frame's vertices, so shots can render in any order). See actors.py."""
import sys, os, math, struct, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import bmesh
import numpy as np
from mathutils import Vector
import heads, mocap as M, poses
from common import *
from men import blob

W143, W14 = ("143_25", .4, 5.0), ("14_24", 11.3, 15.2)
CAST = {  # name: (cuts, walking?, hat, coat greys, voxel)
    "shackleton_walk": ([("142_05", 2.0, 13.4)], True, "cap", (.012, .045), .017),
    "crean_walk": ([("142_15", 2.2, 11.8)], True, "hood", (.010, .035), .017),
    "worsley_walk": ([("91_13", 3.0, 11.2)], True, None, (.02, .06), .03),
    "wave_a": ([("91_13", 0, 1.4), ("143_25", 2.6, 5.0, False, "Left"), ("143_25", 2.7, 4.6, False, "Left"), ("142_05", 0, 1.6), ("143_25", .8, 3.6, False, "Right"), ("142_15", 0, 1.8), ("143_25", 2.6, 5.0, False, "Left"), ("91_13", 0, 2.4)], False, "hood", (.010, .035), .024),
    "wave_b": ([("14_24", 11.3, 14.2, False, "Left"), ("14_24", 11.8, 15.0, False, "Left"), ("142_15", 0, 1.6), ("14_24", 11.5, 15.0, True, "Right"), ("91_13", 0, 2.4, True), ("14_24", 11.3, 13.8, True, "Right")], False, None, (.02, .06), .024),
    "wave_c": ([("142_15", 0, 1.8), ("141_16", 0, 1.8), ("141_16", .55, 1.8), ("141_16", .5, 1.75), ("141_16", .6, 2.4), ("142_05", 0, 1.6), W143, ("91_13", 0, 2)], False, "cap", (.035, .10), .024),
    "wave_d": ([("13_27", 19.8, 22.3, False, "Left"), ("13_27", 20.0, 22.3, False, "Left"), ("91_13", 0, 2.2), ("143_25", 2.7, 4.8, True, "Right"), ("143_25", 2.6, 5.0, True, "Right"), ("142_15", 0, 1.8), ("14_24", 11.3, 14.4, True, "Right"), ("91_13", 0, 1.8)], False, "hood", (.02, .06), .024),
    "step_down": ([("142_15", 1.4, 6.0), ("91_13", 0, 2.2), ("141_16", 0, 1.8), ("141_16", .55, 1.8), ("141_16", .5, 2.4), ("91_13", 0, 2.4)], "facing", None, (.010, .035), .024),
    "still": ([("91_13", 0, 2.6), ("142_05", 0, 1.9), ("91_13", 11.6, 14.0), ("142_15", 0, 1.9), ("91_13", 0, 2.5, True), ("142_05", 0, 1.9, True)], False, "hood", (.035, .10), .024),
}
HOLD = float(os.environ.get("HOLD", .5))                      # how firmly clothes cling to a man flinging his arms about (acts as its 4th power)
CAST.update({
    "slide_front": (lambda: poses.slide(0), False, "cap", (.022, .075), .015), "slide_own": (lambda: poses.slide(1), False, None, (.02, .06), .020), "slide_rear": (lambda: poses.slide(2), False, "hood", (.016, .055), .017),
    "row_port": (lambda: poses.row(-1, 4.0), False, "souwester", (.025, .08), .015), "row_star": (lambda: poses.row(1, 4.0), False, "cap", (.02, .065), .015),
    "row_port_on": (lambda: poses.row(-1, None), False, "souwester", (.025, .08), .015), "row_star_on": (lambda: poses.row(1, None), False, "cap", (.02, .065), .015), "bow": (poses.bow, False, "hood", (.022, .07), .017),
    "boss_off": (lambda: poses.cockpit(back=True), False, "hood", (.022, .07), .015), "boss_ice": (lambda: poses.cockpit(True), False, "souwester", (.022, .07), .015), "helm": (poses.helm, False, "souwester", (.022, .07), .017), "helm_wave": (poses.helm_wave, False, "souwester", (.022, .07), .017), "axe": (poses.axe, False, "hood", (.022, .07), .015),
})
ICED = ("axe", "boss_ice")                                       # their clothes are caked in frozen spray
LEAD = 36                                                        # frames easing out of the tailor's pose, thrown away


def capsules():
    """The body and clothes as fused capsules in the binding pose."""
    P, R = M.bind(); X = {n: Vector(M.BONES.fk(P, R)[0][0, i]) for n, i in M.J.items()}; v = Vector
    hip, chest, neck = X["Hips"], X["Spine1"], X["Neck1"]; trunk = []
    for k, s in ((-1, "Left"), (1, "Right")):
        trunk += [(hip + v((k * .075, .03, -.05)), X["Spine"] + v((k * .06, .015, 0)), .118, .108), (X["Spine"] + v((k * .06, .015, 0)), chest + v((k * .075, .0, .0)), .108, .118), (chest + v((k * .075, 0, .01)), X[s + "Arm"] + v((-k * .035, 0, .02)), .105, .075), (neck + v((0, -.01, .03)), X[s + "Arm"] + v((-k * .05, -.01, .045)), .062, .058)]
    trunk += [(chest, neck + v((0, 0, .06)), .10, .062)]; arms, legs, boots, mitts = [], [], [], []
    for k, s in ((-1, "Left"), (1, "Right")):
        a, e, h = X[s + "Arm"], X[s + "ForeArm"], X[s + "Hand"]; d = (h - e).normalized(); arms += [(a, e, .064, .050), (e, h, .050, .036)]
        mitts += [(h - d * .05, h + d * .02, .044, .042), (h + d * .02, h + d * .115, .046, .040), (h + d * .015 + v((0, .02, 0)), h + d * .07 + v((0, .062, 0)), .022, .018)]
        t, n, f, b = X[s + "UpLeg"], X[s + "Leg"], X[s + "Foot"], X[s + "ToeBase"]; f = f + v((0, -.01, 0)); legs += [(t + v((0, 0, -.02)), n, .096, .064), (n, f + v((0, 0, .03)), .064, .046)]
        boots += [(n.lerp(f, .42), f + v((0, 0, .02)), .070, .056), (v((f.x, f.y - .045, .046)), v((b.x, b.y - .02, .046)), .045, .046), (v((b.x, b.y - .02, .046)), v((b.x + k * .004, b.y + .058, .044)), .046, .036), (f + v((0, 0, .02)), v((b.x, b.y - .03, .058)), .054, .044)]
    return X, trunk, arms, legs, boots, mitts


# Which joint carries which stretch of body: (joint, from, to, radius)
SEGS = [("Hips", "Hips", "Spine", .16), ("Spine", "Spine", "Spine1", .16), ("Spine1", "Spine1", "Neck1", .15), ("Neck1", "Neck1", "Head", .08)] + [q for s in ("Left", "Right") for q in (
    (s + "Shoulder", s + "Shoulder", s + "Arm", .10), (s + "Arm", s + "Arm", s + "ForeArm", .065), (s + "ForeArm", s + "ForeArm", s + "Hand", .05), (s + "Hand", s + "Hand", s + "HandIndex1", .06),
    (s + "UpLeg", s + "UpLeg", s + "Leg", .09), (s + "Leg", s + "Leg", s + "Foot", .06), (s + "Foot", s + "Foot", s + "ToeBase", .05), (s + "ToeBase", s + "ToeBase", None, .045))]


def weights(V, X, only=None, power=5):
    W = []
    for j, a, b, r in SEGS:
        if only and j not in only: W.append(np.full(len(V), 1e-9)); continue
        a = np.array(X[a]); b = np.array(X[b]) if b else a + [0, .09, 0]; d = b - a; u = np.clip((V - a) @ d / (d @ d), 0, 1); W.append((np.linalg.norm(V - a - u[:, None] * d, axis=1) / r + .05) ** -power)
    W = np.array(W); W /= W.sum(0); W[W < .02] = 0; return (W / W.sum(0)).T


def verts(o):
    P = np.empty(len(o.data.vertices) * 3, "f"); o.data.vertices.foreach_get("co", P); return P.reshape(-1, 3).astype(float)


def drive(o, frames, path):
    """Make a mesh follow precomputed vertices inside Blender (PC2 point cache)."""
    with open(path, "wb") as f: f.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, frames.shape[1], 1.0, 1.0, len(frames))); f.write(frames.astype("<f4").tobytes())
    m = o.modifiers.new("move", "MESH_CACHE"); m.cache_format = "PC2"; m.filepath = path; m.frame_start = 1


def trim(o, bad):
    """Cut cloth open where bad(co) says so."""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if bad(v.co)], context="VERTS"); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS"); bm.to_mesh(o.data); bm.free()


def hems(o, neck, hem, wrists):
    """Straighten the cut edges: a round collar, flat cuffs, an even hem."""
    bm = bmesh.new(); bm.from_mesh(o.data); edge = [v for v in bm.verts if v.is_boundary]; ring = [v for v in edge if v.co.z > neck - .10 and math.hypot(v.co.x, v.co.y) < .20]
    if ring:
        A = np.array([[1, *(np.array([v.co.x, v.co.y + .005]) / max(1e-6, math.hypot(v.co.x, v.co.y + .005)))] for v in ring]); z = A @ np.linalg.lstsq(A, np.array([v.co.z for v in ring]), rcond=None)[0]
        for v, a, q in zip(ring, A, z): v.co = (a[1] * .099, a[2] * .099 - .005, q)
    for v in set(edge) - set(ring):
        if abs(v.co.x) > .3 and v.co.z > hem + .06:
            h, d = min(wrists, key=lambda w: np.linalg.norm(np.array(v.co) - w[0])); v.co = np.array(v.co) - ((np.array(v.co) - h) @ d + .005) * d
        elif v.co.z < hem + .05: v.co.z = hem
    near = {f for v in edge for f in v.link_faces}; inner = [v for v in {v for f in near for v in f.verts} if not v.is_boundary]
    for _ in range(3): bmesh.ops.smooth_vert(bm, verts=inner, factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(o.data); bm.free(); o.data.update()


def stick(m):
    """Fix a material's texture to the cloth instead of to space."""
    N = Nodes(m.node_tree); a = N.n("Attribute", attribute_name="rest").outputs["Vector"]
    for l in [l for l in m.node_tree.links if l.from_node.type == "TEX_COORD"]: m.node_tree.links.new(a, l.to_socket)


def dress(name, hat):
    """Give him his head: rigid parts, placed by the Head joint (see actors.py)."""
    k = sum(map(ord, name)); knit = material("head knit", .015, .06, .95, 120, 1, .0012, weave=260); cloth = material("head cloth", .03, .10, .6, 14, .7, .004, coat=.12, frost=.5 * (name in ICED))
    for o in heads.make(name, hat, knit, cloth, seed=k, grey=(.02, .035, .06, .10)[k % 4], long=(.8, 1.0, 1.25)[k % 3]): V = verts(o) + [0, .085, .115]; o.data.vertices.foreach_set("co", V.astype("f").ravel()); o.data.update(); o.name = "head:" + o.name
    if hat == "souwester":                                       # a muffler wound twice fills the gap between hat and collar
        P, R = M.bind(); X = M.BONES.fk(P, R)[0][0]; c = X[M.J["Neck1"]] - X[M.J["Head"]] + [0, -.012, .020]; ring = lambda q, r, z, w, tip: [(Vector((c[0] + r * math.cos(a), c[1] + .004 + r * math.sin(a), c[2] + z + tip * math.sin(a + q))), Vector((c[0] + r * math.cos(a + .4), c[1] + .004 + r * math.sin(a + .4), c[2] + z + tip * math.sin(a + .4 + q))), w, w) for a in np.arange(0, 6.3, .4)]
        o = blob(ring(k, .088, .018, .040, .012) + ring(k + 2, .078, .072, .034, .014), "head:muffler", .009, 4); o.data.materials.append(material("muffler", .035, .11, .95, 60, 1, .003, weave=150, frost=.35 * (name in ICED))); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))


def rehead(name):
    """Swap the head of a man already built, without simulating him again."""
    p = os.path.abspath(os.path.join(HERE, "../renders/actors", name)); bpy.ops.wm.open_mainfile(filepath=p + ".blend")
    for o in list(bpy.data.objects):
        if o.name.split(".")[0] not in ("coat", "trousers", "boots", "mitts", "scarf"): bpy.data.objects.remove(o)
    dress(name, CAST[name][2]); d = dict(np.load(p + ".npz")); np.savez(p + ".npz", **{k: v for k, v in d.items() if not k.startswith("v:") or k[2:] in ("coat", "trousers", "boots", "mitts", "scarf")}); bpy.ops.wm.save_as_mainfile(filepath=p + ".blend", compress=True); print("ACTOR", name, "new head", flush=True)


def build(name):
    cuts, walk, hat, grey, voxel = CAST[name]; t0 = time.time(); out = os.path.abspath(os.environ.get("OUT", os.path.join(HERE, "../renders/actors"))); os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = 24
    mats = {"wool": material("knit", .02, .06, .95, 30, 1, .006, weave=90), "boot": material("boot", .015, .05, .85, 9, .7, .006), 
            "oilskin": material("coat " + name, *grey, .92, 9, .8, .006, weave=70, frost=.55 * (name in ICED)), "trousers": material("trousers", .012, .05, .93, 11, .8, .006, weave=60, frost=.45 * (name in ICED))}
    for m in mats.values(): stick(m)
    X, trunk, arms, legs, boots, mitts = capsules(); fat = lambda segs, p: [(a, b, ra + p, rb + p) for a, b, ra, rb in segs]
    P0, R0 = M.bind(); P, R = cuts() if callable(cuts) else M.settle(*M.splice(cuts), walk); n = int(os.environ.get("LIMIT", len(P))); P, R = P[:n], R[:n]
    # Ease from the binding pose into the first frame, then play.
    k = np.clip(np.arange(LEAD) / (LEAD - 8), 0, 1); k = k * k * (3 - 2 * k); R_ = np.concatenate([M.blend(np.repeat(R0, LEAD, 0), np.repeat(R[:1], LEAD, 0), k), R]); P_ = np.concatenate([P0 * (1 - k[:, None]) + P[:1] * k[:, None], P])
    Xb, Gb = M.BONES.fk(P0, R0); Xa, Ga = M.BONES.fk(P_, R_); T = Ga @ np.swapaxes(Gb, -1, -2); js = [M.J[s[0]] for s in SEGS]

    def skin(V, W):
        """Linear blend skinning, a block of frames at a time."""
        F = np.zeros((len(T), len(V), 3))
        for i, j in enumerate(js):
            idx = np.flatnonzero(W[:, i])
            if len(idx): F[:, idx] += W[idx, i][None, :, None] * (np.einsum("fab,vb->fva", T[:, j], V[idx] - Xb[0, j]) + Xa[:, None, j])
        return F
    parts = {}; tmp = os.path.join(out, name)
    body = blob(trunk + arms + legs, "body", .026, 5); drive(body, skin(verts(body), weights(verts(body), X)), tmp + "_body.pc2")
    c = body.modifiers.new("c", "COLLISION"); body.collision.thickness_outer = .010; body.collision.cloth_friction = 14
    waist, hem = X["Hips"].z + .06, X["Hips"].z - .24; coat_pad = .046
    skirt = [(Vector((k * .085, .025, waist)), Vector((k * .10, .035, hem - .03)), .150, .172) for k in (-1, 1)]
    wrist = {s: (np.array(X[s + "Hand"]), np.array((X[s + "Hand"] - X[s + "ForeArm"]).normalized())) for s in ("Left", "Right")}
    coat = blob(fat(trunk + arms, coat_pad) + skirt, "coat", voxel, 3); trim(coat, lambda q: q.z < hem and abs(q.x) < .33 or math.hypot(q.x, q.y + .005) < .098 and q.z > X["Neck1"].z - .02 or any((np.array(q) - h) @ d > -.005 and abs(q.x) > .3 for h, d in wrist.values())); hems(coat, X["Neck1"].z, hem, list(wrist.values())); coat.data.materials.append(mats["oilskin"])
    boot = {s: X[s + "Leg"].lerp(X[s + "Foot"], .60).z for s in ("Left", "Right")}
    slacks = blob(fat(legs, .020) + [(a, b, ra + .008, rb + .008) for a, b, ra, rb in trunk if a.z < waist], "trousers", voxel, 3); trim(slacks, lambda q: q.z < boot["Left"] or q.z > waist + .05); slacks.data.materials.append(mats["trousers"])
    seated = name.startswith(("slide", "row", "helm", "axe")); legs_only = {"Hips", "Spine", "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg"}; top = {s[0] for s in SEGS if not any(w in s[0] for w in ("Leg", "Foot", "Toe"))} | ({"LeftUpLeg", "RightUpLeg"} if seated else set())
    for o, hold, only in ((coat, lambda V: np.maximum.reduce([smooth(.150, .105, np.hypot(V[:, 0], V[:, 1] + .005)) * (V[:, 2] > X["Neck1"].z - .04), *[smooth(-.05, -.02, (V - h) @ d) * (np.abs(V[:, 0]) > .3) for h, d in wrist.values()]]), top), (slacks, lambda V: np.maximum(smooth(waist - .02, waist + .02, V[:, 2]), smooth(boot["Left"] + .05, boot["Left"] + .01, V[:, 2])), legs_only)):
        V = verts(o); drive(o, skin(V, weights(V, X, only)), tmp + f"_{o.name}.pc2"); h = np.maximum(hold(V), 0 if name.endswith("_walk") else HOLD * (1 - .35 * smooth(waist, hem, V[:, 2]) * (o is coat))); g = o.vertex_groups.new(name="pin")
        for lv in range(1, 41): g.add(np.flatnonzero(np.round(h * 40) == lv).tolist(), lv / 40, "REPLACE")
        cl = o.modifiers.new("cloth", "CLOTH"); st = cl.settings; st.quality = 9; st.mass = .30; st.air_damping = 1.5; st.vertex_group_mass = "pin"; st.shrink_min = -.03; st.tension_stiffness = st.compression_stiffness = 25; st.shear_stiffness = 9; st.bending_stiffness = .45; st.tension_damping = st.compression_damping = 8
        cl.collision_settings.collision_quality = 3; cl.collision_settings.distance_min = .006; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = len(T); parts[o.name] = []
    if name.startswith("slide"):                                  # the air tears at their clothes as they gather speed
        bpy.ops.object.effector_add(type="WIND", location=(0, 4, .6), rotation=(math.pi / 2, 0, 0)); fan = bpy.context.object.field; fan.noise = 2.5
        for f in range(1, len(T) + 1, 6): fan.strength = 26 * float(np.interp((f - LEAD) / 24, poses.T, poses.V)) ** 2 / 200; fan.keyframe_insert("strength", frame=f)
    sc.frame_start, sc.frame_end = 1, len(T)
    for f in range(1, len(T) + 1):
        sc.frame_set(f)
        if f > LEAD:
            dg = bpy.context.evaluated_depsgraph_get()
            for o in (coat, slacks): e = o.evaluated_get(dg).data; q = np.empty(len(e.vertices) * 3, "f"); e.vertices.foreach_get("co", q); parts[o.name].append(q.reshape(-1, 3))
    # Rigid-ish parts: boots, mitts, scarf and head follow the bones alone.
    b = blob(boots, "boots", .011, 5); V = verts(b); V[:, 2] = np.where(V[:, 2] < .022, .008 + .1 * V[:, 2], V[:, 2]); b.data.vertices.foreach_set("co", V.astype("f").ravel()); b.data.materials.append(mats["boot"]); h = blob(mitts, "mitts", .010, 5); h.data.materials.append(mats["wool"]); neck = X["Neck1"] + Vector((0, 0, .035))
    sf = blob([(neck + Vector((.080 * math.cos(a), .078 * math.sin(a), .012 * math.sin(3 * a))), neck + Vector((.080 * math.cos(a + .5), .078 * math.sin(a + .5), .012 * math.sin(3 * a + 1.5))), .042, .042) for a in np.arange(0, 6.3, .5)], "scarf", .012, 3); V = verts(sf); q = np.hypot(V[:, 0], V[:, 1] + .005); f = np.minimum(1, (.086 + .034 * smooth(neck.z + .015, neck.z + .055, V[:, 2])) / np.maximum(q, 1e-6)); V[:, 0] *= f; V[:, 1] = (V[:, 1] + .005) * f - .005; sf.data.vertices.foreach_set("co", V.astype("f").ravel()); sf.data.materials.append(mats["wool"])
    keep = [b, h, sf]
    for o in keep:
        V = verts(o)
        F = skin(V, weights(V, X, {"mitts": {"LeftHand", "RightHand", "LeftForeArm", "RightForeArm"}, "boots": {s + j for s in ("Left", "Right") for j in ("Leg", "Foot", "ToeBase")}, "scarf": {"Neck1", "Spine1"}}[o.name], 7))
        parts[o.name] = F[LEAD:]
    root = P * [1, 1, 0] * (0 if callable(cuts) else 1); save = {"root": root.astype("f"), "head": Xa[LEAD:, M.J["Head"]].astype("f"), "headrot": Ga[LEAD:, M.J["Head"]].astype("f"), "feet": Xa[LEAD:][:, [M.J["LeftFoot"], M.J["LeftToeBase"], M.J["RightFoot"], M.J["RightToeBase"]]].astype("f")}
    bpy.data.objects.remove(body)
    for o in [coat, slacks, *keep]:
        o.modifiers.clear(); o.vertex_groups.clear(); o.data.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", verts(o).astype("f").ravel()); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
        F = np.asarray(parts[o.name]) - root[:, None]; save["v:" + o.name] = np.clip(np.round(F * 12000), -32767, 32767).astype("<i2")
    dress(name, hat); np.savez(tmp + ".npz", **save); bpy.ops.wm.save_as_mainfile(filepath=tmp + ".blend", compress=True)
    for q in ("body", "coat", "trousers"): os.remove(f"{tmp}_{q}.pc2")
    c = np.asarray(parts["coat"]); print(f"ACTOR {name} frames {n} coat {c.shape[1]} spread {np.abs(c - root[:, None]).max():.2f} m, fastest vertex {np.linalg.norm(np.diff(c, axis=0), axis=2).max() * 24:.1f} m/s, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    todo = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(CAST)
    for name in todo:
        if name != "--heads": (rehead if "--heads" in todo else build)(name)
