"""Render a long run of frames safely: python3 tools/render.py blender/shot_X.py OUT_DIR A:B [--batch 24] [-- shot options]

One Blender left running for hundreds of frames starts to draw whole materials pure black (seen on the lee shore
after 61 frames; the same frames come out right in a new Blender). So: a new Blender for every batch, and
each frame is looked at for solid black. Bad ones are set aside in OUT_DIR/bad and done again, twice at most.
Frames already there are checked and kept, so it can be stopped and started.."""
import argparse, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grade import load

LIMIT = 1000                                                     # exact zeros; a sound 3072-wide night frame has 0 to 300


def black(p):
    try: a = load(p)
    except Exception: return 1 << 30                             # cut off half way
    n = int((a == 0).sum()); n = int(n * (3072 / a.shape[1]) ** 2) if n > 150 else 0      # a handful in a small picture is only deep shadow
    return n + (0 if np.isfinite(a).all() else 1 << 30)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("shot"); ap.add_argument("out"); ap.add_argument("frames"); ap.add_argument("--batch", type=int, default=24); ap.add_argument("--list", action="store_true", help="only say which frames are bad or missing")
    argv = sys.argv[1:]; cut = argv.index("--") if "--" in argv else len(argv); A = ap.parse_args(argv[:cut]); more = argv[cut + 1:]
    path = lambda i: os.path.join(A.out, f"{i:04d}.exr"); every = range(*map(int, A.frames.split(":"))); os.makedirs(os.path.join(A.out, "bad"), exist_ok=True)

    def check(ix):
        ix = list(ix); have = [i for i in ix if os.path.exists(path(i))]
        with ProcessPoolExecutor(4) as ex: n = dict(zip(have, ex.map(black, map(path, have), chunksize=4)))
        return [i for i in ix if n.get(i, 1 << 30) > LIMIT]

    def aside(ix):
        for i in ix:
            if os.path.exists(path(i)): os.replace(path(i), os.path.join(A.out, "bad", f"{i:04d}.exr"))

    todo = check(every); print(len(todo), "to render:", todo, flush=True)
    if A.list: sys.exit()
    aside(todo)
    for go in range(3):
        again = []
        for k in range(0, len(todo), A.batch):
            b = todo[k:k + A.batch]; subprocess.run(["blender", "-b", "--python-exit-code", "1", "--python", A.shot, "--", *more, "--frames", ",".join(map(str, b)) + ("," if len(b) == 1 else ""), "--out", A.out], check=True, stdout=subprocess.DEVNULL)
            bad = check(b); again += bad; print("batch", b[0], "to", b[-1], "bad:", bad, flush=True)
        todo = again
        if not todo: print("all", len(every), "frames are sound"); sys.exit()
        if go < 2: aside(todo)
    sys.exit(f"still black after three tries, look at them: {todo}")
