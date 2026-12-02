"""Set helpers: stage materials (plaster, wood, brass, glass, paper, ink), 3D text, lights and grouping.

Everything faces -y (toward the camera), like the people.
"""

import math
import os

import bpy
from mathutils import Quaternion

from . import materials as M
from .people import srgb
from .scene import look_at
from .shapes import link

FONT = "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf"

# Colors of the set.
PLASTER = "#E6DFD3"
WOOD = "#4A2E1B"
WOOD_LIGHT = "#7A5233"
PAPER = "#EFE6D2"
INK_RED = "#8E1F1F"
COLD = "#CFE2FF"


# ---------------------------------------------------------------- materials


def plaster(name):
    m = M.clay(name, srgb(PLASTER))
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.88
    p.inputs["Subsurface Weight"].default_value = 0.05
    return m


def wood(name, color=WOOD):
    """Varnished wood: stretched noise as grain, a light clear coat."""
    m, nt, p = M._principled(name)
    M._set(p, color=srgb(color), rough=0.45, coat=0.35, coat_rough=0.15, spec=0.4)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 14.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    grain = M._noise(nt, 9.0, detail=8.0, rough=0.6, distortion=3.0, coord=mp.outputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    base = srgb(color)
    ramp.color_ramp.elements[0].color = (*[c * 0.55 for c in base], 1)
    ramp.color_ramp.elements[1].color = (*[min(1, c * 1.35) for c in base], 1)
    nt.links.new(grain.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    M._bump(nt, p, grain.outputs["Fac"], 0.15, distance=0.004)
    return m


def brass(name, rough=0.3):
    return M.gold(name, color=(0.86, 0.6, 0.3), rough=rough)


def glass(name, alpha=0.1):
    """Display-case glass: nearly clear, with sharp reflections. Faked with alpha, because EEVEE's refraction
    through a thin double-sided shell went dark and hid what is inside."""
    m, nt, p = M._principled(name)
    M._set(p, color=(0.9, 0.95, 1.0), rough=0.03, spec=1.0, coat=1.0, coat_rough=0.0)
    p.inputs["Alpha"].default_value = alpha
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    if hasattr(m, "use_transparency_overlap"):
        m.use_transparency_overlap = False
    return m


def paper(name):
    m, nt, p = M._principled(name)
    M._set(p, color=srgb(PAPER), rough=0.8, sss=0.05, sss_scale=0.01, spec=0.2)
    fib = M._noise(nt, 300.0, detail=6.0)
    M._bump(nt, p, fib.outputs["Fac"], 0.08, distance=0.002)
    return m


def ink(name, color=INK_RED):
    return M.matte(name, srgb(color), 0.55)


# ---------------------------------------------------------------- helpers


def text(name, body, location, size, mat, rotation=None, extrude=0.0008, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    if os.path.exists(FONT):
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.size = size
    cu.extrude = extrude
    ob = link(bpy.data.objects.new(name, cu))
    ob.data.materials.append(mat)
    ob.location = location
    ob.rotation_mode = "QUATERNION"
    # Text lies in XY facing +z; stand it up to face -y.
    ob.rotation_quaternion = (rotation or Quaternion()) @ Quaternion((1, 0, 0), math.pi / 2)
    return ob


def area(name, location, target, energy, color, size=(1.0, 1.0), spread=None, volume=1.0, specular=1.0):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size, ld.size_y = size
    ld.energy = energy
    ld.color = color
    ld.volume_factor = volume
    ld.specular_factor = specular
    if spread is not None:
        ld.spread = spread
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = location
    look_at(ob, target)
    return ob


def spot(name, location, target, energy, color, size_deg, blend=0.3, soft=0.1, volume=1.0):
    ld = bpy.data.lights.new(name, "SPOT")
    ld.energy = energy
    ld.color = color
    ld.spot_size = math.radians(size_deg)
    ld.spot_blend = blend
    ld.shadow_soft_size = soft
    ld.volume_factor = volume
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = location
    look_at(ob, target)
    return ob


def parent_all(obs, parent):
    """Parent objects built in the parent's local frame (as if the parent sat at its own location with no
    rotation): they keep their built positions relative to the parent's origin."""
    inv = Matrix.Translation(parent.location).inverted()
    for o in obs:
        if o.parent is None:
            o.parent = parent
            o.matrix_parent_inverse = inv


def group(name, location=(0, 0, 0)):
    e = link(bpy.data.objects.new(name, None))
    e.location = location
    return e


# ---------------------------------------------------------------- the mold
