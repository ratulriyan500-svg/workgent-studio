#!/usr/bin/env python3
"""M6 Pro Finish — WorkGent cinematic grade as a reusable 3D LUT.

Generates assets/grade/workgent.cube (32^3) from the WorkGent palette:
  * gentle S-curve contrast (shadows down, highlights up, blacks stay black)
  * deep-green tint in the shadows (#0C3B2E world)
  * warm gold tint in the highlights (#C9A24B accent)
  * saturation 1.07 around luma

Black (0,0,0) maps to exactly (0,0,0) so fade-to-black / dip
transitions still reach true black. White stays near-white.

Usage:
  python3 lib/grade.py [--size 32] [--out assets/grade/workgent.cube]
  python3 lib/grade.py --verify <frame.png>   # apply LUT to a frame,
          measure mean RGB shift + check black stays black
"""
import argparse
import os
import subprocess
import sys

import numpy as np

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZE = 32

# WorkGent palette tints (0..1 RGB)
SHADOW_TINT = np.array([-0.012, 0.030, -0.005])   # deep green in shadows
HIGHLIGHT_TINT = np.array([0.025, 0.008, -0.030])  # warm gold in highlights


def smoothstep(a, b, x):
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def grade_rgb(rgb):
    """rgb: (..., 3) float 0..1 -> graded float 0..1."""
    x = rgb.astype(np.float64)
    # 1. gentle S-curve contrast: 0 at 0/0.5/1, +-0.0225 at 0.25/0.75
    x = x + 0.12 * (x - 0.5) * (1.0 - (2 * x - 1) ** 2)
    # 2. saturation 1.07 around luma
    luma = x @ np.array([0.299, 0.587, 0.114])
    x = luma[..., None] + (x - luma[..., None]) * 1.07
    # 3. shadow green tint (luma < 0.35) + highlight gold warmth (luma > 0.6)
    # The shadow tint is gated by luma so pure black stays exactly black
    # (fade-to-black / dip transitions must still reach true black).
    w_shadow = smoothstep(0.35, 0.0, luma) * np.clip(luma / 0.08, 0.0, 1.0)
    w_shadow = w_shadow[..., None]
    w_high = smoothstep(0.6, 1.0, luma)[..., None]
    x = x + w_shadow * SHADOW_TINT + w_high * HIGHLIGHT_TINT
    return np.clip(x, 0.0, 1.0)


def build_lut(size=SIZE):
    coords = np.linspace(0.0, 1.0, size)
    r, g, b = np.meshgrid(coords, coords, coords, indexing="ij")
    lattice = np.stack([r, g, b], axis=-1)
    return grade_rgb(lattice)


def write_cube(lut, path):
    size = lut.shape[0]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write("# WorkGent cinematic grade — M6 Pro Finish\n")
        fh.write("# deep-green shadows, warm gold highlights, S-curve, sat 1.07\n")
        fh.write(f"LUT_3D_SIZE {size}\n")
        fh.write("DOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n\n")
        # .cube order (IRIDAS spec, as ffmpeg reads it): RED varies
        # FASTEST, then green, blue slowest (outermost). Writing it
        # B-fastest (the first M6 attempt) swaps R and B — verified:
        # pure red (255,0,0) came out blue and gold came out cyan.
        # So: B outer, G middle, R inner.
        for bi in range(size):
            for gi in range(size):
                for ri in range(size):
                    v = lut[ri, gi, bi]
                    fh.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    return path


def verify(frame_png):
    """Apply the LUT to a frame with ffmpeg and report the shift."""
    lut = os.path.join(STUDIO, "assets", "grade", "workgent.cube")
    out = "/tmp/m6/grade-check.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", frame_png,
                    "-vf", f"lut3d=file={lut}", out], check=True)
    from PIL import Image
    a = np.asarray(Image.open(frame_png).convert("RGB"), dtype=np.float64)
    b = np.asarray(Image.open(out).convert("RGB"), dtype=np.float64)
    d = b - a
    print(f"frame {os.path.basename(frame_png)}: mean RGB shift "
          f"R={d[..., 0].mean():+.2f} G={d[..., 1].mean():+.2f} "
          f"B={d[..., 2].mean():+.2f} (of 255)")
    print(f"  mean abs shift per channel: {np.abs(d).mean(axis=(0, 1))}")
    # black stays black: pure-black test frame
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                    "-i", "color=c=black:s=64x64:d=0.1",
                    "-vf", f"lut3d=file={lut}", "-frames:v", "1",
                    "/tmp/m6/black-check.png"],
                   check=True)
    blk = np.asarray(Image.open("/tmp/m6/black-check.png").convert("RGB"))
    print(f"  pure black -> max channel value {blk.max()} (must be 0)")
    # channel-order check: a LUT written in the wrong .cube order swaps
    # R and B (gold turns cyan, red turns blue). Pure red must stay red,
    # pure gold must stay gold (R > G > B).
    from PIL import Image as _Im
    for name, rgb, want in (("red", (255, 0, 0), "R max"),
                            ("gold", (201, 162, 75), "R>G>B"),
                            ("blue", (0, 0, 255), "B max")):
        _Im.new("RGB", (8, 8), rgb).save(f"/tmp/m6/sw-{name}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"/tmp/m6/sw-{name}.png",
                        "-vf", f"lut3d=file={lut}",
                        f"/tmp/m6/sw-{name}-g.png"], check=True)
        px = np.asarray(_Im.open(f"/tmp/m6/sw-{name}-g.png").convert("RGB"))[4, 4]
        ok = (px[0] > px[2] if name in ("red", "gold") else px[2] > px[0])
        print(f"  swatch {name} {rgb} -> {tuple(px)} (want {want}) "
              f"{'OK' if ok else 'CHANNEL SWAP — LUT ORDER WRONG'}")
    # white stays near-white
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                    "-i", "color=c=white:s=64x64:d=0.1",
                    "-vf", f"lut3d=file={lut}", "-frames:v", "1",
                    "/tmp/m6/white-check.png"],
                   check=True)
    wht = np.asarray(Image.open("/tmp/m6/white-check.png").convert("RGB"))
    print(f"  pure white -> mean {wht.mean():.1f} (must be ~255)")


def main():
    ap = argparse.ArgumentParser(prog="grade")
    ap.add_argument("--size", type=int, default=SIZE)
    ap.add_argument("--out", default=None)
    ap.add_argument("--verify", default=None, help="frame PNG to grade-check")
    args = ap.parse_args()
    out = args.out or os.path.join(STUDIO, "assets", "grade", "workgent.cube")
    lut = build_lut(args.size)
    # sanity: black maps to black, white maps to near-white
    assert np.allclose(lut[0, 0, 0], 0.0), "LUT must map black to black"
    assert lut[-1, -1, -1].mean() > 0.95, "LUT must keep white near-white"
    write_cube(lut, out)
    print(f"GRADE LUT -> {out} ({args.size}^3, "
          f"{os.path.getsize(out)} bytes)")
    if args.verify:
        verify(args.verify)
    return 0


if __name__ == "__main__":
    sys.exit(main())
