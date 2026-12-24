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
