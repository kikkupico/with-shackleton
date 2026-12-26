"""Where the moon and stars stood at a given moment and place. numpy only.
python3 blender/heavens.py prints the sky for the first night out."""
import math
import numpy as np

rad, deg = np.radians, np.degrees
FIRST_NIGHT = dict(when=(1916, 4, 25, 3.7), lat=-60.6, lon=-54.9)  # midnight by the sun, some 30 miles north of Elephant Island (45 by daybreak: Worsley)


def julian(y, m, d, h):
    if m < 3: y, m = y - 1, m + 12
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + h / 24 + 2 - y // 100 + y // 400 - 1524.5


def sidereal(J, lon): return (280.46061837 + 360.98564736629 * (J - 2451545.0) + lon) % 360


def horizon(ra, dec, J, lat, lon):
    """RA and declination of date, in degrees -> azimuth from north through east, altitude."""
    H, d, p = rad(sidereal(J, lon) - np.asarray(ra, float)), rad(np.asarray(dec, float)), rad(lat); alt = np.arcsin(np.sin(p) * np.sin(d) + np.cos(p) * np.cos(d) * np.cos(H))
    return deg(np.arctan2(-np.cos(d) * np.sin(H), np.sin(d) * np.cos(p) - np.cos(d) * np.sin(p) * np.cos(H))) % 360, deg(alt)


def precess(ra, dec, J):
    """J2000 -> the equator and equinox of date (IAU 1976)."""
    T = (J - 2451545.0) / 36525; z, Z, th = (rad(v / 3600) for v in (2306.2181 * T + .30188 * T * T, 2306.2181 * T + 1.09468 * T * T, 2004.3109 * T - .42665 * T * T)); a, d = rad(np.asarray(ra, float)), rad(np.asarray(dec, float))
    A, B, C = np.cos(d) * np.sin(a + z), np.cos(th) * np.cos(d) * np.cos(a + z) - np.sin(th) * np.sin(d), np.sin(th) * np.cos(d) * np.cos(a + z) + np.cos(th) * np.sin(d); return deg(np.arctan2(A, B) + Z) % 360, deg(np.arcsin(np.clip(C, -1, 1)))


def sun(J):
    n = J - 2451545.0; g = rad(357.528 + .9856003 * n); L = 280.460 + .9856474 * n + 1.915 * np.sin(g) + .020 * np.sin(2 * g); return equator(L, 0, J) + (L % 360,)


def equator(L, B, J):
    e = rad(23.4393 - .0130 * (J - 2451545.0) / 36525); L, B = rad(L), rad(B); return deg(np.arctan2(np.sin(L) * np.cos(e) - np.tan(B) * np.sin(e), np.cos(L))) % 360, deg(np.arcsin(np.sin(B) * np.cos(e) + np.cos(B) * np.sin(e) * np.sin(L)))


def moon(J):
    """The main terms of the lunar theory: good to a few tenths of a degree. RA, dec, longitude."""
    T = (J - 2451545.0) / 36525; L, D, M, m, F = (218.3165 + 481267.8813 * T, 297.8502 + 445267.1115 * T, 357.5291 + 35999.0503 * T, 134.9634 + 477198.8676 * T, 93.2721 + 483202.0175 * T); s = lambda x: np.sin(rad(x))
    lon = L + 6.289 * s(m) + 1.274 * s(2 * D - m) + .658 * s(2 * D) + .214 * s(2 * m) - .185 * s(M) - .114 * s(2 * F) + .059 * s(2 * D - 2 * m) + .057 * s(2 * D - M - m) + .053 * s(2 * D + m) + .046 * s(2 * D - M) - .041 * s(M - m)
    lat = 5.128 * s(F) + .281 * s(m + F) + .278 * s(m - F) + .173 * s(2 * D - F); return equator(lon, lat, J) + (lon % 360,)


def moon_seen(J, lat, lon):
    """Azimuth, altitude (with parallax), how much of the disc is lit."""
    ra, dec, L = moon(J); az, alt = horizon(ra, dec, J, lat, lon); return float(az), float(alt - .95 * math.cos(rad(alt))), float((1 - math.cos(rad(L - sun(J)[2]))) / 2)


if __name__ == "__main__":
    w = FIRST_NIGHT; y, m, d, h = w["when"]
    J = julian(2000, 1, 1, 12); print("check J2000:", J); J = julian(1992, 4, 12, 0); print("check moon 1992-04-12 (Meeus: RA 134.69, dec 13.77, lon 133.16):", [round(float(v), 2) for v in moon(J)])
    print("moon phase 1916 (longitude from the sun):", [(q, round(float((moon(julian(1916, 4, q, 0))[2] - sun(julian(1916, 4, q, 0))[2]) % 360))) for q in (17, 18, 24, 25)])
    B = {"Acrux": (186.650, -63.099), "Mimosa": (191.930, -59.689), "Gacrux": (187.791, -57.113), "Rigil Kent": (219.902, -60.834), "Hadar": (210.956, -60.373), "Canopus": (95.988, -52.696), "Antares": (247.352, -26.432), "Spica": (201.298, -11.161), "Achernar": (24.429, -57.237), "Sirius": (101.287, -16.716), "Arcturus": (213.915, 19.182), "Vega": (279.235, 38.784)}
    for dh in (-5, -3, 0, 3, 5):
        J = julian(y, m, d, h + dh); a, k = horizon(*sun(J)[:2], J, w["lat"], w["lon"]); print(f"\n{(24 + dh) % 24:02d}:00  sun {k:.0f} high; moon azimuth {moon_seen(J, w['lat'], w['lon'])[0]:.0f}, {moon_seen(J, w['lat'], w['lon'])[1]:.0f} high, {moon_seen(J, w['lat'], w['lon'])[2]:.0%} lit")
        print("  ", "; ".join(f"{n} {a:.0f}/{k:.0f}" for n, (a, k) in ((n, horizon(*precess(*p, J), J, w["lat"], w["lon"])) for n, p in B.items()) if k > 0))
