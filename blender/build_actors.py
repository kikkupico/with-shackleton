"""blender -b --python blender/build_actors.py -- NAME   One man moved by motion
capture, his clothes simulated as cloth -> renders/actors/NAME.blend and .npz
(every frame's vertices, so shots can render in any order). See actors.py."""
import sys, os, math, struct, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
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
CAST.update({  # the farewell, arms high
    "hail_a": (lambda: poses.hail([("14_24", 11.6, 15.2, False, "Left"), ("13_27", 19.9, 22.3, False, "Left"), ("14_24", 11.8, 15.1, False, "Left"), ("143_25", 1.0, 4.4, True, "Left"), ("13_27", 19.9, 22.2, False, "Left"), ("14_24", 11.6, 15.0, False, "Left")]), False, "cap", (.010, .035), .024),
    "hail_b": (lambda: poses.hail([("143_25", 1.0, 4.5, False, "Right"), ("143_25", 1.4, 4.4, False, "Right"), ("13_27", 19.9, 22.3, True, "Right"), ("91_13", 0, 1.3), ("143_25", 1.0, 4.5, False, "Right"), ("14_24", 11.7, 15.0, True, "Right")]), False, "hood", (.016, .05), .024),
    "hail_c": (lambda: poses.hail([("13_27", 19.9, 22.3), ("14_24", 13.2, 15.2), ("13_27", 19.9, 22.2, True), ("14_24", 13.2, 15.2, True), ("13_27", 20.0, 22.3), ("91_13", 0, 1.4), ("13_27", 19.9, 22.3, True), ("14_24", 13.2, 15.0)]), False, "helmet", (.012, .04), .024),
})
CAST["beside"] = (poses.beside, False, None, (.022, .07), .015)    # Shackleton, the first night out
CAST["hoist"] = (poses.hoist, False, "cap", (.022, .07), .015)    # at the farewell, putting up the sail
CAST.update({  # under the canvas, with the stove between them
    "mess_crean": (lambda: poses.mess(0), False, "helmet", (.016, .055), .015), "mess_worsley": (lambda: poses.mess(1), False, "cap", (.02, .065), .015),
    "pump": (poses.pump, False, "hood", (.030, .09), .015),
    "bail": (poses.bail, False, "hood", (.022, .07), .015),
})
HOLD = .15                                                       # how firmly clothes cling (acts as its 4th power): loose on men sitting, firmer on men walking or flinging their arms about
CAST.update({
    "slide_front": (lambda: poses.slide(0), False, "cap", (.022, .075), .013), "slide_own": (lambda: poses.slide(1), False, None, (.02, .06), .020), "slide_rear": (lambda: poses.slide(2), False, "hood", (.016, .055), .017),
    "row_port": (lambda: poses.row(-1, 4.0), False, "helmet", (.025, .08), .013), "row_star": (lambda: poses.row(1, 4.0), False, "cap", (.02, .065), .013),
    "sit_port": (lambda: poses.sit(-1), False, "helmet", (.025, .08), .013), "sit_star": (lambda: poses.sit(1), False, "cap", (.02, .065), .013), "bow": (poses.bow, False, "hood", (.022, .07), .017),
    "boss_off": (lambda: poses.cockpit(back=True), False, "hood", (.022, .07), .015), "boss_ice": (lambda: poses.cockpit(True), False, "hood", (.022, .07), .015), "helm": (poses.helm, False, "helmet", (.025, .085), .013), "helm_off": (lambda: poses.helm(1104, True), False, "helmet", (.025, .085), .013), "helm_wave": (poses.helm_wave, False, "helmet", (.022, .07), .013), "axe": (poses.axe, False, "hood", (.022, .07), .015),
    "drink_boss": (lambda: poses.drink(0), False, "hood", (.022, .07), .015), "drink_crean": (lambda: poses.drink(1), False, "helmet", (.016, .055), .015), "haul": (poses.haul, False, "cap", (.02, .065), .017), "slump": (poses.slump, False, "helmet", (.025, .085), .015),
})
SLACK = float(os.environ.get("SLACK", .16))                      # how much more cloth than the cut needs: this is what falls into folds
ICED = ("axe", "boss_ice")                                       # their clothes are caked in frozen spray
LEAD = 52                                                        # frames easing out of the tailor's pose, thrown away


