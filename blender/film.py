"""Render one still, or a run of numbered frames: flat, or --pano for the full sphere."""
import math, os, time
import bpy
import mathutils
import render

FPS = 24


def args(ap, out):
    ap.add_argument("--width", type=int, default=960); ap.add_argument("--samples", type=int, default=48); ap.add_argument("--t", type=float, default=0)
    ap.add_argument("--frames", help="a:b:step, or a,b,c: written as numbered EXRs into --out"); ap.add_argument("--out", default=out)
    ap.add_argument("--pano", action="store_true", help="the whole sphere: level horizon, one fixed heading"); return ap


def shoot(A, frame):
    """frame(t, tmp) updates the scene; tmp is a path stem for scratch files."""
    sc = bpy.context.scene; render.setup(sc, A.samples); sc.render.resolution_x, sc.render.resolution_y = A.width, A.width // 2 if A.pano else A.width * 9 // 16; cam = sc.camera
    def level():
        """Follow the head's position, never its tilt or turning."""
        if "ahead" not in cam: d = cam.matrix_basis.to_3x3() @ mathutils.Vector((0, 0, -1)); cam["ahead"] = math.atan2(-d.x, d.y)
        cam.data.type = "PANO"; cam.data.panorama_type = "EQUIRECTANGULAR"; cam.rotation_mode = "XYZ"; cam.rotation_euler = (math.pi / 2, 0, cam["ahead"])
    sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"
    if A.frames: os.makedirs(A.out, exist_ok=True)
    jobs = [(i / FPS, os.path.join(A.out, f"{i:04d}.exr")) for i in ((int(f) for f in A.frames.split(",") if f) if "," in A.frames else range(*map(int, A.frames.split(":"))))] if A.frames else [(A.t, A.out)]
    mode = cam.rotation_mode
    for t, out in jobs:
        out = os.path.abspath(out)
        if A.frames and os.path.exists(out): continue
        cam.rotation_mode = mode; t0 = time.time(); stem = os.path.splitext(out)[0]; frame(t, stem); A.pano and level(); t1 = time.time(); sc.render.filepath = out; bpy.ops.render.render(write_still=True)
        for f in os.listdir(os.path.dirname(stem)):
            if f.startswith(os.path.basename(stem)) and f.endswith(".vdb"): os.remove(os.path.join(os.path.dirname(stem), f))
        print(f"FRAME {t:.2f}s setup {t1 - t0:.1f} render {time.time() - t1:.1f}", flush=True)


def clear(live):
    for o in live:
        d = o.data; bpy.data.objects.remove(o); getattr(bpy.data, {"Mesh": "meshes", "Volume": "volumes", "PointCloud": "pointclouds"}[d.rna_type.identifier]).remove(d)
    live.clear()
