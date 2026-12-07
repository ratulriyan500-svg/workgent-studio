#!/usr/bin/env python3
"""M4 re-timing probe builder — applies a director plan's scene windows to
a copy of the pilot project, so the engine's plan->window re-timing can be
measured.

What it does (and does NOT do):
  * Takes the pilot (demo-diary-ep1: real media, real narration, real
    caption words) and rebuilds its project.json with the plan's scene
    windows (here: the throwaway flower-shop plan).
  * Remaps every caption word and SFX event proportionally WITHIN its own
    scene: new_abs = plan_start + (old_abs - v4_start) * scale. Words
    stay inside their scene and keep their relative pacing — this is a
    PROBE-ONLY remap so the render stays complete and viewable. It is
    NOT a production technique: for a real directed video the narration
    is TTS'd for the plan's windows and Whisper aligns the words inside
    them (studio produce path); the engine then only has to scale its
    choreography, which is what this probe measures.
  * Copies the pilot's assets (no out/, no .cache) into the probe dir.

The probe proves two things:
  (a) scene durations in the render equal the plan windows (ffprobe);
  (b) the choreography follows the windows — compare the probe render
      (new engine) against the same probe rendered with
      STUDIO_NO_RETIME=1 (old engine): bubbles/rows/ring/CTA land at
      scaled times in (a) and are cut off or bunched in (b).

Usage:
  python3 lib/make_retime_probe.py --pilot projects/demo-diary-ep1 \
      --plan directed/throwaway-flower-shop/plan.json \
      --out projects/m4-retime-probe
"""
import argparse
import json
import os
import shutil
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))
from engine import V4_SCENES  # noqa: E402

# Which engine scene renders each caption id (mirrors lib/engine.py's
# hardcoded per-scene caption calls). cap6b is split: idx 0-2 in scene 3,
# idx 3-5 in scene 4.
CAPTION_SCENE = {
    "cap1": 1, "cap2": 1, "cap3": 1,
    "cap4": 2, "cap5": 2,
    "cap6a": 3, "cap6b": 3,
    "cap7a": 5, "cap7b": 5, "cap8": 5,
    "cap9": 6,
    "cap10": 7, "cap11": 7, "brand1": 7, "brand2": 7,
}


def main():
    ap = argparse.ArgumentParser(prog="make_retime_probe")
    ap.add_argument("--pilot", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    pilot = os.path.abspath(args.pilot)
    out = os.path.abspath(args.out)
    proj = json.load(open(os.path.join(pilot, "project.json"), encoding="utf-8"))
    plan = json.load(open(args.plan, encoding="utf-8"))
    plan_scenes = {int(s["n"]): (float(s["start"]), float(s["end"]))
                   for s in plan["scenes"]}
    assert sorted(plan_scenes) == [1, 2, 3, 4, 5, 6, 7], "plan must have 7 scenes"
    scales = {n: (plan_scenes[n][1] - plan_scenes[n][0]) / (V4_SCENES[n][1] - V4_SCENES[n][0])
              for n in range(1, 8)}
    delay = float(proj.get("narration_delay_s", 0.6))
    warnings = []

    def remap_time(n, abs_t):
        v0, _ = V4_SCENES[n]
        p0, _ = plan_scenes[n]
        return p0 + (abs_t - v0) * scales[n]

    # --- captions: remap word timings within their own scene ---
    for cid, cap in proj["captions"].items():
        if "timings" not in cap:
            continue
        scene = CAPTION_SCENE.get(cid)
        if scene is None:
            warnings.append(f"caption {cid} has no engine scene — timings left as-is")
            continue
        new_timings = []
        for idx, (st, en) in enumerate(cap["timings"]):
            n = 4 if (cid == "cap6b" and idx >= 3) else scene
            ns = round(remap_time(n, st + delay) - delay, 2)
            ne = round(remap_time(n, en + delay) - delay, 2)
            p0, p1 = plan_scenes[n]
            if ns + delay < p0 - 0.01 or ne + delay > p1 + 0.01:
                warnings.append(f"caption {cid} word {idx} remapped to "
                                f"{ns + delay:.2f}-{ne + delay:.2f}s, outside "
                                f"plan scene {n} ({p0:.2f}-{p1:.2f})")
            new_timings.append([ns, ne])
        cap["timings"] = new_timings

    # --- SFX: remap by the v4 scene containing each event ---
    new_sfx = []
    for fname, t, v in proj.get("sfx_events", []):
        n = next((k for k, (a, b) in V4_SCENES.items() if a <= t < b), 7)
        new_sfx.append([fname, round(remap_time(n, t), 2), v])
    new_sfx.sort(key=lambda e: e[1])
    proj["sfx_events"] = new_sfx

    proj["scenes"] = {str(n): [plan_scenes[n][0], plan_scenes[n][1]]
                      for n in range(1, 8)}
    proj["name"] = os.path.basename(out.rstrip("/"))
    proj["plan_source"] = {
        "plan": os.path.relpath(os.path.abspath(args.plan), STUDIO),
        "note": ("TIMING PROBE ONLY — pilot media/narration with the plan's "
                 "scene windows; caption/SFX times remapped proportionally "
                 "within each scene (probe-only, see make_retime_probe.py). "
                 "Not a real video: narration speaks the v4 words at v4 "
                 "times while captions follow the remapped times."),
        "scales": {str(n): round(s, 3) for n, s in scales.items()},
    }
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    shutil.copytree(os.path.join(pilot, "assets"), os.path.join(out, "assets"))
    json.dump(proj, open(os.path.join(out, "project.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("PROBE   ", out)
    print("SCALES  ", {n: round(s, 3) for n, s in scales.items()})
    print("SCENES  v4 -> plan:")
    for n in range(1, 8):
        print(f"  {n}. {V4_SCENES[n][0]:.2f}-{V4_SCENES[n][1]:.2f} "
              f"-> {plan_scenes[n][0]:.2f}-{plan_scenes[n][1]:.2f}  (x{scales[n]:.3f})")
    print("WARNINGS:", warnings or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
