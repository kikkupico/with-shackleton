"""A 1916 whaling station: tin sheds, tanks, chimneys, jetty and catchers."""
import math
import bpy
import numpy as np
from common import *
from land import haze


def tin(name, lo, hi, air):
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]; o = N.n("TexCoord").outputs["Object"]
    streak = N.noise(N.n("Mapping", {"Vector": o, "Scale": (1.6, 1.6, .12)}), 1.5, 9); patch = N.noise(o, .35, 7)
    v = N.remap(N.math("ADD", N.math("MULTIPLY", streak, .6), N.math("MULTIPLY", patch, .4)), .36, .64, lo, hi)
    s = N.n("SeparateXYZ", {0: o}); rib = N.math("SINE", N.math("MULTIPLY", N.math("ADD", s.outputs[0], s.outputs[1]), 40.0))
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); b.inputs["Roughness"].default_value = .6
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": rib, "Strength": .5, "Distance": .03})); return haze(m, *air)


def plain(name, v, air, rough=.8):
    m = bpy.data.materials.new(name)
    if not m.use_nodes:
        m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (v, v, v, 1); b.inputs["Roughness"].default_value = rough
    return haze(m, *air) if air else m


class Kit:
    def __init__(self, air):
        self.dark, self.pale, self.white = tin("tin dark", .03, .12, air), tin("tin pale", .16, .38, air), tin("painted", .42, .7, air)
        self.roof, self.snow, self.glass = tin("roof", .04, .14, air), plain("roof snow", .78, air), plain("glass", .015, air, .15)
        self.trim, self.timber, self.brick = plain("trim", .6, air), tin("timber", .03, .10, air), tin("brick", .05, .14, air)

    def shed(self, at, w, d, h, turn, wall, pitch=.55, seed=0, bays=1):
        """Gabled building: w across the gable, d along the ridge. bays: gables side by side."""
        root = link(bpy.data.objects.new("shed", None)); root.location = at; root.rotation_euler = (0, 0, turn); r = np.random.default_rng(seed); bw = w / bays
        for k in range(bays):
            cx = -w / 2 + bw * (k + .5); a, top = bw / 2, h + bw / 2 * pitch
            sec = [(-a, -2), (a, -2), (a, h), (0, top), (-a, h)]
            V = [(cx + x, y, z) for y in (-d / 2, d / 2) for x, z in sec]
            mesh("walls", V, [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5), (1, 6, 7, 2), (0, 4, 9, 5)], wall, False, root)
            for s in (-1, 1):
                e = .35; q = [(cx, -d / 2 - e, top), (cx + s * (a + e), -d / 2 - e, h - e * pitch), (cx + s * (a + e), d / 2 + e, h - e * pitch), (cx, d / 2 + e, top)]
                ob = mesh("roof", q, [(0, 1, 2, 3)], self.roof, False, root); ob.modifiers.new("t", "SOLIDIFY").thickness = .12
                # patches of snow left on the roof
                nu, nv = 40, 14; P, keep = [], []; ph = r.uniform(0, 50)
                for i in range(nu):
                    for j in range(nv):
                        u, v = i / (nu - 1), j / (nv - 1); p = [q[0][m] * (1 - u) * (1 - v) + q[3][m] * u * (1 - v) + q[1][m] * (1 - u) * v + q[2][m] * u * v for m in range(3)]
                        n = float(fbm(np.array(u * d * .22 + ph), np.array(v * a * .3 + ph + s * 9), 3, 4)); P.append((p[0], p[1], p[2] + .16 + .1 * n)); keep.append(n > .47)
                F = [f for f in grid_faces(nu, nv) if all(keep[m] for m in f)]
                if F: mesh("roof snow", P, F, self.snow, True, root)
        for s in (-1, 1):                                        # windows down the sides and on the gable ends
            for y in np.arange(-d / 2 + 2.2, d / 2 - 1.5, 3.4):
                if r.random() < .8:
                    box("frame", (s * (w / 2 + .02), y, h * .55), (.08, 1.25, 1.45), self.trim, root, bevel=0); box("glass", (s * (w / 2 + .05), y, h * .55), (.08, .95, 1.15), self.glass, root, bevel=0)
            for x in np.arange(-w / 2 + 1.8, w / 2 - 1.2, 2.9):
                for z in ([h * .32, h * .78] if h > 6 else [h * .5]):
                    box("frame", (x, s * (d / 2 + .02), z), (1.25, .08, 1.45), self.trim, root, bevel=0); box("glass", (x, s * (d / 2 + .05), z), (.95, .08, 1.15), self.glass, root, bevel=0)
        return root

    def tank(self, at, r, h):
        a = np.linspace(0, 2 * math.pi, 48, endpoint=False); prof = [(r, -2), (r, h), (r * 1.02, h), (.05, h + r * .22)]
        V = [(at[0] + q * math.cos(k), at[1] + q * math.sin(k), at[2] + z) for q, z in prof for k in a]; mesh("tank", V, grid_faces(4, 48, True), self.dark, False)

    def chimney(self, at, h, r=.75):
        x, y, z = at; tube("chimney", [(x, y, z - 1), (x, y, z + h)], [r * 1.25, r], self.brick, None, False)
        for k in range(3):
            g = k * 2.09; tube("guy", [(x, y, z + h * .8), (x + h * .45 * math.cos(g), y + h * .45 * math.sin(g), z + .5)], .03, self.timber, None, False)
        return (x, y, z + h)

    def jetty(self, start, length, turn, w=5):
        root = link(bpy.data.objects.new("jetty", None)); root.location = start; root.rotation_euler = (0, 0, turn)
        for i in range(int(length / .5)):
            box("plank", (0, i * .5, 1.7), (w, .44, .12), self.timber, root, bevel=0)
        for y in np.arange(1, length, 4):
            for s in (-1, 1): tube("pile", [(s * w * .46, y, -5), (s * w * .46, y, 2.3)], .19, self.timber, root, False)

    def catcher(self, at, turn, L=30):
        """Steam whale catcher: high bow with harpoon platform, crow's nest, tall funnel."""
        root = link(bpy.data.objects.new("catcher", None)); root.location = at; root.rotation_euler = (0, 0, turn)
        T = np.linspace(-1, 1, 41); S = np.linspace(0, 1, 9); V = []
        bm = lambda t: 3.1 * (1 - abs(t) ** (3.2 if t < 0 else 2.2)) ** .7; sh = lambda t: 1.7 + (2.3 * t * t if t > 0 else .5 * t * t)
        for s in (1, -1):
            for t in T:
                for u in S: V.append((s * bm(t) * math.sin(u * math.pi / 2) ** .5, t * L / 2 + (.9 * u if t == 1 else 0), -1.6 + (sh(t) + 1.6) * u))
        n = 41 * 9; F = grid_faces(41, 9); mesh("hull", V, F + [tuple(n + i for i in q[::-1]) for q in F], self.dark, True, root)
        mesh("deck", [(s * bm(t) * .98, t * L / 2, sh(t) - .5) for t in T for s in (-1, 1)], grid_faces(41, 2), self.timber, True, root)
        box("house", (0, -1.5, 2.6), (3, 6.5, 2.6), self.pale, root); box("bridge", (0, .8, 4.7), (2.8, 2, 1.7), self.white, root); box("glass", (0, 1.83, 4.9), (2.5, .06, .7), self.glass, root, bevel=0)
        tube("funnel", [(0, -2.6, 3.5), (0, -2.9, 8.2)], .62, self.dark, root, False)
        for y, h in ((6.5, 14), (-9, 10)):
            tube("mast", [(0, y, 1), (0, y - .3, h)], [.17, .08], self.timber, root, False)
            for s in (-1, 1): tube("stay", [(s * 2.7, y - 1.4, 1.6), (0, y - .3, h * .92)], .025, self.timber, root, False)
        tube("nest", [(0, 6.3, 11), (0, 6.3, 12.1)], .5, self.white, root, False); tube("line", sag((0, 6.2, 13.6), (0, -9.3, 9.6), .5), .02, self.timber, root)
        tube("gun", [(0, L / 2 - 1.2, 3.6), (0, L / 2 - 1.2, 4.6), (0, L / 2 + .3, 4.9)], .12, self.dark, root, False)
        return root
