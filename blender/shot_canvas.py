"""Under the canvas of the James Caird, early May 1916, before dawn: breakfast by the light of the stove. Crean and
Worsley sit with their backs against the sides and hold the Primus between their feet; you
have McCarthy's place, the third man at the stove, crouched by the mast and looking aft at
the hatch. Behind you is the crawl under the thwart to the sleeping bags in the bows.

blender -b --python blender/shot_canvas.py -- [--t 3] [--pano] [--frames 0:600 --out renders/canvas_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix
import actors, film, mocap, ocean as ocean_, poses, sea as S, sky
from act import wobble
from actors import Actor
from boat import Ride, aboard, spindrift
from caird import COCKPIT, HALF, beam, deck_z, hull_x, keel, sheer
from common import *

A = film.args(argparse.ArgumentParser(), "renders/canvas.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
boat = bpy.data.objects["caird"]; rng = np.random.default_rng(4); hw, y0, y1 = COCKPIT; FLOOR = -.25                       # the tops of the store boxes
for n in ("shackleton", "crean", "mcnish"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
for o in list(boat.children_recursive):                          # the way from the hatch into the cabin is open
    if o.name.startswith("bulkhead") and max(v.co.y for v in o.data.vertices) > y1 - .1: bpy.data.objects.remove(o)

# ---- what she is made of, from inside ------------------------------------------
damp = material("wet planks", .035, .13, .38, 5, .6, .005, (6, .5, 6), coat=.5); rib = material("ribs", .05, .17, .45, 6, .6, .005, (3, 3, 1), coat=.35); lid = material("box lid", .10, .30, .6, 5, .5, .003, (1, 7, 7)); case_ = material("store box", .09, .26, .55, 5, .6, .004, (7, 1, 7), coat=.2)
stone = material("ballast", .03, .16, .4, 5, .7, .010, coat=.5); fur = material("reindeer bag", .05, .24, .95, 7, 1, .02, (1, .4, 1)); tin = material("aluminium", .42, .62, .30, 9, .25, .001); tin.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = .9; soot = material("sooted aluminium", .03, .32, .5, 7, .4, .001); soot.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = .6
brass = material("brass", .22, .45, .28, 12, .2, .001); brass.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1; wool = material("wet wool", .04, .16, .95, 40, 1, .004, weave=110)


def thin(m):
    """Wet canvas with the day behind it: some of the light comes through, less at the seams
    where the strips were sewn together, and in the darker, sodden patches."""
    N = Nodes(m.node_tree); out = m.node_tree.nodes["Material Output"]; b = m.node_tree.nodes["Principled BSDF"]; pos = N.n("TexCoord").outputs["Object"]; x, y, z = N.n("SeparateXYZ", {0: pos}).outputs
    wavy = N.math("ADD", y, N.math("MULTIPLY", N.noise(pos, 1.6, 3), .10)); off = N.math("ABSOLUTE", N.math("SUBTRACT", N.math("PINGPONG", N.math("ADD", wavy, 9.13), .29), .02)); lap = N.remap(off, .016, .022, .34, 1); stitch = N.math("MULTIPLY", N.remap(N.math("ABSOLUTE", N.math("SUBTRACT", off, .012)), .0015, .003, 1, 0), N.math("GREATER_THAN", N.math("FRACT", N.math("MULTIPLY", x, 110)), .45))
    thread = N.math("ADD", N.n("TexWave", {"Vector": pos, "Scale": 95}, bands_direction="X").outputs["Fac"], N.n("TexWave", {"Vector": pos, "Scale": 95}, bands_direction="Y").outputs["Fac"]); sodden = N.remap(N.noise(pos, 3.4, 9, .4), .40, .60, .55, 1); grime = N.remap(N.noise(pos, 17, 8), .35, .65, .72, 1.1)
    g = N.math("MULTIPLY", N.math("MULTIPLY", N.math("MULTIPLY", sodden, grime), N.math("MULTIPLY", lap, N.remap(thread, .2, 1.8, .88, 1.06))), .11); g = N.math("ADD", g, N.math("MULTIPLY", stitch, .010))
    N.put(out.inputs["Surface"], N.n("MixShader", {0: .55, 1: b, 2: N.n("BsdfTranslucent", {"Color": N.n("CombineColor", {0: g, 1: g, 2: g})})}))


thin(bpy.data.materials["canvas"])


def lining():
    """The planks as seen from inside, each overlapping the next, and bent ribs over them."""
    k = 9; T = np.linspace(-.985, .985, 120); sv = np.concatenate([[i / k + 1e-4, (i + 1) / k - 1e-4] for i in range(k)])
    for side in (1, -1):
        P = []
        for t in T:
            for s in sv: z = keel(t) + (sheer(t) - keel(t)) * s ** 1.35; P.append((side * max(.004, hull_x(t, z) - .010 - .016 * ((s * k) % 1)), t * HALF, z))
        mesh("lining", P, grid_faces(len(T), len(sv)), damp, False, boat)
        for y in np.arange(-.80, 3.2, .27): t = y / HALF; tube("rib", [(side * max(.01, hull_x(t, z) - .035), y, z) for z in np.linspace(keel(t) + .03, sheer(t) - .01, 12)], .017, rib, boat)
        tube("riser", [(side * (hull_x(y / HALF, .27) - .055), y, .27) for y in np.linspace(-.9, 3.0, 30)], .022, rib, boat)
    for y in (1.02,): box("thwart fwd", (0, y, .31), (2 * hull_x(y / HALF, .31) - .10, .24, .04), rib, boat, bevel=.008)
    tube("mast below", [(0, 1.05, -.46), (0, 1.05, .82)], .06, bpy.data.materials["wood"], boat, False)


def lids():
    """Box lids and sledge runners under the canvas: McNish had no planks to spare."""
    for y in np.arange(-.72, 3.0, .42):
        for i in range(2):
            y_ = y + .10 + .15 * i + rng.normal(0, .02); w = float(beam(y_ / HALF)) * .93; a, b = sorted(rng.uniform(-w, w, 2))
            if b - a < .45: a, b = -w * rng.uniform(.5, 1), w * rng.uniform(.3, 1)
            X = np.linspace(a, b, 8); d = .055; V = [(x, y_ + s * d, float(deck_z(x, y_)) - .012 - q) for x in X for s, q in ((-1, 0), (1, 0), (1, .010), (-1, .010))]; F = [(4 * j + c, 4 * j + (c + 1) % 4, 4 * j + 4 + (c + 1) % 4, 4 * j + 4 + c) for j in range(7) for c in range(4)] + [(3, 2, 1, 0), (28, 29, 30, 31)]; mesh("lid", V, F, lid, False, boat)
    for x in (-.42, .40): tube("runner", [(x, y, float(deck_z(x, y)) - .055) for y in np.linspace(-.9, 2.4, 16)], .018, rib, boat)


def pebble(c, r, seed):
    a, b = np.meshgrid(np.linspace(0, 2 * math.pi, 15), np.linspace(-math.pi / 2, math.pi / 2, 9), indexing="ij"); q = np.random.default_rng(seed); k = 1 + .10 * np.sin(2 * a + q.uniform(0, 6)) + .07 * np.sin(3 * b + q.uniform(0, 6)); e = q.uniform(.6, 1.2, 3) * r; w = q.uniform(0, 3)
    x, y = e[0] * k * np.cos(a) * np.cos(b), e[1] * k * np.sin(a) * np.cos(b); return np.stack([c[0] + x * math.cos(w) - y * math.sin(w), c[1] + x * math.sin(w) + y * math.cos(w), c[2] + .7 * e[2] * k * np.sin(b)], -1).reshape(-1, 3), grid_faces(15, 9)


def stores():
    """Boxes laid on stone ballast; stones in every gap, and water washing between them."""
    V, F, n = [], [], 0; CASES = [(-.47, -.15, FLOOR, .36, .52, .02), (.47, -.15, FLOOR, .36, .50, -.03), (0, -.15, FLOOR, .50, .44, .01), (.02, .52, FLOOR - .01, .62, .38, .04), (-.30, 1.62, -.13, .44, .50, .06), (.28, 1.66, -.12, .42, .46, -.05), (0, 2.22, -.08, .56, .48, .03), (-.02, -.74, FLOOR - .02, .7, .30, -.02),
        (.52, .47, -.02, .34, .44, .06), (.55, .45, .17, .30, .36, -.10), (-.62, -.66, -.03, .26, .34, .03), (.62, -.67, .02, .26, .36, -.04), (-.60, .84, -.05, .28, .36, -.06)]
    for i in range(620):
        y = rng.uniform(-.92, 3.0); w = max(.05, hull_x(y / HALF, -.27) - .04); x = rng.uniform(-w, w); r = rng.uniform(.035, .085)
        if any(abs(x - q[0]) < q[3] / 2 + .03 and abs(y - q[1]) < q[4] / 2 + .03 for q in CASES): continue
        P, f = pebble((x, y, FLOOR - .05 - .6 * r + .05 * rng.random()), r, i); V.append(P); F += [tuple(n + k for k in q) for q in f]; n += len(P)
    mesh("ballast", np.concatenate(V), F, stone, True, boat)
    for x, y, a, w, l, turn in CASES:
        box("store", (x, y, a - .10), (w, l, .20), case_, boat, (0, 0, turn), .010)
        for s in (-1, 1): box("batten box", (x + s * w * .36, y, a - .004), (.05, l - .02, .010), lid, boat, (0, 0, turn), .003)
    m = material("bilge water", .01, .02, .04, 3, .25, .006); mesh("bilge", [(-.7, -.93, FLOOR - .075), (.7, -.93, FLOOR - .075), (.55, 2.9, FLOOR - .075), (-.55, 2.9, FLOOR - .075)], [(0, 1, 2, 3)], m, False, boat)
    X = lambda q, r: [(-.62 + r * math.cos(c), .28 + q, FLOOR + .17 + r * math.sin(c)) for c in np.linspace(0, 2 * math.pi, 25)]; prof = [(-.21, .0), (-.21, .125), (-.12, .152), (0, .160), (.12, .152), (.21, .125), (.21, 0)]; mesh("breaker", [p for q, r in prof for p in X(q, r)], grid_faces(len(prof), 25), case_, True, boat)      # one of the two water casks
    for q in (-.17, -.07, .07, .17): tube("hoop", X(q, .1635 if abs(q) < .1 else .146), .006, soot, boat, False)


def bag(at, length, turn, seed, full=1.0, name="bag"):
    """A sleeping bag of reindeer skin, hair inside and out, sodden; full = with a man in it."""
    u, a = np.meshgrid(np.linspace(0, 1, 90), np.linspace(0, 2 * math.pi, 56), indexing="ij"); body = np.interp(u, (0, .05, .18, .32, .55, .85, .97, 1), (.10, .16, .20, .25, .22, .17, .13, .03)) * (1 + .10 * np.sin(u * 9 + seed)); h = np.interp(u, (0, .1, .28, .5, .62, .9, 1), (.10, .16, .21, .19, .17, .15, .04)) * (.35 + .65 * full)
    lump = fbm(u * 9 + seed * 7 + 9, np.cos(a) * 1.4 + 9, seed, 4) - .5; fold = fbm(u * 26 + 3, np.sin(a) * 2.2 + seed + 20, seed + 1, 3) - .5; k = 1 + .55 * lump + .24 * fold; x, z = body * np.cos(a) * k, h * np.sin(a) * k; z = np.where(z < 0, z * .45, z); y = (u - .5) * length; bend = .10 * np.sin(u * 3.0 + seed); c, s = math.cos(turn), math.sin(turn)
    return mesh(name, np.stack([at[0] + (x + bend) * c - y * s, at[1] + (x + bend) * s + y * c, at[2] + z + .06], -1).reshape(-1, 3), grid_faces(90, 56), fur, True, boat)


def sack(at, r, turn, seed, mat):
    """A kit bag, stuffed and sagging, its neck tied."""
    u, a = np.meshgrid(np.linspace(0, 1, 50), np.linspace(0, 2 * math.pi, 40), indexing="ij"); k = np.interp(u, (0, .06, .3, .7, .86, .97, 1), (.05, .75, 1, .92, .42, .22, .02)) * (1 + .5 * (fbm(u * 6 + seed * 5, np.cos(a) * 1.5 + seed + 9, seed, 4) - .5) + .12 * np.sin(a * 7 + seed) * smooth(.5, .9, u)); x, z, y = r * k * np.cos(a), r * .8 * k * np.sin(a), (u - .5) * r * 3.4; c, s = math.cos(turn), math.sin(turn)
    mesh("sack", np.stack([at[0] + x * c - y * s, at[1] + x * s + y * c, at[2] + np.maximum(z, -.6 * r)], -1).reshape(-1, 3), grid_faces(50, 40), mat, True, boat)


def stowage():
    """Everything they owned lies along the sides: the sail and spars, kit bags, an oar, rope."""
    sail = material("stowed sail", .10, .30, .7, 6, .7, .006, weave=120); n, Y = 80, np.linspace(.50, 2.75, 80); a = np.linspace(0, 2 * math.pi, 44); u, a = np.meshgrid(np.arange(n) / n, a, indexing="ij"); r = .105 * (1 + .55 * (fbm(u * 14 + 5, np.cos(a) * 2 + 7, 2, 4) - .5) + .10 * np.sin(5 * a + u * 9)) * (1 - .28 * np.exp(-((u * 7 % 1 - .5) / .09) ** 2)); cx = np.array([hull_x(y / HALF, .36) - .15 for y in Y])[:, None]
    mesh("sail roll", np.stack([-cx + r * np.cos(a), Y[:, None] + 0 * a, .41 + .02 * np.sin(u * 8) + r * np.sin(a)], -1).reshape(-1, 3), grid_faces(n, 44), sail, True, boat); tube("spare oar", [(.70, -.88, .36), (.66, 2.3, .36)], .024, lid, boat, False)
    sack((.56, .86, .02), .15, .15, 3, sail); sack((-.55, .56, .06), .15, -.35, 6, bpy.data.materials["box lid"]); sack((.50, .44, .29), .095, 1.35, 9, sail); sack((-.60, -.70, .09), .11, .2, 11, sail)
    V = rng.normal(0, .012, (400, 3)); q = np.linspace(0, 60, 400); tube("coil below", [(-.22 + (.13 + v[0]) * math.cos(c), .86 + (.10 + v[1]) * math.sin(c), FLOOR + .01 + c * .0016 + abs(v[2])) for c, v in zip(q, np.apply_along_axis(lambda w: np.convolve(w, np.ones(9) / 9, "same"), 0, V))], .009, bpy.data.materials["rope"], boat)


lining(); lids(); stores(); stowage()
SLEEPER = bag((-.16, 2.02, -.05), 1.72, .05, 3); bag((.27, 1.92, -.09), 1.70, -.12, 5, .30); bag((.05, 2.25, .06), 1.3, .30, 8, .12)
P, f = pebble((-.155, 1.30, .055), .118, 77); mesh('sleeper hat', P, f, wool, True, boat)      # all that shows of the man asleep

# ---- the stove, the pot, the mugs ----------------------------------------------
MID = Vector((0, -.15, FLOOR)); lathe = lambda name, prof, mat, parent, at=(0, 0, 0), n=48: mesh(name, [(at[0] + r * math.cos(c), at[1] + r * math.sin(c), at[2] + z) for r, z in prof for c in np.linspace(0, 2 * math.pi, n)], grid_faces(len(prof), n), mat, True, parent)
stove = link(bpy.data.objects.new("stove", None), boat); stove.location = MID; zb, zr, pr = poses.POT
lathe("tank", [(0, .002), (.080, .002), (.090, .012), (.090, .060), (.082, .078), (.05, .090), (.014, .096), (.012, .140), (.022, .150), (.030, .152), (.030, .160), (0, .161)], brass, stove)
for c in np.arange(3) * 2 * math.pi / 3 + .5: tube("leg", [(.088 * math.cos(c), .088 * math.sin(c), .03), (.098 * math.cos(c), .098 * math.sin(c), .19), (.100 * math.cos(c), .100 * math.sin(c), zb - .004), (.02 * math.cos(c), .02 * math.sin(c), zb - .004)], .0045, soot, stove, False)
lathe("pot", [(0, zb), (pr - .02, zb), (pr - .004, zb + .010), (pr, zb + .025), (pr, zr), (pr + .006, zr + .004), (pr + .005, zr + .008), (pr - .003, zr + .006), (pr - .005, zr), (pr - .005, zb + .03)], soot, stove)
for s in (1, -1): tube("handle", [(s * pr, -.03, zr - .035), (s * (pr + .030), -.022, zr - .030), (s * (pr + .030), .022, zr - .030), (s * pr, .03, zr - .035)], .004, soot, stove)
m = material("hoosh", .10, .34, .35, 34, .8, .006, coat=.6); HOOSH = mesh("hoosh", [(r * math.cos(c), r * math.sin(c), zr - .065) for r in np.linspace(0, pr - .004, 22) for c in np.linspace(0, 2 * math.pi, 48)], grid_faces(22, 48), m, True, stove); FLAT = np.array([v.co for v in HOOSH.data.vertices])


def glow(name, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = Nodes(m.node_tree); N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: N.remap(N.n("LayerWeight", {"Blend": .35}).outputs["Facing"], .1, .9, .1, 1), 1: N.n("Emission", {"Strength": strength}), 2: N.n("BsdfTransparent")})); return m


FLAME = glow("flame", 9); JETS = [lathe("jet", [(.0085, 0), (.0100, .010), (.0075, .024), (.001, .040)], FLAME, stove, (0, 0, 0), 10) for _ in range(14)]
for i, o in enumerate(JETS): c = i * 2 * math.pi / 14; o.matrix_local = Matrix.Translation((.027 * math.cos(c), .027 * math.sin(c), .158)) @ Euler((-.75 * math.sin(c), .75 * math.cos(c), 0)).to_matrix().to_4x4()
lamp = bpy.data.objects.new("burner", bpy.data.lights.new("burner", "POINT")); link(lamp, stove); lamp.location = (0, 0, .190); lamp.data.shadow_soft_size = .035


def steam():
    """Steam off the pot: curls that rise, spread and thin out under the canvas."""
    m = bpy.data.materials.new("steam"); m.use_nodes = True; N = Nodes(m.node_tree); pos = N.n("TexCoord").outputs["Object"]; x, y, z = N.n("SeparateXYZ", {0: pos}).outputs; go = N.n("Value"); go.name = "clock"; up = N.math("SUBTRACT", z, go.outputs[0])
    drift = N.n("CombineXYZ", {0: N.math("ADD", x, N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.n("CombineXYZ", {0: 3.0, 1: 1.0, 2: up}), 4, 2), .5), N.math("MULTIPLY", z, .5))), 1: N.math("ADD", y, N.math("MULTIPLY", z, -.18)), 2: N.math("MULTIPLY", up, .55)}); r = N.math("SQRT", N.math("ADD", N.math("POWER", x, 2), N.math("POWER", y, 2)))
    d = N.math("MULTIPLY", N.remap(N.noise(drift, 15, 5, 1.2), .44, .68), N.math("MULTIPLY", N.remap(N.math("SUBTRACT", r, N.math("MULTIPLY", z, .22)), .03, .13, 1, 0), N.math("MULTIPLY", N.remap(z, .0, .05), N.remap(z, .10, .46, 1, 0)))); m.node_tree.nodes.remove(m.node_tree.nodes["Principled BSDF"])
    # A fog volume this small shows the renderer's own grid as squares, so it is thin sheets facing you, each a slice of the steam.
    n = 12; ds = .30 / n; lit = N.n("AddShader", {0: N.n("BsdfDiffuse", {"Color": (.5, .5, .5, 1)}), 1: N.n("BsdfTranslucent", {"Color": (.5, .5, .5, 1)})}); a = N.math("MULTIPLY", d, 34 * ds, clamp=True)
    N.put(m.node_tree.nodes["Material Output"].inputs["Surface"], N.n("MixShader", {0: a, 1: N.n("BsdfTransparent"), 2: lit})); e = Vector((.05, .60, 0)) - Vector((MID[0], MID[1], 0)); e.normalize(); side = Vector((-e.y, e.x, 0)); V = []
    for k in range(n): c = e * ((k + .5) * ds - .15); V += [c + side * a_ * .26 + Vector((0, 0, b)) for a_, b in ((-1, 0), (1, 0), (1, .47), (-1, .47))]
    o = mesh("steam", V, [tuple(range(4 * k, 4 * k + 4)) for k in range(n)], m, False, stove); o.location = (0, 0, zr - .05); o.visible_shadow = False; return go.outputs[0]


STEAM = steam()


def mug(parent):
    e = link(bpy.data.objects.new("mug", None), parent); lathe("mug wall", [(0, 0), (.036, 0), (.039, .004), (.041, .082), (.043, .084), (.040, .083), (.037, .006), (0, .006)], tin, e, n=32); tube("mug ear", [(.040, 0, .070), (.066, 0, .066), (.066, 0, .026), (.039, 0, .018)], .004, tin, e); lathe("in it", [(0, .060), (.039, .060)], m, e, n=32); return e


# ---- the men --------------------------------------------------------------------
actors.WEAVE = .5; actors.COAT = .19; actors.SMOCK = 3.2; N_ = 600; men = [Actor(n, *poses.mess_at(i), lift=FLOOR, parent=boat) for i, n in enumerate(("mess_crean", "mess_worsley"))]; helm = aboard("helm", boat); BONES_ = []
for i in range(2): P, R = poses.mess(i, N_); X, G = mocap.BONES.fk(P, R); BONES_.append((X, G))
spoon = link(bpy.data.objects.new("spoon", None), boat); tube("spoon stem", [(0, 0, .05), (0, 0, -.20)], .005, tin, spoon, False); lathe("spoon bowl", [(0, -.235), (.016, -.228), (.022, -.214), (.020, -.198)], tin, spoon, n=20); mugs = [mug(boat) for _ in men]; mine = mug(boat)
HAIR = [tube("hair", [(x + .010 * math.sin(i * 1.3 + k), y + .012 * math.sin(i * .9 + 2 * k), -.012 * i) for i in range(7)], .0011, fur, boat, False) for k, (x, y) in enumerate(rng.normal(0, .014, (26, 2)))]


def hand(i, side, t):
    """Palm of a man's hand in the boat, and the way his forearm points."""
    f = np.clip(t * 24, 0, N_ - 1.001); k = int(f); X = BONES_[i][0]; q = X[k] * (1 - f + k) + X[k + 1] * (f - k); a = men[i]; g = lambda v: Vector((*(a.R @ v + a.at)[:2], v[2] + FLOOR)); h, e = g(q[mocap.J[side + "Hand"]]), g(q[mocap.J[side + "ForeArm"]]); return h + (h - e).normalized() * .07, (h - e).normalized()


