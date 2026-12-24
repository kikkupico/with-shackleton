"""The Great Wave. Everything is a function of time, so frames render in any order.

Still, full sphere:   blender -b --python blender/shot_wave.py -- --width 5760 --samples 64
Flat motion test:     blender -b --python blender/shot_wave.py -- --flat --draft --frames 0:288 --out renders/motion
--frames a:b:step writes numbered EXRs into --out; tools/encode.py turns them into a video."""
import sys, os, argparse, glob, hashlib, inspect, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler
import great, ocean as ocean_, render, sea as S, sky
from act import Man, wobble
from caird import HALF, COCKPIT, beam
from common import smooth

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
ocean = great.Great(18, 175, 20, seed=23, height=5.2, peak=100, white=.022, swell=(.30, 210, .8))
HIT = 175 / 20  # crest reaches the boat


def path():
    """The boat's ride for the whole shot: height, pitch, roll, drift per frame."""
    T = np.arange(-24, 24 * 20) / FPS; q = np.array([(0, 2.6), (0, -2.6), (-.9, 0), (.9, 0), (0, 0)])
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
        eye = Vector((0, drift[i], z[i])) + Euler((pitch[i], roll[i], 0)).to_matrix() @ Vector((-.14, -1.95, 1.62))
        X, Y, Z = ocean(gx, gy + drift[i], T[i], np.full(gx.shape, .25))[:3]
        near = np.hypot(X - eye.x, Y - eye.y) < 1.1
        if near.any():
            need[i] = max(0, Z[near].max() + .55 - eye.z)
    wide = np.array([need[max(0, i - 5):i + 6].max() for i in range(len(T))])
    print("LIFT max", need.max().round(2), flush=True)
    # The blow: she is slammed back and over, then staggers.
    s = np.maximum(T - (HIT - .42), 0); kick = (s > 0) * np.exp(-s / .75) * (1 - np.exp(-s / .05))
    pitch = pitch + .20 * kick * np.cos(6.5 * s); roll = roll - .42 * kick * np.sin(5.2 * s + .35); z = z - .35 * kick * np.sin(8 * s)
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
    return Matrix.Translation((0, y, z)) @ Euler((pitch, roll, 0)).to_matrix().to_4x4(), pitch, roll


def drops(t, eye, n):
    """Spray blown past the boat on the wind, wrapping round a box."""
    r = np.random.default_rng(1); box = np.array([18.0, 21, 6]); v = np.array([.8, -13, -1.5])
    P = (r.random((n, 3)) * box + v * t + .15 * np.sin(t * 5 + r.random((n, 3)) * 9)) % box + np.array([-9, eye.y - 5, eye.z - 1.7])
    far = np.linalg.norm(P - np.array(eye), axis=1) > 1.6; k = np.random.default_rng(2)
    R = np.clip(k.lognormal(-5.7, .5, n), .0015, .008); V = np.tile(v, (n, 1)) + k.normal(0, 1.2, (n, 3))
    return S.streaks("drops", P[far], V[far], R[far])


def blow(t):
    """0..1: how hard the breaker is bursting over the boat."""
    return float(smooth(HIT - .75, HIT - .3, t) * smooth(HIT + 1.35, HIT + .4, t))


def torrent(t, eye, M, k, n=5200):
    """Water driven over the bow and through the boat, bursting off the men."""
    r = np.random.default_rng(31); life = .55; u = (t / life + r.random(n)) % 1; a = u * life; c = r.random((n, 5))
    P0 = np.stack([(c[:, 0] - .5) * 4.2, 1 + 4 * c[:, 1], .7 + 1.9 * c[:, 2] ** 1.5], -1); V = np.stack([(c[:, 0] - .5) * 7, -11 - 6 * c[:, 3], 4.5 * c[:, 4] - 1], -1)
    P = P0 + V * a[:, None]; P[:, 2] -= 4.9 * a ** 2; V[:, 2] -= 9.8 * a
    keep = (r.random(n) < k) & (np.linalg.norm(P - np.array([-.14, -1.95, 1.62]), axis=1) > .75)
    keep[0] = True; m = np.array(M); P = P[keep] @ m[:3, :3].T + m[:3, 3]; V = V[keep] @ m[:3, :3].T
    return S.streaks("drops", P, V, np.clip(r.lognormal(-5.3, .6, n)[keep], .002, .014), 1 / 45)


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


