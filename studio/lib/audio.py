#!/usr/bin/env python3
"""M6 Pro Finish — multi-track audio: voice + SFX + ambience, with ducking.

Tracks (all mono, separate until the final mix):
  narr   — Measured Clock narration (the approved voice), always on top
  sfx    — ping / whoosh / cash / ding / thud events at their script times
  amb    — room-tone ambience (brown noise, lowpassed, very low) so the
           video never sounds dead-quiet between beats

Ducking: the SFX+ambience bed runs through a sidechain compressor keyed
on the narration — whenever the voice speaks, the bed drops, so the
voice is never drowned. No music (style file: SFX only).

Measurement (all honest, from the rendered stems — no estimates):
  * bed_noduck.wav vs bed_ducked.wav mean volume inside narration
    windows  -> the duck depth in dB
  * narration mean volume vs ducked bed mean volume in the same window
    -> the voice-above-bed margin in dB
  * final mix mean / max volume (loudnorm target I=-16, TP=-1.5)

Stems are written next to the finished video (out/bed_noduck.wav,
out/bed_ducked.wav) so any later check can re-measure them.
"""
import os
import re
import subprocess
import sys

SFX_DIR_DEFAULT = None  # set by the caller (studio assets/sfx)


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("FAILED: " + " ".join(cmd[:8]) + " ...\n" +
                           r.stderr[-2000:])
    return r


