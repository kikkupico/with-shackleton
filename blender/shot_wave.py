"""The Great Wave, midnight, 5 May 1916 (docs/references.md): from astern, seen past
Shackleton at the tiller. Everything is a function of time, so frames render in any order.

Still, full sphere:   blender -b --python blender/shot_wave.py -- --width 5760 --samples 64
Flat motion test:     blender -b --python blender/shot_wave.py -- --flat --draft --frames 0:288 --out renders/motion
--frames a:b:step (or a,b,c) writes numbered EXRs into --out; tools/encode.py turns them into a video."""
import sys, os, argparse, glob, hashlib, inspect, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler
import great, ocean as ocean_, poses, render, sea as S, sky
from boat import aboard
from caird import HALF, COCKPIT, beam
from common import smooth
from rig import Rig

FPS = 24
ap = argparse.ArgumentParser()
ap.add_argument("--width", type=int); ap.add_argument("--samples", type=int)
ap.add_argument("--t", type=float, default=5.75); ap.add_argument("--frames")
ap.add_argument("--flat", action="store_true", help="ordinary 16:9 camera instead of the full sphere")
ap.add_argument("--draft", action="store_true", help="coarser sea, foam and spray")
ap.add_argument("--front", action="store_true", help="sphere, but only the view ahead")
ap.add_argument("--out", default="renders/wave.exr")
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
W = A.width or (640 if A.flat else 1920); N = A.samples or (16 if A.draft else 32)

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend"))
sc = bpy.context.scene
ocean = great.Great(18, 240, 20, seed=23, height=5.2, peak=100, white=.022, swell=(.30, 210, .8))
ocean.pale = .75; HIT = 240 / 20  # crest reaches the boat


YAW = math.pi - .22                                              # she runs north-east; the wave comes from the south-west, a little off the quarter
EYE = Vector((.30, -1.22, 1.50)); TURN = Matrix.Rotation(YAW, 4, "Z"); UPWAVE = np.array(TURN.to_3x3() @ EYE)      # you, in the cockpit, looking aft past the man at the tiller


def path():
    """The boat's ride for the whole shot: height, pitch, roll, drift per frame."""
    T = np.arange(-24, 24 * 22) / FPS; q = np.array([(0, 2.6), (0, -2.6), (-.9, 0), (.9, 0), (0, 0)]); c, s = math.cos(YAW), math.sin(YAW); q = q @ np.array([[c, s], [-s, c]])
    drift = -11 * smooth(HIT - .5, HIT + 1.6, T)                 # flung bodily along by the crest
    h = np.array([ocean(q[:, 0], q[:, 1] + dy, t, np.full(5, 1.5), lip=False)[2] for t, dy in zip(T, drift)])

    def ease(v, sec):
        k = np.exp(-.5 * (np.arange(-24, 25) / FPS / sec) ** 2); k /= k.sum()
        return np.convolve(np.pad(v, 24, "edge"), k, "valid")
    z = ease((h[:, :4].sum(1) + 2 * h[:, 4]) / 6, .1)
    pitch = ease(np.arctan2(h[:, 0] - h[:, 1], 5.2), .22) * .85; roll = ease(np.arctan2(h[:, 2] - h[:, 3], 1.8), .2) * .55
    # As the crest folds over, the real surface is higher than the smooth swell.
    # Lift the boat so the viewer's head stays above it.
    gx, gy = np.meshgrid(np.linspace(-4, 4, 33), np.linspace(-10, 12, 89)); need = np.zeros_like(T)
    for i in np.flatnonzero(np.abs(T - HIT) < 2.5):
        eye = Vector((0, drift[i], z[i])) + TURN.to_3x3() @ Euler((pitch[i], roll[i], 0)).to_matrix() @ EYE
        X, Y, Z = ocean(gx, gy + drift[i], T[i], np.full(gx.shape, .25))[:3]
        near = np.hypot(X - eye.x, Y - eye.y) < 1.1
        if near.any():
            need[i] = max(0, Z[near].max() + .55 - eye.z)
    wide = np.array([need[max(0, i - 5):i + 6].max() for i in range(len(T))])
    print("LIFT max", need.max().round(2), flush=True)
    # The blow: her stern is flung up, she is thrown over, then staggers.
    s = np.maximum(T - (HIT - .42), 0); kick = (s > 0) * np.exp(-s / .75) * (1 - np.exp(-s / .05))
    pitch = pitch - .20 * kick * np.cos(6.5 * s); roll = roll - .42 * kick * np.sin(5.2 * s + .35); z = z - .35 * kick * np.sin(8 * s)
    return T, z + ease(wide, .1), pitch, roll, drift


