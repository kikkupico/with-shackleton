"""The Great Wave. Everything is a function of time, so frames render in any order.

Still, full sphere:   blender -b --python blender/shot_wave.py -- --width 5760 --samples 64
Flat motion test:     blender -b --python blender/shot_wave.py -- --flat --draft --frames 0:288 --out renders/motion
--frames a:b:step writes numbered EXRs into --out; tools/encode.py turns them into a video."""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler
import render, sea as S, sky
from caird import HALF, beam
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
ocean = S.Sea().rogue(14, 105, 12)
HIT = 105 / 12  # crest reaches the boat


def path():
    """The boat's ride for the whole shot: height, pitch, roll, drift per frame."""
    T = np.arange(-24, 24 * 20) / FPS; q = np.array([(0, 2.6), (0, -2.6), (-.9, 0), (.9, 0), (0, 0)])
    drift = -7 * smooth(HIT - .5, HIT + 1.6, T)                 # flung bodily along by the crest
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
    return T, z + ease(wide, .1), pitch, roll, drift


TRACK = path()


def pose(t):
    z, pitch, roll, y = (float(np.interp(t, TRACK[0], v)) for v in TRACK[1:])
    return Matrix.Translation((0, y, z)) @ Euler((pitch, roll, 0)).to_matrix().to_4x4(), pitch, roll


def drops(t, eye, n):
    """Spray blown past the boat on the wind, wrapping round a box."""
    r = np.random.default_rng(1); box = np.array([18.0, 21, 6]); v = np.array([.8, -13, -1.5])
    P = (r.random((n, 3)) * box + v * t + .15 * np.sin(t * 5 + r.random((n, 3)) * 9)) % box + np.array([-9, eye.y - 5, eye.z - 1.7])
    P = P[np.linalg.norm(P - np.array(eye), axis=1) > 2.8]
    return S.points("drops", P, np.clip(np.random.default_rng(2).lognormal(-5.7, .5, len(P)), .0015, .009))


LIVE = []


def frame(t, vdb):
    for o in LIVE:
        d = o.data; bpy.data.objects.remove(o)
        {"MESH": bpy.data.meshes, "VOLUME": bpy.data.volumes}.get(d.rna_type.identifier.upper(), bpy.data.pointclouds).remove(d)
    M, pitch, roll = pose(t); inv = np.array(M.inverted()); z = M.translation.z
    bpy.data.objects["caird"].matrix_world = M
    eye = M @ Vector((-.14, -1.95, 1.62))

    def inside(X, Y):
        x, y = (inv[k][0] * X + inv[k][1] * Y + inv[k][2] * z + inv[k][3] for k in (0, 1))
        return (np.abs(y) < HALF * .97) & (np.abs(x) < .86 * beam(np.clip(y / HALF, -1, 1)))
    LIVE[:] = [S.surface(ocean, t, inside, (eye.x, eye.y), .5 if A.draft else 1, 58 if A.flat else None),
               S.whitewater(ocean, t, vdb, .28 if A.draft else .16, engulf=3.2 * math.exp(-((t - HIT - .15) / .6) ** 2), at=tuple(eye)),
               S.spray(ocean, t, 350000 if A.draft else 2200000, eye=tuple(eye)), drops(t, eye, 700)]
    cam.location = eye
    tilt = 0
    if A.flat:                                                   # glance up as it towers
        tilt = math.radians(13) * float(smooth(HIT - 4, HIT - .9, t) * smooth(HIT + 1.6, HIT + .3, t))
    cam.rotation_euler = (math.pi / 2 + tilt, 0, 0)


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
