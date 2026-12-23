"""Cycles settings shared by every shot."""
import bpy


def setup(sc, samples):
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "METAL"
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "GPU"; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .02
    c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    try: c.denoising_use_gpu = True
    except AttributeError: pass
    c.max_bounces = 5; c.diffuse_bounces = 2; c.glossy_bounces = 3; c.volume_bounces = 4; c.transparent_max_bounces = 6
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    sc.view_settings.view_transform = "Standard"
    sc.render.use_persistent_data = True