def track():
    """Working the ride out takes most of a minute, so keep it until the code changes."""
    src = b"".join(open(os.path.join(HERE, f), "rb").read() for f in ("great.py", "ocean.py", "common.py")) + inspect.getsource(path).encode(); f = os.path.join(HERE, "../renders", f"ride_{hashlib.md5(src).hexdigest()[:10]}.npy")
    if not os.path.exists(f):
        for old in glob.glob(os.path.join(HERE, "../renders/ride_*.npy")): os.remove(old)
        np.save(f, np.array(path()))
    return np.load(f)


TRACK = track()


def pose(t):
    z, pitch, roll, y = (float(np.interp(t, TRACK[0], v)) for v in TRACK[1:])
    return Matrix.Translation((0, y, z)) @ TURN @ Euler((pitch, roll, 0)).to_matrix().to_4x4(), pitch, roll


def drops(t, eye, n):
    """Spray blown past the boat on the wind, wrapping round a box."""
    r = np.random.default_rng(1); box = np.array([18.0, 21, 6]); v = np.array([.8, -13, -1.5])
    P = (r.random((n, 3)) * box + v * t + .15 * np.sin(t * 5 + r.random((n, 3)) * 9)) % box + np.array([-9, eye.y - 5, eye.z - 1.7])
    far = np.linalg.norm(P - np.array(eye), axis=1) > 1.6; k = np.random.default_rng(2)
    R = np.clip(k.lognormal(-6.7, .5, n), .0006, .004); V = np.tile(v, (n, 1)) + k.normal(0, 1.2, (n, 3)); thin = 1 / k.uniform(90, 300, n); solid = k.uniform(.10, .45, n)      # mist with a few drops in it, not dashes
    return S.streaks("drops", P[far], V[far], R[far], thin[far], solid[far])


def blow(t):
    """0..1: how hard the breaker is bursting over the boat."""
    return float(smooth(HIT - .75, HIT - .3, t) * smooth(HIT + 1.35, HIT + .4, t))


def torrent(t, eye, M, k, n=2600, each=26):
    """Water driven over the stern and through the boat: ragged gouts, each
    tearing into a string of drops of every size. M: her frame, turned to face the wave."""
    r = np.random.default_rng(31); life = .55; u = (t / life + r.random(n)) % 1; a = np.repeat(u * life, each); c = r.random((n, 5)); g = r.normal(0, 1, (n * each, 6))
    P0 = np.stack([(c[:, 0] - .5) * 4.2, 1 + 4 * c[:, 1], .7 + 1.9 * c[:, 2] ** 1.5], -1); V = np.stack([(c[:, 0] - .5) * 7, -11 - 6 * c[:, 3], 4.5 * c[:, 4] - 1], -1)
    V = np.repeat(V, each, 0) + g[:, :3] * (1.1, 1.6, 1.1)                       # the gout spreads as it flies
    P = np.repeat(P0, each, 0) + g[:, 3:] * (.05, .16, .05) + V * a[:, None]; P[:, 2] -= 4.9 * a ** 2; V[:, 2] -= 9.8 * a
    size = np.clip(r.lognormal(-6.0, .75, n * each), .0008, .010); open_ = 1 / r.uniform(90, 420, n * each); solid = r.uniform(.2, .9, n * each)
    m = np.array(M); near = np.linalg.norm(P - UPWAVE, axis=1); keep = np.repeat(r.random(n) < k, each) & (near > .75); keep[0] = True
    size *= np.clip(near / 2.2, .3, 1); solid *= smooth(.75, 1.6, near)          # nothing big or hard right at the lens
    return S.streaks("drops", P[keep] @ m[:3, :3].T + m[:3, 3], V[keep] @ m[:3, :3].T, size[keep], open_[keep], solid[keep])


def bilge(t, M, pitch, roll):
    """Water left in the cockpit: level with the horizon, sloshing, foamy."""
    fill = float(smooth(HIT - .2, HIT + .6, t))
    if fill <= 0:
        return None
    hw, y0, y1 = COCKPIT; X, Y = np.meshgrid(np.linspace(-hw, hw, 60), np.linspace(y0, y1, 80), indexing="ij"); s = max(0, t - HIT)
    Z = -.1 + .68 * fill - np.tan(pitch * .8) * (Y - (y0 + y1) / 2) + np.tan(roll * .8) * X
    Z += (.07 * np.sin(5.5 * t + 3 * Y) + .05 * np.sin(7.3 * t + 5 * X)) * math.exp(-s / 3) + .05 * (S.fbm(X * 4 + t * 1.5 + 9, Y * 4 + 9, 3, 4) - .5)
    ob = S.mesh("bilge", np.stack([X, Y, np.clip(Z, -.12, .92)], -1).reshape(-1, 3), S.grid_faces(60, 80), ocean_.material_(), True); ob.matrix_world = M
    f = np.clip(.35 + .9 * (S.fbm(X * 2.2 + 20 + .5 * t, Y * 2.2 + 20 - .8 * t, 4, 4) - .35), 0, 1)
    ob.data.attributes.new("foam", "FLOAT", "POINT").data.foreach_set("value", f.astype("f").ravel())
    ob.data.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.stack([X * 4 + .6 * t, Y * 4 - .9 * t, 0 * X], -1).astype("f").ravel())
    return ob


