"""blender -b --python blender/collisions.py -- [SCENE ...]   What goes through what:
sets the men where each scene has them, steps through the take, and lists every pair
that overlaps by more than a centimetre, how deep, and when. ACTORS=dir tests a trial build."""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from actors import Actor
from boat import aboard, spot
from caird import COCKPIT, HALF, beam, deck_z

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); bpy.context.view_layer.update()
import poses
ON = lambda *names: [(n, *spot(n)) for n in names]
SCENES = {"farewell": (12, "caird", ON("sit_port", "sit_star", "boss_off")), "ice": (12, "caird", ON("axe", "boss_ice", "helm")),
          "landfall": (12, "caird", ON("row_port", "row_star", "helm", "bow")), "wave": (16, "caird", ON("helm_wave")), "lee_shore": (20, "caird", ON("helm", "bail", "pump")), "slide": (11, None, [(n, (0, y), 0, 0) for n, y in zip(("slide_front", "slide_own", "slide_rear"), poses.SLED)])}
SKIP = ("tiller", "furled sail", "gasket", "coil", "lifeline", "lashing", "col", "deck", "hull", "bulkhead", "side", "mizzen stay", "floor", "batten", "ridge", "gunwale")      # the deck is measured apart; the rest is out of reach

OUTWARD = [Vector(v).normalized() for v in ((.90, .37, .21), (-.83, .30, .35), (.12, -.95, .28))]


def solid(o, M=None):
    """Vertices, triangles and a search tree of a closed mesh, in the boat's frame."""
    me = o.data if o.type == "MESH" else bpy.data.meshes.new_from_object(o); me.calc_loop_triangles(); V = np.empty(len(me.vertices) * 3, "f"); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3).astype(float); F = np.empty(len(me.loop_triangles) * 3, "i"); me.loop_triangles.foreach_get("vertices", F); F = F.reshape(-1, 3)
    if M is not None: M = np.array(M); V = V @ M[:3, :3].T + M[:3, 3]
    return V, F, BVHTree.FromPolygons(V.tolist(), F.tolist()), V.min(0), V.max(0)


def depth(a, b):
    """How far vertices of a lie inside b, at most (metres)."""
    V, _, _, _, _ = a; _, _, tree, lo, hi = b; q = V[((V > lo) & (V < hi)).all(1)]; worst = 0
    for p in q[::max(1, len(q) // 600)]:
        p = Vector(p); at, n, _, d = tree.find_nearest(p)
        if d > worst and (p - at).dot(n) < 0 and d < .15:
            inside = True      # really inside? count the walls on the way out, three ways: clothes are open at the hems
            for up in OUTWARD:
                hits, o = 0, p
                for _ in range(12):
                    h, _, _, l = tree.ray_cast(o, up)
                    if h is None: break
                    hits += 1; o = h + up * 1e-4
                inside &= hits % 2 == 1
            if inside: worst = d
    return worst


def meet(a, b): return max(depth(a, b), depth(b, a)) if (a[3] < b[4]).all() and (b[3] < a[4]).all() else 0


def check(scene, every=1.0):
    T, boat, men = SCENES[scene]; root = bpy.data.objects[boat] if boat else None; wood = []; worst = {}
    if root: inv = root.matrix_world.inverted(); wood = [(o.name.split(".")[0], solid(o, inv @ o.matrix_world)) for o in root.children_recursive if o.type in ("MESH", "CURVE") and o.name.split(".")[0] not in SKIP and not any(o.name.startswith(q) or (o.parent and o.parent.name.startswith(q)) for q in ("mcnish", "crean", "shackleton"))]
    crew = [aboard(n, root) if n.startswith("helm") else Actor(n, at, turn, lift=lift, parent=root) for n, at, turn, lift in men]
    for t in np.arange(.5, T, every):
        parts = []
        for m, (n, *_) in zip(crew, men): m.set(t); bpy.context.view_layer.update(); parts.append([(o.name.split(".")[0], solid(o)) for o, _ in m.parts] + [(o.name.split(".")[0].replace("head:", ""), solid(o, o.matrix_basis)) for o in m.heads if o.name.split(".")[0] not in ("head:beard", "head:brows", "head:eyes")])
        def note(k, d):
            if d > .010 and d > worst.get(k, (0, 0))[0]: worst[k] = (d, t)
        for i, P in enumerate(parts):
            n = men[i][0]; P = dict(P); cloth = [q for q in ("coat", "trousers", "mitts", "boots") if q in P]
            if root:
                for q in cloth:
                    V = P[q][0]; out = (np.abs(V[:, 0]) > COCKPIT[0] + .04) | (V[:, 1] < COCKPIT[1] - .04) | (V[:, 1] > COCKPIT[2] + .04); on = out & (np.abs(V[:, 1]) < HALF * .97); on[on] &= np.abs(V[on, 0]) < beam(V[on, 1] / HALF)
                    if on.any(): note((n, q, "deck"), float((deck_z(V[on, 0], V[on, 1]) - V[on, 2]).max()))
                    for w, s in wood: note((n, q, w), meet(P[q], s))
            for a, b in (("mitts", "trousers"),): note((n, a, "own " + b), meet(P[a], P[b]))
            for j in range(i + 1, len(parts)):
                for q, a in parts[i]:
                    for r, b in parts[j]: note((n, q, men[j][0] + "'s " + r), meet(a, b))
    print(f"SCENE {scene}: {len(worst)} overlaps over 10 mm"); [print(f"  {k[0]:12s} {k[1]:10s} in {k[2]:24s} {d * 1000:5.0f} mm at {t:4.1f} s") for k, (d, t) in sorted(worst.items(), key=lambda q: -q[1][0])]
    for m in crew: [bpy.data.objects.remove(o) for o, _ in m.parts]; [bpy.data.objects.remove(o) for o in m.heads]


if __name__ == "__main__":
    for s in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or SCENES: check(s)
