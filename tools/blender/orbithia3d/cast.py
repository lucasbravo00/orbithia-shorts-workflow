"""People for the realistic style: an MPFB body, real strand hair, a face expression and a hand-made pose.

    p = person("Teacher", phenotype=..., skin="young_caucasian_female", clothes=(...), hair=Hair("bob", "#3A2418"),
               at=(0.7, 2.0), yaw=-40, pose=dict(wrist_R=(...)), face=dict(smile=0.6), look=(0, 1, 1.2))

Everything is built at the origin facing -y (where MPFB, the hair and the glasses expect it), posed with
orbithia3d.acting, and only then moved to its place. Pose positions are in the units of an adult about 1.75 m
tall and scale with the body, so one pose fits a child too.
"""

import math
from dataclasses import dataclass, field

import bpy
from mathutils import Matrix, Vector

from . import acting as ACT
from . import realhuman as RH

REF_HEAD_Z = 1.575  # head bone of the reference adult: pose positions are scaled by head height over this

STAND = dict(
    wrist_L=(0.25, 0.0, 0.9), wrist_R=(-0.25, 0.0, 0.9), elbow_L=(0.3, 1.0, 0.0), elbow_R=(-0.3, 1.0, 0.0),
    bend_L=0.0, bend_R=0.0, twist_L=0.0, twist_R=0.0, curl_L=0.35, curl_R=0.35, turn=0.0, lean=0.0, sway=0.0,
    hips=(0.0, 0.0, -0.016), nod=0.0, breath=0.0,
)
SCALED = ("wrist_L", "wrist_R", "hips", "ankle_L", "ankle_R")

FACE_UNITS = {
    "smile": (("mouth-corner-puller", 1.0), ("mouth-upward-retraction", 0.3)),
    "laugh": (("mouth-corner-puller", 1.0), ("mouth-open", 0.55), ("eye-left-slit", 0.5), ("eye-right-slit", 0.5),
              ("eyebrows-left-inner-up", 0.3), ("eyebrows-right-inner-up", 0.3)),
    "open": (("mouth-open", 1.0),),
    "surprise": (("mouth-open", 0.35), ("eyebrows-left-up", 0.8), ("eyebrows-right-up", 0.8),
                 ("eye-left-opened-up", 0.4), ("eye-right-opened-up", 0.4)),
    "brow_L": (("eyebrows-left-up", 1.0),),
    "brow_R": (("eyebrows-right-up", 1.0),),
    "frown": (("eyebrows-left-down", 0.6), ("eyebrows-right-down", 0.6), ("mouth-depression", 0.4)),
    "blush_shy": (("mouth-compression", 0.5), ("eyebrows-left-inner-up", 0.6), ("eyebrows-right-inner-up", 0.6)),
}


@dataclass
class Hair:
    """A hairdo grown as strands. style: back (combed back), side (short, side part), crop (short, messy),
    bob (falls to the jaw with a fringe), bun (pulled back to a bun)."""
    style: str
    color: str
    tip: str = ""
    count: int = 26000
    extra: dict = field(default_factory=dict)


def _brows_z(rig):
    brows = RH.find_child(rig, "eyebrow")
    return sum((brows.matrix_world @ v.co).z for v in brows.data.vertices) / len(brows.data.vertices)


def _darker(hex_, k):
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % tuple(int(c * k) for c in (r, g, b))


