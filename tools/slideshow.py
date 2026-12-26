"""The whole film as a slideshow: every line of docs/script.md over a picture, for as long
as it takes to say. python tools/slideshow.py PICTURES out.mp4 [--sheet sheet.png]

PICTURES holds <scene>_flat/NNNN.exr and <scene>_pano/NNNN.exr (single frames from the shot
scripts); the wave comes from renders/wave360_frames."""
import argparse, os, re, subprocess, sys, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import grade

W, H, PACE, PAUSE, FPS = 1280, 720, 2.3, .8, 12                  # words a second, seconds between lines
FONT = "/System/Library/Fonts/Supplemental/Georgia.ttf"
# For each line of the scene: (frame) of a flat picture, or (frame, yaw, pitch) looking that way out of a full circle.
SHOTS = {                                                        # several pictures for a line: the first with the words, the rest in silence
    1: ("farewell", [[40], [(60, 180, -8), (60, 150, -20)], [(60, -4, 0), 130, 236]]),
    2: ("canvas", [[(72, 0, -12), (72, 180, -8)], [72, 212, 352], [492, (492, 0, 6)]]),
    3: ("wave", [[(112, 0, 0), (150, 0, 0)], [(200, 0, 5), (250, 0, 12)], [(275, 0, 10), (300, 0, 0), (330, 0, -10), (369, 0, 0)]]),
    4: ("lee_shore", [[100, 180, (220, 0, 0)], [340, (220, 85, -8), (220, -95, 0), 430]]),
    5: ("landfall", [[40, 170, 280], [("landing", 220), ("landing", 400), ("landing", 500, 180, 5)], [("landing", 500, 90, 0)]]),
    6: ("slide", [[(60, 180, 0), 8], [(60, 90, 0), (60, 0, 10)], [8, 110, 240]]),
    7: ("stromness", [[40, (100, 90, 0)], [(100, 0, 0), 180]]),
}
SILENT = 4.0                                                     # seconds for a picture without words


HOUR = {"farewell": 1.0, "ice": .72, "canvas": .70, "wave": .42, "lee_shore": .45, "landfall": .62, "landing": .50, "slide": .66, "stromness": .92}      # how light it is, so the day passes


def tone(a, light): return (np.clip(a / max(np.percentile(a, 97), 1e-6), 0, 1) ** .55 * 240 * light).astype("uint8")


def look(a, yaw, pitch, fov=84):
    """A flat view out of a full circle; yaw to the right of ahead, in degrees."""
    h, w = a.shape; f = W / 2 / np.tan(np.radians(fov / 2)); x, y = np.meshgrid(np.arange(W) - W / 2 + .5, H / 2 - np.arange(H) - .5); p, q = np.radians(pitch), np.radians(yaw)
    fwd, up = f * np.cos(p) - y * np.sin(p), f * np.sin(p) + y * np.cos(p); lon, lat = np.arctan2(x, fwd) + q, np.arctan2(up, np.hypot(x, fwd))
    u, v = (lon / (2 * np.pi) + .5) * w - .5, np.clip((.5 - lat / np.pi) * h - .5, 0, h - 1.001); i, j = np.floor(u).astype(int), v.astype(int); s, t = u - i, v - j
    return (a[j, i % w] * (1 - s) + a[j, (i + 1) % w] * s) * (1 - t) + (a[j + 1, i % w] * (1 - s) + a[j + 1, (i + 1) % w] * s) * t


CACHE = {}
def picture(folder, scene, shot):
    if isinstance(shot, int): shot = (shot,)
    if isinstance(shot[0], str): scene, shot = shot[0], shot[1:]
    if (scene, shot) not in CACHE:
        round_ = len(shot) == 3 or scene == "wave"; p = os.path.join(HERE, "../renders/wave360_frames", f"{shot[0]:04d}.exr") if scene == "wave" else f"{folder}/{scene}_{'pano' if round_ else 'flat'}/{shot[0]:04d}.exr"
        a = grade.load(p); CACHE[scene, shot] = Image.fromarray(tone(look(a, *shot[1:]) if round_ else a, HOUR[scene])).resize((W, H))
    return CACHE[scene, shot].copy()