def capsules():
    """The body and clothes as fused capsules in the binding pose."""
    P, R = M.bind(); X = {n: Vector(M.BONES.fk(P, R)[0][0, i]) for n, i in M.J.items()}; v = Vector
    hip, chest, neck = X["Hips"], X["Spine1"], X["Neck1"]; trunk = []
    for k, s in ((-1, "Left"), (1, "Right")):
        trunk += [(hip + v((k * .075, .03, -.05)), X["Spine"] + v((k * .06, .015, 0)), .118, .108), (X["Spine"] + v((k * .06, .015, 0)), chest + v((k * .075, .0, .0)), .108, .118), (chest + v((k * .075, 0, .01)), X[s + "Arm"] + v((-k * .045, 0, .0)), .100, .058), (neck + v((0, -.01, .03)), X[s + "Arm"] + v((-k * .06, -.01, .020)), .062, .044)]
    trunk += [(chest, neck + v((0, 0, .06)), .10, .062)]; arms, legs, boots, mitts = [], [], [], []
    for k, s in ((-1, "Left"), (1, "Right")):
        a, e, h = X[s + "Arm"], X[s + "ForeArm"], X[s + "Hand"]; d = (h - e).normalized(); arms += [(a + v((-k * .015, 0, -.012)), e, .048, .040), (e, h, .040, .032)]
        mitts += [(h - d * .085, h - d * .075, .071, .071), (h - d * .085, h - d * .01, .069, .056), (h - d * .02, h + d * .02, .054, .044), (h + d * .02, h + d * .115, .046, .040), (h + d * .015 + v((0, .02, 0)), h + d * .07 + v((0, .062, 0)), .022, .018)]
        t, n, f, b = X[s + "UpLeg"], X[s + "Leg"], X[s + "Foot"], X[s + "ToeBase"]; f = f + v((0, -.01, 0)); legs += [(t + v((0, 0, -.02)), n, .096, .064), (n, f + v((0, 0, .03)), .064, .046)]
        boots += [(n.lerp(f, .42), f + v((0, 0, .02)), .070, .056), (v((f.x, f.y - .045, .046)), v((b.x, b.y - .02, .046)), .045, .046), (v((b.x, b.y - .02, .046)), v((b.x + k * .004, b.y + .058, .044)), .046, .036), (f + v((0, 0, .02)), v((b.x, b.y - .03, .058)), .054, .044)]
    return X, trunk, arms, legs, boots, mitts


def smock(X, waist, hem):
    """A windproof blouse as in Hurley's photographs: it hangs from sloping shoulders as one
    loose barrel, with wide straight sleeves, and shows nothing of the body inside."""
    v = Vector; chest, neck, hip = X["Spine1"], X["Neck1"], X["Hips"]; S = [(hip + v((0, .03, -.04)), chest, .176, .172), (chest, neck + v((0, 0, -.05)), .172, .118), (neck + v((0, 0, -.05)), neck + v((0, 0, .06)), .118, .104)]
    for k, s in ((-1, "Left"), (1, "Right")):
        a, e, h = X[s + "Arm"], X[s + "ForeArm"], X[s + "Hand"]; S += [(hip + v((k * .070, .03, -.04)), chest + v((k * .070, 0, 0)), .160, .158), (chest + v((k * .070, 0, 0)), a + v((-k * .070, 0, -.055)), .158, .100), (neck + v((0, -.005, -.010)), a + v((-k * .045, -.005, -.030)), .096, .066), (a + v((-k * .045, 0, -.030)), a.lerp(e, .5), .072, .074), (a.lerp(e, .5), e, .074, .077), (e, h - (h - e) * .30, .077, .064), (h - (h - e) * .30, h, .064, .046)]
        S.append((v((k * .080, .025, waist)), v((k * .095, .035, hem - .03)), .160, .180))
    return S


