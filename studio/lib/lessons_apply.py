#!/usr/bin/env python3
"""M7 — measured lessons, applied deterministically to a director plan.

The director already reads lessons.json into its prompt (lib/director.py),
but a prompt mention is not proof that a lesson changed a decision. This
module applies the lesson-derived rules AFTER the draft and records every
change as (lesson, before, after, reason) — the before/after IS the
evidence that learning happened. A rule only fires when it changes
something; a plan that already follows a lesson records nothing for it.

Rules (each tied to a real measured lesson in styles/workgent/lessons.json):
  L1 absolution-dip — lesson black-at-scene-boundary-is-a-fade + style
     file §6 (dip into the absolution beat): the boundary INTO the
     scene named "absolution" must be dip 0.5. If the draft chose
     anything else there, it is overridden and the override is recorded.
  L2 hf-endcard — lesson hf-endcard-costs-32s + M5 fix F (the HF endcard
     renders brighter and drifts from the approved v4 ffmpeg end card):
     a Demo Diary plan must NOT declare an HF endcard. If the draft
     asked for one, it is removed and recorded.
  L3 transcribe-small — lesson whisper-small-strict-windows: the
     production block records transcribe_model "small" (the blueprint
     default is "base").
  L4 timings-script-words — lesson whisper-no-bengali-script: the
     production block records timings "script-words-retimed, never
     Whisper text" (subtitles come from script words re-timed).
  L5 draft-first — lesson draft-warm-cache-6s: the production block
     records iterate "draft-first-then-final" (render final once).

Honest limit: these rules encode lessons from RENDER measurements
(times, QC, frame checks). There is no real audience-performance data
yet (the first Reel was posted today; no view/comment data collected),
so no rule here claims to learn from views — that starts only once real
performance data exists (see docs/m7-notes.md).
"""
import json
import os

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _app(lesson, before, after, reason):
    return {"lesson": lesson, "before": before, "after": after,
            "reason": reason}


def apply_to_plan(plan):
    """Apply L1-L5 to a full director plan (plan.json dict). Returns the
    list of applications (also stored as plan["lesson_applications"])."""
    apps = []
    cuts = plan.setdefault("cuts", {})
    trans = cuts.setdefault("transitions", [])
    # --- L1: dip into the absolution beat ---
    abs_n = None
    for sc in plan.get("scenes", []):
        if "absolution" in (sc.get("name") or "").lower():
            abs_n = sc["n"]
            break
    if abs_n and abs_n > 1:
        key = f"{abs_n - 1}-{abs_n}"
        cur = next((t for t in trans if t.get("boundary") == key), None)
        if cur is None:
            trans.append({"boundary": key, "type": "dip", "duration": 0.5,
                          "why": "dip into the absolution stillness (style file §6)",
                          "lesson": "black-at-scene-boundary-is-a-fade"})
            apps.append(_app("black-at-scene-boundary-is-a-fade",
                             "no transition declared",
                             "dip 0.5 at " + key,
                             "style §6: dip-to-black into the absolution beat; "
                             "black at a boundary is an intentional fade, and "
                             "the absolution beat is a stillness beat"))
        elif cur.get("type") != "dip":
            before = f"{cur.get('type')} {cur.get('duration')}"
            cur["type"] = "dip"
            cur["duration"] = 0.5
            cur["lesson"] = "black-at-scene-boundary-is-a-fade"
            cur["why"] = (cur.get("why", "") +
                          " [lesson override: dip — the absolution beat "
                          "needs stillness, not motion]").strip()
            apps.append(_app("black-at-scene-boundary-is-a-fade",
                             f"{before} at {key}",
                             "dip 0.5 at " + key,
                             "the draft's transition fought the absolution "
                             "stillness; the lesson + style §6 require a dip"))
    # --- L2: no HF endcard for Demo Diary ---
    if plan.get("hf_endcard"):
        plan["hf_endcard"] = False
        apps.append(_app("hf-endcard-costs-32s",
                         "HF endcard declared",
                         "ffmpeg end card (approved v4 look)",
                         "HF endcard costs ~32s and renders brighter than "
                         "the approved v4 end card (M5 fix F) — declare it "
                         "only when the motion is worth it"))
    # --- L3-L5: production block ---
    prod = plan.setdefault("production", {})
    rules = [
        ("transcribe_model", "small", "whisper-small-strict-windows",
         "Whisper small + strict scene windows: caption timing mean diff "
         "0.22s (base/tiny were 0.43-1.02s)"),
        ("timings", "script-words-retimed", "whisper-no-bengali-script",
         "no Whisper model emits Bengali script — subtitles/captions come "
         "from script words re-timed, never from Whisper text"),
        ("iterate", "draft-first-then-final", "draft-warm-cache-6s",
         "draft warm-cache render is 6s vs final cold 85s — iterate in "
         "draft, render final once"),
    ]
    for key, val, lesson, reason in rules:
        before = prod.get(key)
        if before != val:
            apps.append(_app(lesson,
                             before if before else "unset (blueprint default)",
                             val, reason))
            prod[key] = val
    plan["lesson_applications"] = apps
    return apps


def apply_to_cuts(cuts, scenes):
    """Apply the cut-level rules (L1 only — L2-L5 are plan/production
    level) to a cuts dict for an EXISTING script. `scenes` is the
    blueprint-parsed scene list (with names). Returns applications."""
    apps = []
    trans = cuts.setdefault("transitions", [])
    abs_n = None
    for sc in scenes:
        if "absolution" in (sc.get("name") or "").lower():
            abs_n = sc["n"]
            break
    if abs_n and abs_n > 1:
        key = f"{abs_n - 1}-{abs_n}"
        cur = next((t for t in trans if t.get("boundary") == key), None)
        if cur is None:
            trans.append({"boundary": key, "type": "dip", "duration": 0.5,
                          "why": "dip into the absolution stillness (style file §6)",
                          "lesson": "black-at-scene-boundary-is-a-fade"})
            apps.append(_app("black-at-scene-boundary-is-a-fade",
                             "no transition declared",
                             "dip 0.5 at " + key,
                             "style §6: dip-to-black into the absolution beat"))
        elif cur.get("type") != "dip":
            before = f"{cur.get('type')} {cur.get('duration')}"
            cur["type"] = "dip"
            cur["duration"] = 0.5
            cur["lesson"] = "black-at-scene-boundary-is-a-fade"
            cur["why"] = (cur.get("why", "") +
                          " [lesson override: dip — the absolution beat "
                          "needs stillness, not motion]").strip()
            apps.append(_app("black-at-scene-boundary-is-a-fade",
                             f"{before} at {key}",
                             "dip 0.5 at " + key,
                             "the draft's transition fought the absolution "
                             "stillness; the lesson + style §6 require a dip"))
    cuts["lesson_applications"] = apps
    return apps
