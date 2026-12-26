"""Point Wild, 24 April 1916. You are Shackleton, the last to come aboard: the Stancomb Wills rows you
out to the James Caird, you climb across into her cockpit, the sail goes up, the line is let go, and the
men on the beach (references/photos/2-farewell.jpg from the other side) grow small. One take of 45 s. Real coast.

blender -b --python blender/shot_farewell.py -- [--width 960] [--samples 48] [--t 0] [--out renders/farewell.exr]"""
import sys, os, argparse, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
import film, sea as S, land as L, pointwild as P, wills as W
from act import wobble
from actors import Actor, wait
from mathutils import Matrix
from boat import Ride, aboard, inside
from caird import deck_z
from rig import Rig, cords
import ocean as ocean_
from common import *

A = film.args(argparse.ArgumentParser(), "renders/farewell.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
ocean = P.build(); AIR, shore, crest, lie, BRINE = P.AIR, P.shore, P.crest, P.lie, P.BRINE

# The men, strung along the tide line as in the photograph, facing the boat.
men = [Actor(who, (x, float(shore(x)) - s), turn, lie, size, start, rate) for x, s, who, turn, size, start, rate in (      # x along the beach, metres up from the water, turn; in knots, as Hurley caught them
    (-6.7, 6.6, "hail_a", -.22, 1.00, 0, .95), (-5.9, 8.4, "wave_d", -.20, .97, 5.0, 1), (-5.2, 6.3, "hail_b", -.16, 1.03, 1.2, 1), (-3.7, 6.2, "wave_a", -.12, .98, 6.4, .93), (-3.0, 8.0, "hail_a", -.10, 1.02, 6.3, 1.05), (-1.9, 5.9, "hail_b", -.06, .99, 5.4, .94),
    (-.6, 6.1, "still", 0, 1.04, 4.0, .9), (.5, 6.5, "hail_a", .02, 1.05, 3.2, .97), (1.2, 5.6, "wave_b", .04, .96, 2.6, 1.04), (1.9, 6.2, "hail_b", .07, 1.0, 8.3, 1.03), (3.7, 7.6, "hail_c", .12, 1.02, 0, .95), (5.1, 6.0, "wave_c", .18, 1.01, 3.1, .95), (6.0, 6.9, "hail_a", .20, .98, 9.4, 1))]

ON, SLIP, TURN = 9.0, 17.0, 31.0                                # you stand up to climb across; the line is let go; you turn to the open sea
boat = bpy.data.objects["caird"]
for n in ("mcnish", "crean", "shackleton"):
    for o in [bpy.data.objects[n], *bpy.data.objects[n].children_recursive]: o.hide_render = True
crew = [aboard("helm_off", boat)]; hand = aboard("hoist", boat)      # the others are below, stowing: no face is ever close
for k in (-1, 1):                                                # the oars are in, laid along the deck
    Q = [(k * .20, y, float(deck_z(k * .20, y)) + .045) for y in np.linspace(-.45, 2.45, 12)]; tube("oar", Q, .024, bpy.data.materials["wood"], boat, False); box("blade", (k * .20, 2.75, float(deck_z(k * .2, 2.75)) + .05), (.13, .62, .02), bpy.data.materials["wood"], boat, bevel=.004)
rig = Rig(boat, ("main", "jib", "mizzen"), lee=1, sheet=.62, blow=.45)      # a fresh west wind on the port beam
way = lambda t: 1.25 * (max(t - SLIP, 0) - 3.0 * (1 - math.exp(-max(t - SLIP, 0) / 3.0)))      # she gathers way slowly
ride = Ride(ocean, lambda t: (-.8 + .02 * max(t - SLIP, 0), 13.0 + way(t)), 46)

# The Stancomb Wills brings you out, puts her bow against the Caird's side by the cockpit, and drops back.
HEAD = -.61; AHEAD = np.array([-math.sin(HEAD), math.cos(HEAD)]); TOUCH = np.array([-.8 - .98, 13.0 - 1.45]) - AHEAD * 3.22
def ferry(t):
    s = np.interp(t, np.arange(0, 46, .05), GONE); return tuple(TOUCH - AHEAD * s)
u = np.arange(0, 46, .05); v = np.where(u < 4, 1.35, 1.35 * smooth(8.6, 4.0, u)); GONE = np.cumsum(v[::-1])[::-1] * .05; back = np.cumsum(.42 * smooth(14.0, 18.5, u) * smooth(40, 26, u)) * .05; GONE = GONE + back
wills = W.build(); wride = Ride(ocean, ferry, 46); rowers = W.Rowers(wills); mate = Actor("wave_c", (0, -1.55), 0, lift=-.16, parent=wills)
EYES = ((0, 1.72, 1.04), (.02, 1.95, 1.62), (.40, -1.30, 1.52))      # sitting in her bow; standing up; in the Caird's cockpit
LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; Q, wp, wr = wride(t); Q = Q @ Matrix.Rotation(HEAD, 4, "Z"); wills.matrix_world = Q
    stand, over, turn = float(smooth(ON, ON + 1.4, t)), float(smooth(ON + 1.3, ON + 3.6, t)), float(smooth(TURN, TURN + 3.2, t)); a, b, c = (Vector(e) for e in EYES)
    at = (Q @ a.lerp(b, stand)).lerp(M @ c, over) + Vector((0, 0, .16 * 4 * over * (1 - over) + .03 * math.sin(over * math.pi * 3) * (0 < over < 1)))
    f, g = inside(M), W.inside(Q); LIVE.append(S.surface(ocean, t, lambda X, Y: f(X, Y) | g(X, Y), (at.x, at.y), .8, mat=BRINE)); ocean_.tick(t); LIVE.extend(o for o in [ocean_.spatter(ocean, t, crest, 5.6, -26, 26, at)] if o); [m.set(t) for m in crew]
    for m in men: m.set(t)
    rowers.set(t); hand.set(max(0, t - 10)); mate.set(wait(t, .1, 1.4, 14.5)); rig.hoist = float(smooth(13.5, 19.5, t)); rig.fill = float(.25 + .75 * smooth(17, 21, t)); rig.set(t); w = lambda i, r=1.0: wobble(t, i, r)
    if t < SLIP + 1.2:                                           # her mooring line, down over the bow to a stone on the bottom
        p = M @ Vector((0, 3.45, 1.06)); fall = float(smooth(SLIP, SLIP + 1.2, t)); LIVE.append(cords("mooring", [([tuple(q) for q in sag(tuple(p.lerp(Vector((p.x, p.y + 2, -.8)), fall)), (-.8, 27, -2.2), .5 + fall, 24)], .011)], bpy.data.materials["rope"], None))
    cam.location = at; yaw = np.interp(t, *zip(*LOOK)); tip = np.interp(t, *zip(*TIP)); cam.rotation_euler = (math.radians(tip) + .006 * w(6, 1.1), .10 * roll, math.radians(yaw) + .03 * w(8, .5))


ease = lambda K, n=12: [(a + (b - a) * u, p + (q - p) * u * u * (3 - 2 * u)) for (a, p), (b, q) in zip(K, K[1:]) for u in np.linspace(0, 1, n, endpoint=False)] + [K[-1]]
LOOK = ease([(0, -34), (3.0, -34), (4.6, -8), (7.5, -42), (ON + 1, -62), (ON + 3.8, -20), (15.0, 60), (17.2, 184), (20.5, 196), (26, 194), (TURN, 194), (TURN + 3.4, 355), (46, 352)])      # where the flat test looks, in degrees left of the sea
TIP = ease([(0, 86), (7.5, 84), (ON + 2, 74), (ON + 4.5, 88), (17, 84), (22, 86), (46, 88)]); SEA_AHEAD = 0.0


L.pale_sky(sc, .40, AIR + .02, .07, sun=(-.5, .55, .5), energy=1.3)
c = bpy.data.cameras.new("cam"); c.lens = 26; c.clip_end = 30000; c.clip_start = .02; cam = link(bpy.data.objects.new("cam", c)); sc.camera = cam; cam["ahead"] = 0.0
film.shoot(A, frame)
