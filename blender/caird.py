"""The James Caird: 22.5 ft double-ended whaler, decked with canvas over
battens, a small cockpit aft, two masts. Shape follows
references/photos/1-launch.jpg. Origin amidships at the waterline."""
import math
import bpy
import numpy as np
from common import *

HALF = 3.45
COCKPIT = (0.56, -2.45, -0.95)  # half width, aft edge, forward edge


def beam(t): return 1.0 * np.clip(1 - np.abs(t) ** 2.5, 0, 1) ** 0.75
def sheer(t): return 0.55 + 0.36 * np.abs(t) ** 2.2
def keel(t): return -0.5 + 0.75 * smooth(0.72, 1.0, np.abs(t)) ** 1.5


def deck_z(x, y):
    t = np.clip(np.asarray(y) / HALF, -1, 1)
    u = np.clip(np.abs(x) / np.maximum(beam(t), 0.03), 0, 1)
    return sheer(t) + 0.03 + 0.2 * (1 - u ** 2) * (1 - np.abs(t) ** 3)


def hull_x(t, z):
    """Half-breadth inside the planking at height z."""
    s = np.clip((z - keel(t)) / (sheer(t) - keel(t)), 0, 1) ** (1 / 1.35)
    return float(beam(t) * np.sin(s * math.pi / 2) ** (0.62 + 0.5 * abs(t)))


