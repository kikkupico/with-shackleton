"""Grade a folder of EXR frames and encode them: python3 tools/encode.py renders/motion out.mp4 [--fps 24] [--pano] [--night]

--night keeps a night scene dark: one white point for the whole take, so nothing pumps."""
import argparse, glob, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from grade import load, grade, grain


def bright(p): return float(np.percentile(load(p)[::3, ::3], 97))


def one(job):
    i, p, fov, white = job; a = load(p)
    if fov == 360:                                               # the denoiser leaves a hairline where the sphere's two edges meet
        n = 5; k = (np.arange(2 * n) + .5) / (2 * n); a = a.copy(); j = np.arange(-n, n); a[:, j] = a[:, [-n - 1]] * (1 - k) + a[:, [n]] * k
    if white:                                                    # the slideshow's night tone, with just enough grain to keep the dark from banding
        y = np.clip(a / white, 0, 1) ** .55; h, w = a.shape
        return (np.clip(y * .583 + .010 * grain(h, w, max(1, w / fov * .11), i, fov < 360), 0, 1) * 255 + .5).astype("u1")
    return (grade(a, seed=i, fov=fov) * 255 + .5).astype("u1")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--fps", default="24"); ap.add_argument("--pano", action="store_true", help="the frames are full spheres"); ap.add_argument("--night", action="store_true"); ap.add_argument("--crf", default="17"); ap.add_argument("--fade", type=float, default=0, help="seconds over which the end goes to black")
    A = ap.parse_args(); files = sorted(glob.glob(os.path.join(A.src, "*.exr")))
    white = 0
    if A.night:
        with ProcessPoolExecutor(6) as ex: white = float(np.median(list(ex.map(bright, files, chunksize=8)))) * 1.15
    h, w = one((0, files[0], 90, white)).shape
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", A.fps, "-i", "-",
                           "-c:v", "libx264", "-crf", A.crf, "-pix_fmt", "yuv420p", "-movflags", "+faststart", A.dst], stdin=subprocess.PIPE)
    with ProcessPoolExecutor(6) as ex:
        for i, f in enumerate(ex.map(one, [(i, p, 360 if A.pano else 90, white) for i, p in enumerate(files)], chunksize=4)):
            left = (len(files) - 1 - i) / float(A.fps); k = min(1, left / A.fade) if A.fade else 1; k = k * k * (3 - 2 * k)
            ff.stdin.write(f.tobytes() if k == 1 else (5 + (f - 5.0).clip(0) * k + .5).astype("u1").tobytes())
    ff.stdin.close(); sys.exit(ff.wait())
