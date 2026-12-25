"""blender -b --python blender/collisions_ashore.py   The landing, measured: men in boulders,
hands in clothes, boots off the ground, and stones or men in the way of your eyes."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from collisions import solid, meet
import film


def rocks(least=.14):
    """Every stone at least this wide (metres), as a body of its own."""
    out = []
    for o in bpy.data.objects:
        if o.type != "MESH" or "tone" not in o.data.attributes and o.name != "seat": continue
        V, F, _, _, _ = solid(o)
        if o.name == "seat": out.append(("seat", solid(o))); continue
        tone = np.empty(len(V), "f"); o.data.attributes["tone"].data.foreach_get("value", tone); cut = np.r_[0, np.flatnonzero(np.diff(tone)) + 1, len(V)]; which = np.searchsorted(cut, F[:, 0], "right") - 1; order = np.argsort(which, kind="stable"); F = F[order]; ends = np.searchsorted(which[order], np.arange(len(cut)))
        for i in range(len(cut) - 1):
            v = V[cut[i]:cut[i + 1]]
            if np.ptp(v[:, 0]) < least or np.hypot(v[:, 0].mean() - 3, v[:, 1].mean() - G["SEA"] - 3) > 14: continue
            f = F[ends[i]:ends[i + 1]] - cut[i]; out.append((o.name, (v, f, BVHTree.FromPolygons(v.tolist(), f.tolist()), v.min(0), v.max(0))))
    return out


def measure(A, frame):
    men, lie, you = G["men"], G["lie"], G["you"]; stones = rocks(); print(len(stones), "stones"); worst, feet, near = {}, {}, []
    def note(k, d, t):
        if d > .010 and d > worst.get(k, (0, 0))[0]: worst[k] = (d, t)
    for t in np.arange(.5, 24, 1.5):
        bodies = {}
        for n, m in men.items():
            m.set(t); bpy.context.view_layer.update(); P = {o.name.split(".")[0]: solid(o, o.matrix_world) for o, _ in m.parts}; bodies[n] = P; b = P["boots"][0]; g = b[:, 2] - lie(b[:, 0], b[:, 1]); feet.setdefault(n, []).append(g.min())
            if "mitts" in P:
                note((n, "mitts", "own trousers"), meet(P["mitts"], P["trousers"]), t)      # sleeves run into the mitts, so not the coat
            for q in P:
                if q == "body": continue
                for w, s in stones: note((n, q, w), meet(P[q], s), t)
        e = you(t)[0]; d = [((s[2].find_nearest(e)[3]), w) for w, s in stones if (np.abs((s[3] + s[4]) / 2 - np.array(e)) < 2).all()] + [(s[2].find_nearest(e)[3], f"{n}'s {q}") for n, P in bodies.items() for q, s in P.items()]; near.append((*min(d), t))
    print(f"SCENE landing: {len(worst)} overlaps over 10 mm"); [print(f"  {k[0]:12s} {k[1]:10s} in {k[2]:16s} {d * 1000:5.0f} mm at {t:4.1f} s") for k, (d, t) in sorted(worst.items(), key=lambda q: -q[1][0])]
    for n, v in feet.items(): print(f"  boots of {n:12s} lowest point {min(v) * 1000:5.0f} to {max(v) * 1000:5.0f} mm above the ground")
    for d, w, t in sorted(near)[:4]: print(f"  your eyes {d:.2f} m from {w} at {t:.1f} s")


film.shoot = measure; G = {"__file__": f"{HERE}/shot_landing.py", "__name__": "__main__"}
exec(compile(open(G["__file__"]).read(), G["__file__"], "exec"), G)
