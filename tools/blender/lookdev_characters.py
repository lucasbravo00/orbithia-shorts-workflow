"""Character look test: the same two people on the same stage, one image per surface style.

    npm run blender -- tools/blender/lookdev_characters.py -- --style vinilo --engine eevee --out out/blender/personajes
    (--style all renders every style; --scale 50 renders at half size for quick checks)
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from orbithia3d import scene, stage  # noqa: E402
from orbithia3d.people import STYLE_SHAPES, Person  # noqa: E402

PALETTES = {
    # Person A: absorbed in the phone. Person B: looks at the viewer, hand on the hip.
    "default": (
        dict(skin="#8A5A3C", hair="#1C1410", top="#8E2F3A", top2="#E0A83E", bottom="#26344A", shoes="#EFE5D3",
             sole="#C9BBA4", trim="#F3E9D7", mouth="#4A1E18", blush="#B8614E"),
        dict(skin="#F1CBAE", hair="#5A2C1C", top="#2D7C78", top2="#1F5C59", shirt="#F3E9D7", bottom="#4A3428",
             shoes="#1D1B1A", sole="#3A3532", trim="#CFA569", mouth="#7A2C2A", blush="#E79484"),
    ),
    "porcelana": (
        dict(skin="#C99C7C", hair="#2A2220", top="#F2EFE8", top2="#1E3F9A", bottom="#1E3F9A", shoes="#F2EFE8",
             sole="#1E3F9A", trim_gold=True, trim="#CFA569", mouth="#9A3A3A", blush="#D98C80"),
        dict(skin="#F6E6D8", hair="#6B3A24", top="#1E3F9A", top2="#F2EFE8", shirt="#F2EFE8", bottom="#F2EFE8",
             shoes="#1E3F9A", sole="#F2EFE8", trim_gold=True, trim="#CFA569", mouth="#A04040", blush="#E8A196"),
    ),
}


def build_scene(style, engine, scale, samples, shot="wide"):
    scene.reset()
    scene.setup_render(engine=engine, scale=scale, samples=samples)
    scene.world((0.003, 0.005, 0.009), 1.0)
    stage.build()
    pa, pb = PALETTES.get(style, PALETTES["default"])
    a = Person("A", style, pa, pose="phone", head_turn=(-8, 16), gaze=(0.0, -0.35), hair="curly", top="sweater",
               glasses=True, mouth="neutral")
    a.build(location=(-0.36, 0.05, 0.14), yaw_deg=18)
    b = Person("B", style, pb, pose="hip", head_turn=(6, -4), gaze=(0.0, 0.0), hair="bun", top="jacket",
               mouth="smile")
    b.build(location=(0.36, -0.05, 0.14), yaw_deg=-14)
    if shot == "close":
        # Both faces, at head height.
        sh = STYLE_SHAPES[style]
        hz = 0.14 + a.neck_z + sh["head"] * sh["head_shape"][2] * 0.9
        scene.camera((0.0, -3.3, hz + 0.02), (0.0, 0.0, hz - 0.28), lens=60, fstop=2.0)
    else:
        scene.camera((0.0, -4.5, 1.0), (0.0, 0.0, 0.76), lens=50, fstop=2.8)
    scene.bloom(strength=0.3, threshold=0.9, size=0.7)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="all")
    ap.add_argument("--engine", default="eevee")
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--out", default="out/blender/personajes")
    ap.add_argument("--suffix", default="")
    ap.add_argument("--shot", default="wide", choices=["wide", "close"])
    args = ap.parse_args(argv)
    styles = list(STYLE_SHAPES) if args.style == "all" else args.style.split(",")
    for st in styles:
        build_scene(st, args.engine, args.scale, args.samples, args.shot)
        scene.render_still(os.path.join(args.out, f"{st}-{args.shot}-{args.engine}{args.suffix}.png"))


main()
