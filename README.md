# WorkGent Autonomous Video Editing Studio

Script in, finished video out. Zero cost, no GPU, no card — ffmpeg +
HyperFrames + Whisper on a plain CPU VM, with GitHub Actions as the free
parallel cloud renderer.

## What it is

An autonomous video editing studio for the WorkGent content system
(Demo Diary series: one real Facebook page, one real pain, one demo
website built and revealed). It directs, produces, QC-checks and
batches short vertical videos (1080x1920, 30fps) with Bengali captions,
a human voiceover, sound effects and real demo-site footage.

## Milestones

- **M1 — Core Foundation**: one-command render (`studio render`), scene
  cache, parallel scenes, QC, reusable assets, HyperFrames verified.
- **M2 — AI Media Intelligence**: faster-whisper transcription, blueprint
  generator (script -> project.json), live site capture, HyperFrames
  endcard/title scenes.
- **M3 — Advanced Editing Engine**: full `studio produce` (script ->
  finished video), AI director + critic gate (fail-safe: critic
  unavailable = BLOCKED), publishable Bengali subtitles, GitHub Actions
  workflow (dry-run passed).
- **M4 — Autonomous Director**: `studio batch` weekly batch runner
  (failure isolation, approval sheet), plan->engine re-timing (the
  director's scene windows actually shape the render), director refuses
  to invent client names (code-level enforcement + critic rule 7).
- **M5 — Pro Motion**: 3D camera, gold-dust particles, arc-entry kinetic
  type, caption-timing fix (test render matched v4 on 7/8 checkpoints).
- **M6 — Pro Finish**: colour grading (workgent.cube 32³ LUT), multi-track
  audio + ducking, transitions (dip, gold-edged curtain), speed ramps.
- **M7 — Master Studio**: the director chooses transitions/ramps itself
  (zoom/flash/cut) with reasons, invented a second format — "দামের হিসাব"
  (The Price List) — and learns from past lessons via deterministic
  rules proven by A/B.

No ceiling: M8, M9… — each level opens only after the previous proves
itself with real renders.

## Layout

```
studio/                  the studio (studio.py, lib/, assets/, styles/)
studio/projects/<name>/  a project (project.json + assets/, committed)
.github/workflows/render.yml   parallel render (7 scene jobs + concat)
```

## Use

```bash
cd studio
./bin/studio render projects/demo-diary-ep1          # final 1080p
./bin/studio produce scripts/video1.script.md        # script -> video
./bin/studio direct "idea in Bengali"                # director + critic
./bin/studio batch batches/week-1/queue.json         # weekly batch
```

## Rules

- ৳0 always. No card, no paid API, no GPU.
- Nothing public or sent without Ratul's approval.
- Critic gate: below 7/10 = blocked, never auto-passed.
- Client names and demo URLs are never invented — missing means missing.
