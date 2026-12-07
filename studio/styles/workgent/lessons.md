# WorkGent style lessons — learned from measured results

Every entry below comes from a measurement (a render, a QC report, a critic score), never from an opinion. The director reads this file into every plan prompt.

## whisper-small-strict-windows (2026-12-07, M2 blueprint diff)

Whisper small + strict scene windows: caption timing mean diff 0.22s vs the hand-tuned pilot (base/tiny were 0.43-1.02s). Use small for narration timing; never global-order alignment (it drifts ~2s by the last scene).

Measurement: mean abs diff 0.22s over 67 words, small + strict windows

## whisper-no-bengali-script (2026-12-07, M2 whisper notes)

No Whisper model emits Bengali script (tiny Romanized, base Arabic/Urdu, small Devanagari) even with language='bn'. Subtitles must come from script words re-timed — never from Whisper text.

Measurement: 3 models tested on the 25.4s Bengali narration

## draft-warm-cache-6s (2026-12-07, M1 speed table)

Draft warm-cache render is 6s vs final cold 85s (same video). Iterate in draft; render final once.

Measurement: draft warm 6s, final cold 85s, v4 baseline 269s

## hf-endcard-costs-32s (2026-12-07, M2 HF notes)

A HyperFrames endcard costs ~32s to render (56s total with check) — declare hf_scenes only when the motion is worth it; the spec-hash cache is what keeps re-renders fast.

Measurement: endcard 4.88s, check PASS, render 32.1s

## black-at-scene-boundary-is-a-fade (2026-12-07, M1/M2 QC)

Black up to 0.35s at a scene boundary is an intentional fade, not a QC failure — the approved v4 itself has black 7.17-7.43s at the scene 1->2 cut.

Measurement: v4 QC frames t7.17-7.43 black by design

## render-demo-diary-ep1-build-report-draft (2026-12-07, projects/demo-diary-ep1/out/build-report-draft.json)

Render of demo-diary-ep1: 2.5s total, 7/7 scenes cached, QC PASS.

Measurement: total_seconds=2.5, cached=7/7, qc_pass=True

## render-demo-diary-ep1-build-report-final (2026-12-07, projects/demo-diary-ep1/out/build-report-final.json)

Render of demo-diary-ep1: 32.2s total, 3/7 scenes cached, QC PASS.

Measurement: total_seconds=32.2, cached=3/7, qc_pass=True

## produce-demo-diary-ep1 (2026-12-07, projects/m3-e2e/produce-report.json)

Full produce of demo-diary-ep1: 340.0s script-to-video, 383 assets generated fresh, 5 source-footage inputs (Flow clip + v2 art).

Measurement: produce_seconds=340.0, fresh=383, source=5

## render-m4-retime-probe-build-report-final (2026-12-07, projects/m4-retime-baseline/out/build-report-final.json)

Render of m4-retime-probe: 72.8s total, 0/7 scenes cached, QC PASS.

Measurement: total_seconds=72.8, cached=0/7, qc_pass=True

## render-demo-diary-ep1-m7-build-report-draft (2026-12-07, projects/m7-test/out/build-report-draft.json)

Render of demo-diary-ep1-m7: 152.7s total, 0/7 scenes cached, QC PASS.

Measurement: total_seconds=152.7, cached=0/7, qc_pass=True

## render-demo-diary-ep1-m7-build-report-final (2026-12-07, projects/m7-test/out/build-report-final.json)

Render of demo-diary-ep1-m7: 213.8s total, 0/7 scenes cached, QC PASS.

Measurement: total_seconds=213.8, cached=0/7, qc_pass=True

