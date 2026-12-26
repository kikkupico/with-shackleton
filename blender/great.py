"""The great wave: one wave that rears out of a natural sea (ocean.py), peaks in the
middle, topples there first and unzips to both sides, with its avalanche of white
water, spray, and the wide field of foam it leaves behind. A function of time."""
import math
import bpy
import numpy as np
import ocean, sea as S
from common import *

G = 9.81


class Great(ocean.Ocean):
    """tall metres at its peak; `start` metres ahead at t = 0, coming at `speed` m/s."""
    def __init__(self, tall=18, start=175, speed=20, **sea):
        self.tall, self.y0, self.speed = tall, start, speed; super().__init__(**sea)

    linger = .34; torn = 1.0                                     # torn: 0 the break is one mass, 1 it falls in ragged patches with dark water between (HMNZS Otago's film)
    pale = 0.0                                                   # how white the crest already is far off, before it falls
    boat = None                                                  # (x, y, deck height, 0..1): while she is buried, foam volume stands in for the torn surface around her

    def crest(self, t): return self.y0 - self.speed * t

    def line(self, x, t):
        """Where the crest runs: the peak leads, the shoulders trail, nothing is straight."""
        bow = 34 * (1 - np.exp(-((x + 4) / 260) ** 2)); return self.crest(t) + bow + 24 * (fbm(x * .011 + 13, x * 0 + t * .05 + 2, 61, 3) - .5) + 4.5 * (fbm(x * .11 + 3, x * 0 + t * .16 + 5, 62, 3) - .5)

    def stage(self, x, t):
        """How far each stretch has broken: (pitching lip, collapsed), 0..1 each."""
        b = np.interp(self.crest(t), [-100, 0, 20, 60, 103, 175], [.45, .78, .62, .22, -.10, -.55]) + .50 * np.exp(-((x + 4) / 26) ** 2) - .28 * (1 - np.exp(-(x / 90) ** 2))
        b = b + .75 * (fbm(x * .06 + 21, x * 0 + t * .12 + 9, 9, 2) - .5) + .30 * (vnoise(x * .27 + 4, x * 0 + t * .5, 10) - .5) + .06 * (vnoise(x * .8 + 4, x * 0 + t * 1.1, 12) - .5)
        b = b + self.torn * (1 - .75 * np.exp(-((x + 4) / 11) ** 2)) * (.95 * (fbm(x * .075 + 57, x * 0 + t * .10 + 3, 14, 3) - .5) - .10); gone = smooth(.42, 1.0, b); far = np.exp(-(x / 480) ** 2); return smooth(.10, .50, b) * (1 - .75 * gone) * far, gone * far

    def face(self, x, y, t):
        """0..1 height, the bare profile, and metres behind the crest."""
        d = y - self.line(x, t); c = self.crest(t); near = smooth(135, 25, c); grow = np.interp(c, [-150, -42, 53, 175], [.7, 1, 1, .80])
        peak = np.exp(-((x + 4) / 150) ** 2); lat = (.70 + .30 * peak) * (.84 + .32 * fbm(x * .016 + 40, x * 0 + t * .04 + 3, 2, 3)) * np.exp(-(x / 1100) ** 2) * grow      # a wall from one side of the sea to the other
        front = (32 - 22 * near) * (1.25 - .25 * peak); prof = np.where(d < 0, 1 / np.cosh(np.clip(d / front, -40, 0)) ** 1.2, .75 * np.exp(-(np.maximum(d, 0) / 52) ** 2) + .25 * np.exp(-np.maximum(d, 0) / 95)); return prof * lat, prof, d

    def reach(self, x, d, t, gone):
        """How far down the face the white water has run, in metres: it pours in tongues."""
        k = self.torn; return 2 + 17 * gone * ((.45 - .20 * k) + 1.1 * fbm(x * .10 + 4, d * .08 + t * .5, 81, 3) + k * .75 * (fbm(x * .42 + 9, d * .03 + t * .25, 93, 3) - .28))

    def swell(self, x, y, t, lip):
        """The sea it grows out of. One time, or one per point (then long waves only)."""
        if np.ndim(t) == 0:
            hold = self.foamy; self.foamy = lip
            try: return super().__call__(x, y, t, self.sp)
            finally: self.foamy = hold
        X, Y, Z = x.copy(), y.copy(), 0 * x; q = np.round(t * 5) / 5
        for u in np.unique(q): k = np.flatnonzero(q == u); F = self.sample(x[k], y[k], u, np.full(len(k), 3.0), ("z", "x", "y")); X[k] += self.chop * F["x"]; Y[k] += self.chop * F["y"]; Z[k] = F["z"]
        return X, Y, Z, 0 * x, 0 * x, y, 0 * x

    def __call__(self, x, y, t, spacing=None, lip=True):
        x, y = np.asarray(x, float), np.asarray(y, float); sh = x.shape; x, y = x.ravel(), y.ravel(); self.sp = np.zeros_like(x) if spacing is None else np.asarray(spacing, float).ravel()
        X, Y, Z, foam, _, _, aged = self.swell(x, y, t, lip); f, prof, d = self.face(x, y, t); calm = 1 - .55 * np.minimum(f, 1); X, Y, Z = x + (X - x) * calm, y + (Y - y) * calm, Z * calm
        near = np.exp(-(x / 700) ** 2); Z = Z + self.tall * f - 4.2 * np.exp(-((d + 44) / 21) ** 2) * near * np.minimum(1, 2 * f + .4); Y = Y - 2.2 * np.minimum(f, 1) ** 5
        if not lip: return [v.reshape(sh) for v in (X, Y, Z, foam, f, y, aged)]
        k = np.flatnonzero((np.abs(d) < 150) & (np.abs(x) < 900))
        if len(k):
            u, w, D, P, z, sp = x[k], y[k], d[k], prof[k], f[k], self.sp[k]; pitch, gone = self.stage(u, t); room = 1 - self.boat[3] * np.exp(-(np.hypot(u - self.boat[0], (w - self.boat[1]) * .7) / 11) ** 4) if self.boat else 1.0; fine = smooth(.7, .3, sp)
            # The lip is thrown out ahead of the crest and falls, so the surface folds over itself.
            reach = pitch * np.maximum(0, 4.2 + 6 * (fbm(u * .15 + 2, u * 0 + t * .3 + 5, 41, 3) - .5) + 2.4 * (fbm(u * .8, u * 0 + t * .8, 42, 3) - .5)) * room; j = np.exp(-(np.abs(D + 1.5) / 1.25) ** 2.4)
            Y[k] -= reach * j; Z[k] -= reach ** 1.5 * .27 * j ** 1.5 - .5 * pitch * np.exp(-((D + .4) / 1.6) ** 2)
            # Where it has collapsed the slope itself is heaped and torn, tumbling as it comes.
            lead = self.reach(u, D, t, gone); rag = fbm(u * .42 + 8, D * .42 + t * 1.6, 83, 4) - .5; slide = smooth(1.15, .75, -D / lead + 1.1 * rag) * smooth(5, 0, D) * gone
            heap = 1 - np.abs(2 * fbm(u * .55 + 60, D * .55 + 5 * t, 7, 4) - 1); Z[k] += room * slide * (1.9 * (heap - .55) + .5 * (fbm(u * 2.1, D * 2.1 + 9 * t, 84, 3) - .5) * fine) + .5 * (fbm(u * .7, D * .7 + t, 85, 3) - .5) * smooth(.6, .95, P) * fine
            fringe = np.exp(-(np.abs(D + 1.7) / .85) ** 2) * pitch * (.35 + 1.1 * fbm(u * .5 + 60, D * .5 + t, 86, 4)); crown = smooth(.94, 1.0, P) * np.maximum(pitch, gone) * (.3 + 1.1 * fbm(u * .6 + 2, t * 1.2 + 0 * u, 87, 3)); fresh = np.maximum(np.maximum(fringe, crown), 1.1 * slide)
            rim = self.pale * smooth(.84, .95, P + .10 * (fbm(u * .16 + 31, D * .3 + t * .5, 89, 4) - .5)) * smooth(9, 1, D) * (.55 + .9 * smooth(.35, .6, fbm(u * .045 + 14, u * 0 + t * .15, 90, 3))) * smooth(.45, .75, z); fresh = np.maximum(fresh, rim)
            # What broke here a moment ago: a white field on its back, opening into lace.
            ago = np.maximum(D, 0) / self.speed; p2, g2 = self.stage(u, t - ago); spent = np.maximum(g2, .55 * p2) * (D > -.5); patch = fbm(u * .19 + 5, w * .13 + 5, 88, 5); fresh = np.maximum(fresh, spent * np.exp(-ago / .8) * smooth(.30, .55, patch + .15)); old = .95 * spent * np.exp(-ago / 5) * smooth(.30, .58, patch + .10)
            # Windrows of old foam lie on the sea; the face lifts them up and over.
            m = u + 6 * (fbm(u * .05 + 3, w * .05 + 3, 71, 3) - .5); row = smooth(.52, .74, fbm(m * .20 + 80, w * .045 + 80, 21, 5)) * smooth(.02, .25, z) * (.40 + .25 * np.interp(self.crest(t), [35, 95], [1, 0]))
            flat = smooth(.06, .25, z) * (D < 1); foam[k] *= 1 - .92 * flat; aged[k] *= 1 - .75 * flat; net = .27 * smooth(.46, .68, fbm(m * .09 + 11, w * .05 + 7, 23, 5)) * smooth(.05, .3, z); row = np.maximum(row, net)          # small whitecaps are stretched flat on the steep face
            if self.torn: comb = smooth(.10, .45, z) * smooth(6, -2, D) * (.06 + .50 * smooth(.50, .74, fbm(m * .34 + 41, w * .030 + 17, 25, 4)) * smooth(.36, .60, fbm(m * .04 + 9, w * .03 + 30, 26, 3))); row = np.maximum(row, self.torn * comb * float(np.interp(self.crest(t), [38, 85], [1, .12])))      # seen only as it nears, or far off it looks like a snowy cliff; the face is combed with foam lines from foot to top: the material draws them
            foam[k] = np.clip(np.maximum(foam[k], fresh), 0, 1); aged[k] = np.clip(np.maximum(aged[k], np.maximum(old, row)), 0, 1)
        if self.boat and self.boat[3] > 0:                       # and it never stands higher than her deck close by
            r = np.hypot(X - self.boat[0], (Y - self.boat[1]) * .6); cap = self.boat[2] + .55 * np.maximum(r - 1.6, 0) ** 1.3; over = np.maximum(Z - cap, 0); Z = Z - self.boat[3] * (over - .6 * (1 - np.exp(-over / .6))) * (r < 12)
        return [v.reshape(sh) for v in (X, Y, Z, foam, f, y, aged)]


