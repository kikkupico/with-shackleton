"""The sound of a scene, made from what happens in it: python3 tools/sound.py wave|lee_shore [--video in.mp4 out.mp4]

Everything is placed around the viewer and mixed to first-order ambisonics (AmbiX:
W Y Z X, SN3D, 48 kHz), which a 360 player turns against the viewer's head. The same
mix is also folded down to headphone stereo for the flat tests.
Scene axes: +x right, +y ahead, +z up, metres from the viewer's head."""
import argparse, glob, math, os, subprocess, wave as wav
import numpy as np

SR = 48000; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "../renders")
BANDS = [20, 45, 90, 180, 360, 720, 1440, 2900, 5800, 11500, 20000]


def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def slow(n, rate, seed):
    """Wandering control curve, 0..1, changing about `rate` times a second."""
    r = np.random.default_rng(seed); k = np.arange(n) / SR * rate; v = r.random(int(k[-1]) + 3); i = k.astype(int); f = k - i; f = f * f * (3 - 2 * f); return v[i] * (1 - f) + v[i + 1] * f


def filt(x, gain):
    """Zero-phase filter; gain(f) for an array of frequencies."""
    n = len(x); m = 2 ** math.ceil(math.log2(n + 4096)); return np.fft.irfft(np.fft.rfft(x, m) * gain(np.fft.rfftfreq(m, 1 / SR)), m)[:n]


class Noise:
    """Noise split in octaves, so its colour can change from moment to moment."""
    def __init__(self, n, seed):
        x = np.random.default_rng(seed).normal(size=n); self.b = []
        for lo, hi in zip(BANDS[:-1], BANDS[1:]):
            y = filt(x, lambda f: np.exp(-.5 * (np.log2(np.maximum(f, 1) / math.sqrt(lo * hi)) / .42) ** 2)); self.b.append(y / y.std())

    def __call__(self, db):
        """db: level of each octave from 30 Hz to 15 kHz; numbers or curves."""
        return sum(y * 10 ** (np.asarray(d) / 20) for y, d in zip(self.b, db) if np.max(d) > -70)


class Mix:
    def __init__(self, sec, **trim): self.trim = trim; self.n = int(sec * SR); self.t = np.arange(self.n) / SR; self.a = np.zeros((4, self.n)); self.stems = {}

    def add(self, name, x, at, spread=0.0):
        """at: (x, y, z), numbers or curves. spread 0 a point .. 1 all around."""
        p = np.array([np.broadcast_to(np.asarray(v, float), self.n) for v in at]); p = p / np.maximum(np.linalg.norm(p, axis=0), 1e-6); s = 1 - spread; x = x * 10 ** (self.trim.get(name, 0) / 20)
        a = np.stack([x, -p[0] * x * s, p[2] * x * s, p[1] * x * s]); self.a += a; self.stems[name] = self.stems.get(name, 0) + a

    def hit(self, name, t0, x, at, spread=0.0):
        i = int(t0 * SR); y = np.zeros(self.n); j = max(0, -i); k = min(len(x), self.n - i)
        if k > j: y[i + j:i + k] = x[j:k]; self.add(name, y, at, spread)


def bubbles(n, times, seed, lo=350, hi=2600, long=.05):
    """Water: each bubble rings like a small bell, rising in pitch as it nears the surface."""
    r = np.random.default_rng(seed); y = np.zeros(n)
    for t0 in times:
        f = math.exp(r.uniform(math.log(lo), math.log(hi))); d = long * (900 / f) ** .5 * r.uniform(.5, 1.5); m = int(min(.35, d * 6) * SR); a = np.arange(m) / SR; i = int(t0 * SR)
        if i < 0 or i + m >= n: continue
        y[i:i + m] += r.uniform(.2, 1) ** 2 * np.sin(2 * math.pi * f * (a + r.uniform(.3, 2.2) * a * a)) * np.exp(-a / d) * np.minimum(1, a / .0015)
    return y


def arrivals(t, rate, seed):
    """Random moments, `rate` (a curve) of them a second."""
    r = np.random.default_rng(seed); p = np.cumsum(np.broadcast_to(rate, t.shape)) / SR; k = np.cumsum(r.exponential(size=int(p[-1] * 1.5) + 50)); k = k[k < p[-1]]; return np.interp(k, p, t)