# ---- things that hang and swing --------------------------------------------------
def hanging(x, y, kind):
    e = link(bpy.data.objects.new("hang", None), boat); e.location = (x, y, float(deck_z(x, y)) - .055); l = .10
    if kind == "sock":
        l = .24; prof = np.array([(0, 0, -.02), (0, .002, -.10), (.004, .0, -.17), (.012, .03, -.205), (.02, .085, -.215)]); tube("sock", [tuple(p) for p in prof], [.030, .034, .032, .036, .022], wool, e); tube("string", [(0, 0, 0), (0, 0, -.03)], .002, wool, e, False)
    elif kind == "coil": l = .20; tube("coil hung", [((.05 + .012 * math.sin(a * .31)) * math.cos(a), .030 * math.sin(a * .17) + .010 * math.sin(a * .5), -.12 + (.10 + .018 * math.sin(a * .23 + 1)) * math.sin(a)) for a in np.linspace(0, 44, 260)], .007, bpy.data.materials["rope"], e)
    else: l = .16; tube("mitt cord", [(0, 0, 0), (0, 0, -.06)], .002, wool, e, False); tube("mitt", [(0, 0, -.05), (0, .004, -.10), (0, .004, -.17), (0, 0, -.21)], [.026, .034, .040, .024], wool, e)
    return e, l


