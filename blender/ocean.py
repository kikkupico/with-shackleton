"""A natural sea: thousands of waves from a wind-sea spectrum, whitecaps where the
water really folds, foam that ages into lace, and surf that rears, topples and churns.

Deterministic in time like sea.Sea, and called the same way. The spectrum is cut
into bands of about an octave and a half, each on its own tile (sizes that never line
up) and dropped where the mesh is too coarse to carry it."""
import math
from concurrent.futures import ThreadPoolExecutor
import bpy
import numpy as np
from common import *

G = 9.81
POOL = ThreadPoolExecutor(5)                                      # numpy lets go of the interpreter, so separate moments can be worked out side by side
CUTS = [900, 210, 88, 36, 15, 6.2, 2.6, 1.05]                    # wavelengths (m) between bands


class Ocean:
    """height: significant wave height; peak: dominant wavelength; white: share of the
    surface breaking at any moment; swell: (share of energy, wavelength, direction)."""
    foamy = True
    linger = .7                                                  # seconds a fresh whitecap stays solid; short gives a narrow lip with torn foam behind it

    def __init__(self, seed=1, height=2.0, peak=60.0, wind=-math.pi / 2, white=.01, swell=(.25, 150.0, .5), chop=1.1):
        r = np.random.default_rng(seed); self.bands = []; N = 256; kp = 2 * math.pi / peak; ks = 2 * math.pi / swell[1]; var = [0, 0]; raw = []
        for hi, lo in zip(CUTS[:-1], CUTS[1:]):
            L = lo * N / 6.3 * r.uniform(.93, 1.07); f = np.fft.fftfreq(N, 1 / N) * 2 * math.pi / L; turn = r.uniform(0, 2 * math.pi); kx, ky = np.meshgrid(f, f, indexing="ij"); k = np.hypot(kx, ky); k[0, 0] = 1e9; th = np.arctan2(ky, kx) + turn
            on = (k >= 2 * math.pi / hi) & (k < 2 * math.pi / lo); dk = (2 * math.pi / L) ** 2; u = k / kp
            s = np.clip(9 * u ** -.9, 1.2, 9); D = np.abs(np.cos((th - wind) / 2)) ** (2 * s) * np.sqrt(s) + .02      # long waves march together, short ones scatter
            E = k ** -4.0 * np.exp(-1.25 / u ** 2) * 2.2 ** np.exp(-((np.sqrt(u) - 1) / .11) ** 2) * D * on * dk
            W = np.exp(-((k / ks - 1) / .16) ** 2) * np.abs(np.cos((th - wind - swell[2]) / 2)) ** 60 * on * dk
            var[0] += E.sum(); var[1] += W.sum(); raw.append((L, turn, kx, ky, k, E, W, (r.normal(size=(N, N)) + 1j * r.normal(size=(N, N))) / math.sqrt(2)))
        m0 = (height / 4) ** 2
        for L, turn, kx, ky, k, E, W, z in raw:
            A = z * np.sqrt(2 * (E * m0 * (1 - swell[0]) / var[0] + W * m0 * swell[0] / max(var[1], 1e-12))) ; w = np.sqrt(G * k); w[0, 0] = 0; self.bands.append((L, turn, kx, ky, k, A, w))
        self.chop, self.wind = chop, wind; p = r.uniform(-4000, 4000, (2, 60000)); J = np.concatenate([self.fold(p[0], p[1], t, 0 * p[0]) for t in (0.0, 40.0)])
        lo = np.quantile(J, .004); self.chop = min(chop, chop * .95 / max(1 - lo, 1e-6)); J = 1 - (1 - J) * self.chop / chop       # crests sharpen but never loop
        self.at = np.quantile(J, white); self.soft = max(.03, np.quantile(J, min(.5, white * 4)) - self.at)

    def tiles(self, i, t, what):
        """Fields of band i at time t, real grids twice as fine as the spectrum."""
        L, turn, kx, ky, k, A, w = self.bands[i]; h = A * np.exp(-1j * w * t); N = len(h); out = []; memo = {}
        for q in what:
            F = {"z": lambda: h, "x": lambda: 1j * kx / k * h, "y": lambda: 1j * ky / k * h, "xx": lambda: kx * kx / k * h, "yy": lambda: ky * ky / k * h, "xy": lambda: kx * ky / k * h}[q]()
            M = 2 * N; P = np.zeros((M, M), complex); H = N // 2; P[:H, :H] = F[:H, :H]; P[-H:, :H] = F[-H:, :H]; P[:H, -H:] = F[:H, -H:]; P[-H:, -H:] = F[-H:, -H:]; out.append((np.fft.ifft2(P).real * M * M).astype("f"))
        return L, turn, out

    @staticmethod
    def look(T, u, v):
        n = T[0].shape[0]; i, j = np.floor(u), np.floor(v); a, b = (u - i).astype("f"), (v - j).astype("f"); i, j = i.astype(np.int64) % n, j.astype(np.int64) % n; i2, j2 = (i + 1) % n, (j + 1) % n; w = (1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b; q = i * n + j, i2 * n + j, i * n + j2, i2 * n + j2
        return [sum(g.ravel()[k] * c for k, c in zip(q, w)) for g in T]

    def sample(self, x, y, t, sp, what, bands=None):
        out = {q: np.zeros(len(x), "f") for q in what}
        for i in (range(len(self.bands)) if bands is None else bands):
            lam = CUTS[i + 1]; near = np.flatnonzero(sp * 2.4 < lam * 1.5)
            if not len(near): continue
            L, turn, T = self.tiles(i, t, what); c, s = math.cos(turn), math.sin(turn); n = T[0].shape[0]; X, Y = x[near], y[near]; g = smooth(1.5, .8, sp[near] * 2.4 / lam).astype("f"); F = dict(zip(what, self.look(T, (X * c + Y * s) * n / L, (Y * c - X * s) * n / L)))
            if "x" in F: F["x"], F["y"] = F["x"] * c - F["y"] * s, F["x"] * s + F["y"] * c
            if "xx" in F: a, b, d = F["xx"], F["yy"], F["xy"]; F["xx"], F["yy"], F["xy"] = a * c * c + b * s * s - 2 * d * c * s, a * s * s + b * c * c + 2 * d * c * s, (a - b) * c * s + d * (c * c - s * s)
            for q in what: out[q][near] += F[q] * g
        return out

    def fold(self, x, y, t, sp, bands=None):
        """Jacobian of the sideways motion: small where a crest pinches and breaks."""
        F = self.sample(x, y, t, sp, ("xx", "yy", "xy"), bands); c = self.chop; return (1 - c * F["xx"]) * (1 - c * F["yy"]) - (c * F["xy"]) ** 2

    def __call__(self, x, y, t, spacing=None, lip=True):
        x, y = np.asarray(x, float), np.asarray(y, float); shape = x.shape; x, y = x.ravel(), y.ravel(); sp = np.zeros(len(x)) if spacing is None else np.asarray(spacing, float).ravel()
        F = self.sample(x, y, t, sp, ("z", "x", "y")); X, Y, Z = x + self.chop * F["x"], y + self.chop * F["y"], F["z"].astype(float); foam, aged = np.zeros(len(x)), np.zeros(len(x))
        if len(x) > 5000 and self.foamy:                                       # foam only where someone will see it
            k = np.flatnonzero(np.hypot(x - x.mean(), y - y.mean()) < 1400); c, s = math.cos(self.wind), math.sin(self.wind); u, v = x[k] * c + y[k] * s, y[k] * c - x[k] * s; torn = self.soft * (3.4 * (fbm(u * .22 + 5, v * .55 + 5, 51, 4) - .5) + 2.4 * (fbm(u * 1.1 + 5, v * 2.0 + 5, 52, 4) - .5)); thin = lambda J: smooth(self.at + self.soft, self.at - .5 * self.soft, J)
            backs = (0, .35, .8, 1.5, 2.6, 4.2, 6.5)            # what broke here a moment ago is still white
            for back, J in zip(backs, POOL.map(lambda b: self.fold(x[k], y[k], t - b, np.maximum(sp[k], .35), range(2, len(self.bands))), backs)):
                f = thin(J + torn); foam[k] = np.maximum(foam[k], f * math.exp(-(back / self.linger) ** 2)); aged[k] = np.maximum(aged[k], .85 * f * math.exp(-back / 3.0))
        return [v.reshape(shape) for v in (X, Y, Z, foam, 0 * x, y, aged)]


def phase(x, d, t, period, speed, seed):
    """Goes up by one each time a breaker passes."""
    far = np.linspace(-50, 150, 1600); travel = np.concatenate([[0], np.cumsum(np.diff(far) / speed((far[1:] + far[:-1]) / 2))])
    bend = 1.5 * (fbm(x * .045 + 3, x * 0 + t * .02 + 3, seed, 3) - .5) * 2 + .5 * (fbm(x * .35 + 7, d * .1 + t * .15, seed + 1, 3) - .5) + .10 * (fbm(x * 1.1, d * .3 + t * .6, seed + 2, 2) - .5)
    return (t + np.interp(d, far, travel) + bend) / period


def surf(x, d, t, period, speed, height, broken, seed=0, wide=2.6, rough=1.0):
    """Breakers coming in along falling d. speed(d) m/s; height(d) m; broken(d): 0 green
    water .. 1 all white. Returns lift, push (towards the shore), fresh and old foam."""
    c = speed(d); ph = phase(x, d, t, period, speed, seed); n = np.floor(ph); since = (ph - n) * period; until = (1 - ph + n) * period; H = height(d); B = broken(d)
    def one(i):
        big = .45 + 1.0 * vnoise(x * .055 + i * 7.3, i * 3.1 + 2, seed + 3); wave = H * big; own = vnoise(x * .16 + i * 5.7, i * 1.7 + t * .25, seed + 4) + .35 * (vnoise(x * .9 + i, i + t * .9, seed + 5) - .5)
        return wave, smooth(.12, .42, B * 1.35 - own * .75) * (B > .01)       # it topples in one place, then along the crest
    h, b = one(n); h2, b2 = one(n + 1); s = since * c; a = until * c
    Zb = h * (1 / np.cosh(np.minimum(s / (wide * 1.25), 30))) ; Za = h2 * np.exp(-(a / (wide * (.60 - .12 * b2))) ** 2); lift = np.maximum(Zb, Za)
    side = np.where(Zb >= Za, s, -a); hh, bb = np.where(Zb >= Za, h, h2), np.where(Zb >= Za, b, b2)
    boil = fbm(x * 1.25 + 5, side * 1.5 + t * 1.3 + n * 3, seed + 6, 3); roll = fbm(x * .6 + 2, n * 5 + t * .5, seed + 11, 2); fine = fbm(x * 5 + 5, side * 5 - t * 2.2 + 9, seed + 7, 3); front = np.exp(-(np.maximum(-side - .3, 0) / (.42 * wide)) ** 2) * np.exp(-np.maximum(side, 0) / .30)      # the white water tumbles down the shoreward side: from the sea you see only its ragged top
    lift = lift + rough * hh * bb * front * (.60 * (boil - .5) + .34 * (fine - .5)); push = hh * (.55 * bb + .25 * smooth(.0, .5, B)) * np.exp(-((side + .10) / .55) ** 2) * (.75 + .8 * (roll - .5))
    toe = .9 + 1.6 * fbm(x * .8 + 1, n * 5 + t * .3, seed + 8, 3); fresh = bb * smooth(.42, .0, side + .5 * (fine - .5)) * smooth(-toe - .7, -toe * .5, side + 1.4 * (boil - .5))
    old = .72 * b * np.exp(-since / (.42 * period)) * smooth(.36, .68, fbm(x * .33 + 2, d * .42 + n * 4, seed + 9, 4) + .30 * np.exp(-since / 1.2))
    streak = .26 * smooth(.02, .3, B) * smooth(.50, .74, fbm(x * .22 + 9, d * .5 + 1, seed + 10, 4))
    return lift, push, fresh, np.maximum(old, streak)


def swash(x, X, Y, Z, foam, aged, t, land, e, lim, seed=0):
    """Where the sea ends. The last of each swell runs up as a film that follows the ground,
    thins to nothing and drains back. land(x, y): the ground; e: metres inland of the still
    waterline; lim: how far up the water reaches just now. Returns Z, foam, aged and how thin
    the water is (1 at its very edge), which material_(shore=True) turns into transparency."""
    g = land(X, Y); lim = lim + 1.5 * (fbm(x * .45 + 3, x * 0 + t * .10, seed + 41, 3) - .5) + .55 * (fbm(x * 2.4 + 8, x * 0 + t * .22, seed + 42, 3) - .5); u = lim - e
    depth = np.maximum(Z - g, .055 * smooth(0, 1.1, u)); on = depth > 0; Z = np.where(on, g + depth, Z); thin = np.where(on, smooth(.13, 0, depth), 0)
    ragged = fbm(x * 1.7 + 5, e * 1.7 + t * .15, seed + 43, 4); near = smooth(2.6, .4, np.abs(u)) * (u > -.3); hold = smooth(-7, -1.5, e)
    front = np.exp(-(np.maximum(u - .10, 0) / .16) ** 2 - (np.minimum(u - .10, 0) / .07) ** 2) * smooth(.30, .52, ragged)      # a broken thread of foam along the leading edge
    foam = np.maximum(foam * (1 - .85 * hold), .85 * front * on); aged = np.maximum(aged * (1 - .55 * hold), on * np.maximum(.62 * near * smooth(.38, .62, ragged), .30 * smooth(5, 1, u) * smooth(.45, .7, ragged))); return Z, foam, aged, thin


def material_(name="brine", shore=False, wind=None):
    """wind: (x, y) of a storm that draws the old foam out into long threads."""
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; N = Nodes(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
    att = lambda n, o="Fac": N.n("Attribute", attribute_name=n).outputs[o]; rest, foam, aged = att("rest", "Vector"), att("foam"), att("aged"); clock = N.n("Value"); clock.label = clock.name = "clock"; T = clock.outputs[0]
    def drift(vx, vy): return N.n("VectorMath", {0: rest, 1: N.n("CombineXYZ", {0: N.math("MULTIPLY", T, vx), 1: N.math("MULTIPLY", T, vy)})}, operation="ADD").outputs[0]
    def noise(vec, scale, detail, w, rough=.55): return N.n("TexNoise", {"Vector": vec, "W": N.math("MULTIPLY", T, w), "Scale": scale, "Detail": detail, "Roughness": rough}, noise_dimensions="4D").outputs[0]
    # Foam: solid where fresh; then holes open and grow until only threads are left.
    swirl = N.n("TexNoise", {"Vector": rest, "Scale": 1.1, "Detail": 6}).outputs["Color"]; vec = N.n("VectorMath", {0: rest, 1: N.n("VectorMath", {0: swirl, 3: 1.1}, operation="SCALE").outputs[0]}, operation="ADD").outputs[0]
    age = N.math("ADD", aged, N.math("MULTIPLY", N.math("SUBTRACT", noise(rest, 2.3, 7, .12), .5), .55)); lace = None
    for scale, width in ((.8, .26), (2.7, .26), (8.5, .20)):
        e = N.n("TexVoronoi", {"Vector": vec, "Scale": scale, "Randomness": 1.0}, feature="DISTANCE_TO_EDGE").outputs["Distance"]; wall = N.math("MAXIMUM", N.math("MULTIPLY", age, width), .001); w = N.math("MAXIMUM", N.math("SUBTRACT", 1.0, N.math("DIVIDE", e, wall)), 0.0); lace = w if lace is None else N.math("MAXIMUM", lace, w)
    lace = N.math("MULTIPLY", N.remap(lace, .05, .85), N.math("MULTIPLY", N.remap(age, .05, .62), N.remap(noise(rest, .9, 5, .1), .34, .60, .12, 1))); grain = noise(rest, 9, 8, .5); rag = N.math("ADD", N.math("MULTIPLY", N.math("SUBTRACT", noise(rest, 2.2, 9, .6, .62), .5), 1.7), N.math("MULTIPLY", N.math("SUBTRACT", grain, .5), .9))
    solid = N.remap(N.math("ADD", foam, rag), .38, .92); solid = N.math("MULTIPLY", solid, N.remap(foam, .05, .25)); mask = N.math("MAXIMUM", solid, N.math("MULTIPLY", lace, .72))
    if wind:
        q = N.n("SeparateXYZ", {0: N.n("VectorMath", {0: rest, 1: N.n("VectorMath", {0: swirl, 3: .30}, operation="SCALE").outputs[0]}, operation="ADD").outputs[0]}); c, s = wind; along = N.math("ADD", N.math("MULTIPLY", q.outputs[0], c), N.math("MULTIPLY", q.outputs[1], s)); across = N.math("SUBTRACT", N.math("MULTIPLY", q.outputs[1], c), N.math("MULTIPLY", q.outputs[0], s)); thread = None
        for k, w, g in ((.16, .55, .9), (.45, 1.9, .85), (1.3, 6.0, .7)):
            n = N.n("TexNoise", {"Vector": N.n("CombineXYZ", {0: N.math("MULTIPLY", along, k), 1: N.math("MULTIPLY", across, w)}), "Scale": 1.0, "Detail": 7, "Roughness": .62}).outputs[0]
            n = N.math("MULTIPLY", N.remap(N.math("SUBTRACT", 1.0, N.math("MULTIPLY", N.math("ABSOLUTE", N.math("SUBTRACT", n, .5)), 2.0)), .90, 1.0), g); thread = n if thread is None else N.math("MAXIMUM", thread, n)
        mask = N.math("MAXIMUM", mask, N.math("MULTIPLY", N.math("MULTIPLY", thread, N.remap(aged, .04, .62)), N.remap(noise(rest, .35, 6, .1), .36, .62, .12, .72)))
    # Wind ripples that travel, in gusts: rough patches and slicks.
    gust = N.remap(noise(drift(.9, .5), .045, 4, .05), .36, .62, .35, 1.0); ripple = N.math("ADD", N.math("ADD", noise(drift(-.7, .5), 1.7, 6, .55), N.math("MULTIPLY", noise(drift(.45, .75), 4.6, 5, .9), .42)), N.math("MULTIPLY", noise(drift(-.2, -.35), 13, 3, 1.6), .13))
    milk = N.math("ADD", .010, N.math("MULTIPLY", N.math("MAXIMUM", foam, aged), .05)); N.put(b.inputs["Base Color"], N.n("CombineColor", {i: milk for i in range(3)})); b.inputs["Roughness"].default_value = .09; b.inputs["IOR"].default_value = 1.34
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": ripple, "Strength": N.math("MULTIPLY", gust, .62), "Distance": .17}))
    white = N.n("BsdfDiffuse", {"Color": (.80, .80, .80, 1)}); N.put(white.inputs["Normal"], N.n("Bump", {"Height": N.math("ADD", N.math("MULTIPLY", mask, .8), N.math("ADD", grain, noise(rest, 34, 4, .8))), "Strength": .9, "Distance": .05}))
    out = N.n("MixShader", {0: mask, 1: b.outputs[0], 2: white.outputs[0]})
    if shore:                                                    # the film at the water's edge: only its foam and its shine are left
        body = N.remap(N.math("ADD", att("thin"), N.math("MULTIPLY", N.math("SUBTRACT", noise(rest, 11, 6, .35), .5), .45)), .42, .97, 1, 0); out = N.n("MixShader", {0: N.math("MAXIMUM", body, mask), 1: N.n("BsdfTransparent").outputs[0], 2: out.outputs[0]})
    N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], out.outputs[0]); return m