# Which joint carries which stretch of body: (joint, from, to, radius)
SEGS = [("Hips", "Hips", "Spine", .16), ("Spine", "Spine", "Spine1", .16), ("Spine1", "Spine1", "Neck1", .15), ("Neck1", "Neck1", "Head", .08)] + [q for s in ("Left", "Right") for q in (
    (s + "Shoulder", s + "Shoulder", s + "Arm", .10), (s + "Arm", s + "Arm", s + "ForeArm", .065), (s + "ForeArm", s + "ForeArm", s + "Hand", .05), (s + "Hand", s + "Hand", s + "HandIndex1", .06),
    (s + "UpLeg", s + "UpLeg", s + "Leg", .09), (s + "Leg", s + "Leg", s + "Foot", .06), (s + "Foot", s + "Foot", s + "ToeBase", .05), (s + "ToeBase", s + "ToeBase", None, .045))]


HINGES = [(s + a, s + b) for s in ("Left", "Right") for a, b in (("Arm", "ForeArm"), ("UpLeg", "Leg"))]


def weights(V, X, only=None, power=5):
    W = []
    for j, a, b, r in SEGS:
        if only and j not in only: W.append(np.full(len(V), 1e-9)); continue
        a = np.array(X[a]); b = np.array(X[b]) if b else a + [0, .09, 0]; d = b - a; u = np.clip((V - a) @ d / (d @ d), 0, 1); W.append((np.linalg.norm(V - a - u[:, None] * d, axis=1) / r + .05) ** -power)
    W = np.array(W); W /= W.sum(0); at = [q[0] for q in SEGS]
    for a, b in HINGES:                                          # bend exactly at the knee and the elbow, not where the thinner bone takes over
        if only and not {a, b} <= set(only): continue
        i, j = at.index(a), at.index(b); c = SEGS[j][2]; d = np.array((X[b] - X[a]).normalized() + (X[c] - X[b]).normalized()); k = smooth(-.065, .065, (V - np.array(X[b])) @ d / np.linalg.norm(d)); m = W[i] + W[j]; W[i], W[j] = m * (1 - k), m * k
    W[W < .02] = 0; return (W / W.sum(0)).T


ABOARD = ("helm", "boss", "row", "sit", "bow", "axe", "bail", "pump"); WOOD = ("deck", "coaming", "thwart", "mainmast", "mizzen", "post")


def boat_round(name, parts=WOOD):
    """The Caird's deck, coaming and spars as this man meets them, in his own frame."""
    from boat import spot
    (x, y), turn, lift = spot(name)
    with bpy.data.libraries.load(os.path.join(HERE, "../renders/assets.blend")) as (src, dst): dst.objects = [n for n in src.objects if n.split(".")[0] in parts]
    c, s = math.cos(turn), math.sin(turn); back = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]); V, F = [], []
    for o in dst.objects:
        link(o); m = np.array(o.matrix_basis); me = o.data if o.type == "MESH" else bpy.data.meshes.new_from_object(o); P = np.empty(len(me.vertices) * 3, "f"); me.vertices.foreach_get("co", P); P = P.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]; n = sum(map(len, V)); V.append((P - [x, y, lift]) @ back.T); F += [tuple(n + i for i in p.vertices) for p in me.polygons]
    for o in dst.objects: bpy.data.objects.remove(o)
    return mesh("boat", np.concatenate(V), F, None)


def shore_under(name):
    """What a man on the beach kneels or sits on: level stones, or a boulder."""
    if name.startswith("drink"): return mesh("boat", [(-2, -2, .012), (2, -2, .012), (2, 2, .012), (-2, 2, .012)], [(0, 1, 2, 3)], None)
    V, F = boulder(); return mesh("boat", V, F, None)


def boulder(m=28, n=14):
    """Vincent's seat, in his own frame: worn round, nearly flat on top. The shot uses it too."""
    a, b = np.meshgrid(np.linspace(0, 2 * math.pi, m, endpoint=False), np.linspace(-math.pi / 2, math.pi / 2, n), indexing="ij"); c = np.cos(b); lump = 1 + .10 * np.sin(2 * a + 1) * c + .05 * np.sin(5 * a) * c
    x, y, z = .36 * np.cos(a) * c ** .6 * lump, -.06 + .30 * np.sin(a) * c ** .6 * lump, poses.SEAT - .30 + .30 * np.sign(np.sin(b)) * np.abs(np.sin(b)) ** .55; return np.stack([x, y, z], -1).reshape(-1, 3), [(i * n + j, (i + 1) % m * n + j, (i + 1) % m * n + j + 1, i * n + j + 1) for i in range(m) for j in range(n - 1)]


