"""The rough cut: the whole film, flat and small, to judge how it feels. python3 tools/rough.py out.mp4 [--sheet s.png]
Scene cards and lines come from docs/script.md. Frames: tools/film.sh first. No sound, so the lines are written at the foot
of the picture; in the film they are spoken, or left out."""
import argparse, glob, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = os.path.dirname(HERE)
import closing, grade

W, H, FPS = 640, 360, 12; FONT = closing.FONT
# Where you look during the scenes cut from spheres: (second, yaw to the right, pitch up)
TURNS = {"wave": [(0, 0, 0), (3.5, 0, 6), (6, 0, 14), (7.6, 0, 4), (11, 0, 0)],
         "lee_shore": [(0, -25, 6), (3.5, -25, 8), (6.5, 45, 3), (10.8, 72, 10), (12.5, 60, 4), (15, -20, 8), (20, -30, 9)]}
# scene: what to play: (folder, first, last, step, light or None for the day tone), and when each line of the script comes up, in seconds
SCENES = {1: ([("film/beach", 132, 671, 1.0)], (1.0, 6.2)), 2: ([("film/boarding", 0, 1079, 1.0)], (36.0,)), 3: ([("film/night", 0, 1079, .50)], (1.0, 14.4)), 4: ([("film/canvas", 0, 599, .70)], (1.0, 9.0, 20.0)), 5: ([("wave360_frames", 108, 371, .42)], (.1, 3.1, 4.9)),
          6: ([("lee_shore_360", 0, 479, .62)], (.5, 14.5)), 7: ([("film/landfall", 0, 287, .74), ("film/landing", 0, 215, .74)], (1.5,))}


def look(a, yaw, pitch, fov=84):
    h, w = a.shape; f = W / 2 / np.tan(np.radians(fov / 2)); x, y = np.meshgrid(np.arange(W) - W / 2 + .5, H / 2 - np.arange(H) - .5); p, q = np.radians(pitch), np.radians(yaw); fwd, up = f * np.cos(p) - y * np.sin(p), f * np.sin(p) + y * np.cos(p)
    u, v = ((np.arctan2(x, fwd) + q) / (2 * np.pi) + .5) * w - .5, np.clip((.5 - np.arctan2(up, np.hypot(x, fwd)) / np.pi) * h - .5, 0, h - 1.001); i, j = np.floor(u).astype(int), v.astype(int); s, t = u - i, v - j
    return (a[j, i % w] * (1 - s) + a[j, (i + 1) % w] * s) * (1 - t) + (a[j + 1, i % w] * (1 - s) + a[j + 1, (i + 1) % w] * s) * t


def raw(job):
    path, turn = job; a = grade.load(path); return (look(a, *turn) if turn else a).astype("f")


def turned(scene, t):
    M = np.array(TURNS[scene]); k = int(np.clip(np.searchsorted(M[:, 0], t, "right") - 1, 0, len(M) - 2)); f = np.clip((t - M[k, 0]) / (M[k + 1, 0] - M[k, 0]), 0, 1); f = f * f * (3 - 2 * f); return tuple(M[k, 1:] * (1 - f) + M[k + 1, 1:] * f)


