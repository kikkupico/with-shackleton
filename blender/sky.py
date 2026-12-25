"""Storm sky: layered cloud on a flat ceiling, so it recedes to the horizon."""
import bpy
from common import *


def storm(sc, drift=0.0, sun=(.8, -.5), level=1.0, energy=3.0, scud=0.0):
    """scud: how much torn low cloud runs under the rest. blow() moves both."""
    w = bpy.data.worlds.new("sky"); sc.world = w
    if not w.use_nodes:
        w.use_nodes = True
    N = Nodes(w.node_tree)
    d = N.n("SeparateXYZ", {0: N.n("TexCoord").outputs["Generated"]})
    z = N.math("MAXIMUM", d.outputs[2], 0.0)
    h = N.math("ADD", z, .16)
    p = N.n("CombineXYZ", {0: N.math("DIVIDE", d.outputs[0], h), 1: N.math("ADD", N.math("DIVIDE", d.outputs[1], h), drift), 2: 3.7}).outputs[0]
    def moved(name): n = N.n("VectorMath", {0: p, 1: (0, 0, 0)}, operation="ADD"); n.name = name; return n.outputs[0]
    under = moved("scud"); p = moved("cloud")
    off = N.n("VectorMath", {0: p, 1: (sun[0] * .22, sun[1] * .22, 0)}, operation="ADD").outputs[0]

    def dens(v):
        return N.math("ADD", N.math("MULTIPLY", N.noise(v, .42, 10, .25, .55), .8), N.math("MULTIPLY", N.noise(v, 1.7, 9, .1, .6), .2))
    a, b = dens(p), dens(off)
    thick = N.remap(a, .42, .6)
    lit = N.math("MULTIPLY", N.math("SUBTRACT", a, b), 3.0)           # edge facing the sun
    base = N.math("SUBTRACT", .21, N.math("MULTIPLY", thick, .165))      # thick cloud is dark beneath
    v = N.math("MAXIMUM", N.math("ADD", base, N.math("MULTIPLY", lit, .5)), .03)
    glow = N.remap(z, .0, .3, 1, 0)                                    # pale band at the horizon
    v = N.math("ADD", N.math("MULTIPLY", v, N.math("SUBTRACT", 1.0, N.math("MULTIPLY", glow, .55))), N.math("MULTIPLY", glow, .13))
    if scud: v = N.math("MULTIPLY", v, N.math("SUBTRACT", 1.0, N.math("MULTIPLY", N.remap(N.noise(under, 1.5, 9, .5, .62), .47, .62), scud)))
    v = N.math("MULTIPLY", v, level)                               # night: a few hundredths
    bg = w.node_tree.nodes["Background"]
    N.put(bg.inputs[0], N.n("CombineColor", {0: v, 1: v, 2: v}))
    s = bpy.data.lights.new("sun", "SUN"); s.energy = energy; s.angle = .5
    o = link(bpy.data.objects.new("sun", s))
    o.visible_glossy = False  # overcast: no sun glitter on the water
    o.rotation_euler = Vector((-sun[0], -sun[1], -.75)).to_track_quat("-Z", "Y").to_euler()


def blow(sc, x, y):
    """Move the ceiling by (x, y) cloud heights; the low scud goes nearly three times as fast."""
    n = sc.world.node_tree.nodes
    for name, k in (("cloud", 1.0), ("scud", 2.8)): n[name].inputs[1].default_value = (-x * k, -y * k, 0)
