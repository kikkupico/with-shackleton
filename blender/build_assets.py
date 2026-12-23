"""blender -b --python blender/build_assets.py -- [preview]
Builds the boat and men into renders/assets.blend."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, math
from mathutils import Vector
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders")
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
import caird, men
t = time.time(); root = caird.build(); print("boat", round(time.time() - t, 1), flush=True)
t = time.time(); men.build(root); print("men", round(time.time() - t, 1), flush=True)
bpy.context.scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=OUT + "/assets.blend", compress=True)
if "preview" in sys.argv:
    import render
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w"); sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (.4, .4, .4, 1)
    s = bpy.data.lights.new("s", "SUN"); s.energy = 2.5; s.angle = .2
    so = bpy.data.objects.new("s", s); so.rotation_euler = (.9, 0, 2.2); sc.collection.objects.link(so)
    render.setup(sc, 24)
    c = bpy.data.cameras.new("c"); o = bpy.data.objects.new("c", c); sc.collection.objects.link(o); sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = 900, 600
    for n, p, q, lens in (("side", (5.5, -5, 3.2), (0, 0, .7), 35), ("view", (-.12, -1.95, 1.55), (.02, 1, .95), 20), ("back", (-.1, -1.5, 1.6), (-.1, -2.8, 1.3), 24)):
        o.location = p; o.rotation_euler = (Vector(q) - Vector(p)).to_track_quat("-Z", "Y").to_euler(); c.lens = lens
        sc.render.filepath = f"{OUT}/asset_{n}.png"; bpy.ops.render.render(write_still=True)
    print("done", flush=True)