def grow_hair(rig, body, hair):
    s = head_scale(rig)
    bz = _brows_z(rig)
    head = rig.matrix_world @ rig.pose.bones["Head"].head
    crown = head + Vector((0, 0.01 * s, 0.17 * s))
    ears = bz - 0.035 * s
    st = hair.style
    front_line = {"back": 0.058, "side": 0.045, "crop": 0.04, "bob": 0.042, "bun": 0.05}[st] * s

    def scalp(p):
        rel = p - head
        if rel.y < -0.05 * s:
            ragged = 0.005 * s * math.sin(p.x * 160 / s) + 0.003 * s * math.sin(p.x * 410 / s + 1.7)
            return p.z > bz + front_line + 0.016 * s * min(1.0, abs(p.x) / (0.05 * s)) ** 2 + ragged
        if abs(p.x) > 0.055 * s and rel.y < 0.03 * s:
            return p.z > bz + (0.0 if st in ("bob", "crop") else 0.02 * s)
        return p.z > ears - 0.05 * s * min(1.0, max(0.0, rel.y) / (0.08 * s))

    def fall(p):  # away from the crown and down, as hair hangs
        d = p - crown
        d.z = 0.0
        if d.length < 1e-6:
            d = Vector((0, -1, 0))
        d = d.normalized()
        return d * 0.7 + Vector((0, 0, -1.0))

    side_x = 0.025 * s

    def side_part(p):  # a part on the left: hair goes right from it, and back
        return Vector((-1.0 if p.x < side_x else 0.9, 0.55, -0.25))

    def to_bun(p):
        bun = head + Vector((0, 0.125 * s, 0.075 * s))
        return (bun - p).normalized() + Vector((0, 0.2, 0))

    kw = dict(volume=0.014 * s, length=0.13 * s, comb=(0, 1, -0.2))
    if st == "side":
        kw.update(comb_fn=side_part, length=0.09 * s, volume=0.012 * s)
    elif st == "crop":
        kw.update(comb_fn=lambda p: fall(p) + Vector((0.3, -0.2, 0.6)), length=0.06 * s, volume=0.012 * s)
    elif st == "bob":
        def bob(p):  # the front half is swept to the sides and back, off the face; the back half falls
            if p.y < crown.y + 0.01 * s:
                return Vector((1.0 if p.x > 0 else -1.0, 0.7, -0.45))
            return fall(p)
        kw.update(comb_fn=bob, length=0.16 * s, volume=0.024 * s, step=0.004 * s, lift=0.003, clump_amount=0.25,
                  radius=0.00024)
    elif st == "bun":
        kw.update(comb_fn=to_bun, length=0.12 * s, volume=0.014 * s, lift=0.002)
    kw.update(hair.extra)
    tip = hair.tip or _darker(hair.color, 0.75)
    RH.strand_hair(rig, body, scalp, center=head + Vector((0, 0, 0.09 * s)), count=hair.count,
                   color_hex=hair.color, tip_hex=tip, shell_hex=_darker(hair.color, 0.6), **kw)
    if st == "bun":
        bun = head + Vector((0, 0.125 * s, 0.075 * s))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05 * s, location=bun, segments=32, ring_count=16)
        ob = bpy.context.active_object
        ob.scale = (1.0, 0.8, 0.85)
        m = bpy.data.materials.new("Bun")
        bs = m.node_tree.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value = (*RH.srgb(_darker(hair.color, 0.85)), 1)
        bs.inputs["Roughness"].default_value = 0.55
        ob.data.materials.append(m)
        bpy.ops.object.shade_smooth()
        _to_head(ob, rig)


def mustache(rig, body, color, length=0.035, width=0.034):
    """A full mustache grown from the upper lip, combed down and out."""
    s = head_scale(rig)
    teeth = RH.find_child(rig, "teeth")
    pts = [teeth.matrix_world @ v.co for v in teeth.data.vertices]
    top = max(p.z for p in pts)
    front = min(p.y for p in pts)

    def lip(p):
        return (top + 0.004 * s < p.z < top + 0.022 * s and abs(p.x) < width * s * (1.0 - 0.3 * (p.z - top) / (0.022 * s))
                and p.y < front + 0.002)

    RH.strand_hair(rig, body, lip, center=Vector((0, front + 0.06 * s, top + 0.02 * s)), count=2500,
                   length=length * s, step=0.002 * s, lift=0.0008, volume=0.004 * s, radius=0.00022,
                   comb_fn=lambda p: Vector((1.2 if p.x > 0 else -1.2, -0.2, -1.0)), color_hex=color,
                   tip_hex=_darker(color, 0.8), shell=False, radius_of_interest=0.12 * s, seed=11)


