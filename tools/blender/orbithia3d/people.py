"""Stylized people built from simple shapes. One builder, several surface styles.

A person stands at the origin facing -y, feet on z=0, about 1.3 units tall.
Clothes are separate pieces (collar, cuffs, hem, lapels, buttons, pockets) so they read as real clothes.
"""

import math
import random

import bpy
from mathutils import Euler, Quaternion, Vector

from . import materials as M
from .shapes import (
    align_z,
    arc_on_ellipsoid,
    bake_metaball,
    cap_shell,
    cylinder,
    empty,
    metaball,
    on_ellipsoid,
    parent_keep,
    rounded_box,
    sphere,
    torus,
    tube,
)


def srgb(hex_color):
    """'#RRGGBB' to linear RGB, as Blender's Base Color expects."""
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


# Per-style shape and face settings.
# head: head radius. head_shape: (x, y, z) stretch of the head. body: height factor of the body.
# width: width factor. limb: thickness factor of limbs and clothes. nose: nose size (0 = none).
# mouth_w: mouth width (radians on the head). lens: glasses lens radius, as a fraction of the head.
STYLE_SHAPES = {
    "vinilo": dict(head=0.27, head_shape=(1.04, 0.95, 0.98), body=0.8, width=1.05, limb=1.2, eyes="painted_big",
                   nose=0.0, blush=True, lowpoly=False, brows=False, mouth_w=0.2, lens=0.2),
    "plastilina": dict(head=0.23, head_shape=(1.06, 0.95, 0.97), body=0.95, width=1.05, limb=1.05, eyes="balls",
                       nose=0.16, blush=False, lowpoly=False, brows=True, mouth_w=0.36, lens=0.23),
    "fieltro": dict(head=0.23, head_shape=(0.95, 0.9, 1.16), body=0.92, width=1.0, limb=1.0, eyes="buttons",
                    nose=0.12, blush=True, lowpoly=False, brows=True, mouth_w=0.3, lens=0.2),
    "porcelana": dict(head=0.17, head_shape=(0.95, 0.95, 1.08), body=1.15, width=0.9, limb=0.82, eyes="painted",
                      nose=0.08, blush=True, lowpoly=False, brows=True, mouth_w=0.15, lens=0.17),
    "facetado": dict(head=0.21, head_shape=(1.0, 0.95, 1.05), body=1.06, width=1.0, limb=0.95, eyes="painted",
                     nose=0.1, blush=False, lowpoly=True, brows=True, mouth_w=0.2, lens=0.17),
}


