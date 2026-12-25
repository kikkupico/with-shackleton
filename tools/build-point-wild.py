"""Build the Point Wild ground from the REMA 2 m survey (the Copernicus map is badly wrong on that coast).

Usage (Python with tifffile + imagecodecs + numpy + pillow):
    python tools/build-point-wild.py <49_04_1_2_2m_v2.0_dem.tif> data

Tile (public, no key, CC BY 4.0, credit the Polar Geospatial Center; 274 MB):
    https://pgc-opendata-dems.s3.us-west-2.amazonaws.com/rema/mosaics/v2.0/2m/49_04/49_04_1_2_2m_v2.0_dem.tif

Writes elephant-island (12 m, the whole north-east coast) and point-wild (2 m, laid over it).
REMA's sea mask cuts off the foot of the headland, the spit and the rock tower off its tip. Their
outlines here are read from Landsat 8 (15 m), lined up with REMA's coast; their heights are ours,
judged from photographs. See docs/references.md.
"""
import json, math, sys
import numpy as np
import tifffile
from PIL import Image, ImageDraw

LAT, LON, SEA = -61.0978, -54.8654, 23.55                         # local origin of the outlines; sea level above REMA's ellipsoid
KY, KX = 111410, 111600 * math.cos(math.radians(61.1))
E, AXIS, TS = .0818191908, 6378137., math.radians(71)
MC = math.cos(TS) / math.sqrt(1 - (E * math.sin(TS)) ** 2)
T = lambda p: np.tan(np.pi / 4 - p / 2) / ((1 - E * np.sin(p)) / (1 + E * np.sin(p))) ** (E / 2)
X0, X1, Y0, Y1, M = -700, 1500, -1400, 500, 2.                     # the 2 m patch, metres east and north of the origin

FOOT = [(285, -620), (305, -520), (322, -440), (345, -425), (400, -455), (450, -488), (560, -485), (700, -468), (760, -440), (810, -425), (880, -450), (930, -490), (1000, -512), (1020, -600), (1075, -670), (1000, -720), (700, -650), (400, -680)]
SPIT = [(312, -500), (300, -400), (262, -350), (215, -300), (150, -245), (172, -225), (215, -205), (185, -178), (205, -160), (240, -140), (262, -122), (300, -120), (318, -160), (335, -210), (338, -270), (335, -330), (342, -380), (368, -420), (410, -500)]
TOWER = [(196, -70), (205, -10), (203, 70), (235, 105), (290, 125), (320, 162), (355, 150), (420, 118), (452, 92), (440, 55), (385, 22), (330, -10), (300, -25), (290, -68), (250, -82)]


