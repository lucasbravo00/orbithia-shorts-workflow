"""Scene setup: render settings for Shorts, camera, post (bloom) and rendering."""

import math
import os
import time

import bpy
from mathutils import Vector

WIDTH, HEIGHT, FPS = 1080, 1920, 30


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(engine="EEVEE", samples=None, scale=100, transparent=False):
    s = bpy.context.scene
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = WIDTH, HEIGHT, scale
    r.fps = FPS
    r.film_transparent = transparent
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA" if transparent else "RGB"
    r.use_motion_blur = False

    if engine.upper() == "CYCLES":
        r.engine = "CYCLES"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == "METAL"
        s.cycles.device = "GPU"
        s.cycles.samples = samples or 192
        s.cycles.use_denoising = True
        s.cycles.denoiser = "OPENIMAGEDENOISE"
        s.cycles.max_bounces = 8
        s.cycles.volume_bounces = 1
        s.cycles.caustics_reflective = False
        s.cycles.caustics_refractive = False
    else:
        r.engine = "BLENDER_EEVEE"
        e = s.eevee
        e.taa_render_samples = samples or 96
        e.use_raytracing = True
        e.ray_tracing_method = "SCREEN"
        e.ray_tracing_options.resolution_scale = "1"
        e.ray_tracing_options.trace_max_roughness = 0.6
        e.ray_tracing_options.use_denoise = True
        e.use_fast_gi = True
        e.fast_gi_method = "GLOBAL_ILLUMINATION"
        e.use_shadows = True
        e.shadow_ray_count = 3
        e.shadow_step_count = 8
        e.shadow_resolution_scale = 1.0
        e.volumetric_tile_size = "4"
        e.volumetric_samples = 96
        e.volumetric_start = 0.5
        e.volumetric_end = 40.0
        e.use_volumetric_shadows = True
        e.volumetric_shadow_samples = 32

    vs = s.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.0


def world(color=(0.004, 0.006, 0.01), strength=1.0):
    w = bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    return w


def look_at(ob, target, roll=0.0):
    direction = Vector(target) - ob.location
    ob.rotation_mode = "QUATERNION"
    q = direction.to_track_quat("-Z", "Y")
    if roll:
        from mathutils import Quaternion

        q = q @ Quaternion((0, 0, 1), roll)
    ob.rotation_quaternion = q


def camera(location, target, lens=50, fstop=None, focus=None):
    cam = bpy.data.cameras.new("Camera")
    cam.lens = lens
    cam.sensor_fit = "AUTO"
    cam.sensor_width = 36
    cam.clip_start = 0.05
    cam.clip_end = 200
    ob = bpy.data.objects.new("Camera", cam)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    look_at(ob, target)
    if fstop:
        cam.dof.use_dof = True
        cam.dof.aperture_fstop = fstop
        cam.dof.focus_distance = focus if focus else (Vector(target) - Vector(location)).length
        cam.dof.aperture_blades = 7
    bpy.context.scene.camera = ob
    return ob


def bloom(strength=0.35, threshold=1.0, size=0.6, saturation=1.0):
    """Compositor: soft bloom on the brightest parts (lamps, highlights)."""
    s = bpy.context.scene
    ng = bpy.data.node_groups.new("Post", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold"].default_value = threshold
    glare.inputs["Strength"].default_value = strength
    glare.inputs["Size"].default_value = size
    glare.inputs["Saturation"].default_value = saturation
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], out.inputs[0])
    s.compositing_node_group = ng
    s.render.use_compositing = True
    return ng


def render_still(path):
    s = bpy.context.scene
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    s.render.filepath = os.path.abspath(path)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    print(f"RENDERED {path} in {dt:.1f}s ({s.render.engine})")
    return dt


def radians(deg):
    return math.radians(deg)
