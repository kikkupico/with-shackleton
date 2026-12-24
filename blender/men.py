"""Men in oilskins. Each is a mannequin posed by joint positions, wearing a
slack coat settled by cloth simulation so the folds are real."""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from common import *


def blob(segs, name, voxel=.02, relax=4):
    """Fuse tapered capsules (a, b, ra, rb[, flatten]) into one skin."""
    bm = bmesh.new()
    for a, b, ra, rb in segs:
        a, b = Vector(a), Vector(b)
        n = max(2, int((b - a).length / (min(ra, rb) * .3)) + 1)
        for i in range(n):
            k = i / (n - 1)
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=ra + (rb - ra) * k, matrix=Matrix.Translation(a.lerp(b, k)))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me))
    r = ob.modifiers.new("r", "REMESH"); r.mode = "VOXEL"; r.voxel_size = voxel; r.use_smooth_shade = True
    s = ob.modifiers.new("s", "SMOOTH"); s.iterations = relax; s.factor = .5
    return bake(ob)


def lathe(name, prof, mat, warp=None, n=64):
    v = []
    for r, z in prof:
        for j in range(n):
            a = 2 * math.pi * j / n
            p = [r * math.sin(a), r * math.cos(a), z]  # a=0 faces +Y
            v.append(warp(p, a, r) if warp else p)
    ob = mesh(name, v, grid_faces(len(prof), n, True), mat)
    m = ob.modifiers.new("t", "SOLIDIFY"); m.thickness = .005
    ob.modifiers.new("s", "SUBSURF").render_levels = 2
    return ob


def souwester(mat):
    # Six-gore crown; the brim is short in front and long behind.
    def warp(p, a, r):
        out = max(0, r - .118)
        back = .5 - .5 * math.cos(a)
        p[0] *= .92 * (1 + .03 * abs(math.cos(3 * a))); p[1] = p[1] * 1.06 - back * out * .9
        p[2] += -out * (.35 + 1.0 * back) + .1 * out * math.sin(5 * a + 1)
        k = 15 * float(vnoise(np.array(p[0] * 14 + 9), np.array(p[1] * 14 + p[2] * 9 + 9), 5)) - 7.5
        p[0] *= 1 + .006 * k; p[1] *= 1 + .005 * k; p[2] += .0016 * k
        return p
    prof = [(.004, .098), (.04, .094), (.075, .08), (.101, .055), (.115, .024), (.118, .0), (.121, -.006), (.145, -.012), (.17, -.016), (.19, -.017)]
    return lathe("souwester", prof, mat, warp)


