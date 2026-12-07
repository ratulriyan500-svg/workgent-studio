#!/usr/bin/env python3
"""studio produce — one command: script.md -> finished video, everything
generated fresh.

Pipeline (each step timed and recorded in produce-report.json):
  1. stage source footage (provenance: "source" — the Flow clip and the
     v2 bubble/fbmock/ring art; these are INPUTS, not pipeline outputs,
     and are copied from their canonical locations, never from another
     studio project)
  2. narration: TTS (Measured Clock voice, the approved narration voice)
     from the script's narration lines, speed-adjusted to fit the script
     — OR the script's `narration_pin` (approved audio reused, TTS
     skipped; M5 fix A)
  3. Whisper transcribe (small) -> word timings, with the M5
     determinism gate (two-model cross-check + <60% word-count reject)
     — OR skipped entirely when the script declares `timings_pin`
     (approved timings reused; M5 fix A)
  4. live site capture -> fresh scroll video (seg_scroll)
  5. fresh segment recordings (tap / COD / reviews) from the live site
  6. v4 per-project assets (fbmock rows, logo line, split cards, ring)
  7. blueprint -> project.json (script + real timings)
  8. caption PNGs + boxes.json (browser) + pills/ubars (PIL)
  9. render + QC (the existing studio render path)
 10. Bengali subtitles (.srt/.vtt) from script words + Whisper timings

Provenance rule: nothing is copied from projects/demo-diary-ep1 or
projects/m2-e2e. Anything that cannot be generated fresh (the Flow clip —
it comes from Ratul's Flow account; the v2 source art) is listed as
"source footage" with its canonical path, so the fresh-vs-source split is
auditable in produce-report.json.

Usage:
  python3 lib/produce.py scripts/video1.script.md --project-dir projects/m3-e2e
      [--mode final|draft] [--skip-capture] [--skip-segments]
  studio produce <script.md> --project-dir <dir> [same options]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))
FILES = os.path.dirname(STUDIO)  # ~/workspace/goals/f-commerce-website-clients/files
WORK = os.path.join(FILES, "produced", "work")
V2 = os.path.join(WORK, "v2")

import blueprint as bpmod  # noqa: E402

TTS = "/opt/hatch/bin/tts"
VOICE = "avocado_v2:vdc_6534"  # Measured Clock — the approved narration voice


def run(cmd, timeout=600, input_text=None):
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                       input=input_text)
    return r, round(time.time() - t0, 1)


def ffprobe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(prog="studio produce")
    ap.add_argument("script")
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--mode", choices=["final", "draft"], default="final")
    ap.add_argument("--skip-capture", action="store_true",
                    help="skip fresh live capture; use source recordings")
    ap.add_argument("--skip-segments", action="store_true",
                    help="skip fresh segment recordings; use source clips")
    ap.add_argument("--transcribe-model", default="small")
    args = ap.parse_args()

    script = os.path.abspath(args.script)
    proj_dir = os.path.abspath(args.project_dir)
    assets = os.path.join(proj_dir, "assets")
    os.makedirs(assets, exist_ok=True)
    t_start = time.time()
    steps, provenance = [], {}

    def step(name, fn):
        t0 = time.time()
        print(f"== {name} ...", flush=True)
        try:
            out = fn()
        except Exception as e:
            # A failed step must not lose the record: write a partial
            # produce-report with the steps completed so far, then fail.
            partial = {"project": meta.get("name"), "script": script,
                       "mode": args.mode, "status": "failed",
                       "failed_step": name, "error": str(e),
                       "seconds": round(time.time() - t_start, 1),
                       "steps": steps, "provenance": provenance,
                       "fresh": sorted(k for k, v in provenance.items()
                                       if v["kind"] == "generated-fresh"),
                       "pinned": sorted(k for k, v in provenance.items()
                                        if v["kind"] == "pinned-approved"),
                       "source_footage": sorted(
                           k for k, v in provenance.items()
                           if v["kind"] == "source-footage")}
            with open(os.path.join(proj_dir, "produce-report.json"), "w") as fh:
                json.dump(partial, fh, ensure_ascii=False, indent=1)
            raise
        dt = round(time.time() - t0, 1)
        steps.append({"step": name, "seconds": dt, "detail": out})
        print(f"   {dt}s  {out}", flush=True)
        return out

    spec = bpmod.parse_script(script)
    meta = spec["meta"]
    narr_name = os.path.basename(meta.get("narration", "assets/narration.mp3"))
    narr_path = os.path.join(assets, narr_name)
    demo_url = meta.get("demo_url", "")
    total = float(meta.get("total", spec["scenes"][-1]["end"]))
    delay = float(meta.get("narration_delay_s", 0.6))
    # M5 fix A: a script may pin the approved narration + timings.
    # narration_pin: absolute path to the approved narration audio
    # (TTS skipped — fresh TTS re-renders at a different speed each run).
    # timings_pin: absolute path to an approved project.json whose
    # caption timings replace Whisper alignment (Whisper skipped).
    # Both are recorded as provenance kind "pinned-approved".
    narration_pin = meta.get("narration_pin", "").strip()
    timings_pin = meta.get("timings_pin", "").strip()
    if narration_pin and not os.path.isabs(narration_pin):
        narration_pin = os.path.abspath(os.path.join(
            os.path.dirname(script), narration_pin))
    if timings_pin and not os.path.isabs(timings_pin):
        timings_pin = os.path.abspath(os.path.join(
            os.path.dirname(script), timings_pin))

    # ---- 1. stage source footage (NOT from any studio project) ----
    def stage():
        srcs = {
            "assets/flow-cut.mp4": os.path.join(FILES, "produced", "flow-hook-1am.mp4"),
            "assets/bubble-1.png": os.path.join(V2, "bubble-1.png"),
            "assets/bubble-2.png": os.path.join(V2, "bubble-2.png"),
            "assets/bubble-3.png": os.path.join(V2, "bubble-3.png"),
            "assets/bubble-4.png": os.path.join(V2, "bubble-4.png"),
        }
        for rel, src in srcs.items():
            if not os.path.exists(src):
                raise RuntimeError(f"source footage missing: {src}")
            shutil.copy2(src, os.path.join(proj_dir, rel))
            provenance[rel] = {"kind": "source-footage", "from": src}
        return f"{len(srcs)} files staged (Flow clip + v2 bubble art)"
    step("stage source footage", stage)

    # ---- 2. narration: TTS from the script's own narration lines ----
    narr_text = " ".join(line for sc in spec["scenes"]
                         for line in sc["narration"])
    if not narr_text.strip():
        raise RuntimeError("script has no narration lines to speak")

    def narrate():
        # M5 fix A: pinned narration — reuse the approved audio file
        # instead of a fresh TTS render (same script + voice renders at
        # 24.3/25.36/26.2 s across runs, so every produce got a
        # different-paced narration).
        if narration_pin:
            if not os.path.exists(narration_pin):
                raise RuntimeError(f"narration pin not found: {narration_pin}")
            shutil.copy2(narration_pin, narr_path)
            dur = ffprobe_duration(narr_path)
            provenance[f"assets/{narr_name}"] = {
                "kind": "pinned-approved",
                "how": f"approved narration file {narration_pin}",
                "note": "TTS skipped — pacing identical to approved v4"}
            return (f"narration PINNED {dur:.1f}s (approved v4 audio) — "
                    f"TTS skipped")
        limit = total - delay - 0.5
        tried = []
        for speed in (100, 108, 115):
            r, dt = run([TTS, "speak", "--voice", VOICE, "--language", "bn",
                         "--speed", str(speed), "--output", narr_path,
                         "--text-stdin"], timeout=300, input_text=narr_text)
            if r.returncode != 0:
                raise RuntimeError(f"TTS failed (speed {speed}): "
                                   f"{(r.stderr or r.stdout)[-500:]}")
            dur = ffprobe_duration(narr_path)
            tried.append({"speed": speed, "seconds": dur, "tts_seconds": dt})
            if dur is None:
                raise RuntimeError("could not measure narration duration")
            if dur <= limit:
                provenance[f"assets/{narr_name}"] = {
                    "kind": "generated-fresh", "how": f"TTS Measured Clock speed {speed}"}
                return f"narration {dur:.1f}s (limit {limit:.1f}s) at speed {speed} " \
                       f"[tried: {tried}]"
        provenance[f"assets/{narr_name}"] = {
            "kind": "generated-fresh",
            "how": f"TTS Measured Clock speed 115 (still {tried[-1]['seconds']:.1f}s, "
                   f"over limit {limit:.1f}s — captions still align, end card may "
                   f"overlap the narration tail)"}
        return f"WARNING narration {tried[-1]['seconds']:.1f}s still over limit " \
               f"{limit:.1f}s after speed retries [tried: {tried}]"
    step("narration (TTS Measured Clock)", narrate)

    # ---- 3. Whisper transcribe (+ M5 determinism gate) ----
    def _whisper_run(model, out_dir):
        venv_py = os.path.join(STUDIO, ".venv", "bin", "python")
        py = venv_py if os.path.exists(venv_py) else sys.executable
        os.makedirs(out_dir, exist_ok=True)
        r, dt = run([py, os.path.join(STUDIO, "lib", "transcribe.py"),
                     narr_path, "--model", model,
                     "--lang", "bn", "--out-dir", out_dir], timeout=900)
        if r.returncode != 0:
            raise RuntimeError(f"transcribe ({model}) failed: "
                               + (r.stderr or r.stdout)[-1000:])
        words = os.path.join(out_dir, os.path.splitext(narr_name)[0] + ".words.json")
        return json.load(open(words, encoding="utf-8")), dt

    def transcribe():
        # M5 fix A: pinned timings — no Whisper run at all.
        if timings_pin:
            if not os.path.exists(timings_pin):
                raise RuntimeError(f"timings pin not found: {timings_pin}")
            return ("transcribe SKIPPED — timings pinned (approved v4 "
                    "actuals, Whisper not run)")
        script_words = len(narr_text.split())
        words, dt = _whisper_run(args.transcribe_model, assets)
        # Word-count gate (M5 fix B, per M4-notes): Whisper sometimes
        # returns a collapsed transcription (11 garbage words once for
        # 58 script words). Reject < 60% coverage and re-run once;
        # still < 60% after the retry = blocked, never shipped.
        if len(words) < 0.6 * script_words:
            words, dt2 = _whisper_run(args.transcribe_model, assets)
            dt += dt2
            if len(words) < 0.6 * script_words:
                raise RuntimeError(
                    f"Whisper word count {len(words)} < 60% of script "
                    f"words {script_words} after retry — transcription "
                    f"rejected, produce BLOCKED")
        # Two-model cross-check (M5 fix B): the same audio transcribed
        # by base vs small disagreed by 0.543 s mean (max 1.98 s) on
        # Bengali — one model's timings are not trustworthy alone.
        check_model = "base" if args.transcribe_model != "base" else "small"
        gate_note = ""
        try:
            check_words, _ = _whisper_run(check_model,
                                          os.path.join(assets, "whisper-check"))
            mean_diff, matched, na, nb = bpmod.word_agreement(words, check_words)
            if mean_diff > 0.25:
                # Re-run the primary model once; keep the run that
                # agrees best with the cross-check model.
                words2, dt2 = _whisper_run(args.transcribe_model, assets)
                dt += dt2
                mean2, _, _, _ = bpmod.word_agreement(words2, check_words)
                first_diff = mean_diff
                if mean2 < mean_diff:
                    words, mean_diff = words2, mean2
                    gate_note = (f" — cross-check {mean_diff:.2f}s after "
                                 f"one re-run (first run {first_diff:.2f}s)")
                else:
                    gate_note = (f" — WARNING Whisper UNSTABLE: two-model "
                                 f"mean diff {mean_diff:.2f}s (> 0.25s) "
                                 f"after retry; timings estimated, manual "
                                 f"QC advised")
            else:
                gate_note = f" — cross-check agreement {mean_diff:.2f}s ({matched} pairs)"
        except RuntimeError as e:
            # Cross-check unavailable (e.g. model OOM): degrade loudly,
            # do not silently claim a checked transcription.
            gate_note = f" — cross-check UNAVAILABLE ({e}); single-model timings"
        words_file = os.path.join(assets, os.path.splitext(narr_name)[0] + ".words.json")
        json.dump(words, open(words_file, "w", encoding="utf-8"), ensure_ascii=False)
        provenance[os.path.relpath(words_file, proj_dir)] = {
            "kind": "generated-fresh",
            "how": f"Whisper {args.transcribe_model}{gate_note}"}
        return f"{len(words)} words timed ({dt}s){gate_note}"
    step("transcribe (Whisper)", transcribe)
    words_path = (None if timings_pin else
                  os.path.join(assets, os.path.splitext(narr_name)[0] + ".words.json"))

    # ---- 4. live capture -> fresh scroll video ----
    def scroll_moves(path):
        """M5 fix C gate: does scroll.mp4 actually move? The site's
        scroll-behavior:smooth used to freeze the rAF scroll drive, so
        the clip was a static hero for 3.6 s. Compares the row-brightness
        profiles of the first and last frames and finds the vertical
        shift that best aligns them: a real scroll shifts content by
        hundreds of px (shift >> 0); a static clip's best shift is ~0
        (the hero carousel rotating does not produce a coherent
        vertical shift). Returns (moves, best_shift_rows_of_240)."""
        from PIL import Image
        dur = ffprobe_duration(path)
        if not dur:
            return False, 0
        profs = []
        for t in (0.2, max(0.3, dur - 0.2)):
            tmp = os.path.join(assets, "_scroll_check.png")
            r = run(["ffmpeg", "-v", "error", "-y", "-ss", str(round(t, 2)),
                     "-i", path, "-frames:v", "1", "-vf", "scale=135:240",
                     tmp], timeout=60)
            if r[0].returncode != 0 or not os.path.exists(tmp):
                return False, 0
            g = Image.open(tmp).convert("L")
            px = list(g.getdata())
            profs.append([sum(px[y * 135:(y + 1) * 135]) / 135.0
                          for y in range(240)])
            os.remove(tmp)
        p0, p1 = profs
        best_err, best_shift = 1e18, 0
        for s in range(-200, 201, 2):
            err, n = 0.0, 0
            for y in range(240):
                y2 = y + s
                if 0 <= y2 < 240:
                    err += abs(p0[y] - p1[y2])
                    n += 1
            err /= max(n, 1)
            if err < best_err:
                best_err, best_shift = err, s
        return abs(best_shift) > 25, best_shift

    def capture():
        if args.skip_capture or not demo_url:
            src = os.path.join(WORK, "seg-2.mp4")
            shutil.copy2(src, os.path.join(assets, "seg-2.mp4"))
            provenance["assets/seg-2.mp4"] = {
                "kind": "source-footage", "from": src,
                "note": "capture skipped" if args.skip_capture else "no demo_url"}
            return "capture skipped — source seg-2.mp4 used"
        scroll_path = os.path.join(assets, "capture", "scroll.mp4")
        # M5 fix G: scroll_end_frac (script meta) bounds the scroll clip
        # to hero -> products-bottom, matching the v4 trim mapping.
        scroll_frac = str(meta.get("scroll_end_frac", "1.0"))
        r, dt = run(["node", os.path.join(STUDIO, "lib", "capture.mjs"),
                     "--url", demo_url, "--out", os.path.join(assets, "capture"),
                     "--scroll-end-frac", scroll_frac],
                    timeout=600)
        moves, shift = (False, 0)
        if r.returncode == 0 and os.path.exists(scroll_path):
            moves, shift = scroll_moves(scroll_path)
            if not moves:
                # One re-run (transient screencast stall), then fall back.
                print("CAPTURE  scroll.mp4 is static (shift 0) — re-running "
                      "capture once", flush=True)
                r, dt2 = run(["node", os.path.join(STUDIO, "lib", "capture.mjs"),
                              "--url", demo_url,
                              "--out", os.path.join(assets, "capture"),
                              "--scroll-end-frac", scroll_frac],
                             timeout=600)
                dt += dt2
                if r.returncode == 0 and os.path.exists(scroll_path):
                    moves, shift = scroll_moves(scroll_path)
        if moves:
            shutil.copy2(scroll_path, os.path.join(assets, "seg-2.mp4"))
            provenance["assets/seg-2.mp4"] = {
                "kind": "generated-fresh", "how": "live capture scroll.mp4",
                "scroll_shift_rows": shift}
            return (f"fresh scroll.mp4 from {demo_url} ({dt}s; scroll "
                    f"shift {shift} rows — moves)")
        src = os.path.join(WORK, "seg-2.mp4")
        shutil.copy2(src, os.path.join(assets, "seg-2.mp4"))
        provenance["assets/seg-2.mp4"] = {
            "kind": "source-footage", "from": src,
            "note": "fresh capture failed or scroll static, fell back"}
        return (f"capture FAILED/static ({(r.stderr or '')[-300:]}) — "
                f"source seg-2.mp4 used")
    step("live capture (scroll)", capture)

    # ---- 5. fresh segment recordings (tap / COD / reviews) ----
    def segments():
        if args.skip_segments or not demo_url:
            srcs = {"seg-6.mp4": "seg-6.mp4", "seg-8a.mp4": "seg-8a.mp4",
                    "seg-7.mp4": "seg-7.mp4"}
            for dst, src in srcs.items():
                shutil.copy2(os.path.join(WORK, src), os.path.join(assets, dst))
                provenance[f"assets/{dst}"] = {
                    "kind": "source-footage", "from": os.path.join(WORK, src),
                    "note": "segments skipped" if args.skip_segments else "no demo_url"}
            return "segments skipped — source clips used"
        r, dt = run(["node", os.path.join(STUDIO, "lib", "capture_segments.mjs"),
                     "--url", demo_url, "--out", os.path.join(assets, "segments")],
                    timeout=600)
        ok = r.returncode == 0 and all(
            os.path.exists(os.path.join(assets, "segments", f))
            for f in ("seg-6.mp4", "seg-8a.mp4", "seg-7.mp4"))
        if not ok:
            for f in ("seg-6.mp4", "seg-8a.mp4", "seg-7.mp4"):
                shutil.copy2(os.path.join(WORK, f), os.path.join(assets, f))
                provenance[f"assets/{f}"] = {
                    "kind": "source-footage", "from": os.path.join(WORK, f),
                    "note": "fresh segment capture failed, fell back"}
            return f"segment capture FAILED ({(r.stderr or '')[-300:]}) — source clips used"
        for f in ("seg-6.mp4", "seg-8a.mp4", "seg-7.mp4"):
            shutil.copy2(os.path.join(assets, "segments", f), os.path.join(assets, f))
            provenance[f"assets/{f}"] = {
                "kind": "generated-fresh", "how": "live segment capture"}
        # M4 honesty: surface per-segment verification — a segment found
        # by scroll-fraction fallback is NOT a verified shot of its
        # section (see lib/capture_segments.mjs). Record it, warn loudly.
        seg_rep = os.path.join(assets, "segments", "segments-report.json")
        verified, unverified = [], []
        if os.path.exists(seg_rep):
            rep = json.load(open(seg_rep, encoding="utf-8"))
            for name, s in rep.get("segments", {}).items():
                (verified if s.get("verified") else unverified).append(
                    f"{name} ({s.get('how')})")
                provenance[f"assets/{s['file']}"]["verified"] = bool(s.get("verified"))
                provenance[f"assets/{s['file']}"]["how"] = s.get("how")
        warn = (f" — WARNING unverified segments: {', '.join(unverified)}"
                if unverified else "")
        return (f"3 fresh segments from {demo_url} ({dt}s); "
                f"verified: {', '.join(verified) or 'none'}{warn}")
    step("segment capture (tap/COD/reviews)", segments)

    # ---- 6. v4 per-project assets ----
    def v4assets():
        cap_top = os.path.join(assets, "capture", "top.png")
        if not os.path.exists(cap_top):
            # capture was skipped: fall back to the m2-e2e-era top shot is
            # NOT allowed (pilot reuse) — use the fbmock as the card source
            # instead and say so.
            cap_top = os.path.join(V2, "fbmock.png")
        # M5 fix D: card-web from the PRODUCTS grid, not the hero.
        # The tap segment's recorded scroll position centres an ORDER NOW
        # button — that viewport IS the products area. Crop it out of
        # the fresh full-page screenshot (device px = CSS px x 2).
        products_crop = None
        seg_rep = os.path.join(assets, "segments", "segments-report.json")
        full_png = os.path.join(assets, "capture", "full.png")
        if os.path.exists(seg_rep) and os.path.exists(full_png):
            rep = json.load(open(seg_rep, encoding="utf-8"))
            tap = rep.get("segments", {}).get("tap", {})
            if tap.get("verified") and tap.get("y"):
                from PIL import Image
                full = Image.open(full_png)
                y0 = int(tap["y"] * 2)
                y1 = min(full.height, y0 + 1920 * 2)
                products_crop = os.path.join(assets, "products-crop.png")
                full.crop((0, y0, full.width, y1)).save(products_crop)
                provenance["assets/products-crop.png"] = {
                    "kind": "generated-fresh",
                    "how": f"crop of fresh full.png at tap scroll y={tap['y']}"}
        cmd = [sys.executable, os.path.join(STUDIO, "lib", "gen_v4_assets.py"),
               "--project", proj_dir,
               "--fbmock-source", os.path.join(V2, "fbmock.png"),
               "--site-top", cap_top,
               "--ring-source", os.path.join(V2, "ring.png"),
               "--fbmock-crop", "800,1600"]
        if products_crop:
            cmd += ["--site-products", products_crop]
        else:
            print("WARNING card-web falls back to top.png (hero) — no "
                  "verified tap position for the products crop", flush=True)
        r, dt = run(cmd, timeout=300)
        if r.returncode != 0:
            raise RuntimeError("gen_v4_assets failed: " + (r.stderr or r.stdout)[-1000:])
        for f in ("fbmock-base.png", "fbrow-1.png", "fbrow-2.png", "fbrow-3.png",
                  "logo-line.png", "card-page.png", "card-web.png"):
            provenance[f"assets/{f}"] = {"kind": "generated-fresh",
                                         "how": "gen_v4_assets.py (PIL)"}
        provenance["assets/ring_anim"] = {"kind": "generated-fresh",
                                          "how": "ffmpeg from ring.png"}
        return "fbmock rows, logo line, split cards, ring_anim"
    step("v4 per-project assets", v4assets)

    # ---- 7. blueprint -> project.json ----
    blueprint_rep = {}
    def blueprint():
        proj, rep = bpmod.build(script, proj_dir, words_path=words_path,
                                transcribe_model=args.transcribe_model,
                                timings_pin=timings_pin or None)
        out = os.path.join(proj_dir, "project.json")
        json.dump(proj, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        how = "blueprint from script + Whisper timings"
        if rep.get("pinned"):
            how = (f"blueprint from script + PINNED timings "
                   f"({len(rep['pinned'])} captions, approved v4 actuals)")
            provenance["project.json"] = {"kind": "pinned-approved", "how": how}
        else:
            provenance["project.json"] = {"kind": "generated-fresh", "how": how}
        blueprint_rep["rep"] = rep
        if rep["problems"]:
            raise RuntimeError("blueprint problems: " + "; ".join(rep["problems"]))
        return (f"{rep['scenes']} scenes, {rep['captions']} captions, "
                f"{rep['sfx_events']} SFX; warnings: {rep['warnings'] or 'none'}")
    step("blueprint", blueprint)
    # M4: TTS speed varies run to run, so Whisper sometimes merges words
    # and the blueprint interpolates the missed ones. One fresh
    # re-render (new TTS audio + new Whisper pass) usually aligns
    # cleanly — retry once instead of shipping estimated timings.
    # Bounded to a single retry; if it still interpolates, the
    # interpolated timings ship and are flagged in the report.
    if blueprint_rep.get("rep", {}).get("align", {}).get("interpolated", 0):
        n = blueprint_rep["rep"]["align"]["interpolated"]
        print(f"BLUEPRINT  {n} words interpolated — one retry with fresh narration",
              flush=True)
        step("narration retry (TTS Measured Clock)", narrate)
        step("transcribe retry (Whisper)", transcribe)
        step("blueprint retry", blueprint)
        if blueprint_rep.get("rep", {}).get("align", {}).get("interpolated", 0):
            provenance["project.json"]["how"] += (
                f" (retry still interpolated "
                f"{blueprint_rep['rep']['align']['interpolated']} words — "
                f"estimated timings, flagged)")

    # ---- 8. caption PNGs + pills ----
    def captions():
        r, dt = run(["node", os.path.join(STUDIO, "lib", "gen_captions.mjs"),
                     "--project", proj_dir, "--out", assets], timeout=600)
        if r.returncode != 0:
            raise RuntimeError("gen_captions failed: " + (r.stderr or r.stdout)[-1000:])
        r, dt2 = run([sys.executable, os.path.join(STUDIO, "lib", "gen_pil.py"),
                      "--project", proj_dir, "--out", assets], timeout=300)
        if r.returncode != 0:
            raise RuntimeError("gen_pil failed: " + (r.stderr or r.stdout)[-1000:])
        n_words = len([f for f in os.listdir(assets) if f.startswith("word-")])
        provenance["assets/boxes.json"] = {"kind": "generated-fresh",
                                           "how": "gen_captions.mjs (browser)"}
        provenance["assets/word-*.png + line-*.png"] = {
            "kind": "generated-fresh", "how": f"gen_captions.mjs ({n_words} word PNGs)"}
        provenance["assets/pill-*.png + ubar-*.png"] = {
            "kind": "generated-fresh", "how": "gen_pil.py"}
        return f"{n_words} word PNGs + boxes.json + pills/ubars"
    step("caption assets", captions)

    # ---- 9. render + QC (existing studio path) ----
    def render():
        r, dt = run([os.path.join(STUDIO, "bin", "studio"), "render", proj_dir,
                     "--mode", args.mode], timeout=1800)
        print(r.stdout[-3000:])
        if r.returncode != 0:
            raise RuntimeError(f"render failed (exit {r.returncode}): "
                               + (r.stderr or r.stdout)[-1500:])
        out = os.path.join(proj_dir, "out", f"{meta.get('name', 'video')}-{args.mode}.mp4")
        provenance[out] = {"kind": "generated-fresh", "how": "studio render + QC"}
        return f"rendered {os.path.basename(out)} ({dt}s)"
    step("render + QC", render)

    # ---- 10. Bengali subtitles ----
    def subtitles():
        r, dt = run([sys.executable, os.path.join(STUDIO, "lib", "subtitles.py"),
                     proj_dir], timeout=300)
        if r.returncode != 0:
            raise RuntimeError("subtitles failed: " + (r.stderr or r.stdout)[-1000:])
        # M4 fix: the old code parsed from the LAST "{" in stdout, which
        # is the last word dict deep inside the report — json.loads
        # then always died with "Extra data". Parse the first complete
        # JSON value from the first "{" instead (tolerates a
        # "PROOF SHEET FAILED:" line printed before the JSON).
        dec = json.JSONDecoder()
        rep, _ = dec.raw_decode(r.stdout[r.stdout.index("{"):])
        return f"{rep['cues']} cues, problems: {rep['problems'] or 'none'}"
    step("Bengali subtitles", subtitles)

    report = {"project": meta.get("name"), "script": script, "mode": args.mode,
              "seconds": round(time.time() - t_start, 1), "steps": steps,
              "provenance": provenance,
              "fresh": sorted(k for k, v in provenance.items()
                              if v["kind"] == "generated-fresh"),
              "pinned": sorted(k for k, v in provenance.items()
                               if v["kind"] == "pinned-approved"),
              "source_footage": sorted(k for k, v in provenance.items()
                                       if v["kind"] == "source-footage")}
    with open(os.path.join(proj_dir, "produce-report.json"), "w") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(f"\nPRODUCE DONE in {report['seconds']}s")
    print(f"  fresh: {len(report['fresh'])} assets  |  pinned: "
          f"{len(report['pinned'])}  |  source footage: "
          f"{len(report['source_footage'])}")
    for s in report["pinned"]:
        print(f"    pinned: {s} <- {provenance[s].get('how', '?')}")
    for s in report["source_footage"]:
        print(f"    source: {s} <- {provenance[s].get('from', '?')}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        # A failed step must not lose the record: write a partial report
        # with the steps completed so far, then fail loudly.
        print(f"\nPRODUCE FAILED: {e}", file=sys.stderr)
        try:
            import traceback
            traceback.print_exc()
        except Exception:
            pass
        sys.exit(1)
