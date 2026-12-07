#!/usr/bin/env python3
"""Reel 2 PIL assets — pills/ubars (same system as gen_pil.py, but NO
cap11 CTA: this reel has no CTA button) + Reel 2-only shapes:
  phone-frame-s5.png  scene-5 phone bezel (transparent screen hole) +
                      sticky top bar with gold back chevron
  icon-save.png / icon-share.png   gold-outline bookmark / paper plane
  divider.png         vertical gold divider (scene 4 split)
  ring.png            gold tap ring (BACK tap pulse, scenes 1 + 5)
Bengali text is NEVER rendered here — all Bengali comes from the
browser-rendered word PNGs; PIL only draws shapes.
Usage: python3 lib/gen_reel2_pil.py --project <project-dir> [--out <assets-dir>]
"""
import argparse
import json
import math
import os
from PIL import Image, ImageDraw

GREEN = (12, 59, 46)
GOLD = (201, 162, 75)
CREAM = (247, 241, 227)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = args.out or os.path.join(args.project, "assets")
    os.makedirs(out, exist_ok=True)
    proj = json.load(open(os.path.join(args.project, "project.json")))
    boxes = json.load(open(os.path.join(out, "boxes.json")))
    pill_fill = (0, 0, 0, 205)
    pill_border = GOLD + (140,)

    # ---- caption pills + karaoke underline bars (spoken captions only)
    for name, b in boxes.items():
        if name in ("tagline",):
            continue  # static end-card line has no pill
        ws = b["words"]
        x0 = min(w["x"] for w in ws)
        x1 = max(w["x"] + w["w"] for w in ws)
        pw, ph = (x1 - x0) + 88, b["h"] + 66
        pill = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(pill)
        d.rounded_rectangle([1, 1, pw - 2, ph - 2], radius=40,
                            fill=pill_fill, outline=pill_border, width=3)
        pill.save(os.path.join(out, f"pill-{name}.png"))
        for i, w in enumerate(ws):
            bw = w["w"] + 16
            bar = Image.new("RGBA", (bw, 10), (0, 0, 0, 0))
            db = ImageDraw.Draw(bar)
            db.rounded_rectangle([0, 0, bw - 1, 9], radius=5, fill=GOLD + (255,))
            bar.save(os.path.join(out, f"ubar-{name}-{i}.png"))
        print("pill+ubar", name)

    # ---- scene 5 phone frame: bezel ring + sticky top bar + back chevron
    W, H = 1080, 1920
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(frame)
    # outer bezel: thick dark rounded rect + gold hairline
    d.rounded_rectangle([230, 330, 850, 1570], radius=56,
                        outline=(10, 10, 10, 255), width=30)
    d.rounded_rectangle([230, 330, 850, 1570], radius=56,
                        outline=GOLD + (170,), width=3)
    d.rounded_rectangle([244, 344, 836, 1556], radius=44,
                        outline=(10, 10, 10, 255), width=4)
    # sticky top bar (dark green, sits over the scrolling page)
    d.rounded_rectangle([258, 344, 822, 424], radius=30,
                        fill=(12, 59, 46, 235))
    # back button: gold circle + chevron
    cx, cy, r = 302, 384, 26
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD + (255,), width=4)
    d.line([cx + 8, cy - 12, cx - 8, cy, cx + 8, cy + 12],
           fill=GOLD + (255,), width=5, joint="curve")
    frame.save(os.path.join(out, "phone-frame-s5.png"))
    print("phone-frame-s5.png")

    # ---- save (bookmark) + share (paper plane) icons, gold outline
    save = Image.new("RGBA", (150, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(save)
    d.rounded_rectangle([20, 10, 130, 170], radius=14, outline=GOLD + (255,), width=7)
    d.polygon([(20, 170), (75, 118), (130, 170)], fill=(0, 0, 0, 0),
              outline=GOLD + (255,))
    d.line([20, 170, 75, 118, 130, 170], fill=GOLD + (255,), width=7, joint="curve")
    save.save(os.path.join(out, "icon-save.png"))
    share = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(share)
    # paper plane: folded triangle outline
    d.polygon([(20, 96), (160, 30), (118, 160), (88, 112)], outline=GOLD + (255,), width=7)
    d.line([88, 112, 160, 30], fill=GOLD + (255,), width=6)
    d.line([20, 96, 88, 112], fill=GOLD + (255,), width=6)
    share.save(os.path.join(out, "icon-share.png"))
    print("icon-save.png icon-share.png")

    # ---- vertical gold divider (scene 4) + tap ring
    div = Image.new("RGBA", (10, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(div)
    d.rectangle([3, 0, 6, 1920], fill=GOLD + (230,))
    div.save(os.path.join(out, "divider.png"))
    ring = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(ring)
    d.ellipse([10, 10, 210, 210], outline=GOLD + (255,), width=8)
    d.ellipse([40, 40, 180, 180], outline=GOLD + (140,), width=4)
    ring.save(os.path.join(out, "ring.png"))
    print("divider.png ring.png")
    print("REEL2 PIL ASSETS DONE ->", out)


if __name__ == "__main__":
    main()
