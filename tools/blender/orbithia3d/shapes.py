"""Low-level geometry helpers: spheres, tubes, rounded boxes, tori, metaballs, parenting."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def link(ob, collection=None):
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def _mesh_object(name, bm, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    if mat is not None:
        me.materials.append(mat)
    return link(ob)


def sphere(name, center, radii, mat, segments=64, rings=32, rotation=None):
    """An ellipsoid. `radii` is a number or (rx, ry, rz)."""
    if isinstance(radii, (int, float)):
        radii = (radii, radii, radii)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    ob = _mesh_object(name, bm, mat)
    ob.location = center
    ob.scale = radii
    if rotation is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rotation
    return ob


def cap_shell(name, center, radius, cut, mat, thickness, rotation=None, segments=48):
    """The top of a sphere above local z = cut*radius, as a thin shell (eyelids, caps)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=radius)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, cut * radius), plane_no=(0, 0, 1), clear_inner=True)
    ob = _mesh_object(name, bm, mat)
    ob.location = center
    if rotation is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rotation
    sol = ob.modifiers.new("Shell", "SOLIDIFY")
    sol.thickness = thickness
    sol.offset = -1
    sol.use_rim = True
    return ob


def rounded_box(name, center, size, mat, bevel=0.02, segments=5, rotation=None):
    """A box of full size (sx, sy, sz) with rounded edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = _mesh_object(name, bm, mat, smooth=True)
    ob.location = center
    if rotation is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rotation
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = segments
    mod.limit_method = "NONE"
    mod.harden_normals = False
    return ob


def cylinder(name, center, radius, depth, mat, segments=96, bevel=0.0, rotation=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=depth
    )
    ob = _mesh_object(name, bm, mat, smooth=True)
    ob.location = center
    if rotation is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rotation
    if bevel > 0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 4
        mod.limit_method = "ANGLE"
    ws = ob.modifiers.new("Normals", "WEIGHTED_NORMAL") if bevel > 0 else None
    if ws:
        ws.keep_sharp = True
    return ob


def torus(name, center, major, minor, mat, rotation=None, major_segments=96, minor_segments=24):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major,
        minor_radius=minor,
        major_segments=major_segments,
        minor_segments=minor_segments,
        location=center,
    )
    ob = bpy.context.active_object
    ob.name = name
    ob.data.shade_smooth()
    if rotation is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = rotation
    ob.data.materials.append(mat)
    return ob


def tube(name, points, radii, mat, order=3, resolution=24, bevel_resolution=8, round_caps=True):
    """A smooth tube through `points` with a radius per point (NURBS curve with a round bevel).

    With `round_caps`, a sphere closes each end so limbs look rounded.
    """
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_mode = "ROUND"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = bevel_resolution
    cu.resolution_u = resolution
    cu.render_resolution_u = resolution
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS")
    sp.points.add(len(points) - 1)
    for p, co, r in zip(sp.points, points, radii):
        p.co = (co[0], co[1], co[2], 1.0)
        p.radius = r
    sp.order_u = max(2, min(order, len(points)))
    sp.use_endpoint_u = True
    sp.use_smooth = True
    ob = link(bpy.data.objects.new(name, cu))
    cu.materials.append(mat)
    parts = [ob]
    if round_caps:
        for i, end in enumerate((0, -1)):
            if radii[end] > 0.004:
                parts.append(sphere(f"{name}_cap{i}", points[end], radii[end], mat, segments=32, rings=16))
    return parts


def arc_on_ellipsoid(center, radii, yaw0, yaw1, pitch_fn, lift=0.0, n=9):
    """Points along an arc on an ellipsoid facing -y (yaw to the character's left is +x)."""
    pts = []
    for i in range(n):
        t = i / (n - 1)
        yaw = yaw0 + (yaw1 - yaw0) * t
        pitch = pitch_fn(t)
        d = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
        p = Vector(center) + Vector((d.x * radii[0], d.y * radii[1], d.z * radii[2]))
        n_ = Vector((d.x / radii[0], d.y / radii[1], d.z / radii[2])).normalized()
        pts.append(p + n_ * lift)
    return pts


def on_ellipsoid(center, radii, yaw, pitch, lift=0.0):
    """Point and outward normal on an ellipsoid at (yaw, pitch), front is -y."""
    d = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    p = Vector(center) + Vector((d.x * radii[0], d.y * radii[1], d.z * radii[2]))
    n = Vector((d.x / radii[0], d.y / radii[1], d.z / radii[2])).normalized()
    return p + n * lift, n


def align_z(normal, spin=0.0):
    """Quaternion that turns local +z to `normal`, with an optional spin around it."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized())
    if spin:
        q = q @ Matrix.Rotation(spin, 4, "Z").to_quaternion()
    return q


METABALL_SURFACE = 0.574  # surface radius of a lone ball / its radius (threshold 0.6, stiffness 2)


def metaball(name, mat, elements, resolution=0.012, render_resolution=0.005):
    """A metaball object. `elements` is a list of dicts: co, r (surface radius), type, size, negative, stiffness."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution = resolution
    mb.render_resolution = render_resolution
    mb.threshold = 0.6
    for el in elements:
        e = mb.elements.new()
        e.type = el.get("type", "BALL")
        e.co = el["co"]
        e.radius = el["r"] / METABALL_SURFACE
        e.stiffness = el.get("stiffness", 2.0)
        e.use_negative = el.get("negative", False)
        if "size" in el:
            e.size_x, e.size_y, e.size_z = el["size"]
        if "rot" in el:
            e.rotation = el["rot"]
    mb.materials.append(mat)
    return link(bpy.data.objects.new(name, mb))


def bake_metaball(ob, resolution):
    """Freeze a metaball into a plain mesh. Metaballs are re-polygonized every frame on a grid fixed in
    world space, so a moving one shimmers and its surface creeps over whatever it touches (the hair
    of a moving figure flickered over its forehead). A baked mesh moves rigidly."""
    ob.data.resolution = resolution
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    if not me.materials and ob.data.materials:
        for m in ob.data.materials:
            me.materials.append(m)
    me.shade_smooth()
    name = ob.name
    mw = ob.matrix_world.copy()
    mb = ob.data
    bpy.data.objects.remove(ob)
    bpy.data.metaballs.remove(mb)
    new = link(bpy.data.objects.new(name, me))
    new.matrix_world = mw
    return new


def empty(name, location=(0, 0, 0)):
    ob = link(bpy.data.objects.new(name, None))
    ob.location = location
    ob.empty_display_size = 0.1
    return ob


def parent_keep(children, parent):
    """Parent objects without moving them (parent must not be transformed yet beyond translation)."""
    bpy.context.view_layer.update()
    inv = parent.matrix_world.inverted()
    for c in children:
        c.parent = parent
        c.matrix_parent_inverse = inv