class Tile:
    """Reads only the blocks it needs."""
    def __init__(self, path):
        self.f = tifffile.TiffFile(path); self.p = self.f.pages[0]; g = {t.name: t.value for t in self.p.tags.values()}
        self.px, (self.x0, self.y0) = g["ModelPixelScaleTag"][0], g["ModelTiepointTag"][3:5]

    def window(self, r0, r1, c0, c1, step):
        p, n = self.p, self.p.tilewidth; across = math.ceil(p.imagewidth / n); r0, c0, r1, c1 = max(r0, 0), max(c0, 0), min(r1, p.imagelength), min(c1, p.imagewidth)
        out = np.full(((r1 - r0 + step - 1) // step, (c1 - c0 + step - 1) // step), SEA, "f")
        for j in range(r0 // n, (r1 - 1) // n + 1):
            for i in range(c0 // n, (c1 - 1) // n + 1):
                k = j * across + i
                if not p.databytecounts[k]: continue
                h = self.f.filehandle; h.seek(p.dataoffsets[k]); q = np.squeeze(p.decode(h.read(p.databytecounts[k]), k)[0])
                ys = np.arange(r0, r1, step); xs = np.arange(c0, c1, step); a = (ys >= j * n) & (ys < j * n + q.shape[0]); b = (xs >= i * n) & (xs < i * n + q.shape[1])
                out[np.ix_(a, b)] = q[np.ix_(ys[a] - j * n, xs[b] - i * n)]
        return np.where(out < -900, SEA, out), r0, c0

    def heights(self, lat, lon, step=1):
        r = AXIS * MC * T(np.radians(-lat)) / T(TS); l = np.radians(lon); u, v = (r * np.sin(l) - self.x0) / self.px - .5, (self.y0 - r * np.cos(l)) / self.px - .5
        a, r0, c0 = self.window(int(v.min()) - 4, int(v.max()) + 8, int(u.min()) - 4, int(u.max()) + 8, step); u, v = (u - c0) / step, (v - r0) / step
        ok = (u >= 0) & (v >= 0) & (u < a.shape[1] - 1) & (v < a.shape[0] - 1); i, j = np.clip(u.astype(int), 0, a.shape[1] - 2), np.clip(v.astype(int), 0, a.shape[0] - 2); f, g = u - i, v - j
        z = (a[j, i] * (1 - f) + a[j, i + 1] * f) * (1 - g) + (a[j + 1, i] * (1 - f) + a[j + 1, i + 1] * f) * g - SEA
        return np.where(ok & (z > 1.4), z, 0)


def dist(mask, m, limit=150):
    """Metres from each cell to the nearest True one."""
    d = np.where(mask, 0, 1e4)
    for _ in range(limit):
        e = d.copy()
        for a, b, w in ((0, 1, 1), (0, -1, 1), (1, 0, 1), (-1, 0, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)): e = np.minimum(e, np.roll(d, (a, b), (0, 1)) + w)
        if np.array_equal(e, d): break
        d = e
    return np.minimum(d, limit) * m


def blur(a, s):
    n = int(s * 3) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / s) ** 2); k /= k.sum()
    for ax in (0, 1): a = np.apply_along_axis(lambda q: np.convolve(q, k, "same"), ax, a)
    return a


def fbm(x, y, seed, octaves=5):
    t = np.random.default_rng(seed).random((256, 256)); out = tot = 0; amp = .5
    for _ in range(octaves):
        fx, fy = np.floor(x), np.floor(y); u, v = x - fx, y - fy; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v); a, b = fx.astype(int) & 255, fy.astype(int) & 255; c, d = (a + 1) & 255, (b + 1) & 255
        out = out + amp * ((t[b, a] * (1 - u) + t[b, c] * u) * (1 - v) + (t[d, a] * (1 - u) + t[d, c] * u) * v); tot += amp; amp *= .5; x, y = x * 2.03 + 17, y * 2.03 + 31
    return out / tot


def patch(tile):
    x, y = np.meshgrid(np.arange(X0, X1, M) + M / 2, np.arange(Y1, Y0, -M) - M / 2); z = tile.heights(LAT + y / KY, LON + x / KX); land = z > 0
    wx, wy = (fbm(x / 26, y / 26, 11) - .5) * 34, (fbm(x / 26, y / 26, 12) - .5) * 34      # ragged shores: look the outlines up a little aside
    ii = np.clip(((x + wx - X0) / M).astype(int), 0, x.shape[1] - 1); jj = np.clip(((Y1 - y - wy) / M).astype(int), 0, x.shape[0] - 1)

    def shape(P):
        im = Image.new("L", (x.shape[1], x.shape[0])); ImageDraw.Draw(im).polygon([((a - X0) / M, (Y1 - b) / M) for a, b in P], fill=1); return np.asarray(im)[jj, ii] > 0
    foot = shape(FOOT) | land; ds, dl = dist(~foot, M), dist(land, M); near = dl < 260
    edge = blur(np.where(land, z, 0.), 14) / np.maximum(blur(land.astype(float), 14), 1e-4); k = ds / np.maximum(ds + dl, 1)
    z = np.where(foot & ~land & near, edge * np.clip(k + (fbm(x / 38, y / 38, 3) - .5) * 2 * k * (1 - k), 0, 1) ** .8, z)
    seam = np.exp(-(np.where(land, dist(~land, M), dl) / 14) ** 2) * (foot & (y < -440) & (x > 270) & (x < 1100)); z = z * (1 - seam) + blur(z, 4) * seam
    spit = shape(SPIT); d = dist(~(spit | foot), M)
    low = 3.4 * (1 - np.exp(-d / 16)) + 4.6 * fbm(x / 17, y / 17, 5) ** 1.5 * (1 - np.exp(-d / 8)) - .6 + 20 * np.exp(-((x - 268) / 40) ** 2 - ((y + 160) / 34) ** 2) * np.clip(fbm(x / 13, y / 13, 6) * 2.6 - .85, 0, 1) * np.clip(d / 6, 0, 1)
    z = np.where(spit, np.maximum(z, low), z); tower = dist(~shape(TOWER), M) > 24; d = dist(~tower, M)   # the outline takes in the surf round it
    q = np.hypot((x - 276) / 30, (y - 14) / 36) + .55 * (fbm(x / 17, y / 17, 21) - .5); rise = 9 * (1 - np.exp(-d / 8)) + 64 * np.clip((1.25 - q) / .75, 0, 1) ** .8 * np.clip(d / 9, 0, 1)      # sheer-sided
    z = np.where(tower, np.maximum(rise * (.60 + .80 * fbm(x / 15, y / 15, 8)), .8), z)
    return np.where(z > .3, z, -np.minimum(40, .8 + dist(z > .3, M) * .10))


def save(out, name, z, west, east, north, south):
    z = np.clip(np.round(z * 10), -32768, 32767).astype("<i2"); z.tofile(f"{out}/{name}.bin")
    json.dump({"source": "REMA v2.0 2 m mosaic (Polar Geospatial Center, CC BY 4.0); low shore from Landsat 8, tools/build-point-wild.py", "width": z.shape[1], "height": z.shape[0], "scale": .1, "west": west, "east": east, "north": north, "south": south}, open(f"{out}/{name}.json", "w"), indent=1)
    print(name, z.shape, f"{z.nbytes / 1e6:.1f} MB, top {z.max() / 10:.0f} m")


if __name__ == "__main__":
    tile, out = Tile(sys.argv[1]), sys.argv[2]
    p = patch(tile); save(out, "point-wild", p, LON + X0 / KX, LON + X1 / KX, LAT + Y1 / KY, LAT + Y0 / KY)
    W, E_, N, S, m = -55.0, -54.63, -61.04, -61.15, 12; w, h = round((E_ - W) * KX / m), round((N - S) * KY / m)
    lon, lat = np.meshgrid(W + (np.arange(w) + .5) * (E_ - W) / w, N - (np.arange(h) + .5) * (N - S) / h); z = tile.heights(lat, lon, 4)
    save(out, "elephant-island", np.where(z > 0, z, -np.minimum(40, 1.5 + dist(z > 0, m, 40) * .10)), W, E_, N, S)
