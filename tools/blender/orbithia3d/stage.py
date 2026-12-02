"""A theater stage for look tests: velvet curtain, glossy floor, a round dais with a gold rim,
one warm key spot with a visible beam, a halo on the curtain and a cool rim light."""

import math

import bmesh
import bpy
from mathutils import Vector

from . import materials as M
from .people import srgb
from .scene import look_at
from .shapes import cylinder, link, torus


def _light(name, kind, location, target, energy, color, **kw):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    for k, v in kw.items():
        setattr(ld, k, v)
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = location
    look_at(ob, target)
    return ob


def curtain(y=3.2, width=16.0, height=9.0, color="#0B2A33", folds=2.4, depth=0.09):
    bm = bmesh.new()
    nx, nz = 480, 2
    verts = []
    for iz in range(nz + 1):
        row = []
        for ix in range(nx + 1):
            x = -width / 2 + width * ix / nx
            z = height * iz / nz
            off = depth * math.sin(x * folds * math.pi) + depth * 0.35 * math.sin(x * folds * 2.3 * math.pi + 1.3)
            row.append(bm.verts.new((x, y + off, z)))
        verts.append(row)
    for iz in range(nz):
        for ix in range(nx):
            bm.faces.new((verts[iz][ix], verts[iz][ix + 1], verts[iz + 1][ix + 1], verts[iz + 1][ix]))
    me = bpy.data.meshes.new("Curtain")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    m = M.felt("Velvet", srgb(color))
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Sheen Weight"].default_value = 0.3
    p.inputs["Sheen Tint"].default_value = (0.7, 0.9, 1.0, 1)
    me.materials.append(m)
    return link(bpy.data.objects.new("Curtain", me))


def floor(color="#07090B"):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30)
    me = bpy.data.meshes.new("Floor")
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new("FloorGloss")
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*srgb(color), 1)
    # Roughness varies a little, like a polished stage floor.
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 1.4
    n.inputs["Detail"].default_value = 6
    rmp = nt.nodes.new("ShaderNodeMapRange")
    rmp.inputs["To Min"].default_value = 0.1
    rmp.inputs["To Max"].default_value = 0.26
    nt.links.new(n.outputs["Fac"], rmp.inputs["Value"])
    nt.links.new(rmp.outputs["Result"], p.inputs["Roughness"])
    me.materials.append(m)
    return link(bpy.data.objects.new("Floor", me))


def dais(radius=1.35, height=0.14):
    top = M.porcelain("DaisLacquer", srgb("#1A110C"), gloss=0.7)
    top.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.35
    d = cylinder("Dais", (0, 0, height / 2), radius, height, top, bevel=0.025)
    rim = torus("DaisRim", (0, 0, height - 0.012), radius - 0.01, 0.016, M.gold("DaisGold"))
    return d, rim


def volume(density=0.035, anisotropy=0.45, size=(18, 14, 10), center=(0, 0, 4.5)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new("Haze")
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new("Haze")
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = anisotropy
    vol.inputs["Color"].default_value = (1, 1, 1, 1)
    out = nt.nodes["Material Output"]
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    me.materials.append(m)
    ob = link(bpy.data.objects.new("Haze", me))
    ob.location = center
    ob.scale = size
    return ob


def lights(target=(0, 0, 0.8), key_energy=11000, halo_energy=2600, rim_energy=900, fill_energy=60):
    # The key comes from high on the left and a little from the side, so the camera sees its beam.
    key = _light("Key", "SPOT", (-3.0, -1.6, 5.0), target, key_energy, srgb("#FFD3A1"),
                 spot_size=math.radians(19), spot_blend=0.35, shadow_soft_size=0.12, volume_factor=1.0)
    # A faint warm fill from the camera so faces under the hair do not go black.
    _light("Fill", "AREA", (0.4, -4.0, 1.6), (0, 0, 1.0), fill_energy, srgb("#FFC9A0"),
           shape="DISK", size=2.0, volume_factor=0.0, specular_factor=0.2)
    halo = _light("Halo", "SPOT", (0.4, -0.2, 6.8), (0.2, 3.2, 2.1), halo_energy, srgb("#FF9A4D"),
                  spot_size=math.radians(22), spot_blend=0.8, shadow_soft_size=0.5, volume_factor=0.1)
    rim = _light("Rim", "AREA", (1.2, 1.6, 3.2), (0, 0, 1.1), rim_energy, srgb("#7FA8FF"),
                 shape="DISK", size=1.0, volume_factor=0.0, specular_factor=0.25)
    return key, halo, rim


def build():
    floor()
    curtain()
    dais()
    volume()
    lights()