HANGS = [hanging(*q) for q in ((-.36, -.62, "sock"), (-.27, -.63, "sock"), (.50, .28, "coil"), (.30, -.56, "mitt"), (-.44, .52, "mitt"), (.34, 1.42, "sock"), (-.30, 1.45, "coil"))]
DRIPS = [(rng.uniform(-.7, .7), rng.uniform(-.8, 1.4), rng.uniform(.9, 2.6), rng.uniform(0, 3)) for _ in range(26)]

ocean = ocean_.Ocean(seed=23, height=4.2, peak=78, white=.022, swell=(.30, 190, .45)); ride = Ride(ocean, lambda t: (0, 1.3 * t), 60, fps=6)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); sc.camera = cam; cam.data.lens = 17; cam.data.clip_start = .02; cam.data.clip_end = 20000; EYE = Vector((.05, .60, .36))
sky.storm(sc, drift=2.3); DAY = float(os.environ.get("DAY", .22))      # before sunrise: the stove is brighter than the day, and the men are dark shapes
for n in sc.world.node_tree.nodes:
    if n.type == "BACKGROUND": n.inputs[1].default_value *= DAY
for o in sc.objects:
    if o.type == "LIGHT" and o.data.type == "SUN": o.data.energy *= DAY
LIVE = []; wet = S.points