for n in ("shackleton", "crean", "mcnish"):                      # the others lie under the canvas
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
boss = aboard("helm_wave", bpy.data.objects["caird"])

rig = Rig(bpy.data.objects["caird"], ("reefed", "jib"), lee=-1, sheet=1.0, blow=1.0, helm=lambda t: float(poses.wave_helm(t)))


LIVE = []


def frame(t, vdb):
    for o in LIVE:
        d = o.data; bpy.data.objects.remove(o)
        {"MESH": bpy.data.meshes, "VOLUME": bpy.data.volumes}.get(d.rna_type.identifier.upper(), bpy.data.pointclouds).remove(d)
    M, pitch, roll = pose(t); inv = np.array(M.inverted()); z = M.translation.z
    bpy.data.objects["caird"].matrix_world = M
    boss.set(t); rig.set(t); ocean_.tick(t)
    eye = M @ EYE

    def inside(X, Y):
        x, y = (inv[k][0] * X + inv[k][1] * Y + inv[k][2] * z + inv[k][3] for k in (0, 1))
        return (np.abs(y) < HALF * .97) & (np.abs(x) < .86 * beam(np.clip(y / HALF, -1, 1)))
    ocean.boat = (M.translation.x, M.translation.y, z + .35, float(smooth(HIT - 1.3, HIT - .85, t) * smooth(HIT + 1.3, HIT + .5, t)))
    LIVE[:] = [S.surface(ocean, t, inside, (eye.x, eye.y), .5 if A.draft else 1, 58 if A.flat else None, ocean_.material_(wind=(.10, .995)), far=3),
               great.avalanche(ocean, t, vdb, .22 if A.draft else .16, engulf=3.2 * math.exp(-((t - HIT - .15) / .6) ** 2), at=tuple(eye)),
               great.spray(ocean, t, 900000 if A.draft else 2200000, eye=tuple(eye)), drops(t, eye, 7000),
               great.gouts(ocean, t, tuple(eye), big=1.6 if A.draft else 1), bilge(t, M, pitch, roll)]
    if blow(t) > .02:
        LIVE.append(torrent(t, eye, M @ TURN.inverted(), blow(t)))
    LIVE[:] = [o for o in LIVE if o]
    cam.location = eye
    tilt = 0
    if A.flat:                                                   # glance up as it towers
        tilt = math.radians(13) * float(smooth(HIT - 4, HIT - .9, t) * smooth(HIT + 1.6, HIT + .3, t)) - math.radians(36) * float(smooth(HIT + .9, HIT + 2.0, t) * smooth(HIT + 4.4, HIT + 3.2, t))  # then down at the water in the boat
    if A.flat:                                                   # knocked about; the 360 version stays level
        s = max(0, t - (HIT - .42)); j = math.exp(-s / .5) * (s > 0)
        cam.rotation_euler = (math.pi / 2 + tilt + .09 * j * math.sin(19 * s), .13 * j * math.sin(11 * s + .6), .07 * j * math.sin(14 * s))
    else:
        cam.rotation_euler = (math.pi / 2, 0, 0)


sky.storm(sc, sun=(.75, -.65), level=.18, energy=1.35)                 # midnight, overcast: just enough light that white water shows
c = bpy.data.cameras.new("cam"); c.clip_end = 20000; c.clip_start = .02
if A.flat:
    c.lens = 18; c.sensor_width = 36  # 90 degrees across
else:
    c.type = "PANO"; c.panorama_type = "EQUIRECTANGULAR"
cam = bpy.data.objects.new("cam", c); sc.collection.objects.link(cam); sc.camera = cam
render.setup(sc, N)
sc.render.resolution_x, sc.render.resolution_y = W, W * 9 // 16 if A.flat else W // 2
sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"
if A.front:
    sc.render.use_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = .3, .74, .44, .72

if A.frames:
    os.makedirs(A.out, exist_ok=True)
    jobs = [(i / FPS, os.path.join(A.out, f"{i:04d}.exr")) for i in (range(*map(int, A.frames.split(":"))) if ":" in A.frames else (int(f) for f in A.frames.split(",") if f))]
else:
    jobs = [(A.t, A.out)]
for t, out in jobs:
    out = os.path.abspath(out)
    if A.frames and os.path.exists(out):
        continue  # resume an interrupted run
    vdb = os.path.splitext(out)[0] + ".vdb"
    t0 = time.time(); frame(t, vdb); t1 = time.time()
    sc.render.filepath = out; bpy.ops.render.render(write_still=True); os.remove(vdb)
    print(f"FRAME {t:.2f}s setup {t1 - t0:.1f} render {time.time() - t1:.1f}", flush=True)