def arrive(o, way):
    """A solid thing the cloth meets only once he has taken up his pose."""
    m = o.modifiers.new("c", "COLLISION"); o.collision.thickness_outer = .008; o.collision.cloth_friction = 10
    for f, k in ((1, 1), (LEAD - 22, 1), (LEAD - 6, 0)): o.location = Vector(way) * k; o.keyframe_insert("location", frame=f)


def tuck(P, idx, tree, gap, reach, inward=True):
    """Put the points idx of P back on the right side of a surface: under it, or clear of it."""
    for i in idx:
        p, n, _, d = tree.find_nearest(Vector(P[i]), reach)
        if p is None: continue
        h = (Vector(P[i]) - p).dot(n)
        if inward and h > -gap: P[i] = p - n * gap
        elif not inward and h < gap: P[i] = p + n * gap


def settle(name, parts, polys, rest, hem, neck):
    """Layer by layer, every frame: cloth on top of the deck, hands clear of the clothes,
    trousers and muffler under the smock."""
    from boat import spot
    from caird import COCKPIT, HALF, beam, deck_z
    coat, slacks, scarf = parts["coat"], parts["trousers"], parts["scarf"]; under = np.flatnonzero(rest["trousers"][:, 2] > hem + .015); shin = np.flatnonzero(rest["trousers"][:, 2] < rest["trousers"][:, 2].min() + .22); body = np.flatnonzero(np.abs(rest["coat"][:, 0]) < .30); low = np.flatnonzero(rest["scarf"][:, 2] < neck + .012); at = spot(name) if name.startswith(ABOARD) else None
    for f in range(len(coat)):
        if at:
            (x, y), turn, lift = at; c, s = math.cos(turn), math.sin(turn)
            for P in (coat[f], slacks[f]):
                X, Y = x + c * P[:, 0] - s * P[:, 1], y + s * P[:, 0] + c * P[:, 1]; on = ((np.abs(X) > COCKPIT[0] + .02) | (Y < COCKPIT[1] - .02) | (Y > COCKPIT[2] + .02)) & (np.abs(Y) < HALF * .97); on[on] &= np.abs(X[on]) < beam(Y[on] / HALF); top = deck_z(X[on], Y[on]) - lift + .006; P[on, 2] = np.maximum(P[on, 2], top)
        m = BVHTree.FromPolygons(parts["mitts"][f].tolist(), polys["mitts"]); lo, hi = parts["mitts"][f].min(0) - .01, parts["mitts"][f].max(0) + .01
        for P, idx in ((coat[f], body), (slacks[f], np.arange(slacks.shape[1]))): tuck(P, idx[((P[idx] > lo) & (P[idx] < hi)).all(1)], m, .004, .09, False)
        tuck(slacks[f], shin, BVHTree.FromPolygons(parts["boots"][f].tolist(), polys["boots"]), .006, .06, False)
        b = BVHTree.FromPolygons(coat[f].tolist(), polys["coat"]); tuck(slacks[f], under, b, .006, .07); tuck(scarf[f], low, b, .005, .05)