def _to_head(ob, rig, bone="Head"):
    mw0 = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw0


def head_scale(rig):
    return rig.data.bones["Head"].head_local.z / REF_HEAD_Z


@dataclass
class Person:
    name: str
    body: object
    rig: object
    keys: dict

    def bone_matrix(self, bone):
        return self.rig.matrix_world @ self.rig.pose.bones[bone].matrix

    def grip(self, side="R", reach=0.075):
        """A point in the posed hand (along the fingers) and the fingers' direction, in world space."""
        S = "Right" if side == "R" else "Left"
        pb = self.rig.pose.bones
        mw = self.rig.matrix_world
        h = mw @ pb[S + "Hand"].head
        f = (mw @ pb[S + "FingerBase"].tail - h).normalized()
        return h + f * reach, f

    def head_point(self):
        return self.rig.matrix_world @ self.rig.pose.bones["Head"].tail

    def in_hand(self, ob, side="R", offset=(0, 0, 0), rot=None):
        """Place an object in a posed hand: offset is along the hand bone's own axes (y runs to the fingers)."""
        m = self.bone_matrix(("Right" if side == "R" else "Left") + "Hand")
        local = Matrix.Translation(Vector(offset))
        if rot is not None:
            local = local @ rot.to_matrix().to_4x4()
        ob.matrix_world = m @ local
        return ob


def person(name, phenotype, skin, clothes=(), targets=None, eyebrows="eyebrow001", hair=None, beard=None,
           eyes=None, recolor=None, skin_tone=None, at=(0, 0), yaw=0.0, pose=None, face=None, look=None,
           cap=None, build_hook=None):
    """Build, dress, groom, pose and place one person. Returns a Person.

    recolor: {clothes-name fragment: hex} for MPFB clothes (their textures are kept, the color changes).
    pose: overrides of STAND (see orbithia3d.acting). look: a world point the head turns to.
    face: {FACE_UNITS name or unit name: weight}. build_hook(rig, body): runs at the origin before posing
    (for glasses and anything else that must be fitted to the face at rest).
    """
    eyes_color = None
    if eyes:
        eyes_color = {"IrisMinorColor": (*RH.srgb(_darker(eyes, 0.7)), 1.0), "IrisMajorColor": (*RH.srgb(eyes), 1.0)}
    body, rig = RH.human(name, phenotype, targets or {}, skin, eyebrows, hair=cap, clothes=clothes,
                         eyes_color=eyes_color)
    for frag, hex_ in (recolor or {}).items():
        ob = RH.find_child(rig, frag)
        if ob:
            lo, mid, hi = RH.texture_stats(ob) or (0.05, 0.2, 0.5)
            RH.recolor(ob, hex_, low=lo, high=hi, dark=0.45, bright=1.05, roughness=0.6)
    if skin_tone:
        RH.skin_tone(body, skin_tone[0], mix=skin_tone[1], brightness=skin_tone[2] if len(skin_tone) > 2 else 0.0)
    if hair:
        grow_hair(rig, body, hair)
    if beard:
        mustache(rig, body, beard)
    if build_hook:
        build_hook(rig, body)
    return finish(name, body, rig, face=face, pose=pose, look=look, at=at, yaw=yaw)