def tick(t):
    m = bpy.data.materials.get("brine")
    if m: m.node_tree.nodes["clock"].outputs[0].default_value = t


def spatter(sea, t, line, period, x0, x1, eye, n=110000, seed=3, life=.9, reach=14):
    """Drops thrown up along the toppling crest. line(x, tb) -> points on the crest:
    y, how white it is there (0..1), wave height, and which way is ashore (-1 or 1)."""
    from sea import streaks
    ph = np.random.default_rng(seed).random(n); cyc = np.floor(t / life + ph); tb = (cyc - ph) * life; g = np.zeros((n, 8))
    for c in np.unique(cyc): m = cyc == c; g[m] = np.random.default_rng([seed, int(c) + 500]).random((n, 8))[m]
    x = x0 + (x1 - x0) * g[:, 0]; y, b, h, way = line(x, tb); gust = fbm(x * .8 + 3, tb * 1.7 + 3, seed, 3); k = np.flatnonzero(g[:, 1] < b * smooth(.38, .66, gust))
    if not len(k): return None
    x, y, h, tb, g, gust = x[k], y[k], h[k], tb[k], g[k], gust[k]; age = t - tb; z = h * .75 + .05
    V = np.column_stack([(g[:, 2] - .5) * 1.6, way * (1.2 + 2.0 * g[:, 3]), (.5 + 3.4 * g[:, 4] ** 2 * gust * 1.6) * np.sqrt(np.maximum(h, .05) / .6)]); P = np.column_stack([x, y, z]) + V * age[:, None]; P[:, 2] -= 4.9 * age ** 2; V[:, 2] -= 9.8 * age
    size = np.exp(-7.0 + 1.2 * g[:, 5]) * smooth(life, life * .5, age); ok = (P[:, 2] > -.1) & (np.linalg.norm(P - np.array(eye), axis=1) > 1.5); return streaks("spatter", P[ok], V[ok], size[ok], 1 / 55) if ok.any() else None
