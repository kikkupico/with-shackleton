"""blender -b --python blender/build_sled.py   The three men sat one behind another on coiled rope -> renders/sled.blend"""
import sys, os, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy
import men
from common import *
bpy.ops.wm.read_factory_settings(use_empty=True)
base = {"wool": material("knit", .03, .09, .95, 30, 1, .006, weave=90), "boot": material("boot", .015, .05, .5, 6, .3, .003), "skin": material("skin", .14, .28, .55, 14, .5, .002), "beard": material("beard", .01, .05, .9, 60, 1, .008, (1, 1, .25))}
coat = [material(n, lo, hi, .9, 9, .8, .006, weave=70) for n, lo, hi in (("coat front", .07, .20), ("coat own", .05, .13), ("coat rear", .025, .07))]
base["knit helmet"] = material("knit helmet", .06, .20, .95, 22, 1, .012, weave=55)
rope = material("rope", .2, .5, .8, 40, .9, .004)


def seated(y, knee, foot, hand, elbow, hunch=0.0):
    J = dict(pelvis=(0, y, .19), chest=(0, y - .07 + hunch * .5, .54), neck=(0, y - .05 + hunch, .77 - hunch * .35), head=(0, y - .01 + hunch * 1.6, .92 - hunch * .55))
    for s, k in (("L", -1), ("R", 1)):
        J["sh" + s] = (k * .19, y - .06 + hunch * .8, .69 - hunch * .25); J["el" + s] = (k * elbow[0], y + elbow[1], elbow[2]); J["ha" + s] = (k * hand[0], y + hand[1], hand[2])
        J["hip" + s] = (k * .11, y + .02, .17); J["kn" + s] = (k * knee[0], y + knee[1], knee[2]); J["ft" + s] = (k * foot[0], y + foot[1], .10)
    return J


hug = dict(hand=(.15, .50, .42), elbow=(.31, .20, .46))         # arms locked round the man in front
men.man("front", seated(.60, (.21, .40, .43), (.17, .78), (.17, .44, .30), (.31, .20, .40), .17), {**base, "oilskin": coat[0]}, hat="helmet", slack=-.13, jacket=True)
men.man("own", seated(0, (.31, .38, .40), (.30, .76), **hug), {**base, "oilskin": coat[1]}, hat=None, slack=-.13, jacket=True)
men.man("rear", seated(-.44, (.31, .38, .40), (.30, .74), **hug), {**base, "oilskin": coat[2]}, hat="helmet", nod=.75, slack=-.13, jacket=True)
for i, y in enumerate((.60, 0, -.44)):                           # each on his own mat of coiled rope
    tube(f"mat{i}", [((.05 + .0046 * a) * math.cos(a), y + (.05 + .0046 * a) * 1.0 * math.sin(a), .035 + .008 * math.sin(a * 2.7)) for a in np.arange(0, 56, .35)], .021, rope)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "../renders/sled.blend"), compress=True); print("sled", flush=True)
