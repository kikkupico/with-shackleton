"""The first night out, midnight of 24-25 April 1916, some 30 miles north of Elephant Island: cold and clear,
a south-easter on the starboard quarter, the sea getting up. You are Worsley, steering north by the stars;
Shackleton sits against you, smoking. The others are below. One take of 45 s. The sky is the real one (heavens.py).

blender -b --python blender/shot_night.py -- [--t 3] [--frames 0:1080 --out renders/night_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Matrix, Vector
import film, heavens as H, sea as S, poses
from act import wobble
from boat import Ride, aboard, bursts, inside
from caird import HALF, beam, deck_z
from rig import Rig
import ocean as ocean_
from common import *

ap = film.args(argparse.ArgumentParser(), "renders/night.exr"); ap.add_argument("--star", type=float, help="how wide a star is drawn, in degrees; by default about a pixel"); A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
N0 = H.FIRST_NIGHT; J = H.julian(*N0["when"]); LAT, LON = N0["lat"], N0["lon"]; MOON = H.moon_seen(J, LAT, LON); rad, deg = np.radians, np.degrees
toward = lambda az, alt: np.array([math.sin(rad(az)) * math.cos(rad(alt)), math.cos(rad(az)) * math.cos(rad(alt)), math.sin(rad(alt))])      # she heads due north: north is +Y, east +X


def stars():
    """J2000 right ascension, declination (degrees), magnitude."""
    p = os.path.join(HERE, "../data/stars.npy")
    if not os.path.exists(p): sys.exit("data/stars.npy is missing: run tools/build-stars.py")
    return np.load(p).T


def milky(L, B):
    """How bright the Milky Way is at galactic longitude and latitude (radians): the bulge, the arms, the dark
    clouds along the middle, the Coalsack beside the Cross and the brighter patch in Carina."""
    L = (L + np.pi) % (2 * np.pi) - np.pi; c = np.cos(L); n = lambda f, k, o=6: fbm(L * 2.6 * f + 40, B * 4.2 * f + 40, k, o)      # the seam falls opposite the bulge, below the horizon here
    width = rad(7.5 + 5.5 * np.exp(-((1 - c) / .22))); glow = (.36 + .64 * np.exp(-(1 - c) / .55)) * np.exp(-(np.abs(B + .015) / width) ** 1.35); glow = glow * (.10 + 1.1 * n(1.7, 3) + .75 * n(5.5, 13)); at = lambda l, b, s: np.exp(-(((L - rad(l) + np.pi) % (2 * np.pi) - np.pi) ** 2 * np.cos(B) ** 2 + (B - rad(b)) ** 2) / rad(s) ** 2)
    rift = np.exp(-((B - rad(1.5) - .16 * (n(1.6, 9) - .5) - .07 * (n(6, 21) - .5)) / rad(1.2 + 3.4 * n(2.4, 17))) ** 2) * smooth(.36, .58, n(1.9, 5)) * (.45 + .55 * smooth(-.2, .8, c)); return np.maximum(glow * (1 - .72 * rift) * (1 - .92 * at(301.5, -.8, 2.9)) + .35 * at(287.5, -.8, 2.6) + .20 * at(306, 1, 4), 0)


def sky():
    """The whole sky painted on a sphere: airglow, the Milky Way, every star the eye can see, the moon."""
    w = 8192; h = w // 2; az = (np.arange(w) + .5) / w * 2 * np.pi - np.pi; alt = (np.arange(h) + .5) / h * np.pi - np.pi / 2; q = 4; a, b = np.meshgrid(az[q // 2::q], alt[q // 2::q]); up = np.maximum(np.sin(b), 0)
    # every eighth-degree patch, back to the equator of date, then to galactic
    p = rad(LAT); sd = np.sin(b) * np.sin(p) + np.cos(b) * np.cos(p) * np.cos(a); dec = np.arcsin(np.clip(sd, -1, 1)); ha = np.arctan2(-np.cos(b) * np.sin(a), np.sin(b) * np.cos(p) - np.cos(b) * np.sin(p) * np.cos(a)); ra = rad(H.sidereal(J, LON)) - ha
    P = [float(v) for v in H.precess(192.859, 27.128, J)]; r0, d0 = rad(P[0]), rad(P[1]); B = np.arcsin(np.clip(np.sin(d0) * np.sin(dec) + np.cos(d0) * np.cos(dec) * np.cos(ra - r0), -1, 1)); L = rad(122.932) - np.arctan2(np.cos(dec) * np.sin(ra - r0), np.sin(dec) * np.cos(d0) - np.cos(dec) * np.sin(d0) * np.cos(ra - r0))
    thin = np.exp(-.16 / np.maximum(up, .02)); m = toward(*MOON[:2]); near = np.arccos(np.clip(np.cos(b) * np.sin(a) * m[0] + np.cos(b) * np.cos(a) * m[1] + np.sin(b) * m[2], -1, 1))
    way = milky(L, B); base = .0022 + .0026 * np.exp(-up / .10) + .0100 * way * thin * (1 - .80 * np.exp(-near / .75)) + .0012 * np.exp(-near / .9) + .0030 * np.exp(-near / .16) + .010 * np.exp(-near / .022); base = np.where(b < 0, .004, base); im = np.repeat(np.repeat(base, q, 0), q, 1).astype("f"); k = np.array([1, 3, 4, 3, 1]) / 12
    for ax in (0, 1): im = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 2, "edge"), k, "valid"), ax, im)
    r, d, V = stars(); q_ = np.random.default_rng(1916); pw = (np.clip(way - .03, 0, None) * (1 - .85 * np.exp(-near / .75)) * thin ** 2 * np.cos(b) * (b > 0)).ravel(); pick = q_.choice(pw.size, 26000, p=pw / pw.sum()); ox, oy = (az[q // 2::q][pick % way.shape[1]] + q_.uniform(-1, 1, 26000) * q * np.pi / w), (alt[q // 2::q][pick // way.shape[1]] + q_.uniform(-1, 1, 26000) * q * np.pi / w)      # the dust of stars too faint for the catalogue: ours, thickest where the Milky Way is
    za, zh = H.horizon(*H.precess(r, d, J), J, LAT, LON); ok = zh > .3; za, zh, V = (za[ok] + 180) % 360 - 180, zh[ok], V[ok] + .16 / np.sin(rad(np.maximum(zh[ok], 2))) 
    za, zh, V = np.r_[za, deg(ox)], np.r_[zh, deg(oy)], np.r_[V, 6.3 + 1.5 * q_.random(26000) ** .5]
    s = max((A.star or (360 / A.width if A.pano else 84 / A.width)) * .42, 360 / w * .55); wide = s * (1 + .30 * np.clip(3.2 - V, 0, 4)); flux = .13 * 10 ** (-.29 * (V - 3)); flux[-26000:] *= .45      # a little flatter than nature, as the eye sees it
    for x, y, f, s in zip((za + 180) / 360 * w - .5, (zh + 90) / 180 * h - .5, flux, wide):
        sy = s / 180 * h; sx = sy / max(math.cos((y + .5) / h * math.pi - math.pi / 2), .02); n, m_ = int(3 * sy) + 1, int(3 * sx) + 1; iy = np.arange(int(y) - n, int(y) + n + 2).clip(0, h - 1); ix = np.arange(int(x) - m_, int(x) + m_ + 2); im[iy[:, None], ix[None] % w] += (f * np.exp(-.5 * ((iy - y) / sy) ** 2)[:, None] * np.exp(-.5 * ((ix - x) / sx) ** 2)[None]).astype("f")
    mz, mh = (MOON[0] + 180) % 360 - 180, MOON[1]; g = rad(.27); sz, sh = H.horizon(*H.sun(J)[:2], J, LAT, LON); sun = toward(float(sz), float(sh)); y0, x0 = (mh + 90) / 180 * h, (mz + 180) / 360 * w; iy, ix = np.arange(int(y0) - 12, int(y0) + 13), np.arange(int(x0) - 14, int(x0) + 15); A_, B_ = np.meshgrid(az[ix % w], alt[iy])
    e = np.array([math.cos(rad(mz)), -math.sin(rad(mz)), 0]); u = np.cross(e, m); D = np.stack([np.cos(B_) * np.sin(A_), np.cos(B_) * np.cos(A_), np.sin(B_)], -1); X, Y = D @ e / g, D @ u / g; R = np.hypot(X, Y); Z = np.sqrt(np.clip(1 - R ** 2, 0, 1)); lit = np.clip(X * (sun @ e) + Y * (sun @ u) - Z * (sun @ m), 0, 1) ** .6 * smooth(1.08, .92, R); im[iy[:, None], ix[None] % w] += (2.6 * lit + .012 * (R < 1)).astype("f")
    I = bpy.data.images.new("sky", w, h, alpha=False, float_buffer=True, is_data=True); I.pixels.foreach_set(np.stack([im, im, im, np.ones_like(im)], -1).ravel().astype("f")); I.update(); I.pack()
    W = bpy.data.worlds.new("night"); sc.world = W; W.use_nodes = True; N = Nodes(W.node_tree); v = N.n("SeparateXYZ", {0: N.n("TexCoord").outputs["Generated"]}); u = N.math("ADD", N.math("DIVIDE", N.math("ARCTAN2", v.outputs[0], v.outputs[1]), 2 * math.pi), .5); y = N.math("ADD", N.math("DIVIDE", N.math("ARCSINE", v.outputs[2]), math.pi), .5)
    T = N.n("TexImage", {0: N.n("CombineXYZ", {0: u, 1: y}).outputs[0]}); T.image = I; T.interpolation = "Linear"; T.extension = "REPEAT"; N.put(W.node_tree.nodes["Background"].inputs[0], T.outputs[0])
    l = bpy.data.lights.new("moon", "SUN"); l.energy = .34; l.angle = rad(.5); o = link(bpy.data.objects.new("moon", l)); o.rotation_euler = Vector(-m).to_track_quat("-Z", "Y").to_euler(); print("moon", [round(v, 2) for v in MOON], "stars", len(V), flush=True)


sky(); boat = bpy.data.objects["caird"]
for n in ("mcnish", "crean", "shackleton"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
import actors; actors.COAT = max(actors.COAT, .16)
boss = aboard("beside", boat); aboard_case = box("case", (0, -2.21, .30), (.86, .26, .60), bpy.data.materials["wood"], boat, bevel=.006)
rig = Rig(boat, ("main", "jib", "mizzen"), lee=-1, sheet=.95, blow=.62)
ocean = ocean_.Ocean(seed=31, height=2.1, peak=48, wind=2.36, white=.005, swell=(.35, 150, -2.2)); ride = Ride(ocean, lambda t: (-.10 * t, 1.35 * t), 48); EYES = Vector((-.20, -2.60, 1.70))
M_ = next(o[0] for o in boss.parts if o[0].name.startswith("mitts")); R_ = np.empty(len(M_.data.vertices) * 3, "f"); M_.data.attributes["rest"].data.foreach_get("vector", R_); R_ = R_.reshape(-1, 3); TIPS = np.flatnonzero(R_[:, 0] > 0); TIPS = TIPS[np.argsort(-np.abs(R_[TIPS, 0]))[:60]]      # the ends of his right-hand fingers
gm = bpy.data.materials.new("ember"); gm.use_nodes = True; GLOW = gm.node_tree.nodes["Principled BSDF"].inputs; GLOW["Emission Color"].default_value = (1, 1, 1, 1); paper = material("paper", .16, .7, .8); lamp = bpy.data.lights.new("ember", "POINT"); lamp.shadow_soft_size = .012; LAMP = link(bpy.data.objects.new("ember", lamp))
OVER = [(8.2, .55), (16.6, .35), (24.4, .9), (36.8, .6)]; LIVE = []      # "every other wave that hit her came over"


def cigarette(t, M):
    P = np.empty(len(M_.data.vertices) * 3, "f"); M_.data.vertices.foreach_get("co", P); tip = Vector(P.reshape(-1, 3)[TIPS].mean(0)); head, _ = boss.head(t); draw = float(poses.smoke(t)[1]); way = (tip - Vector(head)); way.z = 0; way = (way.normalized() + Vector((.1, .2, .1))).normalized(); a, b = M @ (tip - way * .012 + Vector((0, 0, .004))), M @ (tip + Vector((0, 0, .010)) + way * .042)
    from rig import cords
    LIVE.append(cords("cigarette", [([tuple(a), tuple(b)], .0042)], paper, None)); LIVE.append(cords("ember", [([tuple(b), tuple(b + (b - a) * .10)], .0043)], gm, None)); GLOW["Emission Strength"].default_value = 1.2 + 7 * draw; LAMP.location = b + (b - a) * .35; lamp.energy = .002 + .010 * draw


def shipped(M):
    """A sea slapping her weather quarter, its top blown in over the boat."""
    m = np.array(M); ev = []
    for i, (t0, k) in enumerate(OVER):
        def f(r, n, k=k):
            y = -1.2 + 2.6 * r.beta(2, 2, n); P = np.stack([np.asarray(beam(y / HALF)) + .12 + .1 * r.random(n), y, .25 + .35 * r.random(n)], -1); V = np.stack([-(1.0 + 3.4 * r.random(n)), .3 + 1.6 * r.random(n), (1.7 + 2.6 * r.random(n) ** 1.3) * (.6 + .5 * k)], -1); return P @ m[:3, :3].T + m[:3, 3], V @ m[:3, :3].T, np.exp(r.uniform(-7.2, -5.9, n))
        ev.append((t0, int(5200 * (.3 + k)), 60 + i, f))
    return ev


LOOK = [(0, 4, 2), (4.5, 4, 2), (9.5, -2, 62), (13.5, -6, 66), (15.5, 46, 6), (19.5, 44, 6), (23, 112, 8), (27, 108, 8), (30.5, 44, 8), (35, 40, 8), (39.5, 20, 46), (45, 10, 58)]      # where the flat test looks: degrees right of north, and up


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; eye = M @ (EYES + Vector((-.10 * roll, .06 * pitch, 0))); e = np.array(eye); LIVE.append(S.surface(ocean, t, inside(M), (eye.x, eye.y), .75, None, ocean_.material_())); ocean_.tick(t); boss.set(t); rig.set(t); bpy.context.view_layer.update(); cigarette(t, M)
    b = bursts("spray", t, shipped(M), puff=40, life=1.5, eye=e, keep=lambda P: np.linalg.norm(P - e, axis=1) > .7)
    if b: LIVE.append(b)
    T, az, up = zip(*LOOK); k = int(np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2)); f = float(smooth(T[k], T[k + 1], t)); cam.location = eye; cam.rotation_euler = (math.radians(90 + up[k] * (1 - f) + up[k + 1] * f) + .15 * pitch, .15 * roll, -math.radians(az[k] * (1 - f) + az[k + 1] * f))


cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))); sc.camera = cam; cam.data.lens = 20; cam.data.clip_start = .02; cam.data.clip_end = 20000; cam["ahead"] = 0.0
film.shoot(A, frame)
