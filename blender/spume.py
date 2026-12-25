"""Water in the air in a storm: mist torn off the crests, driving rain, and solid seas coming aboard."""
import math
import bpy
import numpy as np
import sea as S
from common import *


def mist(name, eye, P, size, thick, seed, wind, glow=.036, stretch=1.9, water=None):
    """Soft ragged puffs that always face the eye, drawn out down the wind. P (n, 3), size: half height (m),
    thick 0..1, water(x, y): height of the sea. They shine a little by themselves, as fog does, so they add no grain."""
    if not len(P): return None
    eye = np.array(eye); D = P - eye; far = np.linalg.norm(D, axis=1); thick = thick * smooth(1.0, 2.6, far / size); k = thick > .012; P, D, size, thick, seed, far = P[k], D[k], size[k], thick[k], seed[k], far[k]
    if not len(P): return None
    D /= far[:, None]; w = np.array([wind[0], wind[1], -.10]); w = w / np.linalg.norm(w); A = w - D * (D @ w)[:, None]; end = np.linalg.norm(A, axis=1); A /= np.maximum(end, 1e-6)[:, None]; B = np.cross(A, D); B *= np.where(B[:, 2] < 0, -1, 1)[:, None]
    long = 1 + (stretch - 1) * end; n = len(P); g = np.linspace(-1, 1, 9); m = len(g); u, v = (q.ravel() for q in np.meshgrid(g, g, indexing="ij")); C = np.column_stack([u, v]); V = P[:, None] + size[:, None, None] * (A[:, None] * u[None, :, None] * long[:, None, None] + B[:, None] * v[None, :, None])
    T = np.repeat(thick[:, None], m * m, 1)
    if water:                                                    # it thins to nothing where it meets the sea, or the flat puff would show as a line drawn on the water
        k = np.flatnonzero(far < 110); w = V[k].reshape(-1, 3); T[k] *= smooth(.05, .75, (w[:, 2] - water(w[:, 0], w[:, 1])).reshape(len(k), -1) / np.minimum(size[k], 2.2)[:, None])
    i, j = (q.ravel() for q in np.meshgrid(np.arange(m - 1), np.arange(m - 1), indexing="ij")); F = np.stack([i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1], -1); F = (F[None] + (np.arange(n) * m * m)[:, None, None]).reshape(-1, 4)
    me = bpy.data.meshes.new(name); me.vertices.add(n * m * m); me.vertices.foreach_set("co", V.astype("f").ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype("i").ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype="i")); me.update()
    q = np.column_stack([np.tile(C, (n, 1)), np.zeros(n * m * m)]); me.attributes.new("card", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", q.astype("f").ravel())
    s = np.repeat(seed * 97, m * m); g = np.stack([u[None] * long[:, None], np.tile(v, (n, 1))], -1).reshape(-1, 2) * np.repeat(np.clip(size, .5, 6) ** .5, m * m)[:, None] * .75; me.attributes.new("grain", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.column_stack([g[:, 0] + s, g[:, 1], s * 1.7]).astype("f").ravel())
    me.attributes.new("thick", "FLOAT", "POINT").data.foreach_set("value", T.ravel().astype("f")); m = bpy.data.materials.get("mist %.3f" % glow)
    if not m:
        m = bpy.data.materials.new("mist %.3f" % glow); m.use_nodes = True; m.node_tree.nodes.clear(); N = Nodes(m.node_tree); a = lambda k, o: N.n("Attribute", attribute_name=k).outputs[o]
        r = N.n("VectorMath", {0: a("card", "Vector")}, operation="LENGTH").outputs["Value"]; f = N.n("TexNoise", {"Vector": a("grain", "Vector"), "Scale": 1.15, "Detail": 7, "Roughness": .60}).outputs[0]
        body = N.remap(N.math("SUBTRACT", N.math("ADD", f, .30), N.math("MULTIPLY", r, .62)), .16, .56); edge = N.remap(r, .70, .98, 1, 0); al = N.math("MULTIPLY", N.math("MULTIPLY", body, edge), a("thick", "Fac")); e = N.n("Emission", {"Color": (glow,) * 3 + (1,)})
        N.put(N.n("OutputMaterial").inputs["Surface"], N.n("MixShader", {0: al, 1: N.n("BsdfTransparent").outputs[0], 2: e.outputs[0]}))
    me.materials.append(m); ob = link(bpy.data.objects.new(name, me)); ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False; return ob


def rain(t, eye, n, wind, seed=1):
    """Rain and spray driven flat by the wind, each drop a thin thread."""
    r = np.random.default_rng(seed); box = np.array([22.0, 22, 15]); v = np.array(wind, float); eye = np.array(eye); V = v * r.uniform(.8, 1.15, n)[:, None] + r.normal(0, 1.1, (n, 3)); P = (r.random((n, 3)) * box + v * t) % box + eye - box * (.5, .5, .36); far = np.linalg.norm(P - eye, axis=1); k = far > 1.1; side = np.linalg.norm(np.cross((P - eye) / far[:, None], V / np.linalg.norm(V, axis=1)[:, None]), axis=1)      # seen end-on a drop is a speck, not a disc
    return S.streaks("rain", P[k], V[k], (np.clip(side * 1.6, .28, 1) * np.clip(r.lognormal(-7.7, .35, n), .0002, .0010) * np.clip(far / 4, .5, 2.2))[k], np.full(k.sum(), 1 / 45), r.uniform(.08, .42, n)[k])


def aboard(t, eye, M, seas):
    """Seas breaking over the weather (starboard) side: ragged gouts, each tearing into a string of drops.
    seas: (time, how heavy 0..1, where along her)."""
    Q, W, R, H = [], [], [], []; m = np.array(M)
    for i, (t0, g, at) in enumerate(seas):
        a0 = t - t0; run = .30 + .75 * g
        if not 0 < a0 < run + 1.2: continue
        n, each = int(300 + 1700 * g), 110; r = np.random.default_rng(700 + i); c = r.random((n, 6)); a = np.repeat(a0 - c[:, 0] * run, each); z = r.normal(0, 1, (n * each, 6)); span = .8 + 2.0 * g
        P0 = np.stack([1.05 + .9 * c[:, 1], at + (c[:, 2] - .5) * 2 * span, .65 + (.5 + 1.9 * g) * c[:, 3] ** 1.4], -1); V = np.stack([-(4.5 + 8 * g * (.5 + .5 * c[:, 4])), -1.5 + (c[:, 2] - .5) * 3, .8 + (2.6 + 2.2 * g) * c[:, 5]], -1)
        V = np.repeat(V, each, 0) + z[:, :3] * np.repeat(.15 + 1.1 * c[:, 5] ** 2, each)[:, None] * (1.5, 1.0, 1.0); P = np.repeat(P0, each, 0) + z[:, 3:] * (.12, .05, .05) + V * a[:, None]; P[:, 2] -= 4.9 * a ** 2; V[:, 2] -= 9.8 * a; k = (a > 0) & (a < 1.2) & (P[:, 2] > .25)
        size = np.clip(r.lognormal(-5.9, .75, n * each), .0007, .011); hard = r.uniform(.2, .9, n * each) * smooth(1.2, .7, a); Q.append(P[k]); W.append(V[k]); R.append(size[k]); H.append(hard[k])
    if not Q or not sum(map(len, Q)): return None
    P, V, R, H = (np.concatenate(q) for q in (Q, W, R, H)); P = P @ m[:3, :3].T + m[:3, 3]; V = V @ m[:3, :3].T; far = np.linalg.norm(P - np.array(eye), axis=1); k = far > .6
    return S.streaks("aboard", P[k], V[k], (R * np.clip(far / 2.0, .3, 1))[k], np.full(k.sum(), 1 / 110), (H * smooth(.6, 1.5, far))[k]) if k.any() else None


def grit(t, eye, P, size, thick, seed, each=70, reach=75):
    """The drops inside the mist near by, down to the ones too small to see singly."""
    k = np.flatnonzero((np.linalg.norm(P - np.array(eye), axis=1) < reach) & (thick > .02))
    if not len(k): return None
    r = np.random.default_rng(55); z = r.normal(0, 1, (4096, 3)); i = ((seed[k] * 4096).astype(int)[:, None] + 37 * np.arange(each)) % 4096; Q = (P[k][:, None] + z[i] * size[k][:, None, None] * (.55, .55, .42)).reshape(-1, 3); R = np.exp(-5.6 + .55 * z[(i * 7 + 3) % 4096, 0]).ravel() * np.repeat(np.clip(thick[k] / .15, .3, 1.2), each); d = np.linalg.norm(Q - np.array(eye), axis=1)
    m = d > 1.2; return S.points("grit", Q[m], np.clip(R * np.clip(d / 14, .25, 1.6), .0006, .012)[m])


def smother(t, M, seas):
    """The white smother that comes over with each sea, as puffs for mist()."""
    m = np.array(M); out = []
    for i, (t0, g, at) in enumerate(seas):
        a0 = t - t0; r = np.random.default_rng(800 + i); n = int(40 + 130 * g); c = r.random((n, 7)); a = a0 - c[:, 0] * (.3 + .7 * g); k = (a > 0) & (a < 1.1)
        if not k.any(): continue
        a, c = a[k], c[k]; P = np.stack([1.25 + .7 * c[:, 1] - (4 + 6 * g * c[:, 4]) * a, at + (c[:, 2] - .5) * 2 * (.8 + 2 * g) - 1.2 * a, .7 + (.4 + 1.7 * g) * c[:, 3] + (1.0 + 2.6 * g * c[:, 5]) * a - 3.6 * a ** 2], -1)
        out.append((P @ m[:3, :3].T + m[:3, 3], (.22 + .42 * c[:, 6]) * (1 + 1.6 * a), (.45 + .3 * g) * smooth(0, .08, a) * smooth(1.1, .4, a), c[:, 0]))
    return out


def soak(mats, dark=.58):
    """Everything is wet through: darker, shining, and white water runs off to leeward. Returns the knobs:
    clocks to set to the time, and washes to set to how much is running (0..1)."""
    clocks, washes = [], []
    for m in mats:
        t = m.node_tree; b = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not b: continue
        N = Nodes(t); c = b.inputs["Base Color"]; old = c.links[0].from_socket if c.links else tuple(c.default_value); N.put(c, N.n("MixRGB", {0: 1.0, 1: old, 2: (dark,) * 3 + (1,)}, blend_type="MULTIPLY").outputs[0]); pos = N.n("TexCoord").outputs["Object"]
        N.put(b.inputs["Roughness"], N.remap(N.noise(pos, 5, 5), .35, .65, .16, .46)); b.inputs["IOR"].default_value = 1.45
        if m.name.split(".")[0] not in ("canvas",): continue
        clock, wash = N.n("Value").outputs[0], N.n("Value").outputs[0]; q = N.n("SeparateXYZ", {0: pos}); run = N.n("CombineXYZ", {0: N.math("ADD", N.math("MULTIPLY", q.outputs[0], 1.6), N.math("MULTIPLY", clock, 2.6)), 1: N.math("MULTIPLY", q.outputs[1], 5.5), 2: N.math("MULTIPLY", clock, .9)})
        n = N.n("TexNoise", {"Vector": run, "Scale": 1.5, "Detail": 7, "Roughness": .62}).outputs[0]; k = N.remap(N.math("ADD", n, N.math("MULTIPLY", wash, .26)), .60, .74); out = next(o for o in t.nodes if o.type == "OUTPUT_MATERIAL"); src = out.inputs["Surface"].links[0].from_socket
        N.put(out.inputs["Surface"], N.n("MixShader", {0: N.math("MULTIPLY", k, .8), 1: src, 2: N.n("BsdfDiffuse", {"Color": (.75, .75, .75, 1)}).outputs[0]})); clocks.append(clock); washes.append(wash)
    return clocks, washes
