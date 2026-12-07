# Whisper — install + Bengali transcription evidence (M2)

## Installed

- **faster-whisper 1.2.1** in `studio/.venv` (isolated venv; the system
  Python is PEP 668 externally-managed, so `--user` installs are refused).
  Deps: ctranslate2 4.9.2, onnxruntime 1.32.0, av 19.0.2, tokenizers 0.23.3,
  huggingface-hub 2.6.0. `studio/.venv` also holds the only Whisper install
  on this VM — `studio transcribe` uses it automatically.
- Models (Hugging Face, free, no account): `tiny` was already cached;
  `base` (~150 MB) and `small` (~500 MB) downloaded during M2.
  Cache: `~/.cache/huggingface/models--Systran--faster-whisper-*`
  (note: NOT under `hub/` — faster-whisper passes its `download_root`
  as the cache dir directly).
- CPU-only, int8 compute, 4 CPUs. No GPU anywhere.

## Two real bugs found and fixed (not faked)

1. **PyAV 19 vs faster-whisper 1.2.1.** `pip install faster-whisper`
   pulls `av 19.0.2`, whose `av.open()` no longer accepts the
   `metadata_errors` kwarg that faster-whisper 1.2.1 passes — every
   transcription crashed at decode. Pinning `av==14.4.0` failed: no
   wheel for this platform and the C build fails (no ffmpeg dev headers).
   Fix: `lib/transcribe.py` decodes audio with **ffmpeg → 16 kHz mono
   WAV → numpy float32 array** and passes the array to Whisper, so the
   pipeline no longer depends on the PyAV version at all.
2. **Model load took 30 s the first time** because the loader did an
   unauthenticated HF Hub check over the network. `--no-download`
   (local_files_only) loads tiny in 1.4 s, base in 2.6 s.

## Measured: narration-v3.mp3 (25.4 s of Bengali narration, Measured Clock)

| model | load | transcribe | realtime | words found | script words: 56 (+2 "—") |
|-------|------|-----------|----------|-------------|---------------------------|
| tiny  | 1.4 s (cached) | 24.3 s | 1.04× | 54 | merges words ("এই প্রশ্নটার" → 1 word) |
| base  | 2.6 s (cached) | 50.5 s | 0.50× | 62 | splits words ("কত?" → 2 words) |
| small | 2.6 s (cached) | 111.1 s | 0.23× | 59 | closest count; 9 segments ≈ caption lines |

First-ever download: base ~150 MB (load 24.1 s incl. download),
small ~500 MB (load 69.8 s incl. download). All ৳0.

## The Bengali-script problem (honest limitation)

**No Whisper model emits Bengali script for this narration**, even with
`language="bn"` forced (detection says bn, probability 1.0):

- tiny → Romanized: "Veya, Dam koto, Aprilosnosdaro..."
- base → Arabic/Urdu script (+ stray Hangul): "بھیا, دام قو تو"
- small → Devanagari script: "मभ्या दाम कोतो?"

The phonetics are right and the word boundaries are usable, but the
TEXT is in the wrong script. Consequences, stated plainly:

- The `.srt` / `.vtt` subtitles the transcriber writes are **not
  publishable as-is** — they carry the wrong script. They are useful as
  timing references, not as on-screen text.
- The blueprint generator therefore aligns caption words to Whisper
  words **by order within each scene, not by text match** (the text
  match is recorded only as a diagnostic — 55–56 of 58 words mismatch,
  by design, not by bug).
- An `initial_prompt` in Bengali script was tried with base and made it
  **worse** (hallucinated junk, 0 word timestamps) — do not use it.

## Alignment quality vs the hand-tuned pilot (v4) timings

Caption word-start times, generated vs pilot, mean absolute difference:

| words source | mean abs diff | worst line | method |
|---|---|---|---|
| tiny, global order | 0.82 s | 2.84 s (cap5) | 1:1 order, drifts with merges |
| base, global order | 1.02 s | 2.62 s (cap9) | 1:1 order, drifts with splits |
| base, scene-anchored | 0.43 s | 1.14 s (cap8) | re-anchors every scene |
| tiny, scene-anchored | 0.82 s | 2.84 s (cap5) | merges still shift words late |
| **small, scene-anchored** | **0.25 s** | **0.84 s (cap3)** | best; closest word count |

Scene-anchored alignment (lib/blueprint.py `align_scenes`): each scene's
narration words align only to the Whisper words starting inside that
scene's base-time window, so a split/merge can only shift words inside
one scene. **Default model is `small`** (best measured alignment) even
though it is the slowest — 111 s for a 25 s narration is a one-time cost
per video and the timing quality is what the captions are judged on.
`base` is the fast fallback (`--model base`, 50 s). `tiny` is not
recommended for captions (merges shift words up to ~2.8 s late).

Caveat: the pilot's own timings are hand-tuned v3 base times, not
ground truth — three models agree some pilot words are ~0.2–0.4 s off
the actual speech (e.g. cap2 "এই": pilot 1.94 s, base 1.78 s,
small 1.76 s, tiny 1.90 s). The 0.25 s mean is a difference from the
pilot, not a measured error against the audio. Final judge stays the
same as always: view the rendered frames.
