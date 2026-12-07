#!/usr/bin/env python3
"""Studio learning loop — metrics -> style-file lessons (M3, L4 seed).

Reads every project's run reports (build-report-*.json, produce-report.json,
concat-report-*.json) and extracts MEASURED facts, then appends new lessons
to styles/workgent/lessons.md + lessons.json (deduplicated by lesson id).
The director (lib/director.py) reads lessons.json into every plan prompt,
so what the renders prove flows back into the next plan.

A lesson is only recorded from a measurement — never from an opinion.
Seed lessons (M1/M2, with their measurements) live in lessons.md already;
this command maintains the file from then on.

Usage:
  python3 lib/learn.py [--seed]
  studio learn [--seed]
"""
import argparse
import glob
import json
import os
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LESSONS_MD = os.path.join(STUDIO, "styles", "workgent", "lessons.md")
LESSONS_JSON = os.path.join(STUDIO, "styles", "workgent", "lessons.json")

SEED = [
    {"id": "whisper-small-strict-windows",
     "date": "2026-12-07", "source": "M2 blueprint diff",
     "text": "Whisper small + strict scene windows: caption timing mean diff "
             "0.22s vs the hand-tuned pilot (base/tiny were 0.43-1.02s). Use "
             "small for narration timing; never global-order alignment (it "
             "drifts ~2s by the last scene).",
     "measurement": "mean abs diff 0.22s over 67 words, small + strict windows"},
    {"id": "whisper-no-bengali-script",
     "date": "2026-12-07", "source": "M2 whisper notes",
     "text": "No Whisper model emits Bengali script (tiny Romanized, base "
             "Arabic/Urdu, small Devanagari) even with language='bn'. "
             "Subtitles must come from script words re-timed — never from "
             "Whisper text.",
     "measurement": "3 models tested on the 25.4s Bengali narration"},
    {"id": "draft-warm-cache-6s",
     "date": "2026-12-07", "source": "M1 speed table",
     "text": "Draft warm-cache render is 6s vs final cold 85s (same video). "
             "Iterate in draft; render final once.",
     "measurement": "draft warm 6s, final cold 85s, v4 baseline 269s"},
    {"id": "hf-endcard-costs-32s",
     "date": "2026-12-07", "source": "M2 HF notes",
     "text": "A HyperFrames endcard costs ~32s to render (56s total with "
             "check) — declare hf_scenes only when the motion is worth it; "
             "the spec-hash cache is what keeps re-renders fast.",
     "measurement": "endcard 4.88s, check PASS, render 32.1s"},
    {"id": "black-at-scene-boundary-is-a-fade",
     "date": "2026-12-07", "source": "M1/M2 QC",
     "text": "Black up to 0.35s at a scene boundary is an intentional fade, "
             "not a QC failure — the approved v4 itself has black 7.17-7.43s "
             "at the scene 1->2 cut.",
     "measurement": "v4 QC frames t7.17-7.43 black by design"},
]


def load_lessons():
    if os.path.exists(LESSONS_JSON):
        try:
            return json.load(open(LESSONS_JSON, encoding="utf-8")).get("lessons", [])
        except Exception:
            return []
    return []


def save_lessons(lessons):
    os.makedirs(os.path.dirname(LESSONS_MD), exist_ok=True)
    with open(LESSONS_MD, "w", encoding="utf-8") as fh:
        fh.write("# WorkGent style lessons — learned from measured results\n\n")
        fh.write("Every entry below comes from a measurement (a render, a QC "
                 "report, a critic score), never from an opinion. The director "
                 "reads this file into every plan prompt.\n\n")
        for ls in lessons:
            fh.write(f"## {ls['id']} ({ls['date']}, {ls['source']})\n\n")
            fh.write(f"{ls['text']}\n\n")
            fh.write(f"Measurement: {ls['measurement']}\n\n")
    json.dump({"lessons": lessons},
              open(LESSONS_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def scan_reports():
    """Extract measured facts from run reports. Returns new lesson dicts."""
    new = []
    for path in sorted(glob.glob(os.path.join(STUDIO, "projects", "*",
                                              "out", "build-report-*.json")) +
                       glob.glob(os.path.join(STUDIO, "projects", "*",
                                              "produce-report.json"))):
        try:
            rep = json.load(open(path, encoding="utf-8"))
        except Exception:
            continue
        proj = rep.get("project", "?")
        if "timings" in rep and rep["timings"].get("total_seconds") is not None:
            secs = rep["timings"]["total_seconds"]
            cached = sum(1 for s in rep["timings"].get("scenes", {}).values()
                         if s.get("cached"))
            qcpass = rep.get("qc", {}).get("pass")
            new.append({
                "id": f"render-{proj}-{os.path.basename(path).split('.')[0]}",
                "date": "2026-12-07", "source": os.path.relpath(path, STUDIO),
                "text": f"Render of {proj}: {secs}s total, {cached}/7 scenes "
                        f"cached, QC {'PASS' if qcpass else 'FAIL'}.",
                "measurement": f"total_seconds={secs}, cached={cached}/7, "
                               f"qc_pass={qcpass}"})
        if "steps" in rep:  # produce report
            secs = rep.get("seconds")
            fresh = len(rep.get("fresh", []))
            src = len(rep.get("source_footage", []))
            new.append({
                "id": f"produce-{proj}",
                "date": "2026-12-07", "source": os.path.relpath(path, STUDIO),
                "text": f"Full produce of {proj}: {secs}s script-to-video, "
                        f"{fresh} assets generated fresh, {src} source-footage "
                        f"inputs (Flow clip + v2 art).",
                "measurement": f"produce_seconds={secs}, fresh={fresh}, source={src}"})
    return new


def main():
    ap = argparse.ArgumentParser(prog="studio learn")
    ap.add_argument("--seed", action="store_true",
                    help="write the M1/M2 seed lessons (first run only)")
    args = ap.parse_args()
    lessons = load_lessons()
    have = {x["id"] for x in lessons}
    added = []
    if args.seed:
        for ls in SEED:
            if ls["id"] not in have:
                lessons.append(ls)
                added.append(ls["id"])
                have.add(ls["id"])
    for ls in scan_reports():
        if ls["id"] not in have:
            lessons.append(ls)
            added.append(ls["id"])
            have.add(ls["id"])
    save_lessons(lessons)
    print(f"LESSONS {len(lessons)} total, {len(added)} added: {added or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