def skinned(V, W, T, X, X0):
    """Move the points V with the bones: weights W, rotations T from the binding pose, joints
    at X, once at X0. Where two bones share a point at a knee or an elbow, it goes with a third
    in between, turned half as far, so a sharp bend keeps its bulk instead of folding flat."""
    F = np.zeros((len(T), len(V), 3)); W = W.copy(); at = [s[0] for s in SEGS]; go = [(W, i, T[:, M.J[n]], M.J[n]) for i, n in enumerate(at)]; H = np.zeros((len(V), len(HINGES)))
    for h, (a, b) in enumerate(HINGES): i, j = at.index(a), at.index(b); m = np.minimum(W[:, i], W[:, j]); W[:, i] -= m; W[:, j] -= m; H[:, h] = 2 * m; go.append((H, h, M.blend(T[:, M.J[a]], T[:, M.J[b]], np.full(len(T), .5)), M.J[b]))
    for w, i, R, j in go:
        idx = np.flatnonzero(w[:, i])
        if len(idx): F[:, idx] += w[idx, i][None, :, None] * (np.einsum("fab,vb->fva", R, V[idx] - X0[0, j]) + X[:, None, j])
    return F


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
        for v, a, q in zip(ring, A, z): v.co = (a[1] * .092, a[2] * .092 - .005, q)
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
    k = sum(map(ord, name)); knit = material("head knit", (.03, .05, .02, .07)[k % 4], (.09, .14, .07, .18)[k % 4], .95, 120, 1, .0016, weave=150); cloth = material("head cloth", .03, .10, .6, 14, .7, .004, coat=.12, frost=.5 * (name in ICED))
    for o in heads.make(name, hat, knit, cloth, seed=k, grey=(.02, .035, .06, .10)[k % 4], long=(.8, 1.0, 1.25)[k % 3]): V = verts(o) + [0, .085, .115]; o.data.vertices.foreach_set("co", V.astype("f").ravel()); o.data.update(); o.name = "head:" + o.name
    if hat == "souwester" or name in ("bail", "pump"):                                       # a muffler wound twice fills the gap between hat and collar
        P, R = M.bind(); X = M.BONES.fk(P, R)[0][0]; c = X[M.J["Neck1"]] - X[M.J["Head"]] + [0, -.012, .020]; ring = lambda q, r, z, w, tip: [(Vector((c[0] + r * math.cos(a), c[1] + .004 + r * math.sin(a), c[2] + z + tip * math.sin(a + q))), Vector((c[0] + r * math.cos(a + .4), c[1] + .004 + r * math.sin(a + .4), c[2] + z + tip * math.sin(a + .4 + q))), w, w) for a in np.arange(0, 6.3, .4)]
        o = blob(ring(k, .088, .018, .040, .012) + ring(k + 2, .078, .072, .034, .014), "head:muffler", .009, 4); o.data.materials.append(material("muffler", .035, .11, .95, 60, 1, .003, weave=150, frost=.35 * (name in ICED))); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))


def rehead(name):
    """Swap the head of a man already built, without simulating him again."""
    p = os.path.abspath(os.path.join(os.environ.get("OUT", os.path.join(HERE, "../renders/actors")), name)); bpy.ops.wm.open_mainfile(filepath=p + ".blend")
    for o in list(bpy.data.objects):
        if o.name.split(".")[0] not in ("coat", "trousers", "boots", "mitts", "scarf"): bpy.data.objects.remove(o)
    dress(name, CAST[name][2]); d = dict(np.load(p + ".npz")); np.savez(p + ".npz", **{k: v for k, v in d.items() if not k.startswith("v:") or k[2:] in ("coat", "trousers", "boots", "mitts", "scarf")}); bpy.ops.wm.save_as_mainfile(filepath=p + ".blend", compress=True); print("ACTOR", name, "new head", flush=True)


def bare(X):
    """Bare hands half closed on whatever they hold, as capsules in the binding pose."""
    S = []; y = Vector((0, 1, 0))
    for k, s in ((-1, "Left"), (1, "Right")):
        h = X[s + "Hand"]; d = (h - X[s + "ForeArm"]).normalized(); n = d.cross(y); n = n if n.x * k < 0 else -n; S += [(h - d * .045, h - d * .005, .024, .024)]
        for i, (o, l) in enumerate(((.031, .92), (.011, 1.0), (-.010, .95), (-.030, .76))):
            a = h + d * .012 + y * o * .55; b = h + d * .083 + y * o - n * .004; c = b + (d * .72 + n * .70) * .044 * l; e = c + (n * .95 - d * .18) * .030 * l; f = e + (n * .45 - d * .85) * .022 * l; S += [(a, b, .0185, .0135), (b, c, .0108, .0098), (c, e, .0096, .0088), (e, f, .0086, .0074)]
        a = h + d * .018 + y * .020; b = a + d * .034 + y * .030 + n * .014; c = b + d * .030 + y * .006 + n * .020; e = c + d * .016 - y * .008 + n * .018; S += [(a, b, .0175, .0140), (b, c, .0118, .0104), (c, e, .0102, .0082)]
    return S


