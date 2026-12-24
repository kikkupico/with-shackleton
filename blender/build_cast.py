"""blender -b --python blender/build_cast.py   Men in wool and Burberry for the scenes ashore -> renders/cast.blend"""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import men
from common import *
bpy.ops.wm.read_factory_settings(use_empty=True)

ARM = {  # elbow, hand for the right arm, as offsets from standing at the origin facing +Y
    "down": ((.29, -.03, 1.13), (.32, .06, .88)), "high": ((.36, .03, 1.62), (.35, .07, 1.88)), "wave": ((.43, .07, 1.45), (.40, .15, 1.74)),
    "out": ((.47, .04, 1.50), (.74, .08, 1.63)), "hip": ((.44, -.06, 1.17), (.22, .05, 1.0)), "brow": ((.42, .16, 1.46), (.18, .22, 1.63)),
    "fwd": ((.28, .16, 1.15), (.25, .38, 1.02)), "back": ((.29, -.17, 1.16), (.28, -.30, .94)),
}


def joints(right, left, lean=(0, 0), stride=0.0, bow=0.0):
    lx, ly = lean
    J = dict(pelvis=(lx * .3, ly * .3, .93), chest=(lx * .7, ly * .7 + bow * .5, 1.27), neck=(lx, ly + bow, 1.49 - bow * .2), head=(lx, ly + bow * 1.35 + .01, 1.64 - bow * .3))
    for s, k, arm in (("R", 1, right), ("L", -1, left)):
        e, h = ARM[arm]
        J["sh" + s] = (k * .19 + lx * .9, ly * .9 + bow * .85, 1.41 - bow * .15 + (.05 if arm in ("high", "wave", "out") else 0))
        J["el" + s] = (k * e[0] + lx * .8, e[1] + ly * .8 + bow * .8, e[2] - bow * .1); J["ha" + s] = (k * h[0] + lx * .8, h[1] + ly * .8 + bow * .8, h[2] - bow * .1)
        f = stride * k
        J["hip" + s] = (k * .1 + lx * .3, ly * .3, .88); J["kn" + s] = (k * .12 + lx * .15, f * .5 + .05, .5); J["ft" + s] = (k * .13, f - (.05 if f < 0 else 0), .09 + (.07 if f < 0 else 0))
    return J


wool = lambda n, lo, hi: material(n, lo, hi, .92, 9, .8, .006, weave=70)
base = {"wool": material("knit", .02, .06, .95, 30, 1, .006, weave=90), "boot": material("boot", .015, .04, .5, 6, .3, .003), "skin": material("skin", .14, .28, .55, 14, .5, .002), "beard": material("beard", .01, .05, .9, 60, 1, .008, (1, 1, .25))}
cloth = [wool("coat dark", .010, .035), wool("coat mid", .02, .06), wool("coat worn", .035, .10)]
POSES = {
    "wave_high": (joints("high", "down", (.03, 0)), 0, "hood"), "wave_left": (joints("hip", "high", (-.04, 0)), 1, None), "both": (joints("out", "out"), 0, "hood"),
    "stand": (joints("down", "down"), 0, None), "wave": (joints("wave", "down", (.02, .02)), 2, None), "lean": (joints("high", "back", (.16, .02)), 1, "hood"),
    "brow": (joints("brow", "down"), 2, None), "wave_step": (joints("wave", "wave", (0, .04), .16), 0, None),
    "walk_a": (joints("back", "fwd", (0, .05), .27, .10), 2, None), "walk_b": (joints("fwd", "back", (.02, .06), -.25, .13), 1, "hood"), "walk_c": (joints("down", "fwd", (0, .05), .2, .06), 0, "souwester"),
}
for name, (j, k, hat) in POSES.items():
    men.man(name, j, {**base, "oilskin": cloth[k]}, hat=hat, nod=.12 if name.startswith("walk") else 0, slack=-.13, jacket=True)
    for o in bpy.data.objects[name + " head"], : o.scale = (1.1,) * 3
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "../renders/cast.blend"), compress=True); print("cast", len(POSES), flush=True)
