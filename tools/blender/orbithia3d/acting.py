"""Hand-made acting for an MPFB `cmu_mb` rig: calm gestures built from a few keyed controls, no mocap.

Retargeted mocap looked exaggerated and deformed on these bodies; the goal is something simpler than realism:
motion that is not mechanical like LEGO. So the motion here is keyed by hand, but not
pose to pose on the joints. A few controls are keyed instead (where each wrist is, where the elbows point, how far
the torso turns, where the head looks, how the hips shift) and everything else is solved per frame:

- each arm and leg is a two-bone IK (the elbow and knee bend on their own, the feet stay planted);
- the wrists ride a damped spring, so a hand overshoots a little and settles (follow-through);
- the head looks at its target through a slower spring, so it arrives a few frames after the torso (overlap);
- the turn spreads over the hips and three spine bones, and the neck splits the look over three bones;
- breathing and a faint drift keep a still pose alive.

Keys are (frame, value) lists eased with smoothstep, so every move starts and ends softly. All positions are in
the armature's own space (the rig faces -Y, its left side is +X), so a rig can be placed and turned freely.
"""

import math

import bpy
from mathutils import Quaternion, Vector

Y = Vector((0, 1, 0))
FWD = Vector((0, -1, 0))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Track:
    """A keyed control: [(frame, value), ...], eased between keys and held past the ends."""

    def __init__(self, keys):
        self.keys = sorted(keys, key=lambda k: k[0])

    def __call__(self, f):
        ks = self.keys
        if f <= ks[0][0]:
            return _copy(ks[0][1])
        for (f0, v0), (f1, v1) in zip(ks, ks[1:]):
            if f <= f1:
                t = smooth((f - f0) / max(1e-6, f1 - f0))
                return _lerp(v0, v1, t)
        return _copy(ks[-1][1])


def _copy(v):
    return Vector(v) if isinstance(v, (tuple, list, Vector)) else float(v)


def _lerp(a, b, t):
    if isinstance(a, (tuple, list, Vector)):
        return Vector(a).lerp(Vector(b), t)
    return a + (b - a) * t


def spring(values, hz=2.2, zeta=0.72, fps=30, substeps=4):
    """Damped spring through a list of Vectors: the output chases the input, overshooting a little."""
    w = 2 * math.pi * hz
    dt = 1.0 / fps / substeps
    x = Vector(values[0])
    v = Vector((0, 0, 0))
    out = []
    for target in values:
        for _ in range(substeps):
            a = (target - x) * (w * w) - v * (2 * zeta * w)
            v += a * dt
            x += v * dt
        out.append(x.copy())
    return out


def two_bone(s, t, l1, l2, hint):
    """Elbow (or knee) position for a chain from s reaching t, bending toward `hint`. Returns (joint, end)."""
    d = t - s
    dist = max(1e-4, min(d.length, (l1 + l2) * 0.999))
    dn = d.normalized()
    h = hint - dn * hint.dot(dn)
    if h.length < 1e-6:
        h = Vector((0, 0, -1)) - dn * dn.z
    h.normalize()
    a = (l1 * l1 + dist * dist - l2 * l2) / (2 * dist)
    height = math.sqrt(max(0.0, l1 * l1 - a * a))
    return s + dn * a + h * height, s + dn * dist


