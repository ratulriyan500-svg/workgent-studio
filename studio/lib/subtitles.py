#!/usr/bin/env python3
"""Studio subtitles — publishable Bengali subtitles from the SCRIPT's own
words, re-timed with Whisper's word timings.

Why this exists (M2 finding): no Whisper model emits Bengali script for
this narration (tiny -> Romanized, base -> Arabic/Urdu, small -> Devanagari)
even with language="bn" forced. Whisper's phonetics and word boundaries
are right, so its TIMINGS are usable — but its TEXT is not. The blueprint
already re-times the script's Bengali caption words to Whisper timings;
subtitles are the same mechanism as an output track.

Cues = one per SPOKEN caption line in project.json (kind == "spoken":
timed captions use their word timings). `at` captions (brand1/brand2 —
staged end-card text that appears WHILE other lines are spoken) and
static lines (disclaimer/URL — persistent on-screen text, not speech)
are excluded; including them would create overlapping cues. For
project.json files written before the "kind" flag existed, the legacy
fallback skips ids starting with brand/disc/url.

Bengali shaping: the .srt/.vtt text is plain UTF-8 Bengali (players shape
it); the proof sheet is rendered through headless Chrome (same path as
caption PNGs) so shaping can be eyeballed — never ffmpeg drawtext.

Usage:
  python3 lib/subtitles.py <project-dir> [--out-dir DIR]
  studio subtitles <project-dir>
Outputs: subtitles.bn.srt, subtitles.bn.vtt, subtitles-cues.json,
subtitle-proof.png (via lib/subtitle_proof.mjs).
"""
import argparse
import json
import os
import subprocess
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fmt_srt(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_vtt(t):
    ms = int(round(t * 1000))
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{m:02d}:{s:02d}.{ms:03d}"


def build(project_dir, out_dir=None):
    proj = json.load(open(os.path.join(project_dir, "project.json"),
                          encoding="utf-8"))
    delay = float(proj.get("narration_delay_s", 0.6))
    out_dir = out_dir or os.path.join(project_dir, "out")
    os.makedirs(out_dir, exist_ok=True)
    cues, skipped = [], []
    for cid, cap in proj["captions"].items():
        kind = cap.get("kind")
        if kind is None:
            # legacy project.json (pre-kind): brand/disc/url are not speech
            kind = "at" if cid.startswith(("brand", "disc", "url")) else "spoken"
        if kind != "spoken":
            skipped.append((cid, f"kind={kind} (not spoken)"))
            continue
        text = " ".join(w["t"] for w in cap["words"])
        if "timings" in cap:
            start = cap["timings"][0][0] + delay
            end = cap["timings"][-1][1] + delay
        else:
            skipped.append((cid, "no timings"))
            continue
        cues.append({"id": cid, "start": round(start, 3), "end": round(end, 3),
                     "text": text,
                     "words": [{"t": w["t"], "g": w["g"]} for w in cap["words"]]})
    cues.sort(key=lambda c: c["start"])
    # --- verification ---
    problems = []
    for a, b in zip(cues, cues[1:]):
        if b["start"] < a["end"] - 0.01:
            problems.append(f"cue overlap: {a['id']} ends {a['end']:.2f}, "
                            f"{b['id']} starts {b['start']:.2f}")
    for c in cues:
        if c["end"] <= c["start"]:
            problems.append(f"cue {c['id']} has non-positive duration")
        if len(c["text"]) > 90:
            problems.append(f"cue {c['id']} too long ({len(c['text'])} chars)")
    # word check: every cue's words must be script words (they come from
    # project.json, which came from the script — this guards against a
    # Whisper-text leak, which would show up as non-Bengali script).
    import re
    bn = re.compile(r"[\u0980-\u09FF]")
    for c in cues:
        pure = c["text"].replace("—", "").replace("-", "")
        letters = [ch for ch in pure if ch.isalpha()]
        if letters and not any(bn.match(ch) for ch in letters):
            problems.append(f"cue {c['id']} has no Bengali letters: {c['text']!r}")
    base = os.path.join(out_dir, "subtitles.bn")
    with open(base + ".srt", "w", encoding="utf-8") as fh:
        for i, c in enumerate(cues, 1):
            fh.write(f"{i}\n{fmt_srt(c['start'])} --> {fmt_srt(c['end'])}\n"
                     f"{c['text']}\n\n")
    with open(base + ".vtt", "w", encoding="utf-8") as fh:
        fh.write("WEBVTT\n\n")
        for c in cues:
            fh.write(f"{fmt_vtt(c['start'])} --> {fmt_vtt(c['end'])}\n"
                     f"{c['text']}\n\n")
    json.dump(cues, open(os.path.join(out_dir, "subtitles-cues.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)
    # --- proof sheet (browser-rendered, same shaping path as captions) ---
    proof = os.path.join(out_dir, "subtitle-proof.png")
    r = subprocess.run(["node", os.path.join(STUDIO, "lib", "subtitle_proof.mjs"),
                        "--cues", os.path.join(out_dir, "subtitles-cues.json"),
                        "--out", proof], capture_output=True, text=True)
    if r.returncode != 0:
        print("PROOF SHEET FAILED:", r.stdout[-1000:], r.stderr[-1000:])
        proof = None
    rep = {"cues": len(cues), "skipped": skipped, "problems": problems,
           "files": [base + ".srt", base + ".vtt",
                     os.path.join(out_dir, "subtitles-cues.json")],
           "proof": proof,
           "first_cue": cues[0] if cues else None,
           "last_cue": cues[-1] if cues else None}
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return rep


def main():
    ap = argparse.ArgumentParser(prog="studio subtitles")
    ap.add_argument("project")
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()
    rep = build(args.project, args.out_dir)
    sys.exit(0 if not rep["problems"] else 2)


if __name__ == "__main__":
    main()
