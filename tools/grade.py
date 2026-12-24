"""Turn a 360 EXR into a black and white plate: python tools/grade.py in.exr out.png [--views]

Film response, halation and grain. Grain and glow are sized in degrees, not
pixels, so they don't smear overhead. No vignette: it can't work in 360.
--views also writes flat front/right/back/left/up crops for checking."""
import argparse, json, subprocess
import numpy as np
from PIL import Image


# Marks a JPEG as a full sphere, so 360 viewers open it as one.
PANO = b"""<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:GPano="http://ns.google.com/photos/1.0/panorama/" GPano:ProjectionType="equirectangular" GPano:UsePanoramaViewer="True" GPano:FullPanoWidthPixels="%d" GPano:FullPanoHeightPixels="%d" GPano:CroppedAreaImageWidthPixels="%d" GPano:CroppedAreaImageHeightPixels="%d" GPano:CroppedAreaLeftPixels="0" GPano:CroppedAreaTopPixels="0"/></rdf:RDF></x:xmpmeta>"""


def load(p):
    s = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "json", p]))["streams"][0]
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-f", "rawvideo", "-pix_fmt", "gbrpf32le", "-"])
    return np.frombuffer(raw, "<f4").reshape(3, s["height"], s["width"])[0].copy()


def blur(a, r):
    """Gaussian blur, wrapping round the horizon."""
    n = int(r * 3) + 1
    k = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); k = (k / k.sum()).astype("f")
    p = np.pad(np.pad(a, ((0, 0), (n, n)), "wrap"), ((n, n), (0, 0)), "edge")
    p = sum(c * p[:, i:i + a.shape[1]] for i, c in enumerate(k))
    return sum(c * p[i:i + a.shape[0]] for i, c in enumerate(k))


def grain(h, w, size, seed, flat=False):
    """Noise with even density on the sphere: fewer samples per row near the poles."""
    r = np.random.default_rng(seed); g = np.empty((h, w), "f"); x = np.arange(w) / w
    for i in range(h):
        n = int(w / size) if flat else max(8, int(w / size * np.cos((i + .5) / h * np.pi - np.pi / 2)))
        v = r.standard_normal(n); p = x * n; k = p.astype(int); f = p - k
        g[i] = v[k % n] * (1 - f) + v[(k + 1) % n] * f
    return g


def grade(a, exposure=1.3, seed=0, g=.03, fov=360):
    h, w = a.shape; deg = w / fov
    a = np.maximum(a, 0) * exposure
    a = a + .10 * blur(np.maximum(a - .55, 0), deg * .8)          # halation round highlights
    a = blur(a, max(.3, deg * .035))                              # lens softness
    x = np.log2(a / .18 + 1e-4)
    y = 1 / (1 + np.exp(-(x + .35) * .92))                       # S-shaped plate response
    y = np.clip((y - .03) / .90, 0, 1)
    y = y + g * grain(h, w, max(1, deg * .11), seed, fov < 360) * (.35 + 2.6 * y * (1 - y))
    return np.clip(.022 + .95 * y, 0, 1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("src"); p.add_argument("dst"); p.add_argument("--views", action="store_true")
    p.add_argument("--exposure", type=float, default=1.3); p.add_argument("--seed", type=int, default=0); p.add_argument("--fov", type=float, default=360, help="below 360: an ordinary flat frame")
    A = p.parse_args()
    a = load(A.src); print("percentiles", np.percentile(a, [1, 25, 50, 75, 99]).round(3))
    im = Image.fromarray((grade(a, A.exposure, A.seed, fov=A.fov) * 255 + .5).astype("u1"))
    if A.dst.endswith(".jpg"):
        im.convert("RGB").save(A.dst, quality=94, xmp=PANO % (im.width, im.height, im.width, im.height))
    else:
        im.save(A.dst)
    if A.views:
        stem = A.dst.rsplit(".", 1)[0]
        ps = [subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-i", A.dst, "-vf", f"v360=e:flat:yaw={y}:pitch={q}:h_fov=90:v_fov=59:w=1280:h=720,format=gray", "-frames:v", "1", f"{stem}_{n}.png"])
              for n, y, q in (("front", 0, 0), ("right", 90, 0), ("back", 180, -8), ("left", -90, 0))]
        assert not any(q.wait() for q in ps)
        sheet = Image.new("L", (1920, 1080))
        for i, n in enumerate(("front", "right", "back", "left")):
            sheet.paste(Image.open(f"{stem}_{n}.png").resize((960, 540)), (i % 2 * 960, i // 2 * 540))
        sheet.save(f"{stem}_sheet.png")