def finish(name, body, rig, face=None, pose=None, look=None, at=(0, 0), yaw=0.0):
    """Expression, pose and placement for a body built at the origin (used by `person`)."""
    # Face: expression units as shape keys; brows and lashes ride the skin.
    sub = body.modifiers.get("Subdivision")
    if sub:
        sub.levels = sub.render_levels
    keys = {}
    if face:
        units = {}
        for k, w in face.items():
            for u, uw in FACE_UNITS.get(k, ((k, 1.0),)):
                units[u] = max(units.get(u, 0.0), uw * w)
        keys = RH.face_units(body, units=tuple(units))
        for u, w in units.items():
            keys[u].value = min(1.0, w)
        for frag in ("eyelash", "eyebrow"):
            ob = RH.find_child(rig, frag)
            if ob:
                RH.follow(ob, body)
                ob.modifiers.move(len(ob.modifiers) - 1, 0)

    # Pose at the origin, then place.
    s = head_scale(rig)
    rot = Matrix.Rotation(math.radians(yaw), 4, "Z")
    origin = Vector((at[0], at[1], at[2] if len(at) > 2 else 0.0))
    if look is None:
        look = origin + rot @ Vector((0, -3, 1.6 * s))
    raw = dict(STAND)
    raw.update(pose or {})
    ACT.Body(rig).pose(_prepare(raw, rig, s, origin, yaw, look))
    rig.location = origin
    rig.rotation_euler.z = math.radians(yaw)
    bpy.context.view_layer.update()
    p = Person(name, body, rig, keys)
    p.pose, p.scale, p.origin, p.yaw, p.look = dict(pose or {}), s, origin, yaw, Vector(look)
    return p


def _prepare(raw, rig, s, origin, yaw, look):
    """Raw controls (adult units, a world look point, an optional seat height) to the armature's own space."""
    c = {k: (Vector(v) if isinstance(v, (tuple, list)) else v) for k, v in raw.items()}
    for k in SCALED:
        if k in c and c[k] is not None:
            c[k] = Vector(c[k]) * s
    if c.get("seat") is not None:  # sitting: the pelvis rests on a seat at this height (meters, absolute)
        rest_hips = rig.data.bones["Hips"].head_local.z
        c["hips"] = Vector((0.0, 0.06 * s, c["seat"] + 0.075 * s - rest_hips)) + c.get("hips_shift", Vector())
    rot = Matrix.Rotation(math.radians(yaw), 4, "Z")
    c["look"] = rot.inverted() @ (Vector(look) - origin)
    return c


def animate(p, first, last, tracks=None, breath_phase=0.0, drift=1.0, t_offset=0):
    """Bake a person's motion. tracks: {control: acting.Track or value}, over the person's still pose; "look" is
    a world point (a Track of points). Breathing and a faint drift of the wrists are added.
    t_offset shifts the breathing and drift clock (frame f breathes like frame f + t_offset): a looped video's last
    scene uses it so its last frame breathes exactly like frame 0."""
    tracks = tracks or {}

    def controls(f):
        raw = dict(STAND)
        raw.update(p.pose)
        for k, t in tracks.items():
            raw[k] = t(f) if callable(t) else t
        look = raw.pop("look", None)
        g = f + t_offset
        raw["breath"] = 0.012 * math.sin(2 * math.pi * g / 105.0 + breath_phase)
        d = Vector((0.004 * math.sin(g / 13.0 + breath_phase), 0.003 * math.sin(g / 17.0 + 1),
                    0.004 * math.sin(g / 11.0 + 2))) * drift
        raw["wrist_L"] = Vector(raw["wrist_L"]) + d
        raw["wrist_R"] = Vector(raw["wrist_R"]) - d
        return _prepare(raw, p.rig, p.scale, p.origin, p.yaw, look if look is not None else p.look)

    ACT.Body(p.rig).bake(first, last, controls)


def animate_face(p, first, last, tracks, step=2):
    """Key the expression: tracks {FACE_UNITS name or unit: Track of weights}. Units must have been loaded
    (pass them in `face` when building, with weight 0)."""
    for f in range(first, last + 1, step):
        units = {}
        for k, t in tracks.items():
            w = t(f)
            for u, uw in FACE_UNITS.get(k, ((k, 1.0),)):
                units[u] = max(units.get(u, 0.0), uw * w)
        for u, w in units.items():
            key = p.keys[u]
            key.value = min(1.0, w)
            key.keyframe_insert("value", frame=f)