def build():
    root = link(bpy.data.objects.new("caird", None))
    paint = material("paint", 0.28, 0.62, 0.55, 3, 0.5, 0.006, (3, .5, 3))
    wood = material("wood", 0.07, 0.24, 0.5, 5, 0.6, 0.006, (5, .5, 5), frost=.15)
    cross = material("wood across", 0.07, 0.24, 0.5, 5, 0.6, 0.006, (.5, 5, 5), frost=.15)
    canvas = material("canvas", 0.17, 0.42, 0.55, 2.2, 0.35, 0.003, weave=130, coat=.3, frost=.22)
    rope = material("rope", 0.2, 0.5, 0.8, 40, 0.9, 0.004)
    dark = material("bilge", 0.03, 0.09, 0.35, 5, 0.5, 0.005, (5, .5, 5), coat=.4)

    # Clinker hull: each strake overlaps the one below it.
    strakes = 9
    T = np.linspace(-1, 1, 97)
    S = np.concatenate([[k / strakes + 1e-4, (k + 1) / strakes - 1e-4] for k in range(strakes)])
    verts = []
    for side in (1, -1):
        for t in T:
            for s in S:
                lap = 0.022 * (1 - (s * strakes) % 1)
                b = float(beam(t))
                x = b * math.sin(s * math.pi / 2) ** (0.62 + 0.5 * abs(t)) + lap * min(1, b * 4)
                verts.append((side * x, t * HALF, keel(t) + (sheer(t) - keel(t)) * s ** 1.35))
    n = len(T) * len(S)
    f = grid_faces(len(T), len(S))
    hull = mesh("hull", verts, f + [tuple(n + i for i in q[::-1]) for q in f], paint, False, root)
    so = hull.modifiers.new("s", "SOLIDIFY"); so.thickness = 0.016
    for side in (1, -1):  # rubbing strake and gunwale
        for dz, r in ((0.02, 0.032), (-0.13, 0.02)):
            tube("gunwale", [(side * (beam(t) + 0.025), t * HALF, sheer(t) + dz) for t in np.linspace(-1, 1, 41)], r, wood, root)
    for e in (1, -1):  # stem and stern posts
        tube("post", [(0, e * (HALF - .12), -.3), (0, e * (HALF + .0), .2), (0, e * (HALF + .04), .7), (0, e * (HALF + .05), 1.08)], .05, wood, root)

    # Canvas deck, simulated as slack cloth pinned at the gunwale and coaming.
    hw, y0, y1 = COCKPIT
    battens = []
    for y in np.arange(-3.0, 3.1, 0.42):
        if y0 - .05 < y < y1 + .05:
            continue
        w = float(beam(y / HALF)) * .97
        battens.append(tube("batten", [(x, y, float(deck_z(x, y)) - .03) for x in np.linspace(-w, w, 9)], .022, wood, root))
    battens.append(tube("ridge", [(0, y, float(deck_z(0, y)) - .035) for y in np.linspace(y1, 3.1, 14)], .03, wood, root))
    nu, nv = 230, 71
    P, pin, keep = [], [], []
    for t in np.linspace(-.985, .985, nu):
        y = t * HALF
        for u in np.linspace(-1, 1, nv):
            x = u * (float(beam(t)) + .03)
            P.append((x, y, float(deck_z(x, y)) + .012))
            keep.append(not (abs(x) < hw and y0 < y < y1))
            d = max(abs(x) - hw, y0 - y, y - y1)
            pin.append(abs(u) > .975 or abs(t) > .97 or (0 <= d < .035))
    F = [q for q in grid_faces(nu, nv) if all(keep[i] for i in q)]
    deck = mesh("deck", P, F, canvas, True, root)
    g = deck.vertex_groups.new(name="pin"); g.add([i for i, p in enumerate(pin) if p], 1, "REPLACE")
    for b in battens:
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(b.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        c = link(bpy.data.objects.new("col", me), root); c.modifiers.new("c", "COLLISION")
        c.collision.thickness_outer = .012; c.hide_render = True; c["tmp"] = 1
    cl = deck.modifiers.new("cloth", "CLOTH"); s = cl.settings
    s.quality = 6; s.mass = .25; s.vertex_group_mass = "pin"; s.shrink_min = -.035
    s.tension_stiffness = s.compression_stiffness = 25; s.shear_stiffness = 8; s.bending_stiffness = .6
    cl.collision_settings.distance_min = .008
    simulate(28)
    bake(deck)
    for o in [o for o in bpy.data.objects if o.get("tmp")]:
        bpy.data.objects.remove(o)
    deck.modifiers.new("s", "SUBSURF").render_levels = 1

    # Lashings down each side.
    rng = np.random.default_rng(3)
    for side in (1, -1):
        zig = []
        for i, y in enumerate(np.arange(-2.9, 2.95, .16)):
            t = y / HALF; x = float(beam(t))
            zig.append((side * (x - .10 if i % 2 else x + .055), y, float(deck_z(x - .1, y)) + .035 if i % 2 else float(sheer(t)) - .01))
        tube("lashing", zig, .008, rope, root, smooth=False)

    # Cockpit: coaming, sides, floor boards.
    ym = (y0 + y1) / 2; L = y1 - y0
    for side in (1, -1):
        box("coaming", (side * hw, ym, .83), (.03, L + .06, .2), wood, root)
        ys = np.linspace(y0, y1, 12)
        mesh("side", [(side * min(hw, .93 * hull_x(y / HALF, z)), y, z) for y in ys for z in (-.12, .1, .3, .5, .76)], grid_faces(12, 5), dark, True, root)
    for y in (y0, y1):
        box("coaming", (0, y, .85), (hw * 2 + .06, .03, .22), cross, root)
        w = min(hw, .93 * hull_x(y / HALF, -.12))
        mesh("bulkhead", [(-w, y, -.12), (w, y, -.12), (hw, y, .76), (-hw, y, .76)], [(0, 1, 2, 3)], dark, False, root)
    for i in range(8):
        x = -.49 + i * .14
        a = next((y for y in np.linspace(y0, y1, 40) if .95 * hull_x(y / HALF, -.12) > abs(x) + .07), y1 - .1)
        box("floor", (x, (a + y1) / 2, -.12), (.128, y1 - a, .025), wood, root)
    box("thwart", (0, -2.2, .32), (1.04, .26, .04), cross, root)

    # Masts, stays, furled lugsail lashed along the deck.
    dz = float(deck_z(0, 1.05))
    tube("mainmast", [(0, 1.05, .2), (0, 1.03, 2.2), (0, 1.0, 4.3)], [.058, .052, .036], wood, root, False)
    tube("mizzen", [(0, -3.0, .2), (0, -3.04, 2.6)], [.045, .03], wood, root, False)
    for side in (1, -1):
        for y in (.55, .85):
            t = y / HALF
            tube("shroud", sag((side * (beam(t) + .02), y, sheer(t)), (0, 1.0, 4.05), .02), .008, rope, root)
        tube("mizzen stay", sag((side * .52, -2.75, .78), (0, -3.04, 2.5), .01), .006, rope, root)
    tube("forestay", sag((0, 3.45, 1.05), (0, 1.0, 4.1), .03), .009, rope, root)
    tube("lifeline", sag((.02, 1.0, dz + .42), (.3, -.95, .98), .16, 13), .012, rope, root)
    pts, rad = [], []
    for i, y in enumerate(np.linspace(-.45, 2.35, 60)):
        x = .43 - .1 * (y + .4)
        pts.append((x + rng.normal(0, .004), y, float(deck_z(x, y)) + .085)); rad.append(.062 + .014 * math.cos(i * math.pi / 3.5) + rng.normal(0, .004))
    tube("furled sail", pts, rad, canvas, root)
    for y in np.arange(-.25, 2.2, .335):  # gaskets
        x = .43 - .1 * (y + .4); z = float(deck_z(x, y)) + .085
        tube("gasket", [(x + .062 * math.cos(a), y + .01 * a, z + .062 * math.sin(a)) for a in np.linspace(0, 12, 26)], .007, rope, root)
    for k, (cx, cy, r0) in enumerate(((-.38, -.55, .17), (.12, 2.45, .15))):  # coils
        tube("coil", [(cx + (r0 - .003 * a + .01 * math.sin(a * 1.7)) * math.cos(a), cy + (r0 - .003 * a) * math.sin(a), float(deck_z(cx, cy)) + .03 + .0022 * a + .008 * math.sin(a * 2.3)) for a in np.linspace(0, 36, 200)], .012, rope, root)
    tube("tiller", [(0, -3.35, .98), (.03, -2.9, 1.05), (.1, -2.35, 1.08)], [.03, .027, .02], wood, root, False)
    return root
