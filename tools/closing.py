"""The closing note, white on black, from docs/script.md: python3 tools/closing.py out.mp4 [--pano] [--width 960] [--fps 24]
--pano: a full sphere with the words three times round, so they are there whichever way you are facing."""
import argparse, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Supplemental/Georgia.ttf"; HERE = os.path.dirname(os.path.abspath(__file__)); BLACK = .02
LEAD, IN, OUT, GAP = 1.5, 1.4, 1.2, .7                           # seconds: dark before the first words, fading in, fading out, dark between


def notes():
    t = open(os.path.join(HERE, "../docs/script.md")).read().split("## Closing note")[1]; return [[p.strip() for p in l.strip("*").split(" / ")] for l in t.split("\n") if l.startswith("*")]


def hold(card): return 1.5 + len(" ".join(card).split()) / 2.9   # unhurried


def flat(card, w, h, size):
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, size); step = size * 1.75
    for k, l in enumerate(card): d.text((w / 2, h / 2 + (k - (len(card) - 1) / 2) * step), l, font=f, fill=255, anchor="mm")
    return np.asarray(im, "f") / 255


def sphere(card, w):
    """The flat card, 80 degrees wide, set straight ahead and a third of a turn to either side."""
    h = w // 2; n = 2 * w // 3; F = flat(card, n, n // 3, n // 30); yaw = (np.arange(w) + .5) / w * 2 * np.pi - np.pi; pit = np.pi / 2 - (np.arange(h) + .5) / h * np.pi
    yaw = (yaw + np.pi / 3) % (2 * np.pi / 3) - np.pi / 3; Y, P = np.meshgrid(yaw, pit); s = n / 2 / np.tan(np.radians(40)); u = np.tan(Y) * s + n / 2 - .5; v = n / 6 - .5 - np.tan(P) / np.cos(Y) * s
    ok = (u > 0) & (u < n - 2) & (v > 0) & (v < n // 3 - 2); u, v = np.where(ok, u, 0), np.where(ok, v, 0); i, j = v.astype(int), u.astype(int); a, b = v - i, u - j
    return np.where(ok, (F[i, j] * (1 - b) + F[i, j + 1] * b) * (1 - a) + (F[i + 1, j] * (1 - b) + F[i + 1, j + 1] * b) * a, 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--pano", action="store_true"); ap.add_argument("--width", type=int, default=960); ap.add_argument("--fps", type=int, default=24); A = ap.parse_args(); W = A.width; H = W // 2 if A.pano else W * 9 // 16
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(A.fps), "-i", "-", "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", A.out], stdin=subprocess.PIPE); total = 0
    def put(a, k):
        global total
        ff.stdin.write(((BLACK + (.90 - BLACK) * k * a) * 255 + .5).astype("u1").tobytes()); total += 1
    ease = lambda x: x * x * (3 - 2 * x); none = np.zeros((H, W), "f"); [put(none, 0) for _ in range(int(LEAD * A.fps))]
    for card in notes():
        im = sphere(card, W) if A.pano else flat(card, W, H, W // 32); up, stay, down = (int(s * A.fps) for s in (IN, hold(card), OUT)); [put(im, ease((k + 1) / up)) for k in range(up)]; [put(im, 1) for _ in range(stay)]; [put(im, ease(1 - (k + 1) / down)) for k in range(down)]; [put(none, 0) for _ in range(int(GAP * A.fps))]
    [put(none, 0) for _ in range(A.fps)]; ff.stdin.close(); assert ff.wait() == 0; print(f"{len(notes())} cards, {total / A.fps:.1f} s")
