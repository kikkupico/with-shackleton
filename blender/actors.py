"""Men built by build_actors.py: load one, place him, set him to any moment."""
import os
import bpy
import numpy as np
from mathutils import Matrix
from common import link, smooth

HOME = os.environ.get("ACTORS") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders", "actors"); LOADED = {}
WEAVE = .4                                                       # how strongly the weave of a coat shows
COAT = .14                                                       # how light the palest cloth is; a scene may set its own before loading men


class Actor:
    """at: (x, y) of his start; turn: heading in radians, 0 = +Y; ground(x, y) -> z
    bends his path and his figure to the lie of the land. Or parent: a boat or sled he
    sits in, at height `lift`; then everything is in its frame."""
    def __init__(self, name, at, turn, ground=None, size=1.0, start=0.0, rate=1.0, lift=0.0, parent=None):
        if name not in LOADED:
            with bpy.data.libraries.load(f"{HOME}/{name}.blend") as (src, dst): dst.objects = list(src.objects)
            LOADED[name] = ([o for o in dst.objects if o and o.type == "MESH"], dict(np.load(f"{HOME}/{name}.npz")))
            for m in {m for o in LOADED[name][0] for m in o.data.materials if m.name.startswith(("coat", "trousers"))}:   # light enough for the folds to show
                for n in m.node_tree.nodes:
                    if n.type == "MAP_RANGE" and n.inputs[4].default_value < .2: up = max(1, COAT / n.inputs[4].default_value); n.inputs[4].default_value *= up; n.inputs[3].default_value = max(n.inputs[3].default_value * up, .55 * n.inputs[4].default_value)
                    if WEAVE != 1 and n.type == "MATH" and n.operation == "MULTIPLY" and any(l.from_node.type == "MATH" and any(q.from_node.type == "TEX_WAVE" for i in l.from_node.inputs for q in i.links) for l in n.inputs[0].links): n.inputs[1].default_value = .12 * WEAVE
        src, self.d = LOADED[name]; self.parts = []; c, s = np.cos(turn), np.sin(turn); self.R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) * size; self.at = np.array([*at, 0.0]); self.ground = ground or (lambda x, y: 0 * x + lift); self.start, self.rate, self.size, self.heads = start, rate, size, []
        for o in [o for o in src if o.name.startswith("head:")]: k = link(bpy.data.objects.new(o.name, o.data), parent); self.heads.append(k)
        for o in [o for o in src if not o.name.startswith("head:")]: k = link(bpy.data.objects.new(o.name, o.data.copy()), parent); self.parts.append((k, self.d["v:" + o.name.split(".")[0]])); k.modifiers.new("s", "SUBSURF").render_levels = 1 if o.name.split(".")[0] in ("coat", "trousers") else 0
        self.n = len(self.d["root"])

    def pick(self, v, t):
        """Between two stored frames; past the end he goes back the way he came."""
        m = self.n - 1.001; f = abs((t * self.rate + self.start) * 24) % (2 * m); f = min(f, 2 * m - f); i = int(f); return v[i] * (1 - f + i) + v[i + 1] * (f - i)

    def place(self, P, root):
        """Feet follow the ground under each of them; from the hips up he stays upright."""
        Q = P @ self.R.T + self.at; c = (root * [1, 1, 0]) @ self.R.T + self.at; k = smooth(.05, .95, P[..., 2]); Q[..., 2] += self.ground(Q[..., 0], Q[..., 1]) * (1 - k) + float(self.ground(c[0], c[1])) * k; return Q

    def set(self, t):
        r = self.pick(self.d["root"], t)
        for o, v in self.parts: o.data.vertices.foreach_set("co", self.place(self.pick(v.astype("f") if len(v) < 2 else v, t) / 12000.0 + r, r).astype("f").ravel()); o.data.update()
        p, R = self.head(t); H = np.eye(4); H[:3, :3] = R * self.size; H[:3, 3] = p
        for o in self.heads: o.matrix_local = Matrix(H.tolist())

    def head(self, t):
        """Where his head joint is, and the way his head faces (rotation matrix)."""
        return self.place(self.pick(self.d["head"], t)[None].astype(float), self.pick(self.d["root"], t))[0], (self.R / np.linalg.norm(self.R[0])) @ self.pick(self.d["headrot"], t)

    def steps(self):
        """Footfalls: (time, x, y, heading) each time a foot is put down."""
        F = self.d["feet"].astype(float); out = []
        for k in (0, 2):
            mid = F[:, k:k + 2].mean(1); v = np.r_[0, np.linalg.norm(np.diff(mid[:, :2], axis=0), axis=1) * 24]; down = (v < .30) & (F[:, k, 2] < .125); i = 0
            while i < len(down):
                j = i
                while j < len(down) and down[j]: j += 1
                if j - i > 4: m = (i + j) // 2; q = mid[m] @ self.R.T + self.at; d = (F[m, k + 1] - F[m, k]) @ self.R.T; out.append(((i / 24 - self.start) / self.rate, q[0], q[1], float(np.arctan2(-d[0], d[1]))))
                i = max(j, i + 1)
        return sorted(out)