class Body:
    """Solves a pose per frame from the controls and bakes it into the rig's keyframes."""

    def __init__(self, rig):
        self.rig = rig
        self.bones = list(rig.data.bones)
        self.rest_q = {b.name: b.matrix_local.to_quaternion() for b in self.bones}
        self.rest_h = {b.name: b.head_local.copy() for b in self.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in self.bones}

    # The pose being built: armature-space rotation and head of each bone set so far.
    def _start(self):
        self.wq, self.head = {}, {}

    def carried(self, name):
        """Where a bone would be if its own rotation were the rest one: (rotation, head)."""
        p = self.parent[name]
        if p is None:
            return self.rest_q[name].copy(), self.rest_h[name].copy()
        m = self.wq[p] @ self.rest_q[p].inverted()
        return m @ self.rest_q[name], self.head[p] + m @ (self.rest_h[name] - self.rest_h[p])

    def put(self, name, q=None, delta=None):
        c, h = self.carried(name)
        if q is None:
            q = c if delta is None else delta @ c
        self.wq[name], self.head[name] = q, h
        return q

    def aim(self, name, direction, twist=0.0):
        """Rotate a bone (by the smallest swing) so it points along `direction`, then twist it about itself."""
        c, h = self.carried(name)
        q = (c @ Y).rotation_difference(direction) @ c
        if twist:
            q = q @ Quaternion(Y, twist)
        self.wq[name], self.head[name] = q, h
        return q

    def length(self, a, b):
        return (self.rest_h[b] - self.rest_h[a]).length

    def arm(self, side, wrist, hint, bend=0.0, twist=0.0, curl=0.3):
        S = "Left" if side == "L" else "Right"
        self.put(S + "Shoulder")
        _c, sh = self.carried(S + "Arm")
        l1, l2 = self.length(S + "Arm", S + "ForeArm"), self.length(S + "ForeArm", S + "Hand")
        elbow, end = two_bone(sh, wrist, l1, l2, hint)
        self.aim(S + "Arm", elbow - sh)
        self.aim(S + "ForeArm", end - elbow, twist=twist * 0.5)
        self.put(S + "Hand", delta=None)
        hq = self.wq[S + "Hand"] @ Quaternion((1, 0, 0), bend) @ Quaternion(Y, twist * 0.5)
        self.wq[S + "Hand"] = hq
        thumb = side + "Thumb"
        for f in (S + "FingerBase", S + "HandFinger1"):
            c, h = self.carried(f)
            self.wq[f], self.head[f] = c @ Quaternion((1, 0, 0), curl), h
        c, h = self.carried(thumb)
        self.wq[thumb], self.head[thumb] = c @ Quaternion((1, 0, 0), curl * 0.4), h

    def leg(self, side, ankle=None, hint=Vector((0, -1, 0))):
        """A planted leg: the ankle stays where it is at rest, or at `ankle` (to sit, kneel or step)."""
        S = "Left" if side == "L" else "Right"
        self.put(side + "HipJoint")
        _c, hip = self.carried(S + "UpLeg")
        ankle = self.rest_h[S + "Foot"] if ankle is None else Vector(ankle)
        l1, l2 = self.length(S + "UpLeg", S + "Leg"), self.length(S + "Leg", S + "Foot")
        knee, end = two_bone(hip, ankle, l1, l2, hint + Vector((0.25 if side == "L" else -0.25, 0, 0)))
        self.aim(S + "UpLeg", knee - hip)
        self.aim(S + "Leg", end - knee)
        self.put(S + "Foot", q=self.rest_q[S + "Foot"].copy())  # flat on the floor, as at rest
        self.put(S + "ToeBase", q=self.rest_q[S + "ToeBase"].copy())

    def solve(self, c):
        """One pose from the controls of one frame (a dict, see `bake`)."""
        self._start()
        hips_q = Quaternion((0, 0, 1), c["turn"] * 0.2) @ Quaternion((0, 1, 0), c["sway"] * 0.6)
        self.wq["Hips"] = hips_q @ self.rest_q["Hips"]
        self.head["Hips"] = self.rest_h["Hips"] + c["hips"]
        for side in "LR":
            ankle = c.get("ankle_" + side)
            self.leg(side, ankle, Vector(c.get("knee_hint", (0, -1, 0))))
        # The rest of the turn, a lean and the breath, spread up the spine.
        for name, share in (("LowerBack", 0.25), ("Spine", 0.25), ("Spine1", 0.3)):
            d = (Quaternion((0, 0, 1), c["turn"] * share) @ Quaternion((1, 0, 0), c["lean"] * share)
                 @ Quaternion((0, 1, 0), -c["sway"] * share))
            if name == "Spine1":
                d = Quaternion((1, 0, 0), -c["breath"]) @ d
            self.put(name, delta=d)
        # Wrist targets ride with the hips (they are set for the body standing; sitting lowers them too).
        self.arm("L", c["wrist_L"] + c["hips"], c["elbow_L"], c["bend_L"], c["twist_L"], c["curl_L"])
        self.arm("R", c["wrist_R"] + c["hips"], c["elbow_R"], c["bend_R"], c["twist_R"], c["curl_R"])
        # The head looks at its target; the neck takes a third of the turn at each of its three bones.
        chest = self.wq["Spine1"] @ self.rest_q["Spine1"].inverted()
        _c, nh = self.carried("Neck")
        eyes = nh + chest @ Vector((0, -0.09, 0.14))
        want = (c["look"] - eyes).normalized()
        total = (chest @ FWD).rotation_difference(want)
        total = Quaternion(chest @ Vector((1, 0, 0)), c["nod"]) @ total
        part = Quaternion().slerp(total, 1.0 / 3.0)
        for name in ("Neck", "Neck1", "Head"):
            self.put(name, delta=part)

    def basis(self, name):
        p = self.parent[name]
        if p is None:
            return self.rest_q[name].inverted() @ self.wq[name]
        carried = self.wq[p] @ self.rest_q[p].inverted() @ self.rest_q[name]
        return carried.inverted() @ self.wq[name]

    def pose(self, c):
        """Set one still pose (no keyframes)."""
        self.solve(c)
        pb = self.rig.pose.bones
        for b in pb:
            b.rotation_mode = "QUATERNION"
            if b.name in self.wq:
                b.rotation_quaternion = self.basis(b.name)
        pb["Hips"].location = self.rest_q["Hips"].inverted() @ c["hips"]
        bpy.context.view_layer.update()

    def bake(self, first, last, controls):
        """Key the rig at every frame. `controls(f)` returns the raw controls; wrists and look go through springs."""
        frames = list(range(first, last + 1))
        raw = [controls(f) for f in frames]
        for key, hz, zeta in (("wrist_L", 2.4, 0.7), ("wrist_R", 2.4, 0.7), ("look", 1.6, 0.85)):
            for c, v in zip(raw, spring([c[key] for c in raw], hz=hz, zeta=zeta)):
                c[key] = v
        pb = self.rig.pose.bones
        for b in pb:
            b.rotation_mode = "QUATERNION"
        for f, c in zip(frames, raw):
            self.solve(c)
            for b in pb:
                if b.name in self.wq:
                    b.rotation_quaternion = self.basis(b.name)
                    b.keyframe_insert("rotation_quaternion", frame=f)
            hips = pb["Hips"]
            hips.location = self.rest_q["Hips"].inverted() @ c["hips"]
            hips.keyframe_insert("location", frame=f)
        act = self.rig.animation_data.action if self.rig.animation_data else None
        _linear(act)


def _linear(action):
    """Every frame is keyed, so linear interpolation is exact between them (and safe for motion blur)."""
    if action is None:
        return
    curves = []
    if hasattr(action, "fcurves"):
        curves = list(action.fcurves)
    else:  # Blender 5 layered actions
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves += list(bag.fcurves)
    for fc in curves:
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"


def to_rig(rig, world_point):
    bpy.context.view_layer.update()
    return rig.matrix_world.inverted() @ Vector(world_point)