def make_head(name, mats, hat):
    # Head in local space (+Y is the face), then aimed.
    hb = blob([((0, -.005, .03), (0, -.01, .06), .092, .094), ((0, .03, -.05), (0, .03, .0), .062, .075), ((0, -.02, -.12), (0, 0, -.03), .06, .065)], name + " balaclava", .009, 4)
    hb.data.materials.append(mats["wool"])
    face = blob([((0, .062, -.025), (0, .06, .035), .04, .046), ((0, .1, .02), (0, .113, -.012), .011, .016), ((-.03, .08, -.012), (.03, .08, -.012), .022, .022), ((0, .078, -.07), (0, .08, -.055), .03, .035), ((-.036, .088, .047), (.036, .088, .047), .014, .014)], name + " face", .005, 4)
    face.data.materials.append(mats["skin"])
    beard = blob([((-.045, .06, -.05), (.045, .06, -.05), .034, .034), ((0, .075, -.06), (0, .075, -.1), .045, .03), ((-.025, .105, -.035), (.025, .105, -.035), .011, .011)], name + " beard", .006, 2)
    beard.data.materials.append(mats["beard"])
    head = [hb, face, beard]
    if hat == "helmet":                                           # knitted helmet with a rolled brim, deep folds at the neck, ear flaps loose
        ring = lambda z, r, th, w, n=14: [((r * math.sin(a), r * 1.08 * math.cos(a) - .015, z + w * math.sin(3 * a + z * 40)), (r * math.sin(a + .45), r * 1.08 * math.cos(a + .45) - .015, z + w * math.sin(3 * a + 1.35 + z * 40)), th, th) for a in np.arange(0, 6.28, .45)]
        o = blob([((0, -.02, .05), (0, -.03, .085), .108, .092)] + ring(.035, .092, .030, .006) + ring(-.085, .088, .036, .010) + ring(-.135, .105, .042, .014) + ring(-.18, .13, .045, .012), name + " helmet", .009, 2)
        o.data.materials.append(mats["knit helmet"]); head.append(o)
    if hat == "cap":                                              # knitted cap pulled down, brim rolled
        rim = [((.098 * math.sin(a), .104 * math.cos(a) - .012, .045 + .006 * math.sin(3 * a)), (.098 * math.sin(a + .45), .104 * math.cos(a + .45) - .012, .045 + .006 * math.sin(3 * a + 1.35)), .020, .020) for a in np.arange(0, 6.28, .45)]
        o = blob([((0, -.015, .06), (0, -.03, .10), .102, .080)] + rim, name + " cap", .009, 2); o.data.materials.append(mats["knit helmet"]); head.append(o)
    if hat == "hood":                                             # Burberry hood, or a balaclava rolled thick
        o = blob([((0, -.03, .035), (0, -.02, .075), .112, .108), ((0, -.05, -.09), (0, -.035, .02), .10, .112)], name + " hood", .011, 3)
        o.data.materials.append(mats["oilskin"]); head.append(o)
    if hat == "souwester":
        h = souwester(mats["oilskin"]); h.location = (0, -.005, .058); h.rotation_euler = (-.12, 0, 0); head.append(h)
    return head


def man(name, j, mats, hat="souwester", look=(0, 1, 0), nod=0.0, slack=-.2, jacket=False):
    """j: joint positions: pelvis, chest, neck, head, and per side
    sh/el/ha (shoulder, elbow, hand) and hip/kn/ft, suffixed L and R."""
    J = {k: Vector(v) for k, v in j.items()}
    trunk = [(J["pelvis"], J["chest"], .165, .175), (J["chest"], J["neck"], .165, .085)]
    limbs, arms, hands, boots = [], [], [], []
    for s in "LR":
        trunk += [(J["chest"].lerp(J["neck"], .5), J["sh" + s], .12, .09)]
        arms += [(J["sh" + s], J["el" + s], .072, .054), (J["el" + s], J["ha" + s], .054, .040)]
        limbs += [(J["pelvis"].lerp(J["hip" + s], .6), J["kn" + s], .115, .08), (J["kn" + s], J["ft" + s], .076, .062)]
        d = (J["ha" + s] - J["el" + s]).normalized()
        hands += [(J["ha" + s] + d * .03, J["ha" + s] + d * .10, .040, .036)]
        side = d.cross(Vector((0, 0, 1))).normalized() * (.045 if s == "L" else -.045)
        hands += [(J["ha" + s] + d * .03, J["ha" + s] + d * .08 + side, .025, .02)]
        fwd = Vector((look[0], look[1], 0)).normalized()
        boots += [(J["kn" + s].lerp(J["ft" + s], .45), J["ft" + s], .088, .078), (J["ft" + s], J["ft" + s] + fwd * .15 + Vector((0, 0, -.02)), .07, .055)]
    limbs = arms + limbs
    body = blob(trunk + limbs, name + " body", .025)
    body.data.materials.append(mats["oilskin"])
    parts = [body]

    # Slack oilskin suit over the mannequin.
    # Or a jacket hanging open at the hips, with the legs as trousers.
    wear, pad = (trunk + arms, .022) if jacket else (trunk + limbs, .031)
    if jacket:
        wear = wear + [(J["pelvis"] + Vector((0, 0, .06)), J["pelvis"] - Vector((0, 0, .13)), .165, .19)]
    coat = blob([(a, b, ra + pad, rb + pad) for a, b, ra, rb in wear], name + " coat", .019, 3)
    coat.data.materials.append(mats["oilskin"])
    g = coat.vertex_groups.new(name="pin")
    ends = [J["neck"]] + [J[k + s] for k in ("ha", "ft") for s in "LR"]
    g.add([v.index for v in coat.data.vertices if min((v.co - e).length for e in ends) < .085], 1, "REPLACE")
    body.modifiers.new("c", "COLLISION"); body.collision.thickness_outer = .008; body.collision.cloth_friction = 12
    cl = coat.modifiers.new("cloth", "CLOTH"); st = cl.settings
    st.quality = 6; st.mass = .35; st.vertex_group_mass = "pin"; st.shrink_min = slack
    st.tension_stiffness = st.compression_stiffness = 30; st.shear_stiffness = 12; st.bending_stiffness = .7
    cl.collision_settings.distance_min = .006
    simulate(34)
    bake(coat); body.modifiers.clear()
    sm = coat.modifiers.new("s", "SUBSURF"); sm.levels = 0; sm.render_levels = 1
    parts.append(coat)

    m = blob(hands, name + " mitts", .009, 5); m.data.materials.append(mats["wool"]); parts.append(m)
    b = blob(boots, name + " boots", .012, 5); b.data.materials.append(mats["boot"]); parts.append(b)
    # Belt of rope at the waist would be hidden by the coat; collar and scarf instead.
    c = blob([(J["neck"] + Vector((.075 * math.cos(a), .07 * math.sin(a), .012 * math.sin(3 * a))), J["neck"] + Vector((.075 * math.cos(a + .5), .07 * math.sin(a + .5), .012 * math.sin(3 * a + 1.5))), .042, .042) for a in np.arange(0, 6.3, .5)], name + " scarf", .011, 3)
    c.data.materials.append(mats["wool"]); parts.append(c)

    head = make_head(name, mats, hat)
    e = link(bpy.data.objects.new(name + " head", None)); e.location = J["head"]
    e.rotation_euler = (-nod, 0, math.atan2(-look[0], look[1]))
    for o in head: o.parent = e
    parts.append(e)
    root = link(bpy.data.objects.new(name, None))
    for o in parts: o.parent = root
    rig(name, root, J, [o for o in parts if o is not e], e)
    return root