def card(text, small=""):
    im = Image.new("L", (W, H), 14); d = ImageDraw.Draw(im); d.text((W / 2, H / 2 - 40), text, font=ImageFont.truetype(FONT, 46), fill=225, anchor="mm"); d.text((W / 2, H / 2 + 22), small, font=ImageFont.truetype(FONT, 24), fill=140, anchor="mm"); return im


def caption(im, line, corner):
    if not line: return im
    d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 27); L = textwrap.wrap(line, 82); top = H - 30 - 36 * len(L); a = np.asarray(im, float).copy(); y = np.arange(H)[:, None]; a *= 1 - .78 * np.clip((y - top + 50) / 60, 0, 1); im = Image.fromarray(a.astype("uint8")); d = ImageDraw.Draw(im)
    for k, l in enumerate(L): d.text((W / 2, top + 36 * k + 16), l, font=f, fill=242, anchor="mm")
    d.text((22, 18), corner, font=ImageFont.truetype(FONT, 18), fill=235, stroke_width=2, stroke_fill=20); return im


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pictures"); ap.add_argument("out"); ap.add_argument("--sheet"); A = ap.parse_args()
    slides, sheet = [], []
    for block in re.split(r"\n## (?=\d)", open(os.path.join(HERE, "../docs/script.md")).read().split("## Closing note")[0])[1:]:
        L = block.split("\n"); n, title = L[0].split(". ", 1); n = int(n); when = next((l.strip("*") for l in L if l.startswith("*") and not l.startswith("**")), ""); lines = [re.sub(r"\*", "", l[2:]) for l in L if l.startswith("- ")]
        slides.append((card(f"{n}. {title}", when), 2.5)); shots = SHOTS.get(n); start = len(slides)
        for k, l in enumerate(lines):
            for q, shot in enumerate(shots[1][k] if shots else [None]):
                im = picture(A.pictures, shots[0], shot) if shots else card("[ not built yet ]", title); sheet.append((n, title, im.copy())); slides.append((caption(im, l if q == 0 else "", f"{n}. {title}"), max(3.5, len(l.split()) / PACE + PAUSE) if q == 0 else SILENT))
        print(f"{n}. {title}: {sum(s for _, s in slides[start:]):.0f} s", flush=True)
    end = [l.strip("*").replace(" / ", "\n") for l in open(os.path.join(HERE, "../docs/script.md")).read().split("## Closing note")[1].split("\n") if l.startswith("*")]
    for l in end: slides.append((card("", l), len(l.split()) / PACE + 2.5))
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", A.out], stdin=subprocess.PIPE); total = 0
    for i, (im, s) in enumerate(slides):
        a = np.asarray(im, float); b = np.asarray(slides[i - 1][0], float) if i else a * 0; N = round(s * FPS); total += N; still = im.tobytes()
        for k in range(N): t = (k + 1) / 5; ff.stdin.write((b * (1 - t) + a * t).astype("uint8").tobytes() if t < 1 else still)
    ff.stdin.close(); ff.wait(); print(f"{len(slides)} slides, {total / FPS / 60:.1f} minutes")
    if A.sheet:
        w, h, cols = 480, 270, 4; out = Image.new("L", (cols * w, -(-len(sheet) // cols) * (h + 26)), 0); d = ImageDraw.Draw(out)
        for i, (n, t, im) in enumerate(sheet): x, y = i % cols * w, i // cols * (h + 26); out.paste(im.resize((w - 4, h)), (x, y + 24)); d.text((x + 6, y + 3), f"{n}. {t}", font=ImageFont.truetype(FONT, 15), fill=230)
        out.save(A.sheet)


if __name__ == "__main__": main()
