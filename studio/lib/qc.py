#!/usr/bin/env python3
"""Studio QC — automated checks for a rendered video (phase 9 of the plan).

Checks: ffprobe specs (duration/resolution/fps/codecs), audio presence +
mean volume, black-frame detection, and thumbnail extraction for human
frame viewing. Writes qc-report.json next to the video. Human viewing of the
thumbnails is still required before calling a render QC-passed.
"""
import json
import os
import re
import subprocess


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r


def probe(path):
    r = _run(["ffprobe", "-v", "error", "-show_entries",
              "stream=codec_type,codec_name,width,height,r_frame_rate",
              "-show_entries", "format=duration,size",
              "-of", "json", path])
    return json.loads(r.stdout)


def volume(path):
    r = _run(["ffmpeg", "-v", "info", "-i", path, "-af", "volumedetect",
              "-vn", "-sn", "-dn", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    mx = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr)
    return (float(m.group(1)) if m else None,
            float(mx.group(1)) if mx else None)


def blackframes(path):
    r = _run(["ffmpeg", "-v", "info", "-i", path,
              "-vf", "blackdetect=d=0.15:pix_th=0.10", "-an", "-f", "null", "-"])
    hits = re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)",
                      r.stderr)
    return [{"start": float(a), "end": float(b), "duration": float(c)}
            for a, b, c in hits]


def thumbnails(path, outdir, times):
    os.makedirs(outdir, exist_ok=True)
    files = []
    for t in times:
        out = os.path.join(outdir, f"t{t}.jpg")
        _run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", path,
              "-frames:v", "1", "-q:v", "3", out])
        files.append(out)
    return files


def qc(path, expected_duration=None, thumb_times=(0.5, 2.0, 8.5, 11.0, 14.0, 17.0, 20.0, 24.0),
       scene_bounds=(), transition_bounds=()):
    """scene_bounds: list of scene-boundary times (seconds). A black segment
    <=0.35s that starts within 0.15s of a boundary is an intentional
    fade-from-black transition, not a defect. (Verified: the approved v4
    itself has black 7.17-7.43s at the scene 1->2 cut.)
    transition_bounds: list of (start, end) windows of declared dip
    transitions (M6). Black inside one of these windows is intentional
    as long as it does not overrun the window by more than 0.15s."""
    report = {"file": path, "checks": {}, "pass": True}
    p = probe(path)
    streams = p.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    dur = float(p["format"]["duration"])
    report["checks"]["duration_s"] = round(dur, 2)
    report["checks"]["size_bytes"] = int(p["format"]["size"])
    if video:
        report["checks"]["resolution"] = f"{video['width']}x{video['height']}"
        report["checks"]["fps"] = video.get("r_frame_rate")
        report["checks"]["video_codec"] = video["codec_name"]
    if expected_duration is not None and abs(dur - expected_duration) > 0.5:
        report["checks"]["duration_ok"] = False
        report["pass"] = False
    else:
        report["checks"]["duration_ok"] = True
    report["checks"]["has_audio"] = audio is not None
    if audio is None:
        report["pass"] = False
    mean_v, max_v = volume(path)
    report["checks"]["audio_mean_db"] = mean_v
    report["checks"]["audio_max_db"] = max_v
    if mean_v is not None and mean_v < -40:
        report["checks"]["audio_level_ok"] = False
        report["pass"] = False
    else:
        report["checks"]["audio_level_ok"] = True
    blacks = blackframes(path)
    # the opening 0-0.5s is intentionally black (hook); a short black
    # segment at a scene boundary is an intentional fade-from-black.
    # Anything else (black mid-scene, or long black) is a defect.
    def _expected(b):
        if b["start"] < 0.5:
            return True
        if (b["duration"] <= 0.35 and
                any(abs(b["start"] - sb) <= 0.15 for sb in scene_bounds)):
            return True
        for ws, we in transition_bounds:
            if b["start"] < we and b["end"] > ws:
                return b["duration"] <= (we - ws) + 0.15
        return False
    bad_blacks = [b for b in blacks if not _expected(b)]
    report["checks"]["black_frames"] = blacks
    report["checks"]["unexpected_black"] = len(bad_blacks) > 0
    if bad_blacks:
        report["pass"] = False
    qdir = os.path.join(os.path.dirname(path), "qc")
    report["thumbnails"] = thumbnails(path, qdir, thumb_times)
    report["note"] = ("Automated checks only. A human must VIEW the thumbnails "
                      "before calling this render QC-passed.")
    with open(os.path.join(os.path.dirname(path), "qc-report.json"), "w") as fh:
        json.dump(report, fh, indent=1)
    return report
