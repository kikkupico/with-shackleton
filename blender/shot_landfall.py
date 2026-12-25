"""South Georgia, 10 May 1916, dusk: in through the gap in the reef to Cave Cove.
Shackleton stands in the bows directing. The gap is so narrow the oars come in.
You have McNish's place, in the cockpit. The cove is shaped from Shackleton's own
plan: see cove.py.

blender -b --python blender/shot_landfall.py -- [--t 3] [--frames 0:288 --out renders/landfall_frames]"""
import sys, os, argparse, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import numpy as np
from mathutils import Euler, Matrix
import cove, film, land as L, sea as S
from act import wobble
from actors import Actor
from boat import EYE, Oars, Ride, aboard, bursts, inside
from caird import deck_z
from rig import Rig
import ocean as ocean_
from common import *

A = film.args(argparse.ArgumentParser(), "renders/landfall.exr").parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "../renders/assets.blend")); sc = bpy.context.scene
WAY = 2.7                                                         # her speed, metres a second
AIR = .18; ocean = cove.Reef(seed=9, height=1.05, peak=32, wind=math.pi / 2 + .25, white=.006, swell=(.35, 80, -.3)); BRINE = L.haze(ocean_.material_(shore=True), 2400, AIR)
at0 = -17.0; LENGTH = 12; where = lambda t: (.35 * math.sin(t * .35), at0 + WAY * t)
ride = Ride(ocean, where, LENGTH)
cove.build(AIR, (0, at0 + 14))

boat = bpy.data.objects["caird"]; wood = bpy.data.materials["wood"]
for n_ in ("shackleton", "crean", "mcnish"):
    for o in [bpy.data.objects[n_], *bpy.data.objects[n_].children_recursive]: o.hide_render = True
STOP = 4.0; rowers = Oars(boat, STOP); helm = aboard("helm", boat)      # "In oars!"
rig = Rig(boat, (), blow=.35)                                    # sail lowered and lashed on deck: they pull the last of it
boss = aboard("bow", boat)


SURF = cove.surf()

L.pale_sky(sc, .11, AIR + .06, .045, sun=(.35, -.9, .35), energy=1.4, angle=1.2)      # the last of the dusk, from the open bay astern
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); link(cam); sc.camera = cam; cam.data.lens = 18; cam.data.clip_start = .02; cam.data.clip_end = 40000; LIVE = []


def frame(t, tmp):
    film.clear(LIVE); M, pitch, roll = ride(t); boat.matrix_world = M; eye = M @ (EYE + Vector((0, 0, .16))); e = np.array(eye)
    LIVE.append(S.surface(ocean, t, inside(M), (eye.x, eye.y), .7, None if A.pano else 58, BRINE)); ocean_.tick(t); LIVE.append(cove.kelp(t, ocean)); rowers.set(t); boss.set(t); helm.set(t); rig.set(t)
    b = bursts("spray", t, SURF, life=2.3, puff=60, drag=.7, eye=e, keep=lambda P: (np.linalg.norm(P - e, axis=1) > 1.5) & (P[:, 2] > -.4))
    if b: LIVE.append(b)
    cam.location = eye; cam.rotation_euler = (math.radians(82) + .25 * pitch + .008 * wobble(t, 4, 1.1), .30 * roll, .05 * wobble(t, 8, .5) + .30 * float(smooth(4.8, 5.8, t) * smooth(8.0, 7.0, t)))  # a glance at the surf close to port


film.shoot(A, frame)
