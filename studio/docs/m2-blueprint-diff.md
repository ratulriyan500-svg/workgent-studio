# Blueprint generator — Video 1 diff vs hand-written pilot (M2)

Generated with: `studio blueprint scripts/video1.script.md --project-dir
projects/m2-e2e --words <model>.words.json` (script = the approved v4
actuals; timings from Whisper word timestamps, scene-anchored alignment).

## Structure: identical

| item | pilot | generated |
|---|---|---|
| top-level keys | — | identical + `hf_scenes` (new, expected) |
| name/title/style/demo_url/ep_label/width/height/fps/total/narration/narration_delay_s/prefix_pills | — | all SAME |
| scenes (7 windows) | — | SAME |
| sfx_events (14) | — | SAME |
| media keys | — | SAME (all paths identical) |
| caption ids (17) | — | SAME, no additions/omissions |
| caption words + gold flags + fonts + sizes + weights | — | SAME, zero diffs |

The only top-level addition is `"hf_scenes": {"7": {"type": "endcard"}}`,
which comes from `hf_scenes: 7=endcard` in the script meta — the pilot
predates HyperFrames scenes.

## Caption word timings: Whisper vs hand-tuned pilot (base times)

Mean absolute difference of word-start times, 67 timed words:

| words source | alignment | mean abs diff | worst line |
|---|---|---|---|
| tiny | global order | 0.82 s | 2.84 s (cap5) |
| base | global order | 1.02 s | 2.62 s (cap9) |
| base | scene-anchored | 0.43 s | 1.14 s (cap8) |
| tiny | scene-anchored | 0.82 s | 2.84 s (cap5) |
| small | scene-anchored (±0.3 s tolerance) | 0.25 s | 0.84 s (cap3) |
| **small** | **scene-anchored, STRICT windows** | **0.22 s** | **0.84 s (cap3)** |

Example (cap9 "এটা সাফার-এর জন্য বানানো একটা ডেমো।"):

| word | pilot | generated (small) |
|---|---|---|
| এটা | 19.52 | 19.50 |
| সাফার-এর | 20.04 | 19.74 |
| জন্য | 20.50 | 20.46 |
| বানানো | 20.76 | 20.64 |
| একটা | 21.16 | 20.76 |
| ডেমো। | 21.48 | 21.14 |

## Why the diff is not zero (honest)

1. Whisper splits/merges words (base: 62 words for 56 spoken; tiny: 54;
   small: 59). A 1:1 order alignment drifts with every split/merge.
   Scene-anchored alignment bounds the drift to one scene; strict
   windows (no tolerance) stop the previous scene's last word leaking
   into the next.
2. The pilot's timings are hand-tuned v3 base times, not ground truth.
   Three models agree some pilot words sit ~0.2–0.4 s off the actual
   speech (e.g. cap2 "এই": pilot 1.94 s, base 1.78 s, small 1.76 s,
   tiny 1.90 s). The 0.22 s mean is a difference from the pilot, not a
   measured error against the audio.
3. Whisper word "starts" lag true onsets by ~0.1–0.3 s on some words
   (the model fires when it is confident, often mid-word).

## Bug found by the diff (fixed in M2)

The ±0.3 s window tolerance leaked scene 5's last word ("করে.", base
18.74 s) into scene 6's pool, so cap9's first word was timed 0.27 s
BEFORE scene 6 starts — ffmpeg's `fade` filter rejects a negative
`st` and the whole e2e render crashed. Fixed two ways: strict windows
in `align_scenes`, and the engine now clamps every fade `st` to ≥ 0
(`lib/engine.py` `caption()` + scene 7 brand words), so a generated
project can never crash a render on one early word again. The
blueprint also warns when a caption word falls before its scene.
