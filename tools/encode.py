"""Grade a folder of EXR frames and encode them: python3 tools/encode.py renders/motion out.mp4 [--fps 24] [--pano]"""
import argparse, glob, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from grade import load, grade


def one(job):
    i, p, fov = job; a = load(p)
    if fov == 360:                                               # the denoiser leaves a hairline where the sphere's two edges meet
        n = 5; k = (np.arange(2 * n) + .5) / (2 * n); a = a.copy(); j = np.arange(-n, n); a[:, j] = a[:, [-n - 1]] * (1 - k) + a[:, [n]] * k
    return (grade(a, seed=i, fov=fov) * 255 + .5).astype("u1")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--fps", default="24"); ap.add_argument("--pano", action="store_true", help="the frames are full spheres")
    A = ap.parse_args(); files = sorted(glob.glob(os.path.join(A.src, "*.exr")))
    h, w = one((0, files[0], 90)).shape
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", A.fps, "-i", "-",
                           "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", A.dst], stdin=subprocess.PIPE)
    with ProcessPoolExecutor(6) as ex:
        for f in ex.map(one, [(i, p, 360 if A.pano else 90) for i, p in enumerate(files)], chunksize=4):
            ff.stdin.write(f.tobytes())
    ff.stdin.close(); sys.exit(ff.wait())