def rehand(name):
    """Take the mittens off a man already built, without simulating him again."""
    p = os.path.abspath(os.path.join(os.environ.get("OUT", os.path.join(HERE, "../renders/actors")), name)); bpy.ops.wm.open_mainfile(filepath=p + ".blend"); d = dict(np.load(p + ".npz")); X = capsules()[0]; P0, R0 = M.bind(); Xb, Gb = M.BONES.fk(P0, R0); P, R = CAST[name][0](); P, R = P[:len(d["root"])], R[:len(d["root"])]; Xa, Ga = M.BONES.fk(P, R)
    for o in [o for o in bpy.data.objects if o.name.split(".")[0] == "mitts"]: bpy.data.objects.remove(o)
    o = blob(bare(X), "mitts", .0042, 3); V = verts(o); o.data.materials.append(material("sooty skin", .035, .17, .55, 26, .7, .0012, coat=.25)); stick(o.data.materials[0]); o.data.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", V.astype("f").ravel()); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    F = skinned(V, weights(V, X, {"LeftHand", "RightHand", "LeftForeArm", "RightForeArm"}, 7), Ga @ np.swapaxes(Gb, -1, -2), Xa, Xb) - d["root"][:, None]; d["v:mitts"] = np.clip(np.round(F * 12000), -32767, 32767).astype("<i2"); np.savez(p + ".npz", **d); bpy.ops.wm.save_as_mainfile(filepath=p + ".blend", compress=True); print("ACTOR", name, "bare hands", len(V), flush=True)


