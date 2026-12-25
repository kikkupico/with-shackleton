"""Real ground from data/ (South Georgia: Copernicus GLO-30; Elephant Island: REMA) in a shot's own metres:
origin at a lat/lon, +Y along a compass bearing, +X to the right of it."""
import json, math, os
import numpy as np

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


class Ground:
    def __init__(self, name, lat, lon, bearing, fine=None):
        """fine: a smaller, sharper map to lay over the first."""
        self.fine = fine and Ground(fine, lat, lon, bearing)
        m = json.load(open(f"{DATA}/{name}.json"))
        self.m, self.a = m, np.fromfile(f"{DATA}/{name}.bin", "<i2").reshape(m["height"], m["width"]) * m["scale"]
        self.lat, self.lon, b = lat, lon, math.radians(bearing)
        self.s, self.c = math.sin(b), math.cos(b)

    def __call__(self, x, y):
        """Height, smoothly (bicubic) interpolated. Off the map is deep sea."""
        x, y = np.asarray(x, float), np.asarray(y, float); m = self.m
        lat = self.lat + (y * self.c - x * self.s) / 111132
        lon = self.lon + (y * self.s + x * self.c) / (111320 * np.cos(np.radians(lat)))
        u = (lon - m["west"]) / (m["east"] - m["west"]) * m["width"] - .5
        v = (m["north"] - lat) / (m["north"] - m["south"]) * m["height"] - .5
        i, j = np.floor(u).astype(int), np.floor(v).astype(int); fu, fv = u - i, v - j

        def w(t):
            return (-.5 * t + t * t - .5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3, .5 * t + 2 * t * t - 1.5 * t ** 3, -.5 * t * t + .5 * t ** 3)
        out = 0; wu, wv = w(fu), w(fv)
        for q in range(4):
            for p in range(4):
                out = out + wu[p] * wv[q] * self.a[np.clip(j + q - 1, 0, m["height"] - 1), np.clip(i + p - 1, 0, m["width"] - 1)]
        off = (u < 0) | (v < 0) | (u > m["width"] - 1) | (v > m["height"] - 1)
        out = np.where(off, -40, out)
        if not self.fine: return out
        f = self.fine; lay = f.inset(lat, lon)                       # blend over the outer tenth of the fine map
        return np.where(lay > 0, out * (1 - lay) + f(x, y) * lay, out)

    def inset(self, lat, lon):
        m = self.m; u, v = (lon - m["west"]) / (m["east"] - m["west"]), (m["north"] - lat) / (m["north"] - m["south"])
        return np.clip(np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v)) * 10, 0, 1)
