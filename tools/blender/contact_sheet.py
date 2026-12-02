"""Side-by-side contact sheet with a label under each image (needs Pillow).

    python3 tools/blender/contact_sheet.py out.png "Label 1=img1.png" "Label 2=img2.png" ... [--height 960] [--cols 3]
"""

import argparse

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for path in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("items", nargs="+")
    ap.add_argument("--height", type=int, default=960)
    ap.add_argument("--cols", type=int, default=0)
    a = ap.parse_args()
    items = [it.split("=", 1) if "=" in it else ("", it) for it in a.items]
    imgs = []
    for label, path in items:
        im = Image.open(path).convert("RGB")
        w = round(im.width * a.height / im.height)
        imgs.append((label, im.resize((w, a.height), Image.LANCZOS)))
    cols = a.cols or len(imgs)
    rows = (len(imgs) + cols - 1) // cols
    cw = max(im.width for _, im in imgs)
    label_h = max(40, a.height // 16) if any(lbl for lbl, _ in imgs) else 0
    gap = 12
    sheet = Image.new("RGB", (cols * cw + (cols + 1) * gap, rows * (a.height + label_h) + (rows + 1) * gap), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    f = font(max(12, int(label_h * 0.55)))
    for i, (label, im) in enumerate(imgs):
        r, c = divmod(i, cols)
        x = gap + c * (cw + gap)
        y = gap + r * (a.height + label_h + gap)
        sheet.paste(im, (x, y))
        if label:
            tw = d.textlength(label, font=f)
            d.text((x + (cw - tw) / 2, y + a.height + label_h * 0.18), label, font=f, fill=(231, 201, 147))
    sheet.save(a.out)
    print("wrote", a.out, sheet.size)


main()
