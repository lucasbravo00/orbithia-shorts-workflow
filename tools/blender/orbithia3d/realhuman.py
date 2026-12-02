"""Realistic people for Orbithia: MPFB (MakeHuman Plugin For Blender) bodies with a skeleton, and mocap.

MPFB is an extension installed in Blender's user repository (extensions.blender.org, GPL-3.0). Its asset packs
(MakeHuman system assets and suits01, both CC0) live in MPFB's user data folder. This module only drives them:

- `human(spec)` builds one person: body shape, skin, eyes, brows, hair, clothes and the `cmu_mb` skeleton, whose
  bones carry the same names as the CMU motion capture BVH files (mocap.cs.cmu.edu, via the cgspeed conversion).
- `retarget(rig, clips)` moves that skeleton with real recorded motion (see `MocapClip`), joining clips with a
  short crossfade, so people walk and gesture with weight instead of switching between poses.
- `face_units(body)` adds blink, mouth and brow shape keys (MPFB expression units) for small facial motion.
"""

import math
import os

import addon_utils
import bpy
from mathutils import Matrix, Quaternion, Vector

addon_utils.enable("bl_ext.blender_org.mpfb", default_set=True)
addon_utils.enable("io_anim_bvh", default_set=True)

from bl_ext.blender_org.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.blender_org.mpfb.services.targetservice import TargetService  # noqa: E402

import bl_ext.blender_org.mpfb as _mpfb  # noqa: E402

MPFB_DIR = os.path.dirname(os.path.abspath(_mpfb.__file__))

# BVH joint name -> cmu_mb bone name, where they differ.
BVH_TO_RIG = {"LeftHandIndex1": "LeftHandFinger1", "RightHandIndex1": "RightHandFinger1"}


def srgb(hex_color):
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def human(name, phenotype, targets, skin, eyebrows, eyelashes="eyelashes01", hair=None, clothes=(),
          eyes_color=None, subdiv=1):
    """Build a person with MPFB. Returns (body mesh, armature). The feet stand on z = 0, facing -y."""
    info = HumanService._create_default_human_info_dict()
    info["name"] = name
    info["phenotype"] = phenotype
    info["targets"] = [{"target": t, "value": v} for t, v in targets.items()]
    info["rig"] = "cmu_mb"
    info["eyes"] = "high-poly.mhclo"
    info["eyebrows"] = eyebrows + ".mhclo"
    info["eyelashes"] = eyelashes + ".mhclo"
    info["teeth"] = "teeth_base.mhclo"
    info["tongue"] = "tongue01.mhclo"
    info["hair"] = (hair + ".mhclo") if hair else ""
    info["clothes"] = [c + ".mhclo" for c in clothes]
    info["skin_mhmat"] = skin + ".mhmat"
    info["skin_material_type"] = "ENHANCED_SSS"
    info["eyes_material_type"] = "PROCEDURAL_EYES"
    if eyes_color:
        info["eyes_material_settings"] = eyes_color
    settings = HumanService.get_default_deserialization_settings()
    settings["subdiv_levels"] = subdiv
    body = HumanService.deserialize_from_dict(info, settings)
    rig = body.parent
    return body, rig


def parts(rig):
    """The meshes MPFB hung under the rig, by kind: body, eyes, eyebrows, hair, clothes..."""
    out = {}
    for ob in rig.children:
        key = ob.name.split(".")[-1].lower() if "." in ob.name else ob.name.lower()
        out.setdefault(key, []).append(ob)
    return out


def find_child(rig, fragment):
    for ob in rig.children_recursive:
        if fragment.lower() in ob.name.lower():
            return ob
    return None


def principled(ob):
    """The first Principled BSDF in each material of an object (for tinting MPFB's materials)."""
    out = []
    for slot in ob.material_slots:
        m = slot.material
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    out.append((m, n))
    return out