def creak(sec, seed, low=1.0, rate=(26, 85)):
    """Timber or rope under strain: it sticks and slips, faster as it gives, and
    each slip rings the wood."""
    r = np.random.default_rng(seed); n = int(sec * SR); u = np.arange(n) / n; f = (rate[0] + (rate[1] - rate[0]) * np.sin(math.pi * u ** r.uniform(.6, 1.6)) ** 1.5) * (1 + .35 * (slow(n, 9, seed + 1) - .5)); ph = np.cumsum(f) / SR; k = np.flatnonzero(np.diff(np.floor(ph)) > 0)
    x = np.zeros(n); x[np.clip(k + r.normal(0, 25, len(k)).astype(int), 0, n - 1)] = r.uniform(.6, 1, len(k)) * np.sin(math.pi * u[k]) ** 1.2; x = filt(x, lambda f: 1 / (1 + (f / 700) ** 2)); x += .004 * r.normal(size=n) * np.sin(math.pi * u) ** 2
    modes = [(q * low * r.uniform(.9, 1.1), d) for q, d in ((170, 14), (310, 16), (540, 18), (890, 20), (1420, 22), (2300, 22), (3600, 18))]
    return filt(x, lambda f: sum(w / (1 + (Q * (f / m - m / np.maximum(f, 1))) ** 2) ** .5 for w, (m, Q) in zip((.6, .9, 1, .8, .5, .22, .08), modes)) * (f > 60))


def patter(t, rate, seed, lo=500, hi=2600):
    """Drops striking canvas and oilskin: soft pats, each with a trace of pitch."""
    r = np.random.default_rng(seed); y = np.zeros(len(t))
    for t0 in arrivals(t, rate, seed):
        d = r.uniform(.004, .014); m = int(7 * d * SR); i = int(t0 * SR); a = np.arange(m) / SR; f = math.exp(r.uniform(math.log(lo), math.log(hi)))
        if i + m < len(t): y[i:i + m] += r.uniform(.35, 1) ** 1.5 * (np.sin(2 * math.pi * f * a) + .5 * np.sin(2 * math.pi * f * 1.63 * a + 1)) * (1 - np.exp(-a / .0018)) * np.exp(-a / d)
    return filt(y, lambda f: 1 / (1 + (f / (1.3 * hi)) ** 4))


def level(x, db): return x * 10 ** (db / 20) / max(1e-9, np.sqrt(np.mean(x[np.abs(x) > 0] ** 2) if np.any(x) else 1))


