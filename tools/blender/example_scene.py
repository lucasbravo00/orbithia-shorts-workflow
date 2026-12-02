"""Example animation: one person on the theater stage, in two scenes that Remotion cross-dissolves.

    npm run blender -- tools/blender/example_scene.py -- --scene wide
    npm run blender -- tools/blender/example_scene.py -- --scene close
    (--still 1.0,3.5 renders single seconds for framing checks; --scale 40 --samples 8 for quick tests)

Each scene is a row of src/shorts/example/scenes.json (start and end in frames). Frames are numbered globally
(frame = seconds x 30) and saved as JPEG (quality 95) to out/blender/example/anim/<scene>/####.jpg, which
Remotion reads through the public/blender symlink. Overlapping ranges are cross-dissolved in Remotion.
A real short has one builder function per scene, timed to the narration with anim.word_time().
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

from orbithia3d import anim, scene, stage  # noqa: E402
from orbithia3d.people import Person  # noqa: E402
from orbithia3d.shapes import empty  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCENES = {s["name"]: s for s in json.load(open(os.path.join(ROOT, "src", "shorts", "example", "scenes.json")))}

PALETTE = dict(skin="#C99C7C", hair="#2A2220", top="#2D7C78", top2="#1F5C59", shirt="#F3E9D7", bottom="#26344A",
               shoes="#1D1B1A", sole="#3A3532", trim="#CFA569", mouth="#7A2C2A", blush="#D98C80")


def base(a):
    scene.reset()
    scene.setup_render(engine=a.engine, scale=a.scale, samples=a.samples)
    sc = bpy.context.scene
    # Fluid motion: EEVEE motion blur on every moving thing.
    sc.render.use_motion_blur = True
    scene.world((0.003, 0.005, 0.009), 1.0)
    stage.build()
    scene.bloom(strength=0.3, threshold=0.9, size=0.7)
    person = Person("P", "porcelana", PALETTE, pose="down", hair="bun", top="jacket", mouth="smile")
    person.build(location=(0.0, 0.0, 0.14))
    return person


def moving_camera(path, lens=40, fstop=2.8):
    """A camera that follows (time_s, location, target) keys, always aimed through a target empty."""
    t0, loc0, tgt0 = path[0]
    cam = scene.camera(loc0, tgt0, lens=lens, fstop=fstop)
    target = empty("CamTarget", tgt0)
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    cam.data.dof.focus_object = target
    anim.key(cam, "location", [(t, loc) for t, loc, _ in path])
    anim.key(target, "location", [(t, tgt) for t, _, tgt in path])
    return cam


def sc_wide(a, rng):
    p = base(a)
    t0, t1 = rng["start"] / anim.FPS, rng["end"] / anim.FPS
    moving_camera([(t0, (-1.4, -5.2, 1.4), (0, 0, 0.9)), (t1, (0.6, -3.8, 1.2), (0, 0, 0.95))])
    # The head turns toward the camera as it arrives.
    anim.key(p.neck_pivot, "rotation_euler", [(t0, (0, 0, math.radians(-25))), (t0 + 2.0, (0, 0, math.radians(-25))),
                                              (t1, (0, 0, math.radians(5)))])


def sc_close(a, rng):
    p = base(a)
    t0, t1 = rng["start"] / anim.FPS, rng["end"] / anim.FPS
    moving_camera([(t0, (0.5, -2.6, 1.3), (0, 0, 1.15)), (t1, (-0.2, -2.0, 1.25), (0, 0, 1.2))], lens=55, fstop=2.0)
    # One arm swings forward and back (negative x = forward).
    pivot = p.arm_pivots[1]
    rest = tuple(pivot.rotation_euler)
    up = (rest[0] - math.radians(70), rest[1], rest[2])
    anim.key(pivot, "rotation_euler", [(t0, rest), (t0 + 1.0, rest), (t0 + 2.0, up), (t1 - 1.0, up), (t1, rest)])


SCENE_FNS = {"wide": sc_wide, "close": sc_close}


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True, choices=sorted(SCENE_FNS))
    ap.add_argument("--engine", default="eevee")
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--out", default=None)
    ap.add_argument("--still", default=None)
    a = ap.parse_args(argv)
    rng = SCENES[a.scene]
    out = a.out or os.path.join(ROOT, "out", "blender", "example", "anim", a.scene)
    SCENE_FNS[a.scene](a, rng)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = rng["start"], rng["end"] - 1
    if a.still:
        for s in a.still.split(","):
            sc.frame_set(int(round(float(s) * anim.FPS)))
            scene.render_still(os.path.join(out, f"still_{float(s):06.2f}.png"))
        return
    os.makedirs(out, exist_ok=True)
    r = sc.render
    r.image_settings.file_format = "JPEG"
    r.image_settings.quality = 95
    r.use_overwrite = False  # an interrupted run resumes where it stopped
    r.use_placeholder = True
    r.filepath = os.path.join(os.path.abspath(out), "####")
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
