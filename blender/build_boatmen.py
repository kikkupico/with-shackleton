"""blender -b --python blender/build_boatmen.py   The man with the axe, for the ice -> renders/boatmen.blend
He kneels at his own origin, on z = 0."""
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
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "../renders/boatmen.blend"), compress=True); print("boatmen", flush=True)