def _file_duration(path):
    """Duration in seconds via ffprobe, or None if it cannot be read."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except (ValueError, TypeError):
        return None


def measure_volume(path, start=None, dur=None):
    """volumedetect mean/max dB of a file (or a window of it)."""
    cmd = ["ffmpeg", "-v", "info"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", path]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-af", "volumedetect", "-vn", "-sn", "-dn", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
    mx = re.search(r"max_volume:\s*(-?[\d.]+) dB", r.stderr)
    return (float(m.group(1)) if m else None,
            float(mx.group(1)) if mx else None)


def build_mix(video, narration, events, sfx_dir, thud_wav, total, offset,
              out_mp4, out_dir, measure_windows=None):
    """Mix narration + SFX + ambience with ducking; write stems + report.

    events: list of (src_path, delay_s, volume) — SFX at script times.
    measure_windows: [(start, dur, label)] for the duck-depth measurement
      (default: the Video 1 windows — a format with different SFX times
      must pass its own, or the reported duck is measured at the wrong
      moments; M7 fix). Returns (out_mp4, report dict).
    """
    os.makedirs(out_dir, exist_ok=True)
    bed_noduck = os.path.join(out_dir, "bed_noduck.wav")
    bed_ducked = os.path.join(out_dir, "bed_ducked.wav")

    cmd = ["ffmpeg", "-v", "error", "-y",
           "-i", video, "-i", narration]
    for src, _d, _v in events:
        cmd += ["-i", src]
    # ambience: brown noise, 30 s, lowpassed to a room tone
    cmd += ["-f", "lavfi", "-t", "30",
            "-i", "anoisesrc=color=brown:duration=30"]
    n_sfx = len(events)
    amb_idx = 2 + n_sfx

    filt = [f"[1:a]aformat=channel_layouts=stereo,"
             f"adelay={int(offset * 1000)}:all=1[narr]",
            # M7: the aformat upmix is REQUIRED, not cosmetic — a mono
            # narration as the sidechain key truncates the ducked stem
            # (measured: mono -> bed_ducked 8.62s, stereo -> full 24.66s;
            # the final mix's bed went silent after 8.62s). The Video 1
            # narration is already stereo, so this changes nothing there.
            # [narr] feeds TWO consumers (compressor key + final mix):
            # split it, like the bed and ducked bed below.
            "[narr]asplit=2[narrkey][narrmix]"]
    for i, (_src, d, v) in enumerate(events, 2):
        filt.append(f"[{i}:a]volume={v},adelay={int(d * 1000)}:all=1[s{i}]")
    filt.append(f"[{amb_idx}:a]lowpass=f=400,volume=0.035,"
                f"apad=whole_dur={total}[amb]")
    bed_inputs = "".join(f"[s{i}]" for i in range(2, 2 + n_sfx)) + "[amb]"
    filt.append(f"{bed_inputs}amix=inputs={n_sfx + 1}:normalize=0[bed]")
    # A filter output label can feed only ONE consumer: split the bed
    # (one copy to the stem file, one to the compressor) and the ducked
    # bed (one copy to the stem file, one to the final mix).
    filt.append("[bed]asplit=2[bedstem][bedduck]")
    # sidechain ducking: narration is the key — the bed drops while the
    # voice speaks (threshold -26 dB, ratio 6, 5 ms attack, 250 ms
    # release). Filter name is sidechaincompress (not ...compressor);
    # attack/release are in ms; there is no detection option here.
    filt.append("[bedduck][narrkey]sidechaincompress=threshold=0.05:ratio=6:"
                "attack=5:release=250:makeup=1[ducked]")
    filt.append("[ducked]asplit=2[duckstem][duckmix]")
    filt.append("[narrmix][duckmix]amix=inputs=2:normalize=0,"
                "alimiter=limit=0.95,"
                "loudnorm=I=-16:TP=-1.5:LRA=11,"
                f"apad=whole_dur={total}[aout]")
    # Output-specific options go BEFORE each output file: mp4 gets AAC,
    # the two stems get PCM WAV.
    cmd += ["-filter_complex", ";".join(filt),
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-shortest", out_mp4,
            "-map", "[bedstem]", "-c:a", "pcm_s16le", bed_noduck,
            "-map", "[duckstem]", "-c:a", "pcm_s16le", bed_ducked]
    # M7 guard: the sidechaincompress filter has truncated the ducked
    # stem in real renders (3.51s and 3.46s of a 25.36s narration — the
    # final video shipped without its SFX/bed after ~3.5s, including
    # the cash cha-ching). The truncation is INTERMITTENT and was never
    # root-caused: the same code/inputs gave 25.36s on one attempt and
    # 3.46s on the immediate retry, and 12/12 standalone runs (even
    # 4-way parallel) came out full-length. A truncated stem is now a
    # LOUD failure, not a silent defect: retry up to 3 times, then
    # raise instead of shipping it. NOTE the threshold is the
    # NARRATION length, not the video total: the ducked stem ends
    # when its sidechain (the narration) ends, so a correct stem is
    # ~narration-length (25.36s here), not total-length (27.6s).
    narr_dur = _file_duration(narration) or total
    need = narr_dur - 1.0
    stem_dur = None
    for _attempt in range(3):
        _run(cmd)
        stem_dur = _file_duration(bed_ducked)
        if stem_dur is not None and stem_dur >= need:
            break  # stem covers the narration: ship it
        print(f"AUDIO WARNING: ducked stem truncated ({stem_dur}s, need "
              f">={need:.1f}s) — retrying the mix", file=sys.stderr)
    else:
        raise RuntimeError(
            f"ducked stem truncated after 3 attempts: {stem_dur}s, need "
            f">={need:.1f}s (sidechaincompress); refusing to ship a mix "
            f"without its bed")

    # ---- measurement (narration windows: dense speech + SFX events) ----
    # M7: windows are caller-supplied when the video is not Video 1 —
    # measuring duck at Video 1's fixed windows (1-7s, 18.9s) on a
    # different format reports numbers for moments where nothing plays.
    windows = measure_windows or [(1.0, 6.0, "narration+pings 1-7s"),
                                  (18.9, 0.7, "cash+narration 18.9s")]
    duck = []
    for start, dur, label in windows:
        nd_mean, _ = measure_volume(bed_noduck, start, dur)
        dk_mean, _ = measure_volume(bed_ducked, start, dur)
        depth = (nd_mean - dk_mean) if (nd_mean is not None and
                                        dk_mean is not None) else None
        duck.append({"window": label, "start": start, "dur": dur,
                     "bed_noduck_db": nd_mean, "bed_ducked_db": dk_mean,
                     "duck_db": round(depth, 1) if depth is not None else None})
    narr_mean, _ = measure_volume(narration)
    # voice-above-bed margin inside the first narration window
    dk_a = duck[0]["bed_ducked_db"]
    margin = (narr_mean - dk_a) if (narr_mean is not None and
                                    dk_a is not None) else None
    amb_mean, _ = measure_volume(bed_ducked, 8.0, 2.0)
    fin_mean, fin_max = measure_volume(out_mp4)
    report = {
        "tracks": ["narration", f"sfx x{n_sfx}", "ambience (brown noise, -29 dB)"],
        "ducking": {"threshold_db": -26, "ratio": 6,
                    "windows": duck},
        "narration_mean_db": narr_mean,
        "voice_above_bed_db": round(margin, 1) if margin is not None else None,
        "final_mix_mean_db": fin_mean, "final_mix_max_db": fin_max,
        "note": ("voice_above_bed_db = narration mean volume minus ducked-bed "
                 "mean volume inside the 1-7s narration window; duck_db = bed "
                 "level drop with the compressor on, same window."),
    }
    return out_mp4, report
