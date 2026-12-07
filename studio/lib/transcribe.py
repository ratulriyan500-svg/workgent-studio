#!/usr/bin/env python3
"""studio transcribe — Whisper (faster-whisper, CPU-only) transcription.

Turns a narration / voice audio file into timed subtitles + word timings
that the blueprint generator (lib/blueprint.py) aligns caption words to.

Usage:
  python3 lib/transcribe.py <audio.mp3> [--model base] [--lang bn]
      [--out-dir DIR] [--words] [--no-download]
  studio transcribe <audio> [--model base] [--lang bn]

Models are downloaded once from Hugging Face (free, no account) into
~/.cache/huggingface. `tiny` is already cached on this VM; `base` is the
default — measurably better Bengali than tiny, still fast on CPU.
`--no-download` fails instead of downloading (use a cached model only).

Outputs (next to the audio, or in --out-dir):
  <stem>.srt            segment-level subtitles
  <stem>.vtt            WebVTT subtitles
  <stem>.words.json     [{word, start, end}] — word-level timings
  <stem>.segments.json  [{start, end, text}] — segment-level timings

Nothing is sent anywhere; transcription runs locally on this VM.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import time
import wave

import numpy as np

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_PY = os.path.join(STUDIO, ".venv", "bin", "python")


def decode_audio_ffmpeg(path):
    """Decode any audio file to a float32 mono 16 kHz numpy array via ffmpeg.

    faster-whisper's own decoder (PyAV) breaks with the av version pip
    installs here (av 19 removed the `metadata_errors` kwarg that
    faster-whisper 1.2.1 passes), and pinning an older av needs a C
    build that fails on this VM. Decoding with ffmpeg first makes the
    pipeline independent of the PyAV version entirely.
    """
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path,
                        "-ac", "1", "-ar", "16000", "-f", "wav", "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg decode failed: " + r.stderr.decode()[-500:])
    with wave.open(io.BytesIO(r.stdout), "rb") as wf:
        n = wf.getnframes()
        raw = wf.readframes(n)
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def _fmt_srt(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_vtt(t):
    ms = int(round(t * 1000))
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{m:02d}:{s:02d}.{ms:03d}"


def transcribe(audio, model="small", lang="bn", out_dir=None, local_only=False):
    from faster_whisper import WhisperModel
    t0 = time.time()
    print(f"MODEL    faster-whisper {model} (cpu, int8)", flush=True)
    wm = WhisperModel(model, device="cpu", compute_type="int8",
                      download_root=os.path.expanduser("~/.cache/huggingface"),
                      local_files_only=local_only)
    t_load = time.time() - t0
    print(f"LOADED   {t_load:.1f}s", flush=True)
    t1 = time.time()
    audio_path = audio
    audio_data = decode_audio_ffmpeg(audio_path)
    segments, info = wm.transcribe(audio_data, language=lang, word_timestamps=True,
                                   vad_filter=True)
    segs, words = [], []
    for seg in segments:
        segs.append({"start": round(seg.start, 3), "end": round(seg.end, 3),
                     "text": seg.text.strip()})
        for w in (seg.words or []):
            words.append({"word": w.word.strip(), "start": round(w.start, 3),
                          "end": round(w.end, 3)})
    t_tr = time.time() - t1
    dur = segs[-1]["end"] if segs else 0.0
    print(f"LANG     detected={info.language} prob={info.language_probability:.2f}", flush=True)
    print(f"TRANSCRIBE {t_tr:.1f}s for {dur:.1f}s of audio "
          f"({dur / max(t_tr, 0.01):.2f}x realtime)", flush=True)
    stem = os.path.splitext(os.path.basename(audio))[0]
    out_dir = out_dir or os.path.dirname(os.path.abspath(audio))
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, stem)
    with open(base + ".srt", "w", encoding="utf-8") as fh:
        for i, s in enumerate(segs, 1):
            fh.write(f"{i}\n{_fmt_srt(s['start'])} --> {_fmt_srt(s['end'])}\n"
                     f"{s['text']}\n\n")
    with open(base + ".vtt", "w", encoding="utf-8") as fh:
        fh.write("WEBVTT\n\n")
        for s in segs:
            fh.write(f"{_fmt_vtt(s['start'])} --> {_fmt_vtt(s['end'])}\n"
                     f"{s['text']}\n\n")
    json.dump(words, open(base + ".words.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump(segs, open(base + ".segments.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"WORDS    {len(words)} words, {len(segs)} segments", flush=True)
    print(f"WROTE    {base}.srt / .vtt / .words.json / .segments.json", flush=True)
    return {"model": model, "language": info.language,
            "language_probability": round(info.language_probability, 3),
            "load_seconds": round(t_load, 1), "transcribe_seconds": round(t_tr, 1),
            "audio_seconds": round(dur, 2), "realtime_factor": round(dur / max(t_tr, 0.01), 2),
            "words": len(words), "segments": len(segs),
            "files": [base + ".srt", base + ".vtt", base + ".words.json",
                      base + ".segments.json"]}


def main():
    ap = argparse.ArgumentParser(prog="studio transcribe")
    ap.add_argument("audio")
    ap.add_argument("--model", default="small")
    ap.add_argument("--lang", default="bn")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--no-download", action="store_true",
                    help="use only a locally cached model; fail if absent")
    args = ap.parse_args()
    rep = transcribe(args.audio, model=args.model, lang=args.lang,
                     out_dir=args.out_dir, local_only=args.no_download)
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
