"""The Scotia Sea, early May 1916: lying to a sea anchor in a freezing gale, the
Caird cased in ice. A man crawls out along the deck to hack it off.
You are Worsley, in the cockpit.

blender -b --python blender/shot_ice.py -- [--t 3] [--frames 0:264 --out renders/ice_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix
import film, land as L, sea as S, sky
from act import Man, wobble
from boat import EYE, Ride, bursts, inside, spindrift, sway
from caird import COCKPIT, HALF, beam, deck_z, hull_x, sheer
from common import *

A = film.args(argparse.ArgumentParser(), "renders/ice.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
boat = bpy.data.objects["caird"]; rng = np.random.default_rng(12)


def ice_material():
    """Sea ice frozen from spray: milky and lumpy, glassy where it is newest."""
    m, N, b = L.new("sea ice"); pos = N.n("TexCoord").outputs["Object"]
    n1, n2 = N.noise(pos, 2.6, 8, .4), N.noise(pos, 14, 7); v = N.remap(N.math("ADD", N.math("MULTIPLY", n1, .7), N.math("MULTIPLY", n2, .3)), .36, .62, .16, .62)
    N.put(b.inputs["Base Color"], N.n("CombineColor", {0: v, 1: v, 2: v})); N.put(b.inputs["Roughness"], N.remap(n1, .35, .65, .06, .32))
    b.inputs["Coat Weight"].default_value = .5; b.inputs["Coat Roughness"].default_value = .06
    N.put(b.inputs["Normal"], N.n("Bump", {"Height": N.math("ADD", n1, N.math("MULTIPLY", n2, .4)), "Strength": .5, "Distance": .02}))
    return m


ICE = ice_material(); hw, y0, y1 = COCKPIT


def casing():
    """One skin of ice from waterline to waterline, over the gunwales and deck."""
    nt, side, top = 420, 34, 110; T = np.linspace(-.992, .992, nt); X, Y, Z, D = [], [], [], []
    for t in T:
        b, y = float(beam(t)) + .03, t * HALF; zs = np.linspace(.02, float(sheer(t)), side); xs = np.array([hull_x(t, z) for z in zs]) + .025
        u = np.linspace(-1, 1, top); X.append(np.r_[-xs, u * b, xs[::-1]]); Z.append(np.r_[zs, deck_z(u * b, np.full(top, y)) + .02, zs[::-1]]); Y.append(np.full(2 * side + top, y))
    X, Y, Z = map(np.array, (X, Y, Z)); n = X.shape[1]; k = np.arange(n); deck = (k >= side) & (k < side + top)
    lump = fbm(X * 1.7 + 30, Y * 1.2 + Z * 2 + 30, 5, 3); knob = 1 - np.abs(2 * fbm(X * 7 + 9, Y * 7 + Z * 6 + 9, 8, 3) - 1)
    thick = .035 + .20 * smooth(.32, .72, lump) + .018 * knob
    sail = np.exp(-((X - (.43 - .1 * (Y + .4))) / .13) ** 2) * smooth(-.65, -.4, Y) * smooth(2.6, 2.3, Y); thick = thick + np.where(deck, .13 * sail, 0)
    run = .055 * np.maximum(0, fbm(Y * 9 + 3, Z * .8 + 3, 14, 3) - .42) * 4     # runnels down the topsides
    thick = np.where(deck, thick, thick * .55 + run); thick *= smooth(-.02, .22, Z)
    a = np.clip((np.abs(X) / (np.asarray(beam(Y / HALF)) + .03) - .80) / .20, 0, 1) ** 2 * math.pi / 3; sgn = np.sign(X)
    ox = np.where(deck, np.sin(a) * sgn, sgn * .97); oz = np.where(deck, np.cos(a), .25)
    d = np.maximum.reduce([np.abs(X) - hw, y0 - Y, Y - y1]); lip = smooth(-.01, .10, d); thick = np.where(deck, thick * (.35 + .65 * lip), thick)
    P = np.stack([X + ox * thick, Y, Z + oz * thick], -1).reshape(-1, 3); hole = (deck & (d < .012)).ravel()
    return mesh("ice casing", P, [q for q in grid_faces(nt, n) if not any(hole[i] for i in q)], ICE, True, boat)


def sleeve(name, a, b, r0, r1, drop=0.0, n=70):
    """Ice grown round a rope or spar: uneven, fatter to windward."""
    pts = np.array([Vector(p) for p in sag(a, b, drop, n)]); s = rng.uniform(0, 90); k = np.arange(n) / n * np.linalg.norm(np.array(b) - np.array(a))
    return tube(name, pts, list(r0 + (r1 - r0) * np.clip(1.8 * (fbm(k * 4 + s, k * 0 + s, 3, 4) - .22), 0, 1)), ICE, boat, False), pts


def icicles(roots):
    """Hanging spikes, merged. roots: (x, y, z, length)."""
    V, F = [], []
    for x, y, z, l in roots:
        i = len(V); w = .010 + .035 * l; lean = rng.normal(0, .05, 2)
        for q in range(5):
            u = q / 4; rr = w * (1 - u) ** .8 * (1 + .25 * math.sin(q * 2.4 + x * 9)) + .0015
            V += [(x + rr * math.cos(c) + lean[0] * l * u, y + rr * math.sin(c) + lean[1] * l * u + .10 * l * u * u, z - l * u) for c in np.arange(6) * math.pi / 3]
        F += [(i + 6 * q + c, i + 6 * q + (c + 1) % 6, i + 6 * q + 6 + (c + 1) % 6, i + 6 * q + 6 + c) for q in range(4) for c in range(6)]
    return mesh("icicles", V, F, ICE, True, boat)


casing(); R = []
sleeve("ice mast", (0, 1.05, .85), (0, 1.0, 4.25), .065, .125); sleeve("ice mizzen", (0, -3.0, .85), (0, -3.04, 2.55), .05, .095)
for a, b, r1, dr in [((s * (float(beam(y / HALF)) + .02), y, float(sheer(y / HALF))), (0, 1.0, 4.05), .042, .02) for s in (1, -1) for y in (.55, .85)] + [((0, 3.45, 1.05), (0, 1.0, 4.1), .045, .03), ((.02, 1.0, float(deck_z(0, 1.05)) + .42), (.3, -.95, .98), .05, .16)] + [((s * .52, -2.75, .78), (0, -3.04, 2.5), .03, .01) for s in (1, -1)]:
    _, p = sleeve("ice rope", a, b, .014, r1, dr); R += [(*p[i], abs(rng.normal(0, .10)) + .03) for i in rng.integers(4, 66, 26)]
for s in (1, -1):                                                # along the gunwales
    for y in rng.uniform(-3.1, 3.1, 150):
        t = y / HALF; R.append((s * (float(beam(t)) + .075), y, float(sheer(t)) - .02, abs(rng.normal(0, .13)) + .03))
    for y in rng.uniform(y0, y1, 24): R.append((s * (hw - .03), y, .76, abs(rng.normal(0, .06)) + .02))
icicles(R)
for i in range(4):                                               # rime on the coaming
    a, b = [((hw, y0, .95), (hw, y1, .95)), ((-hw, y0, .95), (-hw, y1, .95)), ((-hw, y0, .96), (hw, y0, .96)), ((-hw, y1, .96), (hw, y1, .96))][i]; sleeve("ice coaming", a, b, .018, .050, n=40)

# Crew: Crean out on the foredeck with the axe; two others aft.
C = L.cast(["axe"], "boatmen.blend"); iced = bpy.data.materials["oilskin iced"]
for o in [bpy.data.objects["crean"], *bpy.data.objects["crean"].children_recursive]: o.hide_render = True
for n in ("shackleton", "mcnish"):
    for o in bpy.data.objects[n].children_recursive:
        if o.type == "MESH" and o.data.materials and o.data.materials[0].name == "oilskin": o.data.materials[0] = iced
for o in bpy.data.objects:
    if o.name.startswith("souwester") and o.type == "MESH": o.data.materials[0] = iced
AT = Vector((-.24, 2.00, float(deck_z(-.24, 2.00)) + .08)); TURN = .90
hand = L.put(C["axe"], AT, TURN); hand.parent = boat; crean = Man(hand); aft = [(Man(bpy.data.objects[n]), s) for n, s in (("shackleton", 1.0), ("mcnish", 6.0))]
axe = link(bpy.data.objects.new("hatchet", None), hand); wood = bpy.data.materials["wood"]; steel = material("steel", .10, .35, .3, 8, .4, .002)
tube("haft", [(0, -.24, 0), (0, .08, .008), (0, .47, 0)], [.017, .015, .018], wood, axe, False); box("axe head", (0, .43, -.03), (.030, .055, .17), steel, axe, bevel=.006); box("axe edge", (0, .43, -.125), (.014, .10, .05), steel, axe, bevel=.005)

ocean = S.Sea(seed=23, height=5.2); LENGTH = 12
ride = Ride(ocean, lambda t: (0, -.25 * t), LENGTH, heavy=1.0, sink=.14); DIPS = ride.plunges()
print("bow plunges:", [(round(t, 1), round(k, 2)) for t, k in DIPS], "roll max deg", round(math.degrees(abs(ride.roll).max()), 1), "pitch", round(math.degrees(abs(ride.pitch).max()), 1), flush=True)
BLOWS = [-1.2, .9, 2.4, 3.8, 6.1, 7.5, 8.8, 10.9, 12.6]          # the long gaps: hanging on while she rolls


def swing(t):
    """0 with the blade in the ice, 1 at the top of the swing."""
    i = int(np.clip(np.searchsorted(BLOWS, t, "right") - 1, 0, len(BLOWS) - 2)); a, b = BLOWS[i], BLOWS[i + 1]; left = b - t; rest = smooth(.12, .30, t - a)
    return float(.25 * rest + .75 * smooth(1.15, .30, left)) * (1 - max(0, 1 - left / .17) ** 1.6), left


def chop(t, pitch, roll):
    k, left = swing(t); a = -.62 + 2.35 * k; P = Vector((.04, .47 - .20 * k, .40 + .56 * k)); d = Vector((0, math.cos(a), math.sin(a)))
    axe.matrix_local = Matrix.Translation(P) @ Euler((a, 0, 0)).to_matrix().to_4x4(); w = lambda i, r=1.0: wobble(t, 3 + i, r)
    reach = {j: P + d * q + Vector((x, 0, 0)) - Vector(crean.target[j]["rest"]) for j, q, x in (("haL", -.17, -.02), ("haR", .10, .02))}
    crean.pose(hips=(.03 * w(1), .03 * (1 - k), -.02 * (1 - k)), hips_=(-.16 * (1 - k) + .05 * k - pitch * .3, -.3 * roll, 0), chest=(-.26 * (1 - k) + .16 * k - pitch * .3, -.4 * roll, .05 * w(2)), head=(.10 * k - .05, -.2 * roll, .08 * w(3)), reach=reach)


def chips(M):
    """Ice flying off each blow, some of it in lumps."""
    at = np.array(M @ hand.matrix_local @ Vector((.04, .86, .06))); ev = []
    for i, b in enumerate(BLOWS):
        def f(r, n):
            V = np.stack([r.normal(0, 1.3, n), r.normal(.3, 1.2, n), 1.0 + 2.6 * r.random(n)], -1); return at + r.normal(0, .035, (n, 3)), V, np.exp(r.uniform(math.log(.0018), math.log(.011), n))
        ev.append((b, 420, 70 + i, f))
    return ev


def shipped(M):
    """Spray thrown up as the bow buries, and blown back over the boat."""
    m = np.array(M); ev = []
    for i, (t0, k) in enumerate(DIPS):
        def f(r, n, k=k):
            s = np.where(r.random(n) < .5, -1, 1); y = 3.5 - 1.6 * r.random(n) ** 1.5; x = s * (np.asarray(beam(np.clip(y / HALF, -1, .999))) + .1); P = np.stack([x, y, .25 + .3 * r.random(n)], -1)
            V = np.stack([s * (.6 + 2.6 * r.random(n)), -1.5 - 5.5 * r.random(n), (2.2 + 4.2 * r.random(n) ** 1.4) * (.5 + .6 * k)], -1); return P @ m[:3, :3].T + m[:3, 3], V @ m[:3, :3].T, np.exp(r.uniform(-7.0, -5.8, n))
        ev.append((t0 - .1, int(5200 * (.35 + k)), 40 + i, f))
    return ev


cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); sc.camera = cam; cam.data.lens = 20; cam.data.clip_start = .02; cam.data.clip_end = 20000
sky.storm(sc, drift=2.3); LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; eye = M @ EYE; e = np.array(eye); clear = lambda P: np.linalg.norm(P - e, axis=1) > .8
    LIVE.append(S.surface(ocean, t, inside(M), (eye.x, eye.y), .7, 58)); chop(t, pitch, roll)
    for m, s in aft: sway(m, t, s, pitch, roll, lean=-.10, look=(.18 if s == 1 else 0), nod=-.10)
    LIVE.append(spindrift(t, eye, 1100, (1.2, -14, -1.2)))
    LIVE.extend(o for o in (bursts("chips", t, chips(M), life=1.0, puff=1, drag=.5, keep=clear), bursts("spray", t, shipped(M), puff=44, keep=clear, eye=e)) if o)
    cam.location = eye; cam.rotation_euler = (math.radians(82) + .25 * pitch + .012 * wobble(t, 4, 1.3), .30 * roll, math.radians(3) + .05 * wobble(t, 8, .4))


film.shoot(A, frame)
