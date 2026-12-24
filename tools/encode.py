"""Grade a folder of flat EXR frames and encode them: python3 tools/encode.py renders/motion out.mp4 [--fps 24]"""
import argparse, glob, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from grade import load, grade


def one(job):
    i, p = job
    return (grade(load(p), seed=i, fov=90) * 255 + .5).astype("u1")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--fps", default="24")
    A = ap.parse_args(); files = sorted(glob.glob(os.path.join(A.src, "*.exr")))
    h, w = one((0, files[0])).shape
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", A.fps, "-i", "-",
                           "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", A.dst], stdin=subprocess.PIPE)
    with ProcessPoolExecutor(6) as ex:
        for f in ex.map(one, enumerate(files), chunksize=4):
            ff.stdin.write(f.tobytes())
    ff.stdin.close(); sys.exit(ff.wait())