CHAIN = [("hips", "pelvis", "chest", None, .17), ("chest", "chest", "neck", "hips", .17), ("head", "neck", "head", "chest", .09)] + [
    b for s in "LR" for b in (("arm" + s, "sh" + s, "el" + s, "chest", .085), ("fore" + s, "el" + s, "ha" + s, "arm" + s, .07),
                              ("thigh" + s, "hip" + s, "kn" + s, "hips", .11), ("shin" + s, "kn" + s, "ft" + s, "thigh" + s, .085))]


def rig(name, root, J, skins, head):
    """Skeleton with hands and feet pulled to targets, so they stay planted
    on the boat or the ground while the body moves. See act.py."""
    ad = bpy.data.armatures.new(name + " rig"); arm = link(bpy.data.objects.new(name + " rig", ad), root)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for b, a, c, up, _ in CHAIN:
        eb = ad.edit_bones.new(b); eb.head, eb.tail = J[a], J[c]
        if up: eb.parent = ad.edit_bones[up]
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in skins:
        n = len(o.data.vertices); P = np.empty(n * 3, "f"); o.data.vertices.foreach_get("co", P); P = P.reshape(-1, 3); W = []
        for b, a, c, _, r in CHAIN:                              # closeness to each limb, in limb radii
            a, c = np.array(J[a]), np.array(J[c]); d = c - a; u = np.clip((P - a) @ d / (d @ d), 0, 1); W.append((np.linalg.norm(P - a - u[:, None] * d, axis=1) / r + .05) ** -5)
        W = np.array(W); W /= W.sum(0); W[W < .03] = 0; W /= W.sum(0)
        for k, (b, *_) in enumerate(CHAIN):
            idx = np.flatnonzero(W[k]); g = o.vertex_groups.new(name=b); q = np.round(W[k][idx] * 40).astype(int)
            for lv in np.unique(q): g.add(idx[q == lv].tolist(), lv / 40, "REPLACE")
        m = o.modifiers.new("rig", "ARMATURE"); m.object = arm; o.modifiers.move(len(o.modifiers) - 1, 0)
    bpy.context.view_layer.update(); keep = head.matrix_world.copy()
    head.parent = arm; head.parent_type = "BONE"; head.parent_bone = "head"; bpy.context.view_layer.update(); head.matrix_world = keep
    for s in "LR":
        for limb, j in (("fore", "ha"), ("shin", "ft")):
            t = link(bpy.data.objects.new(f"{name} {j}{s}", None), root); t.location = J[j + s]; t["rest"] = tuple(J[j + s]); t["joint"] = j + s
            c = arm.pose.bones[limb + s].constraints.new("IK"); c.target = t; c.chain_count = 2; c.use_stretch = False


