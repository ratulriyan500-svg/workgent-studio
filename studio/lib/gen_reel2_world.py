#!/usr/bin/env python3
"""Reel 2 — fresh night/inbox world background (PIL).

A NEW world for Reel 2, not Video 1's green grid world: a darker night
sky (deep green-black), a warm lamp-glow, gold stars, a gold horizon
line, and a subtle perspective grid floor. Same 3-layer world grammar
as the style file (sky / horizon / floor) so it still reads as
WorkGent, but a different night: darker, warmer, quieter.

Outputs (1080x1920):
  world-night.png        the still world (base for every scene)
  world-night-loop.mp4   6 s loop: slow push-in 1.00->1.02 + gold dust
                         drifting (ffmpeg, baked once like grid-loop-particles)
"""
import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(STUDIO, "projects", "reel2-trust-test", "assets")
os.makedirs(OUT, exist_ok=True)

W, H = 1080, 1920
SKY_TOP = (4, 14, 10)       # near-black green
SKY_MID = (8, 38, 29)       # deep green
SKY_BOT = (12, 59, 46)      # WorkGent deep green at the horizon
GOLD = (201, 162, 75)
CREAM = (247, 241, 227)
HORIZON_Y = int(H * 0.58)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def build_world():
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        if y < HORIZON_Y:
            t = y / HORIZON_Y
            c = lerp(lerp(SKY_TOP, SKY_MID, t * 1.4 if t < 0.7 else 1.0), SKY_BOT, max(0.0, (t - 0.7) / 0.3)) if t > 0.7 else lerp(SKY_TOP, SKY_MID, t / 0.7)
        else:
            t = (y - HORIZON_Y) / (H - HORIZON_Y)
            c = lerp((7, 26, 20), (5, 15, 11), t)
        for x in range(W):
            px[x, y] = c
    d = ImageDraw.Draw(img, "RGBA")
    # warm lamp glow, upper right (the night-inbox warmth)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(glow)
    dg.ellipse([W - 620, -260, W + 260, 620], fill=(247, 214, 140, 60))
    dg.ellipse([W - 420, -120, W + 120, 480], fill=(247, 214, 140, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    d = ImageDraw.Draw(img, "RGBA")
    # stars — seeded, denser + brighter near the top
    rnd = random.Random(20261207)
    for _ in range(90):
        x = rnd.randint(0, W - 1)
        y = int(rnd.expovariate(1 / 260)) % HORIZON_Y
        r = rnd.choice([1, 1, 1, 2, 2, 3])
        a = rnd.randint(70, 210)
        col = GOLD if rnd.random() < 0.55 else CREAM
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))
    # a few soft bokeh motes
    for _ in range(10):
        x = rnd.randint(0, W - 1)
        y = rnd.randint(0, HORIZON_Y)
        r = rnd.randint(6, 16)
        d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD + (rnd.randint(12, 30),))
    # horizon: gold line + glow
    d.rectangle([0, HORIZON_Y - 1, W, HORIZON_Y + 1], fill=GOLD + (200,))
    hz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dh = ImageDraw.Draw(hz)
    dh.rectangle([0, HORIZON_Y - 26, W, HORIZON_Y + 26], fill=GOLD + (70,))
    hz = hz.filter(ImageFilter.GaussianBlur(18))
    img = Image.alpha_composite(img, hz)
    d = ImageDraw.Draw(img, "RGBA")
    # floor: perspective grid, vanishing point at horizon centre
    vpx, vpy = W // 2, HORIZON_Y
    for i in range(-14, 15):
        x_bot = vpx + i * 170
        d.line([vpx + i * 16, vpy, x_bot, H], fill=GOLD + (26,), width=2)
    y = HORIZON_Y
    step = 26
    while y < H:
        a = min(46, int(14 + (y - HORIZON_Y) / (H - HORIZON_Y) * 40))
        d.line([0, y, W, y], fill=GOLD + (a,), width=2)
        step *= 1.32
        y += int(step)
    # vignette: darken edges slightly so foreground pops
    vig = Image.new("L", (W, H), 0)
    dv = ImageDraw.Draw(vig)
    dv.ellipse([-W * 0.25, -H * 0.15, W * 1.25, H * 1.12], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img = Image.composite(img, Image.alpha_composite(img, black),
                          vig.point(lambda v: 255 - int((255 - v) * 0.55)))
    img.convert("RGB").save(os.path.join(OUT, "world-night.png"))
    print("world-night.png written")
    return os.path.join(OUT, "world-night.png")


def build_loop(world_png):
    # gold dust layer (reuse the studio's particle PNGs as the drift source)
    far = os.path.join(STUDIO, "assets", "brand", "particles-far.png")
    near = os.path.join(STUDIO, "assets", "brand", "particles-near.png")
    out = os.path.join(OUT, "world-night-loop.mp4")
    # 6 s loop: slow push-in on the world + two dust layers drifting
    # opposite directions, then loop. Baked once; scenes loop it.
    # (Same scale+crop push-in the engine uses for grid_base — zoompan
    # on a looped still would multiply frames per input frame.)
    fc = (
        "[0:v]scale=w='1080*(1+0.02*clip(t/6,0,1))':h='1920*(1+0.02*clip(t/6,0,1))':"
        "eval=frame,crop=1080:1920:x='(iw-1080)/2':y='(ih-1920)/2',setsar=1[bg];"
        "[1:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[pf];"
        "[2:v]format=rgba,fade=t=in:st=0:d=0.5:alpha=1[pn];"
        "[bg][pf]overlay=x=0:y='-40*clip(t/6,0,1)':shortest=1[tmp];"
        "[tmp][pn]overlay=x=0:y='30*clip(t/6,0,1)':shortest=1,format=yuv420p[vout]"
    )
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-t", "6",
                        "-i", world_png, "-loop", "1", "-t", "6", "-i", far,
                        "-loop", "1", "-t", "6", "-i", near,
                        "-filter_complex", fc, "-map", "[vout]", "-t", "6",
                        "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "18", "-pix_fmt", "yuv420p", "-an", out],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-2000:])
        raise SystemExit("world loop render failed")
    print("world-night-loop.mp4 written (6s)")
    return out


if __name__ == "__main__":
    p = build_world()
    build_loop(p)