def wave():
    """The Great Wave (blender/shot_wave.py): it hits at 12 s. You look aft, at the man
    steering and the wave behind him, so the bow, mast and rigging are at your back."""
    M = Mix(16.0, wind=-25, sea=-25, rigging=-11, rumble=-17, breaker=-27, crash=-15, impact=-13, buried=-26, draining=-10, bilge=-12, drips=-17, slap=-10, creak=-8, spray=-14); t, n = M.t, M.n; HIT = 240 / 20; far_ = lambda t: 240 - 20 * t; SLAM = HIT - .42; T, z, pitch, roll, drift = np.load(sorted(glob.glob(f"{OUT}/ride_*.npy"), key=os.path.getmtime)[-1]); P, R = np.interp(t, T, pitch), np.interp(t, T, roll)
    YAW = math.pi - .22; boat = lambda x, y, z: (math.cos(YAW) * x - math.sin(YAW) * y, math.sin(YAW) * x + math.cos(YAW) * y, z)      # from the boat's own axes to yours
    crest = far_(t); after = smooth(HIT + .3, HIT + 2.0, t); lee = smooth(HIT - 3.75, HIT - .75, t) * smooth(HIT + .2, HIT - .2, t)      # the wave shelters them from the wind just before it falls

    # Wind, from ahead and streaming past, with the rigging singing in the gusts.
    for i, (x, y) in enumerate([(-6, 8), (6, 8), (-9, -3), (9, -3), (0, -9)]):
        g = -31 + 9 * slow(n, .45, 10 + i) + 3 * slow(n, 2.5, 20 + i) - 9 * lee; N = Noise(n, 30 + i); M.add("wind", N([g - 20, g - 11, g - 4, g, g - 1, g - 4, g - 9, g - 16, g - 25, g - 36]), (x, y, 1.5))
    gust = np.clip(1.5 * slow(n, .55, 41) - .25, 0, 1) * (1 - .8 * lee); r = np.random.default_rng(44)
    for i, (x, f0) in enumerate([(-.9, 410), (.9, 465), (0, 610)]):
        f = f0 * (.86 + .30 * gust + .05 * slow(n, 3, 45 + i)); wob = filt(r.normal(size=n), lambda q: np.exp(-(q / 14) ** 2)); wob /= wob.std(); M.add("rigging", 10 ** (-41 / 20) * gust ** 2 * (1 + .6 * wob) * np.sin(2 * math.pi * np.cumsum(f) / SR + .7 * np.cumsum(wob) / SR * 40), boat(x, 3.0, 2.6))

    # The open sea on every side: each patch surges and sighs in its own time.
    for i in range(8):
        a = i * math.pi / 4 + .3; g = -35 + 10 * slow(n, .38, 60 + i) + 5 * after - 5 * lee; N = Noise(n, 70 + i); hiss = 7 * slow(n, .7, 80 + i); M.add("sea", N([g - 20, g - 11, g - 4, g, g + 1, g - 1, g - 8 + hiss * .5, g - 15 + hiss, g - 25 + hiss, g - 38 + hiss]), (9 * math.sin(a), 9 * math.cos(a), -1.5))

    # The great wave. Far off only a tremble in the chest; the crack as the peak goes
    # over; then a roar that spreads to both sides, brighter as the air between shrinks.
    dist = np.maximum(np.abs(crest), 2.5); past = smooth(-3, -75, crest); tremor = Noise(n, 90); q = slow(n, 5, 91) * 3; g = -21 - 20 * np.log10(dist / 12) * .75 + q - 9 * past; M.add("rumble", tremor([g, g + 2, g - 3, g - 12, g - 24, -99, -99, -99, -99, -99]), (-4, crest + 2, 5), .35)
    for i, x in enumerate((-4, -17, 10, -32, 26, -50, 45)):
        go = 95 - .8 * abs(x + 4); broke = smooth(go + 5, go - 45, crest); near = np.hypot(x * .8, np.maximum(np.abs(crest), 3)); boil = 5 * slow(n, 4, 100 + i) + 2 * slow(n, 10, 110 + i); g = -10 - 12 * np.log10(near / 8) + boil - 80 * (1 - broke) ** 2 - 8 * past - 7 * after; air = -.16 * near; N = Noise(n, 120 + i)
        M.add("breaker", N([g - 7, g - 2, g, g, g - 2, g - 4, g - 5 + air * .4, g - 7 + air * .7, g - 11 + air, g - 17 + air * 1.6]), (x, crest, 6 * smooth(-10, 20, crest) - 1.5))
    # Lumps of water crashing down the face.
    for k, t0 in enumerate(arrivals(t, 9 * smooth(HIT - 4.0, HIT - 1.8, t) * smooth(HIT + .4, HIT - .4, t), 130)):
        r = np.random.default_rng(131 + k); m = int(r.uniform(.12, .45) * SR); a = np.arange(m) / m; y = filt(r.normal(size=m), lambda f, c=r.uniform(120, 420): 1 / (1 + (f / c) ** 2)) * np.minimum(1, a / .04) * np.exp(-4 * a); far = max(6, far_(t0)); M.hit("crash", t0, level(y, -17 - 20 * math.log10(far / 14) - 6 * r.random()), (r.normal(-4, 12), far, 3))

    # The blow: hull, chest, everything; then buried in white water.
    m = int(1.6 * SR); a = np.arange(m) / SR; boom = np.sin(2 * math.pi * (31 * a + 40 * .11 * (1 - np.exp(-a / .11)))) * np.exp(-a / .38) * np.minimum(1, a / .004); M.hit("impact", SLAM, .62 * boom, (0, 3, -.5), .5)
    r = np.random.default_rng(140); knock = filt(r.normal(size=m) * np.exp(-a / .035), lambda f: sum(1 / (1 + (9 * (f / q - q / np.maximum(f, 1))) ** 2) ** .5 for q in (82, 131, 214, 370, 690))); M.hit("impact", SLAM, level(knock, -13), (0, 2.5, -.6)); M.hit("impact", SLAM + .31, level(knock, -21), (.8, .4, -1))
    bury = smooth(SLAM - .10, SLAM + .06, t) * np.exp(-np.maximum(t - HIT - .55, 0) / .50)
    for i in range(6):
        s = i * math.pi / 3; g = -15 + 5 * slow(n, 5, 150 + i) + 2 * slow(n, 11, 160 + i) - 75 * (1 - bury) ** 1.5; N = Noise(n, 170 + i); M.add("buried", N([g - 4, g, g + 1, g + 1, g, g - 2, g - 4, g - 7, g - 11, g - 17]), (3 * math.sin(s), 3 * math.cos(s), .8))
    M.add("buried", 10 ** (-21 / 20) * level(bubbles(n, arrivals(t, 260 * bury, 180), 181, 160, 1500, .06), 0) * smooth(0, .3, bury), (0, 1, .5), .6)

    # What is left: water draining off the deck, slopping about in the cockpit, dripping.
    pour = smooth(HIT + .3, HIT + .9, t) * np.exp(-np.maximum(t - HIT - .9, 0) / 1.4)
    for i, x in enumerate((-1.3, 1.3)): g = -30 + 6 * slow(n, 4, 190 + i) - 60 * (1 - pour) ** 2; M.add("draining", Noise(n, 195 + i)([-99, -99, g - 12, g - 5, g - 1, g, g - 1, g - 4, g - 9, g - 16]), (x, .8, -1.2)); M.add("draining", 10 ** (-33 / 20) * level(bubbles(n, arrivals(t, 110 * pour, 200 + i), 205 + i, 500, 3200, .03), 0) * smooth(0, .2, pour), (x, .8, -1.2))
    slosh = np.abs(np.sin(5.5 * t * .5 + 1)) ** 3 * smooth(HIT + .5, HIT + 1.3, t); M.add("bilge", 10 ** (-27 / 20) * level(bubbles(n, arrivals(t, 75 * slosh, 210), 211, 180, 1300, .05), 0) * smooth(0, .15, slosh + .1 * after), (.2, .7, -1.3), .2); g = -38 + 14 * slosh - 60 * (1 - after); M.add("bilge", Noise(n, 212)([-99, -99, g - 6, g, g, g - 3, g - 8, g - 15, g - 25, -99]), (.2 + .5 * np.sin(2.75 * t), .7, -1.3))
    M.add("drips", 10 ** (-32 / 20) * level(patter(t, .2 + 34 * after * np.exp(-np.maximum(t - HIT - 1.5, 0) / 3), 215, 420, 1900), 0), (.6, .8, -.4), .3)

    # The boat: water slapping her planks as she pitches, timber and rope complaining as she rolls.
    dip = np.gradient(P, 1 / SR); work = np.abs(np.gradient(R, 1 / SR)) + .6 * np.abs(dip); last = -9
    for i in np.flatnonzero((dip[1:-1] < dip[:-2]) & (dip[1:-1] <= dip[2:]) & (dip[1:-1] < -.05)):
        if t[i] - last < .7 or SLAM - .3 < t[i] < HIT + .9: continue
        last = t[i]; r = np.random.default_rng(int(i)); m = int(.7 * SR); a = np.arange(m) / SR; y = filt(r.normal(size=m), lambda f: 1 / (1 + (f / 500) ** 2) * (f > 50)) * np.minimum(1, a / .02) * np.exp(-a / .16); M.hit("slap", t[i], level(y, -29 + 14 * min(1, -dip[i] / .5)), boat(r.choice([-1, 1]) * 1.0, 2.6, -1.3)); M.hit("slap", t[i] + .05, level(bubbles(m, r.uniform(0, .4, 30), int(i), 300, 1800, .04), -36), boat(r.choice([-1, 1]) * 1.1, 1.5, -1.3))
    k = 0
    for t0 in arrivals(t, .35 + 5.0 * np.minimum(work, .45), 220):
        if SLAM - .1 < t0 < HIT + .5: continue
        r = np.random.default_rng(221 + k); k += 1; w = float(np.interp(t0, t, work)); at, low = [((0, 3.0, -.4), 1.0), ((-.7, .8, -.9), .8), ((.7, .6, -.9), .85), ((0, 3.0, 1.6), 1.7), ((.5, -1.0, -.8), .75)][r.integers(5)]; M.hit("creak", t0, level(creak(r.uniform(.25, .9), 300 + k, low, (r.uniform(14, 30), r.uniform(45, 110))), -39 + 12 * min(1, w / .4) + r.uniform(-4, 2)), boat(*at))
    M.hit("creak", SLAM + .55, level(creak(1.1, 399, .6, (18, 60)), -23), boat(0, 2, -.8))      # she groans under the weight
    M.add("spray", 10 ** (-37 / 20) * level(patter(t, 25 + 60 * gust + 240 * smooth(HIT - 2.15, HIT - .55, t) * smooth(HIT + 2, HIT + .6, t), 230), 0) * (.6 + .8 * smooth(HIT - 2.75, HIT - .75, t)), (0, 1.2, -.2), .45)

    # Ears full of water: for a moment the top goes out of everything.
    dull = np.array([filt(c, lambda f: 1 / (1 + (f / 650) ** 2)) for c in M.a]); wet = .88 * smooth(HIT - .02, HIT + .12, t) * smooth(HIT + 1.15, HIT + .55, t); M.a = M.a * (1 - wet) + 1.5 * dull * wet
    return M