class Person:
    def __init__(self, name, style, palette, pose="down", head_turn=(0.0, 0.0), gaze=(0.0, 0.0),
                 hair="short", top="sweater", glasses=False, mouth="smile", overrides=None, faceless=False,
                 turtleneck=False, scale=1.0):
        self.name = name
        self.style = style
        # overrides: per-person changes to the style's shape (a caricature's long head, a bigger nose...).
        self.shape = {**STYLE_SHAPES[style], **(overrides or {})}
        self.faceless = faceless  # the "perfect model": smooth, no face, no hair
        self.turtleneck = turtleneck
        self.scale = scale
        self.hands = {}  # side -> (hand center, forearm direction), in the person's local space
        # Joints for animation (empties): rotate arm_pivots[side] about x to swing an arm (negative = forward),
        # leg_pivots[side] to swing a leg. brows: the brow objects, to raise them.
        self.arm_pivots = {}
        self.leg_pivots = {}
        self.brows = []
        self.pal = palette
        self.pose = pose
        self.head_turn = head_turn
        self.gaze = gaze
        self.hair = hair
        self.top = top
        self.glasses = glasses
        self.mouth = mouth
        self.objects = []
        self._mats = {}
        self._xf = False  # while True, body coordinates are scaled by the style's proportions

    def T(self, co):
        """Body coordinates to the style's proportions."""
        if not self._xf:
            return Vector(co)
        s = self.shape
        return Vector((co[0] * s["width"], co[1] * s["width"], co[2] * s["body"]))

    def L(self, r):
        return r * self.shape["limb"] if self._xf else r

    # ------------------------------------------------------------ materials
    def mat(self, role):
        if role in self._mats:
            return self._mats[role]
        style_fn = M.STYLES[self.style]
        p = self.pal
        key = f"{self.name}_{role}"
        if role in ("pupil",):
            m = M.glossy_black(key)
        elif role == "eye_white":
            m = style_fn(key, srgb("#F4F1EA"))
        elif role == "paint":
            m = M.porcelain(key, srgb("#1B1712"), gloss=0.6) if self.style == "porcelana" else M.matte(key, srgb("#1B1712"), 0.4)
        elif role == "mouth_inside":
            m = style_fn(key, srgb("#1A0907"))
        elif role == "tongue":
            m = style_fn(key, srgb("#B4483F"))
        elif role == "mouth":
            m = style_fn(key, srgb(p.get("mouth", "#5A2420")))
        elif role == "blush":
            m = style_fn(key, srgb(p.get("blush", "#E58C7E")))
        elif role == "catchlight":
            m = M.emissive(key, (1, 1, 1), 2.0)
        elif role == "trim":
            m = M.gold(key) if p.get("trim_gold") else style_fn(key, srgb(p["trim"]))
        elif role == "glasses":
            m = M.gold(key, rough=0.18)
        elif role == "glasses_lens":
            m = M.glossy_black(key)
        elif role == "screen":
            m = M.emissive(key, srgb("#9FD3FF"), 2.5)
        elif role == "phone":
            m = M.matte(key, srgb("#15171C"), 0.25)
        else:
            m = style_fn(key, srgb(p[role]))
        self._mats[role] = m
        return m

    # ------------------------------------------------------------ geometry wrappers
    def _seg(self, smooth_segments, low_segments):
        return low_segments if self.shape["lowpoly"] else smooth_segments

    def ball(self, part, center, radii, role, rotation=None):
        seg = self._seg(64, 12)
        rings = self._seg(32, 8)
        center = self.T(center)
        radii = tuple(self.L(r) for r in radii) if not isinstance(radii, (int, float)) else self.L(radii)
        ob = sphere(f"{self.name}_{part}", center, radii, self.mat(role), segments=seg, rings=rings, rotation=rotation)
        if self.shape["lowpoly"]:
            ob.data.shade_flat()
        self.objects.append(ob)
        return ob

    def limb(self, part, points, radii, role, caps=True):
        lp = self.shape["lowpoly"]
        points = [self.T(p) for p in points]
        radii = [self.L(r) for r in radii]
        xf, self._xf = self._xf, False  # points are already scaled; caps must not scale again
        obs = tube(
            f"{self.name}_{part}", points, radii, self.mat(role),
            resolution=4 if lp else 24, bevel_resolution=1 if lp else 8, round_caps=caps,
        )
        if lp:
            obs[0].data.splines[0].use_smooth = False
            for o in obs[1:]:
                o.data.shade_flat()
                # Low-poly caps: replace by coarse spheres.
                bpy.data.objects.remove(o)
            obs = obs[:1]
            if caps:
                for i, end in enumerate((0, -1)):
                    obs.append(self.ball(f"{part}_cap{i}", points[end], radii[end], role))
                    self.objects.remove(obs[-1])
        self._xf = xf
        self.objects.extend(obs)
        return obs

    def ring(self, part, center, major, minor, role, normal=(0, 0, 1), scale=(1, 1, 1)):
        lp = self.shape["lowpoly"]
        center, major, minor = self.T(center), self.L(major), self.L(minor)
        ob = torus(f"{self.name}_{part}", center, major, minor, self.mat(role),
                   rotation=align_z(normal), major_segments=12 if lp else 96, minor_segments=4 if lp else 24)
        ob.scale = scale
        if lp:
            ob.data.shade_flat()
        self.objects.append(ob)
        return ob

    def box(self, part, center, size, role, bevel=0.01, rotation=None):
        center, size = self.T(center), tuple(self.L(v) for v in size)
        ob = rounded_box(f"{self.name}_{part}", center, size, self.mat(role), bevel=bevel,
                         segments=1 if self.shape["lowpoly"] else 5, rotation=rotation)
        self.objects.append(ob)
        return ob

    # ------------------------------------------------------------ body
    def build(self, location=(0, 0, 0), yaw_deg=0.0):
        root = empty(f"{self.name}_root")
        self._xf = True
        self._body()
        self._arms()
        self._xf = False
        head_objs = self._head()
        pivot = empty(f"{self.name}_neckpivot", (0, 0, self.neck_z))
        self.neck_pivot = pivot  # rotate it to turn and tilt the head
        parent_keep(head_objs, pivot)
        pivot.rotation_euler = Euler((math.radians(self.head_turn[1]), 0, math.radians(self.head_turn[0])), "XYZ")
        self.objects.append(pivot)
        parent_keep([o for o in self.objects if o.parent is None], root)
        root.location = location
        root.rotation_euler = (0, 0, math.radians(yaw_deg))
        root.scale = (self.scale,) * 3
        self.root = root
        return root

    def attach(self, ob):
        """Parent a prop built in this person's local space (feet at the origin, facing -y)."""
        ob.parent = self.root
        ob.matrix_parent_inverse.identity()
        return ob

    def attach_hand(self, ob, side=1):
        """Parent a prop built in this person's local space to an arm, so it follows the arm's swing."""
        from mathutils import Matrix

        pivot = self.arm_pivots[side]
        ob.parent = pivot
        ob.matrix_parent_inverse = Matrix.Translation(pivot.location).inverted()
        return ob

    def all_objects(self):
        return [self.root] + list(self.root.children_recursive)

    @property
    def neck_z(self):
        return 0.95 * self.shape["body"]

    def _body(self):
        top = "top"
        # Torso: a tapered tube, flattened front to back.
        torso = self.limb(
            "torso",
            [(0, 0, 0.4), (0, 0, 0.47), (0, 0, 0.62), (0, 0, 0.78), (0, 0, 0.88), (0, 0, 0.935)],
            [0.04, 0.15, 0.145, 0.165, 0.15, 0.05],
            top, caps=False,
        )
        torso[0].scale = (1.0, 0.8, 1.0)
        # Hem band at the waist and collar at the neck.
        self.ring("hem", (0, 0, 0.47), 0.148, 0.02, "top2", scale=(1.0, 0.8, 1.0))
        if not self.turtleneck:
            self.ring("collar", (0, 0, 0.925), 0.062, 0.022, "top2")
        if self.top == "jacket":
            # Shirt showing in the V, lapels, buttons, pockets.
            self.ball("shirt_v", (0, -0.112, 0.8), (0.055, 0.03, 0.1), "shirt")
            for side in (-1, 1):
                rot = Quaternion((0, 1, 0), side * 0.32) @ Quaternion((1, 0, 0), -0.12)
                self.box(f"lapel{side}", (side * 0.05, -0.118, 0.79), (0.035, 0.016, 0.2), "top2", 0.008, rot)
                self.box(f"pocket{side}", (side * 0.085, -0.118, 0.56), (0.07, 0.012, 0.05), "top2", 0.008,
                         Quaternion((1, 0, 0), -0.05))
            for i, z in enumerate((0.67, 0.6)):
                b = cylinder(f"{self.name}_button{i}", self.T((0, -0.124, z)), self.L(0.012), 0.008, self.mat("trim"),
                             segments=24,
                             rotation=Quaternion((1, 0, 0), math.pi / 2))
                self.objects.append(b)
        else:
            # Sweater: a chest stripe and a small emblem.
            self.ring("stripe", (0, 0, 0.74), 0.163, 0.012, "top2", scale=(1.0, 0.8, 1.0))
        if self.turtleneck:
            # A rolled collar up the neck, in the shirt color.
            self.limb("turtleneck", [(0, 0, 0.87), (0, 0, 0.91), (0, 0, 0.95)], [0.085, 0.08, 0.072], "shirt",
                      caps=False)
            self.ring("turtleroll", (0, 0, 0.925), 0.072, 0.024, "shirt")
        # Neck.
        self.limb("neck", [(0, 0, 0.9), (0, 0, 1.0)], [0.048, 0.045], "skin", caps=False)
        # Hips and legs.
        self.ball("hips", (0, 0, 0.45), (0.135, 0.105, 0.085), "bottom")
        for side in (-1, 1):
            x = side * 0.075
            start = len(self.objects)
            self.limb(f"leg{side}", [(x, 0, 0.44), (x * 1.05, 0.0, 0.25), (x * 1.08, 0.0, 0.09)],
                      [0.072, 0.066, 0.06], "bottom", caps=False)
            self.ring(f"pantcuff{side}", (x * 1.08, 0.0, 0.1), 0.06, 0.012, "bottom")
            self.ball(f"shoe{side}", (x * 1.1, -0.04, 0.045), (0.07, 0.11, 0.05), "shoes")
            self.ball(f"sole{side}", (x * 1.1, -0.04, 0.012), (0.072, 0.112, 0.014), "sole")
            pivot = empty(f"{self.name}_hip{side}", self.T((x, 0, 0.44)))
            parent_keep(self.objects[start:], pivot)
            self.objects.append(pivot)
            self.leg_pivots[side] = pivot

    def _arms(self):
        poses = {
            "down": {1: [(0.25, 0.0, 0.66), (0.27, -0.02, 0.47)], -1: [(-0.25, 0.0, 0.66), (-0.27, -0.02, 0.47)]},
            "phone": {1: [(0.25, 0.0, 0.66), (0.27, -0.02, 0.47)], -1: [(-0.24, 0.02, 0.64), (-0.08, -0.2, 0.72)]},
            "wave": {1: [(0.31, 0.0, 0.84), (0.37, -0.02, 1.06)], -1: [(-0.25, 0.0, 0.66), (-0.27, -0.02, 0.47)]},
            "hip": {1: [(0.34, 0.03, 0.7), (0.17, -0.06, 0.55)], -1: [(-0.25, 0.0, 0.66), (-0.27, -0.02, 0.47)]},
            # One hand held up in front of the chest (to show a tag, a card).
            "hold": {1: [(0.25, -0.06, 0.68), (0.17, -0.27, 0.79)], -1: [(-0.25, 0.0, 0.66), (-0.27, -0.02, 0.47)]},
            # Both hands forward at face height (a caliper, a stamp).
            "measure": {1: [(0.27, -0.12, 0.92), (0.14, -0.3, 1.22)], -1: [(-0.27, -0.12, 0.92), (-0.14, -0.3, 1.22)]},
            # One hand raised forward at head height (a stamp held up).
            "raise": {1: [(0.3, -0.12, 0.9), (0.26, -0.3, 1.16)], -1: [(-0.25, 0.0, 0.66), (-0.27, -0.02, 0.47)]},
            # A hand over the mouth (holding back a laugh).
            "cover": {1: [(0.22, -0.13, 0.72), (0.06, -0.2, 0.96)], -1: [(-0.25, 0.0, 0.66), (-0.27, -0.02, 0.47)]},
            # Both hands forward at the waist (a knife and a fork over a plate).
            "cutlery": {1: [(0.26, -0.06, 0.62), (0.14, -0.25, 0.54)], -1: [(-0.26, -0.06, 0.62), (-0.14, -0.25, 0.54)]},
            # Both hands behind the back (hiding something).
            "behind": {1: [(0.25, 0.06, 0.64), (0.12, 0.17, 0.5)], -1: [(-0.25, 0.06, 0.64), (-0.12, 0.17, 0.5)]},
        }[self.pose]
        for side in (-1, 1):
            start = len(self.objects)
            shoulder = Vector((side * 0.185, 0.0, 0.86))
            elbow, wrist = (Vector(p) for p in poses[side])
            self.limb(f"sleeve{side}", [shoulder, elbow, wrist], [0.062, 0.056, 0.05], "top")
            fore = (wrist - elbow).normalized()
            self.ring(f"cuff{side}", wrist - fore * 0.005, 0.05, 0.014, "top2", normal=fore)
            hand_c = wrist + fore * 0.045
            self.hands[side] = (self.T(hand_c), (self.T(wrist) - self.T(elbow)).normalized())
            self.ball(f"hand{side}", hand_c, (0.047, 0.04, 0.055), "skin",
                      rotation=Vector((0, 0, 1)).rotation_difference(fore))
            thumb = hand_c + Vector((-side * 0.035, -0.03, 0.0)) + fore * -0.005
            self.ball(f"thumb{side}", thumb, (0.018, 0.018, 0.028), "skin",
                      rotation=Vector((0, 0, 1)).rotation_difference(fore))
            if self.pose == "phone" and side == -1:
                self._phone(hand_c, fore)
            pivot = empty(f"{self.name}_shoulder{side}", self.T(shoulder))
            parent_keep(self.objects[start:], pivot)
            self.objects.append(pivot)
            self.arm_pivots[side] = pivot

    def _phone(self, hand, fore):
        # The phone sits in the palm, screen tilted up toward the face.
        rot = Quaternion((1, 0, 0), math.radians(-55)) @ Quaternion((0, 0, 1), math.radians(-25))
        center = self.T(hand) + Vector((0.02, -0.03, 0.05))
        body = rounded_box(f"{self.name}_phone", center, (0.075, 0.01, 0.15), self.mat("phone"), bevel=0.008,
                           rotation=rot)
        screen = rounded_box(f"{self.name}_screen", center + rot @ Vector((0, -0.0055, 0)), (0.066, 0.002, 0.138),
                             self.mat("screen"), bevel=0.006, rotation=rot)
        light = bpy.data.lights.new(f"{self.name}_screenglow", "AREA")
        light.shape = "RECTANGLE"
        light.size, light.size_y = 0.06, 0.13
        light.energy = 1.6
        light.color = srgb("#BFE3FF")
        light.volume_factor = 0.0
        lo = bpy.data.objects.new(f"{self.name}_screenglow", light)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = center + rot @ Vector((0, -0.02, 0))
        lo.rotation_mode = "QUATERNION"
        lo.rotation_quaternion = rot @ Quaternion((1, 0, 0), math.radians(90))
        self.objects.extend([body, screen, lo])

    # ------------------------------------------------------------ head
    def _head(self):
        s = self.shape
        hr = s["head"]
        hs = s["head_shape"]
        H = Vector((0, 0, self.neck_z + hr * hs[2] * 0.9))
        R = (hr * hs[0], hr * hs[1], hr * hs[2])
        start = len(self.objects)
        self.ball("head", H, R, "skin")
        if self.faceless:
            return self.objects[start:]
        self._ears(H, R)
        self._eyes(H, R, hr)
        self._mouth(H, R, hr)
        if s["nose"]:
            nr = hr * s["nose"]
            p, n = on_ellipsoid(H, R, 0.0, -0.1, lift=-nr * 0.35)
            self.ball("nose", p, (nr, nr * 0.9, nr * 0.85), "skin")
        if s["blush"]:
            for side in (-1, 1):
                p, n = on_ellipsoid(H, R, side * 0.62, -0.18, lift=-0.0045)
                self.ball(f"blush{side}", p, (hr * 0.13, hr * 0.13, 0.006), "blush", rotation=align_z(n))
        self._hair(H, R, hr)
        if self.glasses:
            self._glasses(H, R, hr)
        return self.objects[start:]

    def _ears(self, H, R):
        for side in (-1, 1):
            p, n = on_ellipsoid(H, R, side * math.pi / 2, -0.05, lift=-0.01)
            self.ball(f"ear{side}", p, (0.02, 0.035, 0.05), "skin")

    def _eyes(self, H, R, hr):
        kind = self.shape["eyes"]
        gy, gp = self.gaze
        for side in (-1, 1):
            if kind == "painted_big":
                yaw, pitch = side * 0.42, -0.02
                p, n = on_ellipsoid(H, R, yaw, pitch, lift=-0.006)
                self.ball(f"eye{side}", p, (hr * 0.13, hr * 0.17, 0.012), "pupil", rotation=align_z(n))
                cp, cn = on_ellipsoid(H, R, yaw - 0.06, pitch + 0.08, lift=0.004)
                self.ball(f"catch{side}", cp, (hr * 0.035, hr * 0.035, 0.004), "catchlight", rotation=align_z(cn))
            elif kind == "painted":
                yaw, pitch = side * 0.36, 0.04
                p, n = on_ellipsoid(H, R, yaw, pitch, lift=-0.0035)
                self.ball(f"eye{side}", p, (hr * 0.07, hr * 0.1, 0.005), "pupil", rotation=align_z(n))
                cp, cn = on_ellipsoid(H, R, yaw - 0.03, pitch + 0.05, lift=0.0)
                self.ball(f"catch{side}", cp, (hr * 0.022, hr * 0.022, 0.003), "catchlight", rotation=align_z(cn))
            elif kind == "balls":
                yaw, pitch = side * 0.34, 0.05
                er = hr * 0.2
                p, n = on_ellipsoid(H, R, yaw, pitch, lift=-er * 0.45)
                self.ball(f"eye{side}", p, er, "eye_white")
                look = Vector((math.sin(gy), -math.cos(gy), math.sin(gp))).normalized()
                self.ball(f"pupil{side}", p + look * er * 0.86, (er * 0.45, er * 0.45, er * 0.45), "pupil")
                # Upper lid: a skin-colored shell over the top of the eye gives a calm, friendly look.
                lid = cap_shell(f"{self.name}_lid{side}", p, er * 1.07, 0.32, self.mat("skin"), er * 0.12,
                                rotation=Quaternion((1, 0, 0), math.radians(-18)))
                self.objects.append(lid)
            elif kind == "buttons":
                yaw, pitch = side * 0.36, 0.06
                p, n = on_ellipsoid(H, R, yaw, pitch, lift=-0.004)
                self.ball(f"eye{side}", p, (hr * 0.13, hr * 0.16, 0.02), "eye_white", rotation=align_z(n))
                pp = p + n * 0.015 + Vector((gy * 0.02, 0, gp * 0.02 - hr * 0.02))
                self.ball(f"pupil{side}", pp, (hr * 0.07, hr * 0.08, 0.016), "pupil", rotation=align_z(n))
            if self.shape["brows"]:
                pts = arc_on_ellipsoid(H, R, yaw - side * 0.14, yaw + side * 0.14,
                                       lambda t: pitch + 0.3 + 0.03 * math.sin(math.pi * t), lift=0.004, n=5)
                self.brows.extend(self.limb(f"brow{side}", pts, [hr * 0.025] * 5, "hair"))

    def _mouth(self, H, R, hr):
        mw = self.shape["mouth_w"]
        if self.shape["eyes"] == "buttons":
            # Puppet mouth: an open half-oval, dark inside with a tongue.
            p, n = on_ellipsoid(H, R, 0.0, -0.36, lift=-0.008)
            q = align_z(n)
            mh = hr * (0.15 if self.mouth == "smile" else 0.09)
            self.ball("mouth_open", p, (hr * mw * 0.9, mh, 0.016), "mouth_inside", rotation=q)
            self.ball("tongue", p + n * 0.004 + Vector((0, 0, -mh * 0.55)), (hr * mw * 0.4, mh * 0.35, 0.012),
                      "tongue", rotation=q)
            return
        if self.mouth == "grin":
            # A wide painted grin: a filled crescent (the dark mouth) with a lip line over it.
            fn = lambda t: -0.31 - 0.1 * math.sin(math.pi * t)
            w = mw
            pts = arc_on_ellipsoid(H, R, -w * 0.82, w * 0.82, lambda t: -0.33 - 0.065 * math.sin(math.pi * t),
                                   lift=-0.002, n=7)
            fill = hr * 0.05
            self.limb("mouth_fill", pts, [fill * 0.3, fill * 0.8, fill, fill, fill, fill * 0.8, fill * 0.3],
                      "mouth_inside")
        elif self.mouth == "smile":
            fn = lambda t: -0.33 - 0.07 * math.sin(math.pi * t)
            w = mw
        else:
            fn = lambda t: -0.34 - 0.015 * math.sin(math.pi * t)
            w = mw * 0.65
        pts = arc_on_ellipsoid(H, R, -w, w, fn, lift=0.0, n=7)
        thick = hr * (0.03 if self.shape["eyes"] == "painted_big" else 0.026)
        self.limb("mouth", pts, [thick * 0.7] + [thick] * 5 + [thick * 0.7], "mouth")

    def _hair(self, H, R, hr):
        style = self.hair
        if style == "none":
            return
        k = hr / 0.2
        els = []
        lp = self.shape["lowpoly"]
        if style == "curly":
            rnd = random.Random(7)
            n = 70
            for i in range(n):
                # Fibonacci sphere directions over the head, skipping the face.
                z = 1 - 2 * (i + 0.5) / n
                rr = math.sqrt(1 - z * z)
                th = i * math.pi * (3 - math.sqrt(5))
                d = Vector((rr * math.cos(th), rr * math.sin(th), z))
                if d.z < -0.3 or (d.y < -0.3 and d.z < 0.5) or (d.y < 0.2 and d.z < -0.05):
                    continue
                c = H + Vector((d.x * R[0], d.y * R[1], d.z * R[2])) * 1.05
                els.append(dict(co=c, r=0.06 * k * (0.85 + 0.3 * rnd.random())))
        else:
            # A cap that hugs the skull, carved out at the face.
            els.append(dict(co=H + Vector((0, 0.025 * k, 0.03 * k)), r=hr * 1.06, type="ELLIPSOID",
                            size=(1.0, 1.0, 1.0)))
            els.append(dict(co=H + Vector((0, -hr * 1.05, -hr * 0.28)), r=hr * 1.12, type="ELLIPSOID",
                            size=(0.95, 1.0, 1.0), negative=True))
            if style == "bun":
                els.append(dict(co=H + Vector((0, 0.06 * k, hr * 1.05)), r=0.085 * k))
            elif style == "short":
                for i, x in enumerate((-0.07, -0.02, 0.04)):
                    els.append(dict(co=H + Vector((x * k, -hr * 0.62, hr * 0.62)), r=0.06 * k))
            elif style == "pilot":
                # A leather flight cap with ear flaps.
                for side in (-1, 1):
                    els.append(dict(co=H + Vector((side * hr * 0.9, 0.0, -hr * 0.35)), r=hr * 0.42, type="ELLIPSOID",
                                    size=(0.45, 1.0, 1.0)))
            elif style == "bob":
                for side in (-1, 1):
                    for z in (-0.02, -0.1):
                        els.append(dict(co=H + Vector((side * hr * 0.92, 0.03 * k, z * k)), r=0.075 * k))
                els.append(dict(co=H + Vector((0, hr * 0.85, -0.08 * k)), r=0.11 * k))
        if style not in ("curly", "pilot"):
            self._strands(H, R, hr, style)
        if style == "pilot":
            # Goggles pushed up on the forehead.
            for side in (-1, 1):
                p, n = on_ellipsoid(H, R, side * 0.33, 0.55, lift=hr * 0.13)
                self.ring(f"goggle{side}", p, hr * 0.17, hr * 0.045, "trim", normal=n)
                self.ball(f"goggle_lens{side}", p, (hr * 0.15, hr * 0.15, hr * 0.03), "glasses_lens",
                          rotation=align_z(n))
        ob = metaball(f"{self.name}hair", self.mat("hair"), els,
                      resolution=0.03 if lp else 0.012, render_resolution=0.03 if lp else 0.004)
        # Always baked to a mesh: a metaball re-meshes every frame and shimmers when it moves.
        ob = bake_metaball(ob, 0.03 if lp else 0.004)
        if lp:
            ob.data.shade_flat()
        self.objects.append(ob)

    def _strands(self, H, R, hr, style):
        """Sculpted locks over the cap, from the hairline back over the crown, so hair is not a beanie."""
        Rs = tuple(r * 1.075 for r in R)
        c = H + Vector((0, 0.025 * hr / 0.2, 0.03 * hr / 0.2))
        n = 7
        th = hr * 0.14
        for i in range(n):
            u = -1 + 2 * i / (n - 1)
            x0 = 0.92 * u  # lateral offset of the lock, as a fraction of the head width
            start = 0.42 + 0.35 * abs(u)  # the hairline rises toward the temples
            end = math.pi - 0.6 if style == "bun" else math.pi - 0.2
            taper = 0.75 if style == "bun" else 0.15
            pts = []
            for k in range(9):
                t = k / 8
                a = start + (end - start) * t
                x = x0 * (1 - taper * t)
                d = Vector((x, -math.cos(a) * math.sqrt(max(0.0, 1 - x * x)),
                            math.sin(a) * math.sqrt(max(0.0, 1 - x * x))))
                pts.append(c + Vector((d.x * Rs[0], d.y * Rs[1], d.z * Rs[2])) - d * th * 0.45)
            radii = [th * 0.55, th, th, th, th, th, th * 0.95, th * 0.8, th * 0.6]
            self.limb(f"lock{i}", pts, radii, "hair")

    def _glasses(self, H, R, hr):
        for side in (-1, 1):
            p, n = on_ellipsoid(H, R, side * 0.36, 0.04, lift=0.02)
            self.ring(f"lens{side}", p, hr * self.shape["lens"], 0.0045, "glasses", normal=n)
        a, _ = on_ellipsoid(H, R, -0.17, 0.08, lift=0.02)
        b, _ = on_ellipsoid(H, R, 0.17, 0.08, lift=0.02)
        self.limb("bridge", [a, (a + b) / 2 + Vector((0, -0.006, 0.006)), b], [0.004] * 3, "glasses", caps=False)