TILE = np.random.default_rng(99).random((64, 64, 64)).astype("f")


def noise3(P):
    """Value noise at arbitrary points (n, 3), 0..1."""
    i = np.floor(P).astype(np.int32); f = (P - i).astype("f"); f = f * f * (3 - 2 * f)
    a, b = i & 63, (i + 1) & 63; out = 0
    for cx in (0, 1):
        for cy in (0, 1):
            for cz in (0, 1):
                w = (f[:, 0] if cx else 1 - f[:, 0]) * (f[:, 1] if cy else 1 - f[:, 1]) * (f[:, 2] if cz else 1 - f[:, 2])
                out = out + w * TILE[(b if cx else a)[:, 0], (b if cy else a)[:, 1], (b if cz else a)[:, 2]]
    return out


def billow(P, step, t=0.0):
    """Heaped, curling noise. Swirled and turned per octave so no grid shows."""
    P = P.astype("f")
    P = P + 1.5 * np.stack([noise3(P * .38 + k + t * .9) for k in (3.1, 17.7, 31.3)], -1) + .45 * np.stack([noise3(P * 1.3 + k - t * 1.6) for k in (5.1, 11.7, 41.3)], -1)
    r = np.random.default_rng(12); out = 0; amp = 0
    for cell, a in ((3.6, 1.0), (1.7, .6), (.85, .42), (.45, .28), (.27, .16)):
        if cell < 1.6 * step:
            continue
        q = np.linalg.qr(r.normal(size=(3, 3)))[0].astype("f")
        out = out + a * (1 - np.abs(2 * noise3(P @ q / cell + r.uniform(0, 60, 3).astype("f")) - 1)); amp += a
    return out / amp