CREW = {n: Man(bpy.data.objects[n]) for n in ("shackleton", "crean", "mcnish")}


def crew(t, pitch, roll):
    """They watch it come, brace, are buried and thrown, then come up gasping."""
    s = t - (HIT - .42); hit = max(0.0, s)
    brace = float(smooth(HIT - 2.6, HIT - .7, t) * smooth(HIT + 2.3, HIT + 1.0, t))
    slam = (s > 0) * math.exp(-hit / .8) * (1 - math.exp(-hit / .07)); throw = slam * math.cos(5.0 * hit); after = float(smooth(HIT + 1.2, HIT + 2.6, t))
    for k, (name, m) in enumerate(CREW.items()):
        w = lambda i, r=1.0: wobble(t, k * 5 + i * 1.7, r)
        lean = -.55 * brace + .55 * throw - .22 * after            # duck behind the arms, get flung back, slump
        side = -.55 * roll + .06 * w(1) + .30 * slam * math.sin(6 * hit + k)
        gasp = after * .05 * math.sin(t * 5.5 + k)                  # breathing hard
        up = float(smooth(HIT - 5.5, HIT - 3, t)) * (1 - brace) * (1 - after)  # heads lift as it towers
        look = dict(shackleton=.55 * float(smooth(1.2, 2, t) * smooth(3.6, 2.8, t)), crean=-.3 * float(smooth(2.6, 3.2, t) * smooth(4.6, 4, t)), mcnish=0)[name]
        m.pose(hips=(.03 * w(2) + .10 * slam * math.sin(5 * hit), .02 * w(3) + .06 * brace - .12 * throw, -.13 * brace - .05 * after + .012 * w(4, 1.4)),
               hips_=(lean * .35 - pitch * .35, side * .4, 0), chest=(lean * .65 - pitch * .25 + gasp, side * .6, .07 * w(5) + look * .3),
               head=(-.35 * brace + .22 * up + .5 * throw - .3 * after + .06 * w(6), -.3 * side, .16 * w(7) * (1 - brace) + look + .4 * after * math.sin(t * 1.7 + k * 2)))


LIVE = []


def frame(t, vdb):
    for o in LIVE:
        d = o.data; bpy.data.objects.remove(o)
        {"MESH": bpy.data.meshes, "VOLUME": bpy.data.volumes}.get(d.rna_type.identifier.upper(), bpy.data.pointclouds).remove(d)
    M, pitch, roll = pose(t); inv = np.array(M.inverted()); z = M.translation.z
    bpy.data.objects["caird"].matrix_world = M
    crew(t, pitch, roll); ocean_.tick(t)
    eye = M @ Vector((-.14, -1.95, 1.62))

    def inside(X, Y):
        x, y = (inv[k][0] * X + inv[k][1] * Y + inv[k][2] * z + inv[k][3] for k in (0, 1))
        return (np.abs(y) < HALF * .97) & (np.abs(x) < .86 * beam(np.clip(y / HALF, -1, 1)))
    ocean.boat = (M.translation.x, M.translation.y, z + .35, float(smooth(HIT - 1.3, HIT - .85, t) * smooth(HIT + 1.3, HIT + .5, t)))
    LIVE[:] = [S.surface(ocean, t, inside, (eye.x, eye.y), .5 if A.draft else 1, 58 if A.flat else None, ocean_.material_(), far=3),
               great.avalanche(ocean, t, vdb, .22 if A.draft else .16, engulf=3.2 * math.exp(-((t - HIT - .15) / .6) ** 2), at=tuple(eye)),
               great.spray(ocean, t, 900000 if A.draft else 2200000, eye=tuple(eye)), drops(t, eye, 900),
               great.gouts(ocean, t, tuple(eye), big=1.6 if A.draft else 1), bilge(t, M, pitch, roll)]
    if blow(t) > .02:
        LIVE.append(torrent(t, eye, M, blow(t)))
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


sky.storm(sc)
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
    jobs = [(i / FPS, os.path.join(A.out, f"{i:04d}.exr")) for i in range(*map(int, A.frames.split(":")))]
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
