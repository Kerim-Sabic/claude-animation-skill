"""PAIR SHEET: a reference still and ours side by side at full size, plus the same pair at 160 px wide (the size a phone feed
shows a Short before anyone taps it), plus optional 2x close-up crops.

usage:  python pair_sheet.py REF.png OURS.png OUT.png [--label "round 3"] [--crop x0,y0,x1,y1 ...] [--size 1080x1920]

Both stills are resized to --size (default 1080x1920). Writes OUT.png = [reference | ours] with the 160 px pair under it, and
OUT_crop<i>.png for each --crop box (coordinates at --size, shown 2x, reference | ours).

Why the 160 px pair: a frame 0 or thumbnail that only reads at full size does not read in the feed. Judge the small pair first.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref"); ap.add_argument("ours"); ap.add_argument("out")
    ap.add_argument("--label", default="")
    ap.add_argument("--crop", action="append", default=[], help="x0,y0,x1,y1 at --size")
    ap.add_argument("--size", default="1080x1920")
    a = ap.parse_args()
    W, H = (int(x) for x in a.size.lower().split("x"))
    out = Path(a.out)
    R = Image.open(a.ref).convert("RGB").resize((W, H), Image.LANCZOS)
    O = Image.open(a.ours).convert("RGB").resize((W, H), Image.LANCZOS)
    sw = 160
    sh = int(round(sw * H / W))
    small = [im.resize((sw, sh), Image.LANCZOS) for im in (R, O)]
    gap = 30
    can = Image.new("RGB", (2 * W + gap, H + sh + 50), "white")
    d = ImageDraw.Draw(can)
    can.paste(R, (0, 0)); can.paste(O, (W + gap, 0))
    can.paste(small[0], (0, H + 20)); can.paste(small[1], (sw + 30, H + 20))
    d.text((2 * sw + 80, H + 30), f"reference (left) | ours (right)  {a.label}   160 px pair at bottom left", fill="black")
    out.parent.mkdir(parents=True, exist_ok=True)
    can.save(out)
    for i, box in enumerate(a.crop):
        x0, y0, x1, y1 = (int(v) for v in box.split(","))
        w, h = x1 - x0, y1 - y0
        c = Image.new("RGB", (4 * w + 20, 2 * h), "white")
        c.paste(R.crop((x0, y0, x1, y1)).resize((2 * w, 2 * h), Image.LANCZOS), (0, 0))
        c.paste(O.crop((x0, y0, x1, y1)).resize((2 * w, 2 * h), Image.LANCZOS), (2 * w + 20, 0))
        c.save(out.with_name(out.stem + f"_crop{i}.png"))
    print(out)


if __name__ == "__main__":
    main()
