"""Moves the men. A pose is: how far the hips shift, how each part of the spine
turns, and where hands and feet are pulled to. Everything else follows."""
import math
import bpy
from mathutils import Euler, Vector


class Man:
    def __init__(self, root):
        self.root = root; kids = root.children_recursive
        self.arm = next(o for o in kids if o.type == "ARMATURE"); self.target = {o["joint"]: o for o in kids if "joint" in o}

    def pose(self, hips=(0, 0, 0), reach=None, **turn):
        """turn: hips_=, chest=, head= as (x, y, z) radians in body axes: -x leans
        forward, +z turns to the left. reach: joint -> offset from its rest place."""
        for name, r in (("hips", turn.get("hips_", (0, 0, 0))), ("chest", turn.get("chest", (0, 0, 0))), ("head", turn.get("head", (0, 0, 0)))):
            b = self.arm.pose.bones[name]; R = b.bone.matrix_local.to_3x3(); M = (R.inverted() @ Euler(r).to_matrix() @ R).to_4x4()
            if name == "hips": M.translation = R.inverted() @ Vector(hips)
            b.matrix_basis = M
        for j, o in self.target.items():
            o.location = Vector(o["rest"]) + Vector((reach or {}).get(j, (0, 0, 0)))


def wobble(t, seed, rate=1.0):
    """Slow, never repeating human sway, about -1..1."""
    return (math.sin(t * 1.1 * rate + seed) + .6 * math.sin(t * 1.93 * rate + seed * 2.3) + .35 * math.sin(t * 3.7 * rate + seed * 4.1)) / 1.6


def wave_arms(m, t, seed, arms, energy=1.0):
    """Waving goodbye: big, slow, tiring, never two men in time.
    arms: which hands are up, e.g. "R", "LR" or "" for a man just standing."""
    rate = (2.9 + .9 * math.sin(seed * 7.3)) * (.9 + .1 * energy); lull = .55 + .45 * math.sin(t * .55 + seed * 3.1); a = energy * lull; reach = {}
    for k, s in enumerate(arms):
        x = math.sin(rate * t + seed * 5 + k * .5)
        reach["ha" + s] = (.17 * a * x, .03 * x, -.10 * (1 - lull) - .05 * a * abs(x))
    sway = wobble(t, seed, .6); beat = math.sin(rate * t + seed * 5 - .5) * a * (.05 if arms else 0)
    m.pose(hips=(.025 * sway, .01 * wobble(t, seed + 3, .5), -.006 + .006 * math.sin(t * 1.5 + seed)), hips_=(0, .02 * sway, .03 * wobble(t, seed + 1, .4)),
           chest=(.015 * math.sin(t * 1.5 + seed), beat, .05 * sway), head=(.04 * wobble(t, seed + 5, .5), -.5 * beat, .16 * wobble(t, seed + 2, .35)), reach=reach)


def walk(m, t, seed, ground, face, speed=.75, stride=.62, limp=0.0):
    """Tired walking downhill in snow. Moves the man's root along `face`
    (radians, 0 = +Y) and plants each foot where the ground is.
    ground(x, y) -> z. The root's starting place is remembered."""
    r = m.root
    if "from" not in r: r["from"] = tuple(r.location)
    d = Vector((-math.sin(face), math.cos(face), 0)); side = Vector((d.y, -d.x, 0)); at = Vector(r["from"]) + d * speed * t
    at.z = ground(at.x, at.y); r.location = at; r.rotation_euler = (0, 0, face); size = r.scale.x
    cyc = speed * t / (2 * stride) + seed; reach = {}; low = 0
    for k, s in enumerate("LR"):
        u = (cyc + .5 * k) % 1; down = .62                          # share of the cycle the foot is planted
        if u < down: f, up, roll = stride * (.62 - 1.24 * u / down) * down * 1.61, 0, 0
        else:
            q = (u - down) / (1 - down); e = q * q * (3 - 2 * q); f = stride * (-.62 + 1.24 * e) * down * 1.61; up = .13 * math.sin(math.pi * q) ** .8 * (1 - .4 * limp * k)
        rest = Vector(m.target["ft" + s]["rest"]); w = at + d * f + side * rest.x * size
        reach["ft" + s] = (0, f - rest.y, .10 + up + (ground(w.x, w.y) - at.z) / size - rest.z)
        a = math.sin(2 * math.pi * (cyc + .5 * k) + .5)
        reach["ha" + s] = Vector(((-.25 if s == "L" else .25), .08 - .15 * a, .845 + .03 * abs(a))) - Vector(m.target["ha" + s]["rest"])
    p = 2 * math.pi * cyc
    m.pose(hips=(.035 * math.sin(p + .4), 0, -.055 + .022 * math.cos(2 * p + .6)), hips_=(-.06, .05 * math.sin(p + .3), .10 * math.sin(p)),
           chest=(-.05 + .02 * math.sin(2 * p), -.06 * math.sin(p + .3), -.16 * math.sin(p)), head=(.05 + .03 * math.cos(2 * p), .02 * math.sin(p), .08 * wobble(t, seed, .5)), reach=reach)