def avalanche(sea, t, path, step=.16, half=72, engulf=0.0, at=(0, 0, 0)):
    """The tumbling white water and torn mist, as a fog volume riding on the wave.
    The grid holds soft shapes; the shader eats fine curls out of their edges."""
    import openvdb
    lo = np.array([-half, sea.crest(t) - 34.0, -2.0]); n = [int(2 * half / step), int(52 / step), int(29 / step)]; x, y, z = (lo[a] + np.arange(n[a]) * step for a in range(3))
    X, Y = np.meshgrid(x, y, indexing="ij"); H = sea(X, Y, t, np.full(X.shape, max(.6, step)), lip=False)[2]; d = Y - sea.line(X, t); pitch, gone = sea.stage(X, t); f = sea.face(X, Y, t)[0]; fade = smooth(half, half - 14, np.abs(X))
    # It pours down the face with a ragged toe, thickest just behind the toe, and
    # breaks up in patches that have nothing to do with straight lines down the slope.
    rag = fbm(X * .34 + 4, d * .34 + t * 1.3, 82, 5) - .5; toe = sea.reach(X, d, t, gone); u = np.clip(-d / toe + 1.3 * rag, -1, 2); big = fbm(X * .15 + 3, d * .20 + t * .7, 87, 4)
    T = gone * (.5 + 1.5 * smooth(0, .7, u)) * smooth(1.2, .45, u) * smooth(-.45, .05, u) * (.55 - .45 * sea.torn + (.8 + .45 * sea.torn) * smooth(.32, .68, big))
    T += .8 * np.maximum(pitch, gone) * smooth(.36, .64, fbm(X * .21 + 1, d * .25 + t * .8, 89, 4)) * np.exp(-((d + 1.2) / 1.5) ** 2); T += engulf * np.exp(-((X - at[0]) / 9) ** 2 - ((Y - at[1]) / 7) ** 2); T *= fade * np.maximum(smooth(1.0, .78, -d / toe), engulf > .05); body, mist = np.zeros(n, "f"), np.zeros(n, "f"); top = 1.7 * T + .4
    I = np.nonzero((T > .08)[..., None] & (z[None, None] > (H - .5)[..., None]) & (z[None, None] < (H + top)[..., None]))
    if len(I[0]):
        c = (I[0], I[1]); hz = z[I[2]] - H[c]; px, pd, pz = x[I[0]], d[c], z[I[2]]; fall = -pd * .6 - pz * .8 - 7 * t; out = -pd * .8 + pz * .6 + 1.5 * t       # the pattern tumbles forward and down, and boils
        bil = billow(np.stack([px, out, fall], -1), step, t); lump = noise3(np.stack([px * .33 + 7, out * .33 + 9, fall * .33 + 4], -1).astype("f")); rise = T[c] * (.25 + 2.4 * (bil - .3) + 1.3 * (lump - .5)); body[I] = np.clip(.5 + (rise - hz) / (.5 + .75 * T[c]), 0, 1)
    # Mist torn off the top, streaming with the wind and thinning with height.
    src = np.clip(.10 * f + np.maximum(pitch, gone) * 1.1, 0, 1.2) * smooth(-9, -1, d) * smooth(12, 1, d) * fade * smooth(.2, .6, f); lift = 1.2 + 3.6 * fbm(X * .12 + 6, d * .1 + t * .4, 85, 3) * np.maximum(gone, .5 * pitch)
    I = np.nonzero((src > .03)[..., None] & (z[None, None] > (H - .3)[..., None]) & (z[None, None] < (H + 3.5 * lift)[..., None]))
    if len(I[0]):
        c = (I[0], I[1]); q = np.stack([x[I[0]], d[c] - 2.5 * t, z[I[2]] - .8 * t], -1).astype("f"); soft = .5 * noise3(q / 4.3) + .3 * noise3(q / 1.9 + 9) + .2 * noise3(q / .9 + 21); mist[I] = np.exp(-np.maximum(z[I[2]] - H[c], 0) / lift[c]) * src[c] * np.clip((soft - .43) / .22, 0, 1) ** 1.4 * .2
    thin = np.ones(n, "f")
    R = float(smooth(.04, 1.0, engulf))                          # the thinned part grows from nothing as she is buried, with a torn edge
    if R > .02:                                             # light must reach a man inside it, or metres of solid foam render black
        near = np.sqrt((x - at[0])[:, None, None] ** 2 + (y - at[1])[None, :, None] ** 2 + ((z - at[2])[None, None] * .6) ** 2); hot = np.nonzero((near < 9 * R) & (body + mist > .01)); q = np.stack([x[hot[0]], y[hot[1]] * .3 + 5.5 * t, z[hot[2]] + 1.2 * t], -1).astype("f")
        rush = .6 * noise3(q * .9 + 3) + .28 * noise3(q * 2.2 + 13) + .12 * noise3(q * 5 + 29); g = near[hot] / R; g = np.clip(g + 9 * (rush - .5) * smooth(2, 5, g), 0, 9) + 9 * smooth(7.5, 9, g); thin[hot] = .008 + .20 * smooth(.47, .66, rush) * smooth(.9, 3, g) + .8 * smooth(3.5, 9, g); mist *= thin
    e = max(4, int(2 / step))                                    # no hard box edges
    for ax in range(3): k = np.arange(n[ax]); s = [1, 1, 1]; s[ax] = -1; w = (smooth(0, e, k) * smooth(0, e, k[::-1])).reshape(s).astype("f"); body *= w; mist *= w
    # Inside the breaker the soft veil replaces the solid mass near the viewer.
    veil = 9 * thin * smooth(.35, .8, body) * (thin < .97); mist += veil.astype("f"); body *= thin >= .97; grids = []
    for name, a in (("density", body), ("mist", mist)): g = openvdb.FloatGrid(); g.copyFromArray(a.astype("f"), tolerance=.004); g.name = name; g.gridClass = openvdb.GridClass.FOG_VOLUME; g.transform = openvdb.createLinearTransform(voxelSize=step); g.transform.postTranslate(tuple(lo)); grids.append(g)
    openvdb.write(path, grids=grids); vol = bpy.data.volumes.new("whitewater"); vol.filepath = path; m = bpy.data.materials.get("whitewater")
    if not m:
        m = bpy.data.materials.new("whitewater"); m.use_nodes = True; m.node_tree.nodes.clear(); N = Nodes(m.node_tree); att = lambda n: N.n("Attribute", attribute_name=n).outputs["Fac"]
        move = N.n("CombineXYZ"); move.name = "tumble"; p = N.n("VectorMath", {0: N.n("TexCoord").outputs["Object"], 1: move.outputs[0]}, operation="ADD").outputs[0]; soft = N.n("TexNoise", {"Vector": p, "Scale": 2.3, "Detail": 9, "Roughness": .74}).outputs[0]
        solid = N.remap(N.math("SUBTRACT", att("density"), N.math("MULTIPLY", N.math("SUBTRACT", soft, .28), 1.9)), .02, .30, 0, 24); den = N.math("ADD", N.math("MULTIPLY", solid, N.math("GREATER_THAN", att("density"), .02)), att("mist"))
        v = N.n("VolumePrincipled", {"Color": (.93, .93, .93, 1), "Density Attribute": "", "Anisotropy": .1}); N.put(v.inputs["Density"], den); N.put(v.inputs["Emission Strength"], N.math("MULTIPLY", den, .006)); N.put(N.n("OutputMaterial").inputs["Volume"], v)      # foam is solid white within a hand's breadth, so it is dense and its creases stay sharp; the faint glow stands in for deep scattering that few bounces miss
    k = m.node_tree.nodes["tumble"].inputs; k[1].default_value = .85 * sea.speed * t; k[2].default_value = 1.2 * t; m.cycles.volume_interpolation = "CUBIC"; vol.materials.append(m); return link(bpy.data.objects.new("whitewater", vol))


