"""Render one still, or a run of numbered frames, for a flat test shot."""
import os, time
import bpy
import render

FPS = 24


def args(ap, out):
    ap.add_argument("--width", type=int, default=960); ap.add_argument("--samples", type=int, default=48); ap.add_argument("--t", type=float, default=0)
    ap.add_argument("--frames", help="a:b:step, written as numbered EXRs into --out"); ap.add_argument("--out", default=out)
    return ap


def shoot(A, frame):
    """frame(t, tmp) updates the scene; tmp is a path stem for scratch files."""
    sc = bpy.context.scene; render.setup(sc, A.samples); sc.render.resolution_x, sc.render.resolution_y = A.width, A.width * 9 // 16
    sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_depth = "16"
    if A.frames: os.makedirs(A.out, exist_ok=True)
    jobs = [(i / FPS, os.path.join(A.out, f"{i:04d}.exr")) for i in range(*map(int, A.frames.split(":")))] if A.frames else [(A.t, A.out)]
    for t, out in jobs:
        out = os.path.abspath(out)
        if A.frames and os.path.exists(out): continue
        t0 = time.time(); stem = os.path.splitext(out)[0]; frame(t, stem); t1 = time.time(); sc.render.filepath = out; bpy.ops.render.render(write_still=True)
        for f in os.listdir(os.path.dirname(stem)):
            if f.startswith(os.path.basename(stem)) and f.endswith(".vdb"): os.remove(os.path.join(os.path.dirname(stem), f))
        print(f"FRAME {t:.2f}s setup {t1 - t0:.1f} render {time.time() - t1:.1f}", flush=True)


def clear(live):
    for o in live:
        d = o.data; bpy.data.objects.remove(o); getattr(bpy.data, {"Mesh": "meshes", "Volume": "volumes", "PointCloud": "pointclouds"}[d.rna_type.identifier]).remove(d)
    live.clear()