def hull(M):
    """The water stops at her planks."""
    inv = np.array(M.inverted()); z = M.translation.z

    def f(X, Y): x, y = (inv[k][0] * X + inv[k][1] * Y + inv[k][2] * z + inv[k][3] for k in (0, 1)); return (np.abs(y) < HALF) & (np.abs(x) < 1.02 * beam(np.clip(y / HALF, -1, 1)) + .03)
    return f


def frame(t, tmp):
    sc.cycles.diffuse_bounces = 4; sc.cycles.transparent_max_bounces = 32; sc.cycles.max_bounces = 7; film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; eye = M @ (EYE + Vector((.012 * wobble(t, 3, .8), .010 * wobble(t, 5, .7), .008 * wobble(t, 7, 1.1))))
    LIVE.append(S.surface(ocean, t, hull(M), (eye.x, eye.y), .7, None if A.pano else 58, ocean_.material_())); ocean_.tick(t)
    for m in (*men, helm): m.set(t)
    lamp.data.energy = 2.2 * (1 + .10 * wobble(t, 2, 7) + .05 * wobble(t, 9, 19))
    STEAM.default_value = .30 * t
    for i, o in enumerate(JETS): o.scale = (1, 1, 1 + .22 * wobble(t, i * 2.1, 9))
    q = FLAT.copy(); r = np.hypot(q[:, 0], q[:, 1]); tip = np.array([-math.tan(roll), -math.tan(pitch)]) * .8; q[:, 2] += (q[:, :2] @ tip) + .004 * np.sin(q[:, 0] * 60 + t * 7) * np.sin(q[:, 1] * 55 - t * 6); HOOSH.data.vertices.foreach_set("co", q.astype("f").ravel()); HOOSH.data.update()
    p, d = hand(0, "Right", t); stirring = t < 17.4; foot = Vector((MID.x, MID.y, FLOOR + zb + .05)); foot.x += .5 * (p.x - foot.x) - .01; foot.y += .5 * (p.y - foot.y); z = (p - foot).normalized() if stirring else Vector((.5, .2, .84)).normalized(); spoon.matrix_local = Matrix.Translation(p if stirring else Vector((.03, -.13, FLOOR + zr + .10))) @ z.to_track_quat("Z", "Y").to_matrix().to_4x4()
    for i, (g, side) in enumerate(((mugs[0], "Right"), (mugs[1], "Right"))):
        p, d = hand(i, side, t); on = (17.8, 16.0)[i]; a = men[i]; rest = Vector((*(a.R @ np.array([.30, .33, 0]) + a.at)[:2], FLOOR + .004)); k = float(smooth(on - .1, on + .2, t)); lips = a.head(t)[0]; tilt = float(smooth(.30, .20, (p - Vector(lips)).length)) * .9; aim = Vector(a.R @ np.array([0, -1, 0]))
        g.matrix_local = Matrix.Translation(rest.lerp(p + aim * .035 + Vector((0, 0, -.045)), k)) @ Matrix.Rotation(tilt * k, 4, Vector((0, 0, 1)).cross(aim))
    mine.location = (.24, .36, FLOOR + .004)
    p, d = hand(0, "Left", t); held = 8.6 < t < 12.1
    for i, o in enumerate(HAIR):
        o.hide_render = not 8.6 < t < 12.6; fall = max(0, t - 12.05); o.location = p + d * .02 + Vector((-.5 * fall + .02 * math.sin(i), .55 * fall + .015 * math.cos(i * 2), -.02 - 3.5 * fall * fall))
    for i, (o, l) in enumerate(HANGS): f = math.sqrt(9.8 / l) * .16; o.rotation_euler = (-pitch * 1.0 + .10 * wobble(t, i * 3, f), -roll * 1.0 + .12 * wobble(t, i * 5 + 1, f), .2 * i)
    D = []
    for x, y, every, late in DRIPS:                              # it comes through the canvas and falls
        a = (t + late) % every; z = float(deck_z(x, y)) - .02 - 4.9 * a * a
        if z > FLOOR: D.append(M @ Vector((x, y, z)))
    if D: LIVE.append(S.points("drips", np.array(D), np.full(len(D), .0026)))
    cam.location = eye; cam.rotation_euler = (math.radians(80), 0, math.pi + math.radians(2) + .05 * wobble(t, 8, .4))


film.shoot(A, frame)