def spray(sea, t, n=2200000, seed=5, life=2.4, eye=None):
    """Fine drops flung from the lip and the collapse. Each has its own birth
    time and is thrown from where the crest was then, so it flies free of the
    wave. Nearly all are smaller than a pixel and read as spume."""
    big = math.sqrt(2200000 / n)
    phase = np.random.default_rng(seed).random(n); cyc = np.floor(t / life + phase); tb = (cyc - phase) * life
    A = np.zeros((n, 9))
    for c in np.unique(cyc):                                     # reborn elsewhere each cycle
        g = np.random.default_rng([seed, int(c) + 1000]); m = cyc == c
        A[m] = np.column_stack([g.normal(size=(n, 7)), g.random((n, 2))])[m]
    x = A[:, 0] * 55; pitch, gone = sea.stage(x, tb); gust = fbm(x * .35 + 7, tb * .9, 13, 4)
    k = np.flatnonzero(A[:, 7] < 2 * (pitch * .5 + gone) * smooth(.25, .7, gust))
    if not len(k):
        k = np.arange(1)
    x, tb, gust, pitch, gone, A = x[k], tb[k], gust[k], pitch[k], gone[k], A[k]
    age = t - tb
    d = np.where(A[:, 8] < .55, -1.5 + 1.2 * A[:, 1], -2 - (6 + 3 * A[:, 1]) * gone); y = sea.line(x, tb) + d
    X, Y, Z, *_ = sea(x, y, tb, lip=False)
    clump = fbm(x * .9 + 5, tb * 2.4 + d * .5 + 5, 17, 5)
    size = np.clip(np.exp(-5.35 + .55 * A[:, 2]), .0025, .022)
    s = (1 - np.exp(-.7 * age)) / .7                             # distance under air drag
    up = (1 + 13 * clump ** 2 * gust * (.35 + gone) + .6 * A[:, 3]) * s - 2.6 * age ** 2 * np.clip(size / .007, .3, 1.5)
    P = np.stack([X + A[:, 4] * .3 * (1 + age) + 2 * s * (clump - .5),
                  Y - (sea.speed * .95 + 4 * clump + 2 * pitch) * s + A[:, 5] * .3 * (1 + age), Z + .2 + up], -1)
    size = size * big * smooth(life, life * .5, age)
    if eye is not None:                                          # none so close that it reads as a ball
        r = np.linalg.norm(P - np.array(eye), axis=1); size = size * np.clip(r / 22, .22, 1); far = r > 3.5; far[0] = True; P, size = P[far], size[far]
    return S.points("spray", P, size)