def words(text):
    """(how bright, how much of the picture stays) for a line at the foot of the picture."""
    im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 16); L, cur = [], ""
    for w in text.split():
        if d.textlength(f"{cur} {w}", font=f) > W * .86: L.append(cur); cur = w
        else: cur = f"{cur} {w}".strip()
    L.append(cur); top = H - 14 - 22 * len(L); [d.text((W / 2, top + 22 * k + 9), l, font=f, fill=255, anchor="mm") for k, l in enumerate(L)]
    return np.asarray(im, "f") / 255, 1 - .72 * np.clip((np.arange(H)[:, None] - top + 26) / 34, 0, 1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--sheet"); ap.add_argument("--only", type=int); A = ap.parse_args(); note = os.path.splitext(A.out)[0] + "_note.mp4"; body = os.path.splitext(A.out)[0] + "_body.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", body], stdin=subprocess.PIPE); n, sheet = 0, []
    def put(a): nonlocal n; ff.stdin.write((np.clip(a, 0, 1) * 255 + .5).astype("u1").tobytes()); n += 1
    for block in re.split(r"\n## (?=\d)", open(os.path.join(ROOT, "docs/script.md")).read().split("## Closing note")[0])[1:]:
        L = block.split("\n"); k, title = L[0].split(". ", 1); k = int(k); when = next(l.strip("*") for l in L if l.startswith("*") and not l.startswith("**")); lines = [re.sub(r"\*", "", l[2:]) for l in L if l.startswith("- ")]
        if A.only and k != A.only: continue
        clips, at = SCENES[k]; card = closing.flat([title], W, H, 26) + np.roll(closing.flat([when], W, H, 14), 34, 0) * .65; t0 = n / FPS
        for i in range(int(3.2 * FPS)): t = i / FPS; put(.02 + .88 * card * min(1, t / .5, max(0, (3.0 - t) / .5)))
        text = [words(l) for l in lines]; stay = [min(2.2 + len(l.split()) / 2.6, nxt - s) for l, s, nxt in zip(lines, at, (*at[1:], 1e9))]; whole = sum((b - a) // 2 + 1 for _, a, b, _ in clips); i = 0
        for c, (folder, a, b, light) in enumerate(clips):
            scene = {"wave360_frames": "wave", "lee_shore_360": "lee_shore"}.get(folder); F = [(os.path.join(ROOT, "renders", folder, f"{f:04d}.exr"), turned(scene, (f - a) / 24) if scene else None) for f in range(a, b + 1, 2)]
            miss = [p for p, _ in F if not os.path.exists(p)]
            if miss: print(f"  {folder}: {len(miss)} frames missing"); F = [f for f in F if os.path.exists(f[0])]
            with ProcessPoolExecutor(5) as ex: P = list(ex.map(raw, F, chunksize=8))
            if not P: continue
            white = float(np.median([np.percentile(p[::3, ::3], 97) for p in P]))          # one exposure for the whole take
            # at night the stars, the moon and its path may go to full white, though the rest stays dark
            for m, p in enumerate(P):
                t = i / FPS; y = np.clip(p / white, 0, 6 if folder == "film/night" else 1) ** .55 * .94 * light; end = 4 if k == max(SCENES) else .8; q = min(1, (m + 1) / 6, (len(P) - 1 - m) / FPS / (end if c == len(clips) - 1 else .5)); q = q * q * (3 - 2 * q); y = .02 + (y - .02) * q
                for (w, keep), s, d in zip(text, at, stay):
                    g = min(1, (t - s) / .4, (s + d - t) / .4)
                    if g > 0: y = y * (1 - g * (1 - keep)) + .93 * w * g
                put(y); i += 1
                if m % max(1, len(P) // 4) == len(P) // 8: sheet.append((y * 255).clip(0, 255).astype("u1"))
        print(f"{k}. {title}: {n / FPS - t0:.0f} s", flush=True)
    ff.stdin.close(); assert ff.wait() == 0; subprocess.run([sys.executable, os.path.join(HERE, "closing.py"), note, "--width", str(W), "--fps", str(FPS)], check=True)
    ls = body + ".txt"; open(ls, "w").write("".join(f"file '{os.path.abspath(p)}'\n" for p in (body, note))); subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", ls, "-c", "copy", "-movflags", "+faststart", A.out], check=True); [os.remove(p) for p in (ls, body, note)]
    if A.sheet:
        o = Image.new("L", (4 * 484, -(-len(sheet) // 4) * 274)); [o.paste(Image.fromarray(s).resize((480, 270)), (484 * (k % 4), 274 * (k // 4))) for k, s in enumerate(sheet)]; o.save(A.sheet)


if __name__ == "__main__": main()