def tint(ob, color_hex, strength=1.0, roughness=None):
    """Multiply an MPFB asset's texture by a color (gray hair, a darker suit)."""
    for m, n in principled(ob):
        nt = m.node_tree
        link = n.inputs["Base Color"].links
        col = (*srgb(color_hex), 1)
        if link:
            src = link[0].from_socket
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = strength
            nt.links.new(src, mix.inputs[6])
            mix.inputs[7].default_value = col
            nt.links.new(mix.outputs[2], n.inputs["Base Color"])
        else:
            n.inputs["Base Color"].default_value = col
        if roughness is not None:
            for l in list(n.inputs["Roughness"].links):
                nt.links.remove(l)
            n.inputs["Roughness"].default_value = roughness


def recolor(ob, color_hex, low=0.02, high=0.22, dark=0.45, bright=1.15, roughness=None):
    """Repaint a textured asset in a new color, keeping its strands and shading: the texture's brightness
    (from `low` to `high`) scales the color from `dark` to `bright`. Turns brown hair white, for example."""
    for m, n in principled(ob):
        nt = m.node_tree
        tex = next((x for x in nt.nodes if x.type == "TEX_IMAGE" and x.name == "diffuseTexture"), None)
        if tex is None:
            continue
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = low
        mr.inputs["From Max"].default_value = high
        mr.inputs["To Min"].default_value = dark
        mr.inputs["To Max"].default_value = bright
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs[6].default_value = (*srgb(color_hex), 1)
        nt.links.new(tex.outputs["Color"], bw.inputs["Color"])
        nt.links.new(bw.outputs["Val"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], mul.inputs[7])
        nt.links.new(mul.outputs[2], n.inputs["Base Color"])
        if roughness is not None:
            n.inputs["Roughness"].default_value = roughness


