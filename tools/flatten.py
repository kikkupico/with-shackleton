"""A flat 16:9 video cut from a finished 360 one, turning its head as the rough cut does, with headphone sound that turns too:
python3 tools/flatten.py lee_shore|wave SPHERE.mp4 AMBIX.wav out.mp4 [--width 1280]
Only as sharp as the sphere: 3072 across the whole circle is about 720 across the view. For more, render the shot flat."""
import argparse, os, subprocess, sys, wave as wav
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rough, sound

ap = argparse.ArgumentParser(); ap.add_argument("scene", choices=rough.TURNS); ap.add_argument("sphere"); ap.add_argument("ambix"); ap.add_argument("out"); ap.add_argument("--width", type=int, default=1280); A = ap.parse_args()
W, H = A.width, A.width * 9 // 16; rough.W, rough.H = W, H; FPS = 24
w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", A.sphere], capture_output=True, text=True, check=True).stdout.strip().strip(",").split(",")[:2])

f = wav.open(A.ambix); assert f.getnchannels() == 4 and f.getsampwidth() == 3 and f.getframerate() == sound.SR
b = np.frombuffer(f.readframes(f.getnframes()), "u1").reshape(-1, 3); a = ((b[:, 0].astype(int) | b[:, 1].astype(int) << 8 | b[:, 2].astype("i1").astype(int) << 16) / 8388608).reshape(-1, 4).T
t = np.arange(a.shape[1]) / sound.SR; g = np.arange(0, t[-1] + .04, 1 / FPS); left = -np.radians(np.interp(t, g, [rough.turned(A.scene, s)[0] for s in g]))
ears = sound.finish(sound.binaural(a, left) * 10 ** (2 / 20), peak=.85); tmp = A.out + ".wav"; sound.write(tmp, ears)

src = subprocess.Popen(["ffmpeg", "-v", "error", "-i", A.sphere, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
dst = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", tmp, "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", A.out], stdin=subprocess.PIPE)
n = 0
while len(p := src.stdout.read(w * h)) == w * h:
    dst.stdin.write(np.clip(rough.look(np.frombuffer(p, "u1").reshape(h, w).astype("f"), *rough.turned(A.scene, n / FPS)) + .5, 0, 255).astype("u1").tobytes()); n += 1
dst.stdin.close(); assert dst.wait() == 0 and src.wait() == 0; os.remove(tmp); print(A.out, n, "frames")