def lee_shore():
    """The Lee Shore (blender/shot_lee_shore.py, 20 s). Its times come from the scene itself: run that with --sound first.
    The gale is on your right, off the starboard beam; the cliffs are on your left; the pump is at your knees."""
    D = np.load(f"{OUT}/lee_shore_heard.npz"); M = Mix(20.0, wind=-19, rigging=-4, sail=-14, sea=-25, crests=-25, surf=-27, cliffs=-25, aboard=-5, draining=-6, spray=-8, rain=-8, bailing=-8, pump=-5, bilge=-9, creak=-9); t, n = M.t, M.n; q = float(D["ahead"]); E = D["eye"]; up, P, R = (np.interp(t, D["T"], D[k]) for k in ("up", "pitch", "roll"))
    place = lambda x, y, z: (math.cos(q) * x + math.sin(q) * y, math.cos(q) * y - math.sin(q) * x, z)      # from the sea's axes to yours: the sphere faces the port bow
    boat = lambda x, y, z: place(x - E[0], y - E[1], z - E[2])
    bank = [Noise(n, 500 + i) for i in range(4)]
    class Shifted:                                                                                          # the same noise, seconds apart, passes for another
        def __init__(self, i): self.b = [np.roll(b, int((i // 4) * 2.37 * SR)) for b in bank[i % 4].b]
        __call__ = Noise.__call__
    N = [Shifted(i) for i in range(28)]; db = lambda v: 20 * np.log10(np.maximum(v, 1e-4)); hiss = lambda sec, seed, c, sharp=2: filt(np.random.default_rng(seed).normal(size=int(sec * SR)), lambda f: (f / c) / (1 + (f / c) ** sharp))
    gust = np.clip(.72 * up + .45 * slow(n, .6, 1) + .16 * slow(n, 2.4, 2) - .12, 0, 1.15)                   # full on the crests; down in the trough almost becalmed

    # The hurricane: out of the starboard side, tearing past the ears, moaning in the rigging, drumming the sail.
    for i, (x, y) in enumerate([(9, 2.4), (7, 8), (7, -5), (0, 9), (-8, -2)]):
        g = -33 + 17 * gust + 4 * slow(n, 3, 10 + i) - (0, 2, 2, 5, 8)[i]; M.add("wind", N[i]([g - 17, g - 8, g - 2, g, g - 1, g - 4, g - 9 + 3 * gust, g - 16 + 5 * gust, g - 25 + 6 * gust, g - 36 + 6 * gust]), place(x, y, 2.0))
    r = np.random.default_rng(20)
    for i, (at, f0) in enumerate([((-.9, .6, 2.4), 295), ((.9, .6, 2.4), 335), ((0, 2.8, 2.0), 440), ((0, -2.7, 2.2), 560)]):
        f = f0 * (.80 + .42 * gust + .05 * slow(n, 3, 21 + i)); w = filt(r.normal(size=n), lambda v: np.exp(-(v / 16) ** 2)); w /= w.std(); ph = 2 * math.pi * np.cumsum(f) / SR + 1.9 * np.cumsum(filt(r.normal(size=n), lambda v: np.exp(-(v / 9) ** 2))) / SR * 40
        M.add("rigging", 10 ** (-34 / 20) * gust ** 2.6 * np.clip(1 + .55 * w, 0, 3) * (np.sin(ph) + .25 * np.sin(2.01 * ph)), boat(*at))
    for k, t0 in enumerate(arrivals(t, 7 * np.clip(np.abs(np.gradient(up, 1 / SR)) * 2.2, 0, 1) + 1.2 * gust, 30)):      # the reefed lug shakes as the wind drops out of it and slams back
        r = np.random.default_rng(3000 + k); m = int(.16 * SR); a = np.arange(m) / SR; y = filt(r.normal(size=m), lambda f, c=r.uniform(130, 330): (f > 45) / (1 + (f / c) ** 3)) * np.minimum(1, a / .004) * np.exp(-a / r.uniform(.02, .05)); M.hit("sail", t0, level(y, -27 + 7 * r.random()), boat(-.3, .9, 2.2), .1)

    # The sea: surging everywhere, and roaring where the scene's own crests are toppling.
    for i in range(6):
        a = i * math.pi / 3; g = -34 + 7 * slow(n, .4, 40 + i) + 4 * up; h = 6 * slow(n, .7, 50 + i); M.add("sea", N[5 + i]([g - 14, g - 6, g - 1, g, g, g - 2, g - 8 + h * .5, g - 15 + h, g - 24 + h, g - 36 + h]), (9 * math.sin(a), 9 * math.cos(a), -1.5))
    C, B = D["crests"], D["breaking"]
    for j in range(12):
        k = np.flatnonzero(np.isclose(C[:, 1], j * math.pi / 6)); near = sum(np.convolve(np.pad(B[:, i], 3, "edge"), [.1, .2, .4, .2, .1, 0, 0], "same")[3:-3] * 14 / C[i, 0] for i in k); g = -17 + np.maximum(db(np.interp(t, D["T"], near)), -50) * .8 + 3 * slow(n, 6, 60 + j)
        M.add("crests", N[11 + j]([g - 10, g - 4, g, g, g - 1, g - 3, g - 5, g - 8, g - 13, g - 21]), place(20 * math.cos(j * math.pi / 6), 20 * math.sin(j * math.pi / 6), 1.0))

    # The cliffs: a line of breakers that never stops, and each great burst up the rock, late by the time the sound takes to come.
    for i, y in enumerate((-70, 10, 90)): g = -25 + 6 * slow(n, .35, 80 + i); M.add("surf", N[23 + i]([g - 1, g + 2, g, g - 4, g - 9, g - 14, g - 20, g - 28, g - 40, -99]), place(-85, y, 6))
    for k, ((x, y), t0, g) in enumerate(zip(D["spots"], D["when"], D["big"])):
        d = math.hypot(x, y); t1 = t0 + d / 343
        if not -3 < t1 < 20: continue
        r = np.random.default_rng(4000 + k); m = int((2.6 + 3 * g) * SR); a = np.arange(m) / SR; far = -16 * math.log10(d / 85) + 9 * math.log10(g); at = place(x, y, 12)
        y1 = filt(r.normal(size=m), lambda f: (f > 22) / (1 + (f / 75) ** 2)) * np.minimum(1, a / .025) * np.exp(-a / (.28 + .3 * g)); M.hit("cliffs", t1, level(y1, -11 + far), at, .15)
        y2 = filt(r.normal(size=m), lambda f: (f > 90) / (1 + (f / 650) ** 1.6) / (1 + (f / (420000 / d)) ** 2)) * smooth(0, .35, a) * np.exp(-a / (.8 + 1.0 * g)) * (.6 + .8 * slow(m, 7, 4200 + k)); M.hit("cliffs", t1, level(y2, -22 + far), at)

    # Seas coming aboard over the weather rail: a rush, the slam on her side, then water across the boat and over you.
    for k, (t0, g, y) in enumerate(D["seas"]):
        r = np.random.default_rng(5000 + k); m = int(1.8 * SR); a = np.arange(m) / SR; j = 20 * math.log10(.25 + .75 * g); hitx = boat(1.0, y, .5)
        lead = hiss(.7, 5100 + k, 900); e = np.linspace(0, 1, len(lead)); M.hit("aboard", t0 - .62, level(lead * e ** 3 * smooth(1, .93, e), -21 + j), boat(2.6, y, .8))
        boom = np.sin(2 * math.pi * (38 * a + 34 * .09 * (1 - np.exp(-a / .09)))) * np.exp(-a / (.16 + .16 * g)) * np.minimum(1, a / .003); M.hit("aboard", t0, 10 ** ((-8 + 1.2 * j) / 20) * boom, hitx, .4)
        knock = filt(r.normal(size=m) * np.exp(-a / .03), lambda f: sum(1 / (1 + (8 * (f / v - v / np.maximum(f, 1))) ** 2) ** .5 for v in (96, 150, 243, 410, 760))); M.hit("aboard", t0, level(knock, -32 + j), hitx)
        for i, (x, late) in enumerate([(.9, .02), (.1, .16), (-.9, .32)]):
            w = filt(r.normal(size=m), lambda f: (f > 70) / (1 + (f / 950) ** 1.7)) * smooth(0, .05, a) * np.exp(-a / (.26 + .34 * g)) * (.55 + .9 * slow(m, 16, 5200 + 10 * k + i)); M.hit("aboard", t0 + late, level(w, -15 - 1.5 * i + j), boat(x, .6 * y + .4 * E[1], 1.2))
        M.hit("draining", t0 + .35, level(bubbles(m, np.sort(r.exponential(.55, int(130 * g + 30))), 5300 + k, 300, 2600, .035), -27 + j), boat(-.4, -1.4, .2), .3)
    wash = sum(g * smooth(a0 + .05, a0 + .35, t) * np.exp(-np.maximum(t - a0 - .35, 0) / .8) for a0, g, _ in D["seas"]); M.add("spray", 10 ** (-33 / 20) * level(patter(t, 45 + 120 * gust + 330 * wash, 100), 0) * (.5 + .6 * gust + .9 * wash), (.6, .5, -.2), .4)
    g = -47 + 9 * gust; M.add("rain", N[26]([-99, -99, -99, g - 12, g - 7, g - 3, g, g, g - 2, g - 8]), place(3, .8, .5), .6)

    # The two men. The pot goes into the bilge, comes up and is flung to leeward; the plunger sucks and thuds, and the hose spits.
    F, (down, out), (stroke, rest) = D["F"], D["bail"], D["pump"]; rise = lambda c, v: F[1:][(c[1:] >= v) & (c[:-1] < v)]
    for k, t0 in enumerate(rise(down, .75)): m = int(.6 * SR); r = np.random.default_rng(6000 + k); M.hit("bailing", t0, level(bubbles(m, np.sort(r.gamma(3, .05, 34)), 6100 + k, 220, 1300, .05), -25 + 3 * r.random()), boat(.0, -1.3, .15)); M.hit("bailing", t0 + .05, level(creak(.05, 6200 + k, 2.6, (60, 90)), -34), boat(.0, -1.3, .15))
    for k, t0 in enumerate(rise(out, .6)): m = int(.7 * SR); a = np.arange(m) / SR; r = np.random.default_rng(6300 + k); w = hiss(.7, 6400 + k, 1100)[:m] * smooth(0, .05, a) * np.exp(-a / .13); M.hit("bailing", t0, level(w, -25), boat(-.9, -1.3, 1.1)); M.hit("bailing", t0 + .42, level(bubbles(m, np.sort(r.exponential(.08, 40)), 6500 + k, 350, 2200, .03), -33), boat(-2.6, -1.6, -.2))
    c = np.interp(t, F, stroke); v = np.gradient(c, 1 / SR); lift, push = np.clip(v / 3, 0, 1), np.clip(-v / 3, 0, 1); at = boat(.267, -1.85, .25); M.add("pump", N[27]([-99, -99, -56, -48, -44, -43, -46, -53, -62, -74]) * 1.6 * (lift ** 1.3 + .45 * push), at)
    M.add("pump", 10 ** (-30 / 20) * level(bubbles(n, arrivals(t, 85 * lift, 120), 121, 260, 1500, .04), 0) * smooth(0, .2, lift + .15), at); M.add("pump", 10 ** (-33 / 20) * level(bubbles(n, arrivals(t - .12, 95 * push, 122), 123, 500, 2600, .025), 0) * smooth(0, .15, push + .1), boat(.74, -1.4, .8))
    for k, t0 in enumerate(rise(-stroke, -.10)):
        if np.interp(t0, F, rest) < .5: m = int(.15 * SR); a = np.arange(m) / SR; M.hit("pump", t0, 10 ** (-23 / 20) * (np.sin(2 * math.pi * 128 * a) * np.exp(-a / .022) + .35 * np.sin(2 * math.pi * 540 * a) * np.exp(-a / .012)) * np.minimum(1, a / .001), at)
    slosh = np.clip(np.abs(np.gradient(R, 1 / SR)) * 2.2 + .5 * np.abs(np.gradient(P, 1 / SR)), 0, 1); M.add("bilge", 10 ** (-29 / 20) * level(bubbles(n, arrivals(t, 12 + 90 * slosh, 130), 131, 170, 1200, .055), 0) * (.35 + slosh), boat(.0, -1.6, .1), .25)

    # Her timber, as she is laid over and comes back.
    k = 0
    for t0 in arrivals(t, .5 + 5 * np.minimum(slosh, .6), 140):
        r = np.random.default_rng(7000 + k); k += 1; w = float(np.interp(t0, t, slosh)); at, low = [((0, .9, .7), 1.0), ((-.8, -1.2, .4), .8), ((.8, -1.4, .4), .85), ((0, .9, 2.2), 1.6), ((-.2, -2.9, .6), .72)][r.integers(5)]; M.hit("creak", t0, level(creak(r.uniform(.25, 1.0), 7100 + k, low, (r.uniform(14, 28), r.uniform(45, 105))), -34 + 9 * w + r.uniform(-4, 2)), boat(*at))
    return M


SCENES = {"wave": wave, "lee_shore": lee_shore}
LOOK = {"lee_shore": lambda t: np.radians(-62 - 30 + 158 * (smooth(4.6, 2.8, t) + smooth(12.2, 14.0, t)))}      # where the flat camera turns, leftwards from the middle of the sphere, as in the shot


def finish(a, peak=.89):
    """Ease the loudest moments under the ceiling: one slow-moving gain for all channels,
    so directions stay true and nothing is roughened. It starts down before the peak."""
    k = int(.002 * SR); m = a.shape[1] // k + 1; e = np.abs(a).max(0); e = np.pad(e, (0, m * k - len(e))).reshape(m, k).max(1); need = np.minimum(0, 20 * np.log10(peak / np.maximum(e, 1e-9))); w = 40
    g = np.lib.stride_tricks.sliding_window_view(np.pad(need, w, "edge"), 2 * w + 1).min(1)
    for i in range(1, m): g[i] = min(g[i], g[i - 1] + .024)     # let go at 12 dB a second
    h = np.hanning(2 * w + 1); g = np.convolve(np.pad(g, w, "edge"), h / h.sum(), "valid"); return np.clip(a * 10 ** (np.interp(np.arange(a.shape[1]) / k - .5, np.arange(m), g) / 20), -.99, .99)


def binaural(a, turn=0.0):
    """Headphone stereo from the ambisonic mix, looking `turn` radians to the left (a number or a curve): 14
    virtual loudspeakers heard by a simple spherical head (delay and shadow)."""
    D = [(math.sin(q), math.cos(q), 0) for q in np.arange(8) * math.pi / 4] + [(x * .577, y * .577, z * .577) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1) if z > 0 or y > 0]; c, s = np.cos(turn), np.sin(turn); W, Y, Z, X = a; a = (W, Y * c - X * s, Z, X * c + Y * s); n = len(W); m = 2 ** math.ceil(math.log2(n + 4096)); f = np.fft.rfftfreq(m, 1 / SR); W, Y, Z, X = (np.fft.rfft(v, m) for v in a); ears = []
    for side in (-1, 1):
        S = 0
        for x, y, z in D:
            sp = (W + 1.5 * (-x * Y + z * Z + y * X)) / len(D); ang = math.acos(max(-1, min(1, side * x))); late = .0875 / 343 * (-math.cos(ang) if ang < math.pi / 2 else ang - math.pi / 2); al = 1.05 + .95 * math.cos(ang * 180 / 150); w0 = 343 / .0875; w = 2 * math.pi * f; S = S + sp * (1 + 1j * al * w / (2 * w0)) / (1 + 1j * w / (2 * w0)) * np.exp(-1j * w * (late + .0004)) * (1 if y >= 0 else 1 / np.sqrt(1 + (f / 7000) ** 2))
        ears.append(np.fft.irfft(S, m)[:n])
    return np.array(ears) * 1.9


def write(path, a):
    q = np.clip(np.round(a.T * 8388607), -8388608, 8388607).astype("<i4").tobytes(); b = np.frombuffer(q, "u1").reshape(-1, 4)[:, :3].tobytes()
    with wav.open(path, "wb") as w: w.setnchannels(len(a)); w.setsampwidth(3); w.setframerate(SR); w.writeframes(b)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("scene", choices=SCENES); ap.add_argument("--video", nargs=2, metavar=("IN", "OUT")); ap.add_argument("--span", nargs=2, type=float, help="only these seconds of the scene"); ap.add_argument("--stems", help="also save each layer's ambisonics here (.npz)"); ap.add_argument("--flat", action="store_true", help="the stereo follows the turning of the shot's flat camera"); A = ap.parse_args()
    M = SCENES[A.scene](); a0, a1 = A.span or (0, len(M.t) / SR); k = slice(round(a0 * SR), round(a1 * SR)); fade = smooth(a0, a0 + .5, M.t) * smooth(a1, a1 - .6, M.t); a = finish((M.a * fade)[:, k]); st = binaural(a, LOOK[A.scene](M.t[k]) if A.flat and A.scene in LOOK else 0.0); st = finish(st * 10 ** (2 / 20), peak=.85); write(f"{OUT}/{A.scene}_ambix.wav", a); ST = f"{OUT}/{A.scene}_{'flat' if A.flat else 'stereo'}.wav"; write(ST, st)
    if A.stems: np.savez(A.stems, **{k: v.astype("f") for k, v in M.stems.items()})
    if A.video: subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", A.video[0], "-i", ST, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", A.video[1]], check=True)
    print(f"{A.scene}: {a.shape[1] / SR:.1f} s, layers {', '.join(M.stems)}")