def texture_stats(ob):
    """Mean brightness of an asset's diffuse texture (to choose `recolor` ranges)."""
    for m, n in principled(ob):
        tex = next((x for x in m.node_tree.nodes if x.type == "TEX_IMAGE" and x.name == "diffuseTexture"), None)
        if tex and tex.image:
            px = list(tex.image.pixels[:])
            lum = [0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4 * 97)
                   if px[i + 3] > 0.5]
            if lum:
                lum.sort()
                return lum[len(lum) // 10], lum[len(lum) // 2], lum[9 * len(lum) // 10]
    return None


def skin_tone(body, mix_hex="#E8D6CC", mix=0.25, brightness=0.04, roughness=None, sss=None):
    """Adjust MPFB's enhanced skin: blend toward a paler tone, lift it a little, change gloss and translucency."""
    for slot in body.material_slots:
        for nd in slot.material.node_tree.nodes:
            if nd.type != "GROUP":
                continue
            ins = nd.inputs
            if "colorMixIn" in ins:
                ins["colorMixIn"].default_value = (*srgb(mix_hex), 1)
                ins["colorMixInStrength"].default_value = mix
            if "Brightness" in ins:
                ins["Brightness"].default_value = brightness
            if roughness is not None and "Roughness" in ins:
                ins["Roughness"].default_value = roughness
            if sss is not None and "SSS strength" in ins:
                ins["SSS strength"].default_value = sss


def trim_cap(cap, remove):
    """Delete the part of a hair cap where `remove(p)` is true, for its world position p.
    Used to move the hairline back (a receding hairline, no bangs)."""
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(cap.data)
    mw = cap.matrix_world
    kill = [v for v in bm.verts if remove(mw @ v.co)]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(cap.data)
    bm.free()


def strand_hair(rig, surface, scalp, center, color_hex="#DAD6CE", tip_hex="#9E978C", shell_hex="#77716A",
                count=26000, length=0.13, step=0.004, comb=(0.0, 1.0, -0.2), lift=0.0015, volume=0.012,
                radius=0.00018, seed=7, radius_of_interest=0.2, shell_inset=2, comb_fn=None, shell=True, clump_amount=1.0):
    """Real hair: strands rooted on the scalp of `surface` (the body), combed in one direction.

    `scalp(p)` says whether a point of the skin grows hair (it draws the hairline). Each strand starts at a
    random scalp point and walks along the head toward `comb` (projected on the skin), at a height above it
    that grows from `lift` at the root to a random layer up to `volume`, so the strands stack into volume.
    Strands from the front are the longest (combed back over the top); gravity pulls them down at the back.
    A thin shell in the hair's darker tone covers the scalp under the strands. Everything follows the head.
    """
    import bisect
    import random

    import bmesh
    from mathutils.bvhtree import BVHTree

    rnd = random.Random(seed)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = surface.evaluated_get(dg)
    me = ev.to_mesh()
    mw = surface.matrix_world.copy()
    allv = [mw @ v.co for v in me.vertices]
    center = Vector(center)
    head_polys = [tuple(p.vertices) for p in me.polygons
                  if all((allv[i] - center).length < radius_of_interest for i in p.vertices)]
    ev.to_mesh_clear()
    used = sorted({i for p in head_polys for i in p})
    remap = {i: k for k, i in enumerate(used)}
    verts = [allv[i] for i in used]
    polys = [tuple(remap[i] for i in p) for p in head_polys]
    bvh = BVHTree.FromPolygons(verts, polys)

    scalp_polys = [p for p in polys if all(scalp(verts[i]) for i in p)]
    tris = []
    for p in scalp_polys:
        for i in range(1, len(p) - 1):
            a, b, c = verts[p[0]], verts[p[i]], verts[p[i + 1]]
            tris.append((a, b, c, ((b - a).cross(c - a)).length / 2))
    cum, acc = [], 0.0
    for t in tris:
        acc += t[3]
        cum.append(acc)
    total = acc
    ys = [v.y for p in scalp_polys for i in p for v in (verts[i],)]
    y_front, y_back = min(ys), max(ys)
    comb = Vector(comb).normalized()

    strands = []
    for _ in range(count):
        r = rnd.random() * total
        a, b, c, _area = tris[min(bisect.bisect_left(cum, r), len(tris) - 1)]
        u, v = rnd.random(), rnd.random()
        if u + v > 1:
            u, v = 1 - u, 1 - v
        p = a + (b - a) * u + (c - a) * v
        front = 1.0 - (p.y - y_front) / max(1e-6, y_back - y_front)
        n_steps = max(4, int(length / step * (0.45 + 0.75 * front) * (0.8 + 0.4 * rnd.random())))
        top_layer = lift + volume * rnd.random() ** 0.8
        comb_here = comb if comb_fn is None else Vector(comb_fn(p)).normalized()
        clump = Vector((0.18 * math.sin(p.x * 80 + 1.3) * math.cos(p.z * 45), 0.0,
                        0.06 * math.sin(p.y * 60 + p.x * 25)))
        pts = []
        for k in range(n_steps):
            loc, nrm, _i, _d = bvh.find_nearest(p)
            if loc is None:
                break
            t_k = k / max(1, n_steps - 1)
            layer = lift + (top_layer - lift) * min(1.0, t_k * 3.0)
            q = loc + nrm * layer
            pts.append(q)
            d = comb_here + clump * (clump_amount * (1.0 - t_k)) + Vector((0, 0, -0.9 * max(0.0, q.y - center.y) / 0.08))
            t = d - nrm * d.dot(nrm)
            if t.length < 1e-6:
                break
            p = loc + t.normalized() * step
        if len(pts) >= 3:
            strands.append(pts)

    cu = bpy.data.hair_curves.new(surface.name + ".hair")
    cu.add_curves([len(s) for s in strands])
    cu.position_data.foreach_set("vector", [c for s in strands for pt in s for c in pt])
    rad = cu.attributes.new("radius", "FLOAT", "POINT")
    vals = []
    for s in strands:
        n = len(s)
        vals += [radius * (1.0 - 0.7 * (i / max(1, n - 1))) for i in range(n)]
    rad.data.foreach_set("value", vals)
    m = bpy.data.materials.new(surface.name + ".hair")
    nt = m.node_tree
    n = nt.nodes["Principled BSDF"]
    info = nt.nodes.new("ShaderNodeHairInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*srgb(tip_hex), 1)
    ramp.color_ramp.elements[1].color = (*srgb(color_hex), 1)
    ramp.color_ramp.elements[0].position = 0.2
    nt.links.new(info.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], n.inputs["Base Color"])
    n.inputs["Roughness"].default_value = 0.4
    n.inputs["Specular IOR Level"].default_value = 0.6
    cu.materials.append(m)
    hair = bpy.data.objects.new(surface.name + ".hair", cu)
    bpy.context.scene.collection.objects.link(hair)

    # The shell: the scalp faces, raised a hair's breadth, in the darker tone. Strands are combed back
    # from their roots, so the outermost rings of scalp faces have no hair over them: the shell drops
    # them (shell_inset rings), or its edge shows as a dark line along the hairline.
    shell_polys = scalp_polys
    for _ in range(shell_inset):
        edge_use = {}
        for p in shell_polys:
            for k in range(len(p)):
                e = tuple(sorted((p[k], p[(k + 1) % len(p)])))
                edge_use[e] = edge_use.get(e, 0) + 1
        rim = {i for e, n in edge_use.items() if n == 1 for i in e}
        shell_polys = [p for p in shell_polys if not rim.intersection(p)]
    bm = bmesh.new()
    vmap = {}
    for p in shell_polys:
        fv = []
        for i in p:
            if i not in vmap:
                loc, nrm, _i, _d = bvh.find_nearest(verts[i])
                vmap[i] = bm.verts.new(loc + nrm * (lift * 0.7))
            fv.append(vmap[i])
        try:
            bm.faces.new(fv)
        except ValueError:
            pass
    sme = bpy.data.meshes.new(surface.name + ".scalp")
    bm.to_mesh(sme)
    bm.free()
    for poly in sme.polygons:
        poly.use_smooth = True
    sm = bpy.data.materials.new(surface.name + ".scalp")
    sn = sm.node_tree.nodes["Principled BSDF"]
    sn.inputs["Base Color"].default_value = (*srgb(shell_hex), 1)
    sn.inputs["Roughness"].default_value = 0.75
    sme.materials.append(sm)

    shell_ob = bpy.data.objects.new(surface.name + ".scalp", sme)
    if shell:
        bpy.context.scene.collection.objects.link(shell_ob)
    else:
        shell_ob = None
    for ob in [o for o in (hair, shell_ob) if o]:
        mw0 = ob.matrix_world.copy()
        ob.parent = rig
        ob.parent_type = "BONE"
        ob.parent_bone = "Head"
        bpy.context.view_layer.update()
        ob.matrix_world = mw0
    bpy.context.scene.render.hair_type = "STRAND"
    bpy.context.scene.render.hair_subdiv = 1
    return hair, shell_ob


# ---------------------------------------------------------------------------------------------------------------
# Face motion: MPFB expression units loaded as shape keys on the body.

def _unit_path(unit, race="caucasian"):
    return os.path.join(MPFB_DIR, "data", "targets", "expression", "units", race, unit + ".target.gz")


def face_units(body, units=("eye-left-closure", "eye-right-closure", "mouth-open", "eyebrows-left-up",
                            "eyebrows-right-up", "eyebrows-left-inner-up", "eyebrows-right-inner-up")):
    """Shape keys for blinking, talking and raising the brows. Brows and lashes follow the skin (see `follow`)."""
    keys = {}
    for u in units:
        TargetService.load_target(body, _unit_path(u), weight=0.0, name=u)
        keys[u] = body.data.shape_keys.key_blocks[u]
    return keys


def follow(asset, body):
    """Make a small asset (brows, lashes) ride the skin, so it moves with blinks and brow raises.
    The asset keeps no armature of its own: the surface deform carries both the skeleton and the shape keys."""
    for mod in list(asset.modifiers):
        if mod.type == "ARMATURE":
            asset.modifiers.remove(mod)
    sd = asset.modifiers.new("FollowSkin", "SURFACE_DEFORM")
    sd.target = body
    with bpy.context.temp_override(object=asset, active_object=asset):
        bpy.ops.object.surfacedeform_bind(modifier=sd.name)
    return sd


def blink(key_l, key_r, frames, close=3, hold=1, open_=4):
    """Natural blinks at the given frames: a fast close, a short hold, a slower opening."""
    for k in (key_l, key_r):
        k.value = 0.0
        k.keyframe_insert("value", frame=0)
        for f in frames:
            for df, v in ((0, 0.0), (close, 1.0), (close + hold, 1.0), (close + hold + open_, 0.0)):
                k.value = v
                k.keyframe_insert("value", frame=f + df)


# ---------------------------------------------------------------------------------------------------------------
# Mocap retargeting.

class MocapClip:
    """One stretch of a CMU BVH file, placed in the scene.

    path: the .bvh file. start/end: source frames at 120 fps (frame 1 is the T-pose, never used).
    at: frame in the shot where the clip starts. heading_deg: which way the person faces when the clip starts
    (0 = toward -y, the camera). origin: where the hips stand (x, y) when the clip starts.
    """

    def __init__(self, path, start, end, at, origin=(0, 0), heading_deg=0.0, source_fps=120, fps=30):
        self.path, self.start, self.end, self.at = path, start, end, at
        self.origin, self.heading = origin, heading_deg
        self.step = source_fps / fps

    @property
    def length(self):
        return int((self.end - self.start) / self.step)


def _import_bvh(path):
    bpy.ops.import_anim.bvh(filepath=path, axis_forward="-Z", axis_up="Y", rotate_mode="NATIVE",
                            use_fps_scale=False, update_scene_fps=False, update_scene_duration=False,
                            global_scale=1.0)
    return bpy.context.object


def _bone_rest_world(arm, name):
    return arm.matrix_world @ arm.data.bones[name].matrix_local


def _forward(arm, posed=True):
    """Which way a skeleton faces, flat on the floor: square to the line through its hips and shoulders."""
    def pos(name):
        if posed:
            return arm.matrix_world @ arm.pose.bones[name].head
        return arm.matrix_world @ arm.data.bones[name].head_local

    left = (pos("LeftUpLeg") - pos("RightUpLeg")) + (pos("LeftArm") - pos("RightArm"))
    left.z = 0
    fwd = left.normalized().cross(Vector((0, 0, 1)))
    return fwd.normalized()


def _sample(clip, rig):
    """World rotations of every rig bone and the hips position, for each shot frame of the clip."""
    src = _import_bvh(clip.path)
    scene = bpy.context.scene

    # Scale the source so its legs are as long as the rig's (hips to ankles, in the rest pose).
    def leg(arm):
        hips = arm.data.bones["Hips"].head_local
        feet = (arm.data.bones["LeftFoot"].head_local + arm.data.bones["RightFoot"].head_local) / 2
        return (arm.matrix_world.to_3x3() @ (hips - feet)).length

    s = leg(rig) / leg(src)
    src.scale = (s, s, s)
    bpy.context.view_layer.update()

    # Turn and move the whole source so that, on its first frame, it faces `heading` and stands at `origin`.
    scene.frame_set(clip.start)
    bpy.context.view_layer.update()
    fwd = _forward(src)
    want = Vector((math.sin(math.radians(clip.heading)), -math.cos(math.radians(clip.heading)), 0))
    yaw = math.atan2(want.y, want.x) - math.atan2(fwd.y, fwd.x)
    src.rotation_euler.z += yaw
    bpy.context.view_layer.update()
    hips = src.matrix_world @ src.pose.bones["Hips"].head
    src.location += Vector((clip.origin[0] - hips.x, clip.origin[1] - hips.y, 0))
    bpy.context.view_layer.update()

    # Rest directions, for the alignment of each rig bone to its source bone.
    align = {}
    for b in rig.data.bones:
        sname = next((k for k, v in BVH_TO_RIG.items() if v == b.name), b.name)
        if sname not in src.data.bones:
            continue
        rr = _bone_rest_world(rig, b.name).to_quaternion()
        sr = _bone_rest_world(src, sname).to_quaternion()
        rd = (rig.matrix_world.to_3x3() @ (b.tail_local - b.head_local)).normalized()
        sb = src.data.bones[sname]
        sd = (src.matrix_world.to_3x3() @ (sb.tail_local - sb.head_local)).normalized()
        a = rd.rotation_difference(sd)
        align[b.name] = (sname, sr.inverted(), a @ rr)

    frames = []
    for i in range(clip.length + 1):
        f = clip.start + i * clip.step
        scene.frame_set(int(f), subframe=f - int(f))
        rot = {}
        for rname, (sname, sr_inv, aligned_rest) in align.items():
            sw = (src.matrix_world @ src.pose.bones[sname].matrix).to_quaternion()
            rot[rname] = (sw @ sr_inv) @ aligned_rest
        hips = src.matrix_world @ src.pose.bones["Hips"].head
        frames.append((rot, hips.copy()))
    bpy.data.objects.remove(src, do_unlink=True)
    return frames


def _smooth(frames, radius=1):
    """A light moving average over the samples: CMU data has some marker jitter in hands and feet."""
    if radius <= 0:
        return frames
    out = []
    n = len(frames)
    for i in range(n):
        lo, hi = max(0, i - radius), min(n - 1, i + radius)
        rot = {}
        for name, q in frames[i][0].items():
            acc = q.copy()
            w = 1.0
            for j in range(lo, hi + 1):
                if j == i:
                    continue
                qj = frames[j][0][name]
                if acc.dot(qj) < 0:
                    qj = -qj
                w += 1.0
                acc = acc.slerp(qj, 1.0 / w)
            rot[name] = acc
        pos = sum((frames[j][1] for j in range(lo, hi + 1)), Vector()) / (hi - lo + 1)
        out.append((rot, pos))
    return out


def retarget(rig, clips, blend=12, smooth=1):
    """Bake the clips onto the rig, in order. Each clip after the first starts `blend` frames before the
    previous one ends and crossfades into it, and continues from where the previous one left the hips."""
    timeline = {}
    prev_end_pos = None
    for c in clips:
        frames = _smooth(_sample(c, rig), smooth)
        if prev_end_pos is not None:
            offset = prev_end_pos - frames[0][1]
            offset.z = 0
            frames = [(r, p + offset) for r, p in frames]
        for i, fr in enumerate(frames):
            f = c.at + i
            if f in timeline:
                old = timeline[f]
                t = min(1.0, (f - c.at + 1) / (blend + 1))
                t = t * t * (3 - 2 * t)
                rot = {}
                for k, q in fr[0].items():
                    qo = old[0].get(k, q)
                    if qo.dot(q) < 0:
                        q = -q
                    rot[k] = qo.slerp(q, t)
                timeline[f] = (rot, old[1].lerp(fr[1], t))
            else:
                timeline[f] = fr
        prev_end_pos = frames[-1][1]

    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    arm_rot = rig.matrix_world.to_quaternion()
    arm_inv = rig.matrix_world.inverted()
    order = []

    def walk(b):
        order.append(b)
        for c in b.children:
            walk(c)

    for b in rig.data.bones:
        if b.parent is None:
            walk(b)

    prev_q = {}
    for f in sorted(timeline):
        rot, hips = timeline[f]
        world = {}
        for b in order:
            pb = rig.pose.bones[b.name]
            rest = b.matrix_local.to_quaternion()
            if b.name in rot:
                w = rot[b.name]
            elif b.parent is not None:
                # No source bone: keep its rest relation to the parent.
                w = world[b.parent.name] @ b.parent.matrix_local.to_quaternion().inverted() @ rest
            else:
                w = arm_rot @ rest
            world[b.name] = w
            if b.parent is None:
                local = (arm_rot @ rest).inverted() @ w
            else:
                parent_rest = b.parent.matrix_local.to_quaternion()
                local = (world[b.parent.name] @ parent_rest.inverted() @ rest).inverted() @ w
            if b.name in prev_q and prev_q[b.name].dot(local) < 0:
                local = -local
            prev_q[b.name] = local
            pb.rotation_quaternion = local
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if b.parent is None:
                head_arm = arm_inv @ hips
                loc = b.matrix_local.to_3x3().inverted() @ (head_arm - b.head_local)
                pb.location = loc
                pb.keyframe_insert("location", frame=f)
    return min(timeline), max(timeline)
