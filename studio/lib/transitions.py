#!/usr/bin/env python3
"""M6 Pro Finish — transitions.

Two sync-safe transition techniques (no overlap, so narration/caption
timing never moves — the total duration is preserved exactly):

1. dip: fade-out at the end of the outgoing scene + fade-in at the
   start of the incoming scene. Premiere's "Dip to Black", driven by
   project.json "transitions": {"1-2": {"type": "dip", "duration": 0.5}}.

2. curtain: a deep-green panel with a gold leading edge sweeps across
   the frame, centred on the cut (half in the outgoing scene, half in
   the incoming one). The panel position is one continuous function of
   GLOBAL time, so the two halves join seamlessly across the cut.
   {"6-7": {"type": "curtain", "duration": 0.4}}

3. zoom (M7): a punch cut — the outgoing scene scales up 1.00 -> 1.12
   over the last half-duration (cap 0.35 s) and the incoming scene
   settles 1.12 -> 1.00 over the first half-duration. The whole
   composited frame punches, like a camera punch-in at the cut.
   {"5-6": {"type": "zoom", "duration": 0.5}}

4. flash (M7): a solid gold frame flashes at the cut — the outgoing
   scene fades gold IN over the last min(half, 0.25) s, the incoming
   scene fades it OUT over the first min(half, 0.25) s, meeting at
   full gold exactly at the cut. {"3-4": {"type": "flash", "duration": 0.5}}

5. cut: an explicit hard cut — no effect at all. The director declares
   it deliberately (with a reason) instead of leaving the boundary
   blank, so "cut" is a choice, not an omission.

Unknown types are dropped by parse() with a warning — the engine never
renders a transition it does not know.

The panel PNG is a studio asset (assets/brand/curtain-panel.png,
1080x1920, deep green #06110C with a 12 px gold #C9A24B stripe on its
LEFT edge — the leading edge as it sweeps left). The flash PNG is
assets/brand/flash-gold.png (solid gold #C9A24B, 1080x1920).

Usage:
  python3 lib/transitions.py --gen-panel   # (re)generate the panel asset
"""
import argparse
import os

from PIL import Image, ImageDraw

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1920
PANEL_COLOR = (6, 17, 12)      # #06110C darker sky
GOLD = (201, 162, 75)          # #C9A24B
STRIPE = 12

# M7: the transition vocabulary the director may choose from. "cut" is
# an explicit hard cut. Anything else is dropped by parse() (with a
# warning) — the engine never renders a transition it does not know.
KNOWN_TYPES = {"dip", "curtain", "zoom", "flash", "cut"}


def gen_panel(path=None):
    path = path or os.path.join(STUDIO, "assets", "brand", "curtain-panel.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img = Image.new("RGB", (W, H), PANEL_COLOR)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, STRIPE - 1, H - 1], fill=GOLD)
    img.save(path)
    print("wrote", path)
    return path


def gen_flash(path=None):
    """M7: solid gold frame for the flash transition."""
    path = path or os.path.join(STUDIO, "assets", "brand", "flash-gold.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", (W, H), GOLD).save(path)
    print("wrote", path)
    return path


def parse(spec):
    """project.json "transitions" -> per-scene in/out table.

    spec: {"1-2": {"type": "dip", "duration": 0.5}, ...}
    returns: {scene_n: {"in": (type, seconds), "out": (type, seconds)}}
    The duration is SPLIT across the cut: half in the outgoing scene,
    half in the incoming one.
    Unknown types are dropped with a warning (never rendered).
    """
    table = {}
    for key, val in (spec or {}).items():
        try:
            a, b = [int(x) for x in key.split("-")]
            typ = val.get("type", "dip")
            dur = float(val.get("duration", 0.4))
        except Exception:
            continue
        if typ not in KNOWN_TYPES:
            print(f"TRANSITION WARNING: unknown type {typ!r} at {key} — dropped")
            continue
        table.setdefault(a, {})["out"] = (typ, dur / 2.0)
        table.setdefault(b, {})["in"] = (typ, dur / 2.0)
    return table


def zoom_z(dur, in_half, out_half):
    """M7: punch-zoom scale factor z(t) for one scene (scene-local t).
    1.12 -> 1.00 over the first min(in_half, 0.35) s (the scene settles
    in from a punch), 1.00 -> 1.12 over the last min(out_half, 0.35) s
    (the scene punches out into the cut), 1.00 in between. Both ends
    smoothstep, so the punch decelerates instead of stopping dead."""
    ih = min(in_half, 0.35) if in_half else 0.0
    oh = min(out_half, 0.35) if out_half else 0.0
    zin = zout = None
    if ih:
        u = f"clip(t/{ih:.2f},0,1)"
        zin = f"(1.12-0.12*({u}*{u}*(3-2*{u})))"
    if oh:
        u = f"clip((t-{dur - oh:.2f})/{oh:.2f},0,1)"
        zout = f"(1+0.12*({u}*{u}*(3-2*{u})))"
    if zin and zout:
        return f"if(lt(t,{ih:.2f}),{zin},if(gt(t,{dur - oh:.2f}),{zout},1))"
    if zin:
        return f"if(lt(t,{ih:.2f}),{zin},1)"
    return f"if(gt(t,{dur - oh:.2f}),{zout},1)"


def curtain_x(W_px, boundary, t_global, dur):
    """Panel left-edge x (in final-canvas pixels) at global time t_global
    for a curtain centred on `boundary` with total duration `dur`.
    The panel is W_px wide: at t = boundary - dur/2 it sits just
    off-frame right (x = W_px); at the cut it exactly covers the frame
    (x = 0, gold stripe on the frame's left edge); at
    t = boundary + dur/2 it is just off-frame left (x = -W_px).
    The formula is identical on both sides of the cut, so the motion
    is continuous across the scene boundary."""
    p = (t_global - (boundary - dur / 2.0)) / dur
    return W_px - 2 * W_px * p


def main():
    ap = argparse.ArgumentParser(prog="transitions")
    ap.add_argument("--gen-panel", action="store_true")
    ap.add_argument("--gen-flash", action="store_true",
                    help="generate the solid-gold flash frame (M7)")
    args = ap.parse_args()
    if args.gen_panel:
        gen_panel()
    if args.gen_flash:
        gen_flash()
    return 0


if __name__ == "__main__":
    main()
