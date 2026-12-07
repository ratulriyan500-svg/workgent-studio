#!/usr/bin/env python3
"""Studio v4-style per-project assets — parameterized from
produced/work/v4/gen_v4_assets.py + v3/gen_pil.py build_card.

Generates, fresh, into a project's assets/ dir:
  fbmock-base.png + fbrow-1/2/3.png  full-PAGE mock with comment rows whited
                                      out + the 3 rows as separate strips
                                      (source: a Facebook-mock screenshot)
  logo-line.png                       gold bar that draws under the logo
  card-page.png / card-web.png        tilted split cards (PAGE / WEBSITE),
                                      built from source screenshots
  ring_anim/00..10.png                expanding gold ring frames
                                      (source: ring.png, via ffmpeg)

Bengali text is NEVER rendered here — PIL only draws shapes and Latin
labels (PAGE / WEBSITE). All Bengali comes from browser-rendered PNGs.

Usage:
  python3 lib/gen_v4_assets.py --project <project-dir>
      --fbmock-source <fbmock.png> --site-top <capture/top.png>
      --ring-source <ring.png>
"""
import argparse
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

GREEN = (12, 59, 46)
GOLD = (201, 162, 75)

LSB = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
if not os.path.exists(LSB):
    LSB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def build_card(src_png, label, angle, out):
    """Split card: screenshot on top (500x530), gold border, Latin label
    below, tilted. Same geometry as v3/gen_pil.py build_card."""
    src = Image.open(src_png).convert("RGB").resize((500, 530), Image.LANCZOS)
    card = Image.new("RGBA", (500, 640), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, 499, 639], radius=28, fill=GREEN + (255,))
    card.paste(src, (0, 0))
    mask = Image.new("L", (500, 640), 0)
    dm = ImageDraw.Draw(mask)
    dm.rounded_rectangle([0, 0, 499, 639], radius=28, fill=255)
    card.putalpha(mask)
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([1, 1, 498, 638], radius=28, outline=GOLD + (255,), width=3)
    f = font(LSB, 46)
    tw = d.textlength(label, font=f)
    d.text(((500 - tw) / 2, 566), label, font=f, fill=GOLD + (255,))
    rot = card.rotate(angle, expand=True, resample=Image.BICUBIC)
    rot.save(out)
    print("card", out, rot.size)


def main():
    ap = argparse.ArgumentParser(prog="studio gen-v4-assets")
    ap.add_argument("--project", required=True)
    ap.add_argument("--fbmock-source", required=True,
                    help="Facebook-mock screenshot (source footage)")
    ap.add_argument("--site-top", required=True,
                    help="fresh capture top.png (demo site hero)")
    ap.add_argument("--site-products", default=None,
                    help="M5 fix D: crop of the products grid (from the "
                         "fresh full.png at the tap scroll position) — "
                         "used as the WEBSITE card source instead of "
                         "--site-top (hero). v4's card showed products "
                         "with prices, not the hero.")
    ap.add_argument("--fbmock-crop", default="800,1600",
                    help="M5 fix D: y-band of the fbmock used for the PAGE "
                         "card (comments region only, default 800,1600). "
                         "The whole mock squashed into the card reads "
                         "small; v4's card showed comments only.")
    ap.add_argument("--ring-source", required=True,
                    help="ring.png (source for ring_anim)")
    args = ap.parse_args()
    out = os.path.join(args.project, "assets")
    os.makedirs(out, exist_ok=True)

    # ---- fbmock base + comment strips (y-bands match the mock layout) ----
    fb = Image.open(args.fbmock_source).convert("RGB")
    strips = [(860, 1085), (1085, 1305), (1305, 1525)]
    base = fb.copy()
    db = ImageDraw.Draw(base)
    for (y0, y1) in strips:
        db.rectangle([0, y0, 1080, y1], fill=(255, 255, 255))
    base.save(os.path.join(out, "fbmock-base.png"))
    for i, (y0, y1) in enumerate(strips, 1):
        fb.crop((0, y0, 1080, y1)).save(os.path.join(out, f"fbrow-{i}.png"))
    print("fbmock base + 3 rows")

    # ---- logo underline bar ----
    line = Image.new("RGBA", (460, 8), (0, 0, 0, 0))
    dl = ImageDraw.Draw(line)
    dl.rounded_rectangle([0, 0, 459, 7], radius=4, fill=GOLD + (255,))
    line.save(os.path.join(out, "logo-line.png"))
    print("logo-line.png")

    # ---- split cards: PAGE from the FB mock's comments band,
    #      WEBSITE from the products crop (M5 fix D) ----
    y0, y1 = (int(x) for x in args.fbmock_crop.split(","))
    fb_card = fb.crop((0, y0, fb.width, y1))
    fb_card_path = os.path.join(out, "_fbmock-card-src.png")
    fb_card.save(fb_card_path)
    build_card(fb_card_path, "PAGE", 4, os.path.join(out, "card-page.png"))
    web_src = args.site_products or args.site_top
    build_card(web_src, "WEBSITE", -4, os.path.join(out, "card-web.png"))
    print(f"cards: PAGE from fbmock[{y0}:{y1}], WEBSITE from "
          f"{'products crop' if args.site_products else 'top.png (hero)'})")

    # ---- ring animation frames (ffmpeg scale/pad, same as v2 prep_ring) ----
    d = os.path.join(out, "ring_anim")
    os.makedirs(d, exist_ok=True)
    for i in range(11):
        s = 0.5 + 1.0 * i / 10
        aa = 1.0 if i < 8 else max(0.0, 1.0 - (i - 7) / 3.0)
        sz = int(300 * s)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", args.ring_source,
                            "-vf", f"scale={sz}:{sz},pad=450:450:(450-{sz})/2:(450-{sz})/2:color=0x00000000,"
                            f"format=rgba,colorchannelmixer=aa={aa:.2f}",
                            os.path.join(d, f"{i:02d}.png")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr[-1000:])
            sys.exit(1)
    print("ring_anim 11 frames")
    print("V4 ASSETS DONE ->", out)


if __name__ == "__main__":
    main()