def gouts(sea, t, eye, n=420, each=260, life=1.7, seed=21, big=1.0):
    """Lumps of water breaking off the front of the collapse, each a cluster
    of drops that spreads and strings out as it flies."""
    ph = np.random.default_rng(seed).random(n); cyc = np.floor(t / life + ph); tb = (cyc - ph) * life; A = np.zeros((n, 8))
    for c in np.unique(cyc):
        m = cyc == c; A[m] = np.random.default_rng([seed, int(c) + 1000]).random((n, 8))[m]
    x = (A[:, 0] - .5) * 90; pitch, gone = sea.stage(x, tb); k = np.flatnonzero(A[:, 7] < .25 * pitch + 1.4 * gone)
    if not len(k):
        return None
    A, x, tb, pitch, gone = A[k], x[k], tb[k], pitch[k], gone[k]; age = t - tb
    d = np.where(A[:, 1] < .5, -1 - 2 * A[:, 2], -3 - 8 * gone * A[:, 2]); X, Y, Z, *_ = sea(x, sea.line(x, tb) + d, tb, lip=False)
    v = np.stack([(A[:, 3] - .5) * 5, -(sea.speed + 1 + 6 * A[:, 4]), 1.5 + 6 * A[:, 5] ** 2], -1)
    c = np.stack([X, Y, Z + .8], -1) + v * age[:, None]; c[:, 2] -= 4.9 * age ** 2; v = v.copy(); v[:, 2] -= 9.8 * age
    r = np.random.default_rng(seed + 1); G = r.normal(size=(len(k), each, 3)); s = (.10 + .30 * A[:, 6]) * (1 + 2.6 * age)
    P = c[:, None] + G * s[:, None, None] * (.35 + .65 * np.abs(r.normal(size=(len(k), each, 1)))) + v[:, None] * r.normal(0, .045, (len(k), each, 1)) * (1 + age[:, None, None])
    R = np.exp(r.normal(-4.7, .5, (len(k), each))) * big * smooth(life, life * .6, age)[:, None]
    P, R = P.reshape(-1, 3), R.ravel(); far = np.linalg.norm(P - np.array(eye), axis=1) > 3; far[0] = True
    return S.points("spray", P[far], np.clip(R[far] * np.clip(np.linalg.norm(P[far] - np.array(eye), axis=1) / 20, .25, 1), .002, .05))