def build(name):
    cuts, walk, hat, grey, voxel = CAST[name]; HOLD_ = float(os.environ.get("HOLD", .45 if name.endswith("_walk") else .35 if name in ("wave_a", "wave_b", "wave_c", "wave_d", "still", "step_down", "hail_a", "hail_b", "hail_c") else HOLD)); t0 = time.time(); top_ = .085 + .75 * grey[1]; grey = (.36 * top_, top_); out = os.path.abspath(os.environ.get("OUT", os.path.join(HERE, "../renders/actors"))); os.makedirs(out, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = 24
    mats = {"wool": material("knit", .02, .06, .95, 30, 1, .006, weave=90), "boot": material("boot", .015, .05, .85, 9, .7, .006), 
            "oilskin": material("smock " + name, *grey, .85, 7, .5, .004, frost=.55 * (name in ICED)), "trousers": material("trousers", .025, .085, .93, 8, .6, .004, frost=.45 * (name in ICED))}
    for m in mats.values(): stick(m)
    X, trunk, arms, legs, boots, mitts = capsules(); fat = lambda segs, p: [(a, b, ra + p, rb + p) for a, b, ra, rb in segs]
    P0, R0 = M.bind(); P, R = cuts() if callable(cuts) else M.settle(*M.splice(cuts), walk); n = int(os.environ.get("LIMIT", len(P))); P, R = P[:n], R[:n]
    # Ease from the binding pose into the first frame, then play.
    k = np.clip(np.arange(LEAD) / (LEAD - 24), 0, 1); k = k * k * (3 - 2 * k); R_ = np.concatenate([M.blend(np.repeat(R0, LEAD, 0), np.repeat(R[:1], LEAD, 0), k), R]); P_ = np.concatenate([P0 * (1 - k[:, None]) + P[:1] * k[:, None], P])
    Xb, Gb = M.BONES.fk(P0, R0); Xa, Ga = M.BONES.fk(P_, R_); T = Ga @ np.swapaxes(Gb, -1, -2)

    skin = lambda V, W: skinned(V, W, T, Xa, Xb)
    parts = {}; tmp = os.path.join(out, name)
    body = blob(trunk + arms + legs, "body", .026, 5); drive(body, skin(verts(body), weights(verts(body), X)), tmp + "_body.pc2")
    c = body.modifiers.new("c", "COLLISION"); body.collision.thickness_outer = .010; body.collision.cloth_friction = 14
    if name.startswith(ABOARD): arrive(boat_round(name), (0, 0, -1.3))
    if name.startswith(("drink", "slump")): arrive(shore_under(name), (0, 0, -1.3))
    if name.startswith("mess"): arrive(mesh("boat", [(-1, -.19, .012), (1, -.19, .012), (1, 1, .012), (-1, 1, .012), (-1, -.30, 1), (1, -.30, 1)], [(0, 1, 2, 3), (1, 0, 4, 5)], None), (0, 0, -1.3))      # the box he sits on and the planks at his back
    if name.startswith("slide"):                                 # the men he is wedged between
        me_ = ("slide_front", "slide_own", "slide_rear").index(name)
        for i in range(3):
            if abs(i - me_) == 1:
                q, Q = poses.slide(i); q, Q = q[:n], Q[:n]; Xo, Go = M.BONES.fk(q, Q); To = Go @ np.swapaxes(Gb, -1, -2); o = blob(trunk + arms + legs, "neighbour", .030, 5); Vo = verts(o); Fo = skinned(Vo, weights(Vo, X), To, Xo, Xb)
                Fo += [0, poses.SLED[i] - poses.SLED[me_], 0]; drive(o, np.concatenate([np.repeat(Fo[:1], LEAD, 0), Fo]), f"{tmp}_n{i}.pc2"); arrive(o, (0, 1.4 * np.sign(me_ - i), 0))
    waist, hem = X["Hips"].z + .06, X["Hips"].z - .20; belt = X["Hips"].z + .10; mats["oilskin"]["belt"] = belt
    wrist = {s: (np.array(X[s + "Hand"]), np.array((X[s + "Hand"] - X[s + "ForeArm"]).normalized())) for s in ("Left", "Right")}
    coat = blob(smock(X, waist, hem), "coat", voxel, 10); trim(coat, lambda q: q.z < hem and abs(q.x) < .33 or math.hypot(q.x, q.y + .005) < .098 and q.z > X["Neck1"].z - .02 or any((np.array(q) - h) @ d > -.005 and abs(q.x) > .3 for h, d in wrist.values())); hems(coat, X["Neck1"].z, hem, list(wrist.values())); V = verts(coat); f = 1 - .13 * np.exp(-((V[:, 2] - belt) / .045) ** 2) * (np.abs(V[:, 0]) < .33); V[:, 0] *= f; V[:, 1] = .015 + (V[:, 1] - .015) * f; coat.data.vertices.foreach_set("co", V.astype("f").ravel()); coat.data.materials.append(mats["oilskin"])
    boot = {s: X[s + "Leg"].lerp(X[s + "Foot"], .60).z for s in ("Left", "Right")}
    slacks = blob(fat(legs, .020) + [(a, b, ra + .008, rb + .008) for a, b, ra, rb in trunk if a.z < waist], "trousers", voxel, 3); trim(slacks, lambda q: q.z < boot["Left"] or q.z > waist + .05)
    V = verts(slacks); nv = np.empty(len(V) * 3, "f"); slacks.data.vertex_normals.foreach_get("vector", nv); V -= nv.reshape(-1, 3) * .034 * smooth(hem - .16, hem - .05, V[:, 2])[:, None]; slacks.data.vertices.foreach_set("co", V.astype("f").ravel())      # drawn in where the smock covers them
    slacks.data.materials.append(mats["trousers"])
    seated = name.startswith(("slide", "row", "sit", "helm", "axe", "drink", "slump", "mess", "bail", "pump")); legs_only = {"Hips", "Spine", "LeftUpLeg", "LeftLeg", "RightUpLeg", "RightLeg"}; top = {s[0] for s in SEGS if not any(w in s[0] for w in ("Leg", "Foot", "Toe"))} | ({"LeftUpLeg", "RightUpLeg"} if seated else set())
    for o, hold, only in ((coat, lambda V: np.maximum.reduce([smooth(.150, .105, np.hypot(V[:, 0], V[:, 1] + .005)) * (V[:, 2] > X["Neck1"].z - .04), .75 * np.exp(-((V[:, 2] - belt) / .022) ** 2) * (np.abs(V[:, 0]) < .33), *[smooth(-.05, -.02, (V - h) @ d) * (np.abs(V[:, 0]) > .3) for h, d in wrist.values()]]), top), (slacks, lambda V: np.maximum(smooth(hem - .15, hem - .05, V[:, 2]), smooth(boot["Left"] + .05, boot["Left"] + .01, V[:, 2])), legs_only)):
        V = verts(o); drive(o, skin(V, weights(V, X, only)), tmp + f"_{o.name}.pc2"); h = np.maximum(hold(V), (HOLD_ if o is coat else max(HOLD_, .5)) * (1 - .35 * smooth(waist, hem, V[:, 2]) * (o is coat))); g = o.vertex_groups.new(name="pin")
        for lv in range(1, 41): g.add(np.flatnonzero(np.round(h * 40) == lv).tolist(), lv / 40, "REPLACE")
        cl = o.modifiers.new("cloth", "CLOTH"); st = cl.settings; st.quality = 9; st.mass = .30; st.air_damping = 1.5; st.vertex_group_mass = "pin"; st.shrink_min = -SLACK if o is coat else -.05; st.tension_stiffness = st.compression_stiffness = 25; st.shear_stiffness = 9; st.bending_stiffness = .12; st.tension_damping = st.compression_damping = 8
        cl.collision_settings.collision_quality = 3; cl.collision_settings.use_self_collision = o is coat; cl.collision_settings.self_distance_min = .004; cl.collision_settings.distance_min = .006; cl.point_cache.frame_start = 1; cl.point_cache.frame_end = len(T); parts[o.name] = []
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
    sf = blob([(neck + Vector((.080 * math.cos(a), .078 * math.sin(a), .012 * math.sin(3 * a))), neck + Vector((.080 * math.cos(a + .5), .078 * math.sin(a + .5), .012 * math.sin(3 * a + 1.5))), .046, .046) for a in np.arange(0, 6.3, .5)], "scarf", .012, 3); V = verts(sf); q = np.hypot(V[:, 0], V[:, 1] + .005); f = np.minimum(1, (.086 + .034 * smooth(neck.z + .015, neck.z + .055, V[:, 2])) / np.maximum(q, 1e-6)); V[:, 0] *= f; V[:, 1] = (V[:, 1] + .005) * f - .005; sf.data.vertices.foreach_set("co", V.astype("f").ravel()); sf.data.materials.append(mats["wool"])
    keep = [b, h, sf]
    for o in keep:
        V = verts(o)
        F = skin(V, weights(V, X, {"mitts": {"LeftHand", "RightHand", "LeftForeArm", "RightForeArm"}, "boots": {s + j for s in ("Left", "Right") for j in ("Leg", "Foot", "ToeBase")}, "scarf": {"Neck1", "Spine1"}}[o.name], 7))
        parts[o.name] = F[LEAD:]
    parts = {k: np.array(v, float) for k, v in parts.items()}; settle(name, parts, {o.name: [tuple(p.vertices) for p in o.data.polygons] for o in (coat, h, b)}, {o.name: verts(o) for o in (coat, slacks, sf)}, hem, X["Neck1"].z)
    root = P * [1, 1, 0] * (0 if callable(cuts) else 1); save = {"root": root.astype("f"), "head": Xa[LEAD:, M.J["Head"]].astype("f"), "headrot": Ga[LEAD:, M.J["Head"]].astype("f"), "feet": Xa[LEAD:][:, [M.J["LeftFoot"], M.J["LeftToeBase"], M.J["RightFoot"], M.J["RightToeBase"]]].astype("f")}
    for o in [o for o in bpy.data.objects if o.name.split(".")[0] in ("body", "boat", "neighbour")]: bpy.data.objects.remove(o)
    for o in [coat, slacks, *keep]:
        o.modifiers.clear(); o.vertex_groups.clear(); o.data.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", verts(o).astype("f").ravel()); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
        F = np.asarray(parts[o.name]) - root[:, None]; save["v:" + o.name] = np.clip(np.round(F * 12000), -32767, 32767).astype("<i2")
    dress(name, hat); np.savez(tmp + ".npz", **save); bpy.ops.wm.save_as_mainfile(filepath=tmp + ".blend", compress=True)
    for q in ("body", "coat", "trousers", "n0", "n1", "n2"): os.path.exists(f"{tmp}_{q}.pc2") and os.remove(f"{tmp}_{q}.pc2")
    c = np.asarray(parts["coat"]); print(f"ACTOR {name} frames {n} coat {c.shape[1]} spread {np.abs(c - root[:, None]).max():.2f} m, fastest vertex {np.linalg.norm(np.diff(c, axis=0), axis=2).max() * 24:.1f} m/s, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    todo = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(CAST)
    for name in todo:
        if not name.startswith("--"): (rehead if "--heads" in todo else rehand if "--hands" in todo else build)(name)
        if not name.startswith(("--", "mess")) or {"--heads", "--hands"} & set(todo): continue
        rehand(name)                                             # no one cooks in mittens
