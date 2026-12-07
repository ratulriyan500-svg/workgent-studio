#!/usr/bin/env python3
"""M5 Pro Motion — generate the gold-dust particle layers.

Two transparent PNGs (1080x1960, 40 px taller than the frame so a slow
vertical drift never exposes an edge):
  particles-far.png   ~70 tiny faint dots (1-3 px) — the distant dust
  particles-near.png  ~35 larger brighter dots (3-7 px) + 6 soft bokeh
                      circles (12-25 px) — the near dust

Dots are soft (concentric circles, fading alpha) in WorkGent gold
(#C9A24B) and warm white. Fixed random seed, so the layers are
reproducible. They are STUDIO assets (shared, not per-project):
the engine overlays them on the grid-world scenes (2, 3, 7) with slow
opposite drifts — far drifts down, near drifts up — which reads as
living dust + parallax depth. Nothing is animated per-dot; the two
layers' slow drift + the grid's own motion carry the life.

Usage: python3 lib/gen_particles.py [--out assets/brand]
"""
import argparse
import os
import random

from PIL import Image, ImageDraw

W, H = 1080, 1960
GOLD = (201, 162, 75)
WHITE = (247, 241, 227)


def soft_dot(d, cx, cy, r, color, alpha):
    """A soft dot: concentric circles, alpha fading outward."""
    steps = 4
    for k in range(steps, 0, -1):
        rr = r * k / steps
        a = int(alpha * (1 - (k - 1) / steps) * 0.6 + alpha * 0.4 / steps)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  fill=color + (max(1, a),))


def make_layer(path, n_dots, r_range, a_range, n_bokeh, seed):
    rnd = random.Random(seed)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for _ in range(n_dots):
        cx = rnd.uniform(0, W)
        cy = rnd.uniform(0, H)
        r = rnd.uniform(*r_range)
        color = GOLD if rnd.random() < 0.7 else WHITE
        soft_dot(d, cx, cy, r, color, rnd.randint(*a_range))
    for _ in range(n_bokeh):
        cx = rnd.uniform(0, W)
        cy = rnd.uniform(0, H)
        r = rnd.uniform(12, 25)
        soft_dot(d, cx, cy, r, GOLD, rnd.randint(25, 50))
    img.save(path)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser(prog="gen_particles")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = args.out or os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "assets", "brand")
    os.makedirs(out, exist_ok=True)
    make_layer(os.path.join(out, "particles-far.png"),
               n_dots=70, r_range=(1, 3), a_range=(50, 120), n_bokeh=0,
               seed=20261207)
    make_layer(os.path.join(out, "particles-near.png"),
               n_dots=35, r_range=(3, 7), a_range=(80, 170), n_bokeh=6,
               seed=20261208)
    print("PARTICLES DONE ->", out)


if __name__ == "__main__":
    main()
