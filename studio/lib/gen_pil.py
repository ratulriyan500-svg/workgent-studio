#!/usr/bin/env python3
"""Studio PIL assets — parameterized from v3/gen_pil.py + v4/gen_v4_assets.py.

From a project's boxes.json (written by gen_captions.mjs) this draws:
  pill-{line}.png        dark caption pill sized to the line
  pill-{line}-{k}.png    prefix pills for lines in project.json "prefix_pills"
                          (pill grows with the words — fixes the too-wide pill)
  ubar-{line}-{i}.png    karaoke gold underline bar per word
  cta-btn.png            CTA button background (from cap11 boxes)
  shadow.png             soft elliptical floor shadow
  scrim.png              bottom gradient scrim (Flow-scene readability)

Bengali text is NEVER rendered here (no raqm guarantee) — all Bengali comes
from the browser-rendered word PNGs; PIL only draws shapes and Latin labels.
Usage: python3 gen_pil.py --project <project-dir> [--out <assets-dir>]
"""
import argparse
import json
import os
from PIL import Image, ImageDraw, ImageFont

GREEN = (12, 59, 46)
GOLD = (201, 162, 75)
CREAM = (247, 241, 227)


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = args.out or os.path.join(args.project, "assets")
    os.makedirs(out, exist_ok=True)
    proj = json.load(open(os.path.join(args.project, "project.json")))
    boxes = json.load(open(os.path.join(out, "boxes.json")))
    # pill colours from the style file (defaults = WorkGent values)
    pill_fill = (0, 0, 0, 205)
    pill_border = GOLD + (140,)

    for name, b in boxes.items():
        if name in ("brand1", "brand2", "disc", "url"):
            continue  # end-card text has no pill
        ws = b["words"]
        x0 = min(w["x"] for w in ws)
        x1 = max(w["x"] + w["w"] for w in ws)
        text_w = x1 - x0
        line_h = b["h"]
        pw, ph = text_w + 88, line_h + 66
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
        # prefix pills (pill grows with the words). Named pill-{line}-{first}-{last}
        # so any caption() call with any starting word finds its pill — the
        # engine's pill_stages branch requests exactly this naming.
        if name in proj.get("prefix_pills", []):
            ph2 = b["h"] + 66
            for first in range(len(ws)):
                x0f = ws[first]["x"]
                for k in range(first, len(ws)):
                    x1k = max(w["x"] + w["w"] for w in ws[first:k + 1])
                    pwk = (x1k - x0f) + 88
                    pk = Image.new("RGBA", (pwk, ph2), (0, 0, 0, 0))
                    dk = ImageDraw.Draw(pk)
                    dk.rounded_rectangle([1, 1, pwk - 2, ph2 - 2], radius=40,
                                         fill=pill_fill, outline=pill_border, width=3)
                    pk.save(os.path.join(out, f"pill-{name}-{first}-{k}.png"))
            print("prefix pills", name)

    # CTA button bg (cap11 pill, stronger border + more padding)
    b = boxes["cap11"]
    ws = b["words"]
    x0 = min(w["x"] for w in ws)
    x1 = max(w["x"] + w["w"] for w in ws)
    pw, ph = (x1 - x0) + 112, b["h"] + 74
    btn = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(btn)
    d.rounded_rectangle([2, 2, pw - 3, ph - 3], radius=44,
                        fill=(5, 16, 12, 200), outline=GOLD + (220,), width=4)
    btn.save(os.path.join(out, "cta-btn.png"))
    print("cta-btn", pw, ph)

    # floor shadow
    sh = Image.new("RGBA", (560, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    for i in range(60):
        a = int(90 * (1 - i / 60) ** 2)
        d.ellipse([i * 1.2, i * 0.45, 560 - i * 1.2, 120 - i * 0.45], fill=(0, 0, 0, a))
    sh.save(os.path.join(out, "shadow.png"))

    # bottom scrim (Flow scene readability)
    scrim = Image.new("RGBA", (1080, 760), (0, 0, 0, 0))
    px = scrim.load()
    for y in range(760):
        f = y / 760
        a = int(165 * f * f)
        for x in range(1080):
            px[x, y] = (0, 0, 0, a)
    scrim.save(os.path.join(out, "scrim.png"))
    print("PIL ASSETS DONE ->", out)


if __name__ == "__main__":
    main()
