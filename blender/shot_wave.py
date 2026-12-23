"""The Great Wave, one frame as a 360 equirectangular EXR.

blender -b --python blender/shot_wave.py -- [--width 1920] [--samples 32] [--t 0] [--crest 36] [--out renders/wave.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler
import render, sea as S, sky
from caird import HALF, beam

ap = argparse.ArgumentParser()
ap.add_argument("--width", type=int, default=1920); ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--t", type=float, default=0); ap.add_argument("--crest", type=float, default=36)
ap.add_argument("--height", type=float, default=14); ap.add_argument("--out", default="renders/wave.exr")
ap.add_argument("--front", action="store_true", help="render only the view ahead, for quick looks")
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend"))
sc = bpy.context.scene
ocean = S.Sea().rogue(A.height, A.crest)

# Float the boat on the water under bow, stern and beams.
def h(x, y): return float(ocean(np.array([x]), np.array([y]), A.t, np.array([1.5]))[2][0])
bow, stern, port, stbd, mid = h(0, 2.6), h(0, -2.6), h(-.9, 0), h(.9, 0), h(0, 0)
z = (bow + stern + port + stbd + 2 * mid) / 6
pitch = math.atan2(bow - stern, 5.2) * .85; roll = math.atan2(port - stbd, 1.8) * .55
M = Matrix.Translation((0, 0, z)) @ Euler((pitch, roll, 0)).to_matrix().to_4x4()
boat = bpy.data.objects["caird"]; boat.matrix_world = M
inv = np.array(M.inverted())
def inside(X, Y):
    y = inv[1][0] * X + inv[1][1] * Y + inv[1][2] * z + inv[1][3]; x = inv[0][0] * X + inv[0][1] * Y + inv[0][2] * z + inv[0][3]
    return (np.abs(y) < HALF * .97) & (np.abs(x) < .86 * beam(np.clip(y / HALF, -1, 1)))

S.surface(ocean, A.t, inside=inside)
S.whitewater(ocean, A.t, os.path.abspath(os.path.splitext(A.out)[0] + ".vdb"))
sp = S.spray(ocean, A.t)
r = np.random.default_rng(1); n = 700  # drops blown past the boat
P = np.stack([r.uniform(-9, 9, n), r.uniform(-7, 14, n), z + r.exponential(1.3, n) + .1], -1)
P = P[np.hypot(P[:, 0], P[:, 1] + 1.9) > 1.6]
S.points("drops", P, np.clip(r.lognormal(-5.7, .5, len(P)), .0015, .009))
sky.storm(sc)
# Horizon stays level: only the position follows the boat.
c = bpy.data.cameras.new("pano"); c.type = "PANO"; c.panorama_type = "EQUIRECTANGULAR"; c.clip_end = 20000; c.clip_start = .02
o = bpy.data.objects.new("pano", c); sc.collection.objects.link(o); sc.camera = o
o.location = M @ Vector((-.14, -1.95, 1.62)); o.rotation_euler = (math.pi / 2, 0, 0)
render.setup(sc, A.samples)
sc.render.resolution_x, sc.render.resolution_y = A.width, A.width // 2
sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"
sc.render.filepath = os.path.abspath(A.out)
print("SETUP", round(time.time() - t0, 1), "pitch", round(math.degrees(pitch), 1), "roll", round(math.degrees(roll), 1), "spray", len(sp.data.points), flush=True)
if A.front:
    sc.render.use_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = .3, .74, .44, .72
t0 = time.time(); bpy.ops.render.render(write_still=True); print("RENDER", round(time.time() - t0, 1), flush=True)