def build(root):
    from caird import deck_z
    mats = {
        "oilskin": material("oilskin", .03, .10, .6, 4, .7, .009, coat=.12),
        "wool": material("wool", .05, .13, .95, 30, 1, .006, weave=90),
        "boot": material("boot", .02, .05, .45, 6, .3, .003),
        "skin": material("skin", .16, .3, .55, 14, .5, .002),
        "beard": material("beard", .02, .1, .9, 60, 1, .008, (1, 1, .25)),
    }
    out = []
    # Shackleton, standing in the cockpit ahead and to the right, gripping the coaming.
    out.append(man("shackleton", dict(
        pelvis=(.33, -1.2, .68), chest=(.31, -1.1, 1.06), neck=(.30, -1.05, 1.31), head=(.30, -1.02, 1.46),
        shL=(.11, -1.05, 1.21), elL=(-.03, -.83, 1.0), haL=(-.06, -.62, .97),
        shR=(.50, -1.09, 1.21), elR=(.68, -.98, .98), haR=(.70, -.75, .9),
        hipL=(.24, -1.2, .62), knL=(.22, -1.1, .25), ftL=(.22, -1.2, -.1),
        hipR=(.43, -1.2, .62), knR=(.43, -1.08, .25), ftR=(.43, -1.25, -.1)), mats, look=(-.25, 1, 0), nod=-.12))
    # Crean, kneeling on deck to port, arms round the mainmast.
    z = float(deck_z(-.35, .55))
    out.append(man("crean", dict(
        pelvis=(-.32, .52, z + .42), chest=(-.27, .68, z + .78), neck=(-.23, .76, z + 1.0), head=(-.22, .8, z + 1.14),
        shL=(-.43, .74, z + .9), elL=(-.42, 1.0, z + .78), haL=(-.12, 1.14, z + .82),
        shR=(-.06, .70, z + .92), elR=(.13, .86, z + .78), haR=(.07, 1.08, z + .68),
        hipL=(-.42, .5, z + .38), knL=(-.5, .72, z + .1), ftL=(-.52, .28, z + .09),
        hipR=(-.22, .5, z + .38), knR=(-.2, .72, z + .12), ftR=(-.2, .27, z + .11)), mats, look=(.1, 1, 0), nod=-.2))
    # McNish, behind the viewer on the stern deck, head down, hand on the tiller.
    out.append(man("mcnish", dict(
        pelvis=(-.2, -2.78, 1.0), chest=(-.17, -2.66, 1.34), neck=(-.15, -2.56, 1.56), head=(-.14, -2.5, 1.68),
        shL=(-.36, -2.62, 1.46), elL=(-.46, -2.5, 1.2), haL=(-.36, -2.28, 1.02),
        shR=(.05, -2.62, 1.46), elR=(.2, -2.66, 1.2), haR=(.1, -2.45, 1.1),
        hipL=(-.3, -2.75, .97), knL=(-.36, -2.35, .75), ftL=(-.34, -2.3, .28),
        hipR=(-.1, -2.75, .97), knR=(-.08, -2.35, .72), ftR=(-.1, -2.3, .28)), mats, look=(.05, 1, 0), nod=.1))
    for m in out: m.parent = root
    return out
