"""blender -b --python blender/build_boatmen.py   Boat crew for the ice and the landfall -> renders/boatmen.blend
Each stands, sits or kneels at his own origin, on z = 0."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import men
from common import *
bpy.ops.wm.read_factory_settings(use_empty=True)
base = {"wool": material("wool", .05, .13, .95, 30, 1, .006, weave=90), "boot": material("boot", .02, .05, .45, 6, .3, .003), "skin": material("skin", .16, .3, .55, 14, .5, .002), "beard": material("beard", .02, .1, .9, 60, 1, .008, (1, 1, .25))}
wet = material("oilskin", .03, .10, .6, 4, .7, .009, coat=.12); iced = material("oilskin iced", .04, .12, .6, 4, .7, .009, coat=.12, frost=.55)

# Kneeling on deck, facing +Y, both hands on a hatchet.
men.man("axe", dict(pelvis=(0, 0, .42), chest=(.02, .15, .77), neck=(.02, .25, .97), head=(.02, .31, 1.10),
    shL=(-.18, .20, .88), elL=(-.27, .32, .64), haL=(-.03, .40, .55), shR=(.21, .20, .88), elR=(.30, .36, .66), haR=(.08, .55, .52),
    hipL=(-.10, 0, .38), knL=(-.17, .22, .10), ftL=(-.18, -.22, .09), hipR=(.10, 0, .38), knR=(.17, .24, .10), ftR=(.18, -.20, .09)), {**base, "oilskin": iced}, look=(0, 1, 0), nod=.35)
# Standing in the bows, left hand on the forestay.
men.man("bow", dict(pelvis=(0, 0, .90), chest=(0, .03, 1.24), neck=(0, .06, 1.46), head=(0, .08, 1.61),
    shL=(-.19, .04, 1.38), elL=(-.31, .20, 1.22), haL=(-.27, .42, 1.36), shR=(.19, .02, 1.36), elR=(.30, -.03, 1.10), haR=(.33, .08, .86),
    hipL=(-.10, 0, .85), knL=(-.16, .10, .48), ftL=(-.18, .08, .09), hipR=(.10, 0, .85), knR=(.16, .02, .48), ftR=(.19, -.12, .09)), {**base, "oilskin": wet}, look=(0, 1, 0))
# Sitting at an oar, facing aft (-Y). k: which side his oar is on.
for name, k, hat in (("row_port", -1, "souwester"), ("row_star", 1, "hood")):
    J = dict(pelvis=(0, 0, .17), chest=(0, -.05, .52), neck=(0, -.09, .74), head=(0, -.12, .89))
    for s, e in (("L", 1), ("R", -1)):                          # facing aft, his left is +x
        J["sh" + s] = (e * .19, -.08, .65); J["el" + s] = (e * .26, -.27, .46); J["ha" + s] = (e * .11, -.45, .40)
        J["hip" + s] = (e * .10, 0, .15); J["kn" + s] = (e * .13, -.42, .20); J["ft" + s] = (e * .12, -.62, -.22)
    men.man(name, J, {**base, "oilskin": wet}, hat=hat, look=(0, -1, 0))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "../renders/boatmen.blend"), compress=True); print("boatmen", flush=True)
