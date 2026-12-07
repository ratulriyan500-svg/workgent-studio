# Autonomous Video Editing Studio — Milestones 1–7: Core Foundation + AI Media Intelligence + Advanced Editing Engine + Autonomous Director + Pro Motion + Pro Finish + Master Studio

One-command video renders from a style file + a script. No manual ffmpeg.
Nothing here publishes anything; this is infrastructure.

## One-command run

```bash
cd files/studio
./bin/studio render projects/demo-diary-ep1            # final 1080p
./bin/studio render projects/demo-diary-ep1 --mode draft   # fast 720p preview
./bin/studio render projects/demo-diary-ep1 --only 3,4     # re-render scenes only
./bin/studio render projects/demo-diary-ep1 --force        # ignore the cache
./bin/studio qc path/to/video.mp4 --expected-duration 27.6
./bin/studio assets --verify                              # check reusable assets
./bin/studio assets --regen-captions projects/demo-diary-ep1
./bin/studio info

# M2 — media intelligence
./bin/studio transcribe assets/narration.mp3 --model small --lang bn
./bin/studio blueprint scripts/video1.script.md --project-dir projects/m2-e2e \
                 --words narration.words.json
./bin/studio capture --url https://safarpanjabi.netlify.app --out /tmp/cap
./bin/studio hf-scene endcard --duration 4.88 --out /tmp/hf-endcard.mp4

# M3 — full produce, AI director, Bengali subtitles, Actions
./bin/studio produce scripts/video1.script.md --project-dir projects/m3-e2e
./bin/studio direct "একটা ফুলের দোকানের Facebook page ..." --name my-idea
./bin/studio critic directed/my-idea/plan.json
./bin/studio subtitles projects/m3-e2e
./bin/studio learn
./bin/studio concat projects/m3-e2e   # concat-only (the Actions job step)
```

Pipeline: **intake** (validate project.json + style + media) → **blueprint**
(print the plan: scenes, captions, SFX) → **render** (parallel scenes →
concat → audio mix) → **QC** (automated checks + thumbnails a human must
view) → **preview** (finished MP4 in `projects/<name>/out/`).

## Measured speed (Demo Diary EP 1, 27.6s, 1080×1920, this VM)

| Run | Time | vs v4 baseline |
|---|---|---|
| v4 build.py, sequential (baseline, isolated rebuild) | 269 s | 1.0× |
| Studio final, cold cache, 2 workers | **85 s** | **3.2×** |
| Studio final, warm cache (only concat+mix+QC) | **39 s** | **6.9×** |
| Studio draft (720p), cold cache | 153 s | 1.8× |
| Studio draft, warm cache | **6 s** | **45×** |

Why it's faster: scenes render in parallel (2 workers on 4 CPUs), the
scene cache skips unchanged scenes (SHA-256 over engine + project +
that scene's inputs), draft mode renders at 720p/ultrafast, and reusable
assets (grid world, logo sting, SFX, caption styles) are rendered once
and never rebuilt per video.

Honest note: the "v4 took ~26 min" figure from the v4 session included
asset generation, QC loops and the pill-blink fix. The pure render was
269 s — that is the baseline the table above uses.

## M2 — what was added (2026-12-07)

**Whisper transcription** (`lib/transcribe.py`, faster-whisper 1.2.1 in
`.venv/`): `studio transcribe <audio> [--model tiny|base|small] [--lang bn]`
→ `.srt` / `.vtt` / `.words.json` / `.segments.json` + a timing report.
Measured on the 25.4 s Bengali narration: tiny 24 s (1.04× realtime),
base 51 s (0.50×), **small 111 s (0.23×)**. Default model is `small` —
slowest, but the best word alignment (see below). **Known limitation:
no Whisper model emits Bengali script for this narration** (tiny →
Romanized, base → Arabic/Urdu script, small → Devanagari) even with
`language="bn"` forced. Phonetics and word boundaries are right, so the
timestamps are usable for alignment; the emitted `.srt`/`.vtt` text is
timing reference only, never publishable. Details + model table:
`docs/whisper-notes.md`.

**Blueprint from script** (`lib/blueprint.py`, script format in
`scripts/video1.script.md`): `studio blueprint <script.md> --project-dir
<dir> [--words <whisper-words.json>]` validates the script (media files
exist, scenes contiguous, total matches) and writes a complete
`project.json` — scenes, 17 captions with word timings, SFX events,
media, `hf_scenes`. Tested on the approved Video 1 script: structure
**identical** to the hand-written pilot (same keys, scenes, SFX, media,
caption ids/words/fonts/gold flags); the only addition is `hf_scenes`.
Word timings vs the hand-tuned pilot: mean abs diff **0.22 s** over 67
words with `small` + scene-anchored alignment (strict scene windows —
the earlier ±0.3 s tolerance leaked a word across a scene boundary and
crashed ffmpeg; see `docs/m2-blueprint-diff.md`). Full diff:
`docs/m2-blueprint-diff.md`.

**Live capture** (`lib/capture.mjs` + `lib/cdp.mjs`): `studio capture
--url <url> --out <dir>` drives headless Chrome (540×960 @2×) through
the VM's proxy and produces `full.png`, `top.png`, `stop-1..4.png`,
`scroll.mp4` (1080×1920) and `capture-report.json`. Verified on the live
SAFAR demo site (8131 px page, ~39 s). The m2-e2e test render uses the
fresh capture's `scroll.mp4` as its `seg_scroll`. One bug fixed live:
the node process hung after finishing because the in-process proxy
server was never closed (`close()` now closes it). Details:
`docs/m2-notes.md`.

**HyperFrames scenes** (`lib/hf_scene.py`): `studio hf-scene
<endcard|title> --duration <s> --out <mp4>` renders a motion-graphics
scene through HyperFrames (check + snapshots first, per the project's
AGENTS.md rules). `endcard` = grid world + stars + logo scale-up +
glow pulse + gold line draw + EP pill; `title` = gold kicker + serif
title + gold bar + caption. Measured: endcard 4.88 s, check PASS, render
32 s, total 56 s. A project opts in with `"hf_scenes": {"7": {"type":
"endcard"}}` in `project.json` (the blueprint emits it from
`hf_scenes: 7=endcard` in the script meta); the engine renders HF
scenes first (cached by spec hash) and uses the clip as scene 7's base
layer, keeping every brand-word / caption / CTA / disclaimer overlay
identical to v4. Two bugs fixed live: doubled `{{ }}` braces in the
templates (HyperFrames StaticGuard rejected them), and a blanket sed
fix that broke a Python nested-dict literal. The `/hyperframes` skill
is not installed in this environment — the templates follow the
AGENTS.md key rules + the M1 test-render instead. Details:
`docs/m2-notes.md`.

**End-to-end proof:** `projects/m2-e2e` (generated project.json from the
Video 1 script + small-word timings + HF scene 7 + fresh live capture)
renders with zero manual commands in **1m22 s** (HF scene cached) /
**2m20 s** (cold, incl. HF re-render), QC PASS (27.66 s, 1080×1920,
30 fps, audio −17.6 dB mean), and **all 8 QC frames were viewed by a
human** — bubble hook, Flow clip + caption pill, grid world, PAGE vs
WEBSITE split, unanswered comments, live site scroll (fresh capture),
COD section, and the HF end card with stars + black CTA pill (the pill
was missing in the first e2e pass because a defensive fade clamp turned
`pill_fade_out=False` into `0.0` — fixed, re-rendered, re-verified).

## M3 — what was added (2026-12-07)

**Full script→finished-video** (`lib/produce.py`): `studio produce
<script.md> --project-dir <dir> [--mode final|draft]` runs all 10 steps
in one command — stage source footage → TTS narration (Measured Clock,
auto speed retries against the script's total) → Whisper transcribe →
live capture → segment capture → v4 per-project assets → blueprint →
caption PNGs → render+QC → Bengali subtitles — and writes
`produce-report.json` with step times + provenance (generated-fresh vs
source-footage). Tested on the approved Video 1 script:
`projects/m3-e2e` finished in **340 s** (narration 26 s, transcribe
70 s, capture 38+24 s, render+QC 151 s), QC PASS (27.66 s, 1080×1920,
30 fps, audio −17.3 dB mean), **all 8 QC frames viewed** — the video
matches the approved v4 frame-for-frame in structure (the fresh
narration shifts the cap1→cap2 transition ~0.6 s earlier and the fresh
capture shows the site's current products; both are correct fresh-build
behaviour, verified against v4's QC frames). **383 assets generated
fresh; the only source footage is the Flow clip + 4 bubble PNGs**
(the same source material v4 used — nothing copied from the pilot or
m2-e2e projects). One real failure on the way: the first attempt died
at the subtitles step (see below); the fix is in `lib/blueprint.py`
(caption `kind`) and `lib/produce.py` now writes a partial
produce-report when a step fails instead of losing the record.

**AI director** (`lib/director.py`, `lib/critic.py`): `studio direct
"<raw idea>" --name <slug>` — Gemini (gemini-3.5-flash-lite — see the
note below) drafts a 7-scene plan in the WorkGent style (hook, beats,
absolution, proof, single CTA, one gold word per caption) using the
style file + recorded lessons; the Nemotron critic (OpenRouter free,
threshold 7, fail-safe: critic unavailable = BLOCKED, never auto-PASS)
scores it; below threshold → one rewrite round → rescore → still
blocked = saved as blocked, no script. PASS writes `plan.json` +
`script.md` (media paths are placeholders for the new video's real
materials). Tested: throwaway flower-shop idea → **9/10 PASS round 1**,
script written; a deliberately bad plan (owner-blame hook, invented
"300% বেশি বিক্রি" / "5000 clients" / "10 lakh visitors", multiple
CTAs) → **BLOCKED 2/10 for exactly the right reasons**. `studio critic
<plan.json>` scores any plan on demand. **Gemini model note (2026-12-07):
gemini-2.5-flash and 2.0-flash now 404 ("no longer available to new
users"); the director uses gemini-3.5-flash-lite (the API's own
recommendation, verified working), with gemini-3-flash-preview as the
backup. The Gemini connector doc records this.** The director invents
placeholder client/demo names when the idea gives none (it invented
"GolapGhor" / golapghor.workgent.site for the throwaway test) — for a
real video the demo URL must come from the user; M4 should make the
director refuse to invent a client. The director's scene windows are
advisory: the engine's choreography is still the fixed v4 7-scene
layout, so a plan's windows do not yet re-time the engine — M4 work.

**Publishable Bengali subtitles** (`lib/subtitles.py`):
`studio subtitles <project-dir>` builds `.srt` + `.vtt` from the
SCRIPT's own Bengali words re-timed with Whisper's word timings (never
Whisper's text — see the M2 Bengali-script limitation), plus a
browser-rendered proof sheet (`out/subtitle-proof.png`, same shaping
path as captions — never ffmpeg drawtext for Bengali). Verified on the
M3 produce: **13 cues, 0 problems**, all Bengali conjuncts shaped
correctly in the proof sheet. The caption `kind` flag (blueprint:
`spoken` / `at` / `static`) decides what becomes a cue — `at` captions
(brand1/brand2 end-card lines, staged while other lines speak) and
static lines (disclaimer/URL) are excluded; including them caused the
first produce failure (cue overlap: brand2 started 23.60 while cap10
ended 24.68). The subtitle step runs last in `studio produce`.

**Metrics → style-file learning** (`lib/learn.py`): `studio learn`
scans every `build-report`/`produce-report` under `projects/*/out/`
and appends measured lessons to `styles/workgent/lessons.md` +
`lessons.json` (deduped by id). Seeded with 5 lessons from M1/M2
measurements (Whisper small + strict windows 0.22 s; Whisper no
Bengali script; draft warm-cache 6 s; HF endcard ~32 s; black ≤0.35 s
at a scene boundary is a fade) + 2 auto-scanned from M1 build reports
+ 1 from the M3 produce (340 s script-to-video, 383 fresh assets, 5
source-footage inputs). The director reads the lessons into its prompt.

**GitHub Actions workflow** (`workflows/render.yml` + `workflows/dry-run.sh`):
7 parallel scene jobs + 1 concat job, Actions cache keyed on
project.json + engine.py hashes, scene artifacts 1 day, finished video
7 days, HyperFrames setup only when the project declares `hf_scenes`.
YAML validated; the dry-run simulates the workflow locally (fresh
checkout copy → npm ci → render one scene fresh → concat from the 7
scene files → QC). **Not yet proven on a real runner** (ffmpeg version,
network, Actions cache, artifact upload/download) — the first real run
on the pilot project is still the proof. **Repo decision still needed
from Ratul** (see `docs/github-actions-design.md`): which public repo,
where the studio code lives in it, who pushes — no repo created, no
login used. One dry-run finding: `vendor/hyperframes/test-render`
holds `gsap.min.js`, which `lib/hf_scene.py` copies into every HF scene
render — it is a runtime dependency despite the name; the dry-run now
copies it, and M4 should move it to a proper assets location.

## M3 — measured times (Video 1, this VM)

| Step | Time |
|---|---|
| `studio produce` total (cold, script→finished video + subtitles) | **340 s** |
| narration (TTS, Measured Clock, speed 100) | 26 s |
| Whisper transcribe (small, 62 words) | 70 s |
| live capture + segment capture | 38 + 24 s |
| v4 assets + blueprint + caption assets | 3 + 0 + 19 s |
| render + QC (HF 37 s + 7 scenes) | 151 s |
| Bengali subtitles | 3 s |
| `studio direct` (draft + critic, round 1 PASS) | ~90 s |
| critic gate test (bad plan → BLOCKED 2/10) | ~60 s |

## Structure

```
studio/
  bin/studio                  one-command wrapper
  studio.py                   CLI (render / qc / assets / info / transcribe /
                              blueprint / capture / hf-scene / produce /
                              concat / subtitles / direct / critic / learn)
  .venv/                      isolated Python env: faster-whisper 1.2.1
  lib/
    engine.py                 generalized v4 pipeline (7 scenes, S-scaling,
                              parallel render, scene cache, concat + audio mix,
                              HyperFrames scene 7 when project.json declares it)
    qc.py                     ffprobe/volume/blackframe checks + thumbnails
    gen_captions.mjs          browser-rendered Bengali word/line PNGs + boxes.json
    gen_pil.py                pills / underline bars / CTA / shadow / scrim
    transcribe.py             Whisper wrapper (ffmpeg decode, no PyAV)
    blueprint.py              script.md -> project.json generator + validator
                              (now marks each caption kind: spoken/at/static)
    cdp.mjs / capture.mjs     live site screen capture (headless Chrome)
    capture_segments.mjs      fresh tap/COD/reviews screencast segments
    gen_v4_assets.py          per-project v4 assets (fbmock rows, logo line,
                              split cards, ring_anim) from fresh capture
    hf_scene.py               HyperFrames scene templates (endcard, title)
    produce.py                studio produce orchestrator (10 steps + provenance
                              + produce-report.json, partial report on failure)
    subtitles.py              script-words + Whisper timings -> .srt/.vtt
                              + proof sheet (browser-rendered)
    subtitle_proof.mjs        renders the subtitle proof sheet
    director.py               raw idea -> scene plan (Gemini) -> script.md
    critic.py                 Nemotron critic gate (threshold 7, fail-safe BLOCK)
    learn.py                  metrics -> lessons (styles/workgent/lessons.md)
  scripts/video1.script.md    Video 1 in the script format (approved v4 actuals)
  styles/workgent/            WorkGent style — the first (and only) style
    style.json                machine-readable palette/fonts/caption/world rules
    style.md                  the human style file
    lessons.md / lessons.json measured lessons (see lib/learn.py)
  assets/                     rendered ONCE, reused forever (manifest.json)
    grid/   grid-loop.mp4, world-build.mp4
    sfx/    ping, whoosh, cash, ding, thud
    brand/  logo, glow, ep pill, cta-btn, scrim, shadow, card-demo,
            hook-bubble, burst-bubble, spark
  projects/demo-diary-ep1/    the pilot (SAFAR EP 1)
    project.json              style, scenes, 13 caption lines + timings,
                              media paths, SFX events
    assets/                   narration, flow-cut, screen captures, word PNGs
    out/                      scenes/ + finished MP4s + qc/ + build-report.json
    .cache/manifest.json      scene cache
  projects/m2-e2e/            M2 end-to-end test project (generated project.json,
                              HF scene 7, fresh live capture as seg_scroll)
  projects/m3-e2e/            M3 end-to-end test project (ONE produce run:
                              everything generated fresh; see produce-report.json)
  directed/                   director outputs (plan.json + script.md per idea)
    _test-bad/                deliberately bad plan, BLOCKED 2/10 by the critic
    throwaway-flower-shop/    throwaway idea, approved 9/10 round 1
  workflows/
    render.yml                GitHub Actions parallel-render workflow (built,
                              YAML-validated, dry-run tested, NOT yet run on
                              a real runner — see docs/github-actions-design.md)
    dry-run.sh                local simulation of the workflow's steps
  vendor/hyperframes/         HyperFrames 0.10.18 (see docs/hyperframes-notes.md)
  docs/
    github-actions-design.md  parallel-render design + repo decision needed
    hyperframes-notes.md      install + test-render evidence
    whisper-notes.md          Whisper install, bugs, model comparison, Bengali-script limit
    m2-notes.md               capture + HyperFrames notes, bugs found/fixed
    m2-blueprint-diff.md      blueprint vs pilot diff + alignment numbers
    m3-notes.md               M3 build notes, bugs found/fixed, measured times
  cache/                      (reserved for future render cache)
```

## How the engine works

- `project.json` is the single source of truth: style name, total length,
  scene windows, caption lines (words, gold flags, font, size, weight,
  timings — timings are v3 base times; the engine adds the +0.6 s
  narration delay), media paths, SFX events.
- **S-scaling:** final S=1.0 (1080×1920, preset veryfast, crf 18); draft
  S=2/3 (720×1280, preset ultrafast, crf 28). All geometry scales through
  the `s()` helper; PNG overlays through `rgba()`. Verified: the draft's
  8 QC frames match the v4 design, and the final's static scenes match
  the delivered v4 at PSNR 46.6 dB (encoder noise only). Animated scenes
  differ by ≤1 frame of phase jitter in moving elements (stars, gold-bar
  draw) — same composition, no geometry/content difference by eye.
- **Scene cache:** per-scene SHA-256 over engine.py + project.json +
  that scene's input files. A changed caption re-renders only the scenes
  that use it. When `hf_scenes` is declared, `lib/hf_scene.py` is also
  hashed into the scene hash, and HF clips are cached separately in
  `out/scenes/hf/` by spec hash.
- **HyperFrames scenes:** a project may declare `"hf_scenes": {"7":
  {"type": "endcard"}}`; the engine renders those scenes through
  HyperFrames before the ffmpeg scenes and uses the clip as the scene's
  base layer. All overlays (brand words, captions, CTA, disclaimer)
  stay in the ffmpeg path, identical to the non-HF scene.
- **Fade safety (M2 fix):** every `fade` filter `st` is clamped to ≥ 0
  and `pill_fade_out=False` is preserved as `False` (an early version of
  the clamp turned it into `0.0`, which faded the CTA pill out at t=0 —
  caught by frame-viewing, fixed, re-verified). A generated project can
  never crash a render on one early word again.
- **QC:** duration ±0.5 s, audio present with mean ≥ −40 dB, black-frame
  detection. Black is allowed at the opening (0–0.5 s, the hook) and as a
  ≤0.35 s fade at a scene boundary — the approved v4 itself has black
  7.17–7.43 s at the scene 1→2 cut, so that rule was corrected from the
  first draft-QC failure. Automated QC is necessary, not sufficient: the
  report says a human must VIEW the thumbnails before calling it passed.

## Asset generators (verified byte-identical to the v3/v4 originals)

- `gen_captions.mjs` — re-renders all word/line PNGs + boxes.json via
  headless Chrome. Test: 17/17 lines identical geometry, 94 PNGs.
- `gen_pil.py` — pills (incl. prefix pills `pill-{line}-{first}-{last}.png`
  for any caption start word), underline bars, CTA, shadow, scrim.
  Test: pills/ubars/CTA/shadow/scrim all byte-identical to the originals.
- Run both with `studio assets --regen-captions <project-dir>`.

## Adding a new project

1. Copy `projects/demo-diary-ep1/` to `projects/<new-name>/`.
2. Replace `assets/` (narration, captures, word PNGs — generate with
   `studio assets --regen-captions`), edit `project.json` (scenes,
   captions, timings, SFX).
3. `studio render projects/<new-name> --mode draft` → view QC frames →
   `studio render projects/<new-name> --mode final`.

## Adding a new style

Copy `styles/workgent/` to `styles/<name>/`, edit `style.json`
(palette, fonts, caption rule, world params, SFX paths), set
`"style": "<name>"` in the project's `project.json`.

## Requirements (all verified on this VM)

- Node v24.22.1, npm 10.9.4, ffmpeg 8.1.2 + ffprobe, Python 3.12.3 + PIL.
- faster-whisper 1.2.1 in `studio/.venv/` (system Python is PEP 668
  externally-managed; do not `pip install --user`). Models auto-download
  to `~/.cache/huggingface/` (tiny/base/small cached; small ≈ 500 MB).
- Chrome (for caption rendering): the existing binary at
  `~/workspace/tools/browsers/chrome/linux-158.0.8127.107/chrome-linux64/chrome`
  (driven by `produced/work/cdp.mjs`).
- HyperFrames 0.10.18 in `vendor/` — now used for `hf_scenes` (see
  `docs/hyperframes-notes.md` for its quirks: own headless-shell
  download, TMPDIR, 1 worker; the `/hyperframes` skill is NOT installed
  here, so the templates follow the AGENTS.md key rules instead).
- No GPU, no card, no accounts, ৳0. Nothing here sends anything anywhere.

## What M4 did (done) — what is still left (for M6+)

Done in M4 (Autonomous Director, 2026-12-07; full notes in `docs/m4-notes.md`):
- `studio batch` — weekly batch runner (L3 Scheduled): queue of scripts
  → finished videos + approval sheet in one sitting. Failure isolation
  (a bad item fails fast and never blocks the rest), incremental
  reporting (a killed batch still leaves an honest partial record),
  `batches/history.json` for the 2-week proof. Test batch: batch-1
  final PASSED (27.66s, 1080×1920, QC PASS, 4 QC frames viewed by
  hand — all clean); bad item failed in 0s as designed.
- Plan → engine re-timing: the director's scene windows now actually
  shape the render (per-scene time scales in `lib/engine.py`,
  `STUDIO_NO_RETIME=1` for the old-engine baseline). Proven on the
  flower-shop plan: bubbles, comment rows and tap-ring land at the
  plan's times instead of being cut off or bunched (frames compared
  new vs old engine at t=3.5/14.5/21.5s).
- Director refuses to invent client names: code-level enforcement in
  `lib/director.py` + critic rubric rule 7. Nameless idea → client
  blank + `client_missing: true`, critic blocks it; named idea + demo
  URL → kept, passes. No false positive.
- Robustness fixes found by testing: HyperFrames cache self-heal
  (permission drift killed a render — the studio now fixes the cache
  chain before every HF render), blueprint interpolation + one
  narration retry (TTS/Whisper flakiness: same audio gave 11 garbage
  words once, 67 clean words on re-run), subtitles JSON parse fix,
  segment-capture verification reporting (all 3 SAFAR segments now
  verified by text).
- GitHub push: snapshot push BLOCKED by the provider (`403 Resource
  not accessible by integration` — the GitHub MCP integration cannot
  write to the repo). Push-ready instead: local git repo at
  `files/studio-push/`, commit `8fd06c5`, 282 files, 15 MB, clean,
  including the binary assets the snapshot cannot carry. Exact missing
  step: `git push` needs authentication this VM does not have (see
  `docs/m4-notes.md` "Push state").

Still left (M6+ / calendar-time):
- The Actions workflow has never run on a real GitHub runner — first
  run on the pilot project is the proof (ffmpeg version, cache,
  artifacts). Blocked on the push (above). The push-ready snapshot at
  `files/studio-push/` is M4 state and stale after M5 — it needs
  re-snapshotting before any push.
- The live 2-consecutive-weekly-batches proof is calendar-time and
  CANNOT be completed in one session — needs two real weekly batches,
  7 days apart, zero failed renders, Ratul approving in one sitting.
- M6 (Pro Finish) is DONE — see below. M7 (Master Studio) follows
  after M6 proves itself. No ceiling: the studio keeps levelling as
  far as the technology allows.
## M5 — what was added (2026-12-07)

**Quality gap fixed first, then Pro Motion** (full diagnosis in
`docs/m5-quality-gap.md`, build notes in `docs/m5-notes.md`). Ratul
judged the M4 batch-1 re-render "very bad" vs hand-built v4; the
diagnosis (frame evidence, side-by-side) found the causes in order:
(1) Whisper word timestamps unreliable for Bengali (two models on the
same audio: mean abs start diff 0.543 s, max 1.98 s) + order-based
mapping → ±0.5–1.0 s caption drift; (2) fresh TTS re-render per produce
(25.36 s / 26.2 s / 24.3 s across runs); (3) fresh capture drift —
`scroll-behavior:smooth` froze the scroll clip, segment `findY`
matched big containers (COD and tap both landed at scroll 2899.75),
and the full-page scroll put the wrong page range at the engine's
trim times; (4) HF endcard brighter than v4's ffmpeg end card.
Fixes A–H: narration + timings **pins** (approved v3 narration +
pilot project.json timings — Whisper/TTS skipped); Whisper
determinism gate + difflib sequence alignment (two-model cross-check,
>0.25 s mean diff = re-run + loud flag); scroll-behavior override +
scroll-moved gate; card crops (products crop, fbmock comments band
800–1600); smallest-match `findY` + scroll-first mount (all 3
segments verified by text for the first time); HF endcard off for
Video 1; scroll range bound to hero→products-bottom (frac 0.31);
still-fallback for static viewports (COD 0.23 s → 1.53 s). **Base
re-render verified: 7/8 v4 checkpoints identical/matching, the 8th
an improvement (m5 shows the real reviews section where v4 shows a
white loading frame); bitrate within 2% of v4.**

**Pro Motion** (`lib/engine.py`, `lib/gen_particles.py`): (1) 3D
camera — Flow clip keeps pushing in 1.00→1.04 after the v4
push-through settles; grid-world (`grid_base`, scenes 3+7) pushes in
1.00→1.03 while the foreground stays fixed (parallax depth); (2)
particles — two gold-dust layers (`assets/brand/particles-far.png`,
`particles-near.png`, manifest 18→20 files) over grid-world scenes
only, drifting in opposite directions; (3) advanced kinetic type —
hook captions enter on a curve (scale 0.85 + overshoot, −24 px drift,
rise; settled positions identical); (4) pro easing — scene 7 logo
settle + gold line draw changed from linear to smoothstep.
Everything scale-aware via `tt()` / scene duration. **Measured on
the Video 1 script (`projects/m5-test`): produce 179.0 s, render
87.3 s, QC PASS (27.66 s, 1080×1920, 9.0 MB, bitrate 2,614,732 bps
vs v4 2,506,704). Frame evidence: camera push-in visible at t=6.5
(v4 vs m5 same instant, ~4% tighter); particles measured ~1.9× the
bright sky pixels at t≈9–9.5; arc entry visible at t=1.44/1.58
(entering word smaller + offset vs v4); gold line draw decelerates
(width increments 199→102→66→58→34). Base regression: all 8 v4
checkpoints still hold. Render cost of the motion layer: +44% cold
(60.5 s → 87.3 s) — M6 candidate: pre-compose particle drift into
the grid loop. Not built: per-dot twinkle, per-scene particle
density, true 3D perspective (needs HyperFrames CSS 3D — M7+
research).

## M6 — what was added (2026-12-07)

**Pro Finish** (full notes in `docs/m6-notes.md`). (1) **Colour
grading** — a real 32³ 3D LUT (`lib/grade.py` →
`assets/grade/workgent.cube`: S-curve, saturation 1.07, deep-green
shadows, warm-gold highlights; black stays exactly black), applied
as the last step of every scene, driven by script meta
`grade: workgent`. Frame evidence vs M5: gold elements warmer
(gold-pixel mean (185,167,84) vs (182,164,93)), sky deeper green;
Flow footage warm amber bokeh over deep green-teal shadows. (2)
**Multi-track audio + ducking** (`lib/audio.py`): narration + SFX
bus + brown-noise ambience as separate tracks, the bed ducked by a
`sidechaincompress` keyed on the narration (−26 dB, ratio 6);
measured from the written stems, not estimated: duck 6.6 dB (1–7 s)
and 10.1 dB (cash moment), voice 18.5 dB above the bed, final mix
mean −17.5 dB / max −1.5 dB. No music — SFX only. (3)
**Transitions** (`lib/transitions.py`): dip to black at 1→2 (0.5 s,
into the absolution beat) and a gold-edged deep-green curtain wipe
at 6→7 (0.4 s, one continuous function of global time, so the halves
join seamlessly) — both sync-safe, declared in script meta
(`transitions: 1-2=dip:0.5, 6-7=curtain:0.4`); QC is
transition-aware. (4) **Speed ramps**: Flow eye-rub at 0.6× under
"একই প্রশ্ন, প্রতিদিন, বারবার।" (`ramps: flow=3.8-5.3@0.6`,
piecewise `setpts`, continuous at both joints — at output t=5.5 M6
shows source 4.49 s vs M5's 4.95 s); the scene-5 scroll ramp stays
the fast ramp. Tap slow-mo rejected (that clip is fully static).
(5) **Particle optimisation**: the drift baked once into
`assets/grid/grid-loop-particles.mp4` (4.88 s, 13.7 s bake);
per-scene PNG overlays removed. **Honest render result: the
optimisation goal was NOT met** — M6 final measured 110.7 / 120.3 /
158.6 / 152.2 s across four forced runs vs M5's 87.3 s (the bake
helped scene 2: 26.8 s → 9.1–24.6 s, but the LUT costs more; the
VM's shared-CPU noise is large — scene 7 ranged 15.1–41.8 s across
identical runs). A concat-grade experiment (one LUT pass in the
concat) made scenes 40–60% faster but the extra re-encode cost
~35 s and totalled 128.5 s — tried and reverted. **Measured on the
Video 1 script (`projects/m6-test`): final QC PASS (27.64 s,
1080×1920, 9.9 MB), frames actually viewed** (t=2 grade, t=5.5
slow-mo, t=7.18 dip, t=11 grade, t=17 scroll, t=22.6/22.85 curtain,
t=24 end card). Bugs fixed along the way (all in `docs/m6-notes.md`):
setpts must be quoted AND in timebase units (seconds collapsed the
Flow clip to 3 frames); the ducking filter is `sidechaincompress`
(ms attack/release); filter labels are single-use (`asplit`); and a
B-fastest `.cube` write swaps R and B (gold turned cyan — caught by
counting gold pixels, not by the mean shift). Still manual: render
time is slower than M5 (M7 must address it); the director does not
yet CHOOSE transitions/ramps; only dip + curtain exist; one LUT for
all scenes.

## M7 — what was added (2026-12-07)

**Master Studio** (full notes in `docs/m7-notes.md`). (1) **The
director chooses, not the script** — new transitions `zoom` (punch
cut, 1.00→1.12), `flash` (solid gold frame at the cut), `cut`
(explicit hard cut) alongside dip/curtain (`lib/transitions.py`);
the engine's generic `finish()` applies any scene's in/out halves
(`lib/engine.py`). The director writes a cut plan (every boundary
with `why` + lesson citation; at most one Flow ramp) into the plan,
and `studio choose-cuts` re-cuts an existing script without
changing its words (`lib/director.py`). Proof: the Video 1 SAFAR
script re-rendered with the director's cuts (`projects/m7-test`) —
dip 1-2, cut 2-3, **zoom 3-4** (M6 had a hard cut), cut 4-5, cut
5-6, curtain **0.6** (M6: 0.4), ramp [3.8,5.3]@0.6; final
QC PASS (27.64 s, 1080×1920, 10.0 MB), frames actually viewed
(zoom punch-in at t=13.15, curtain 0.6 mid-sweep at t=22.5, scroll
and end card matching M6/v4). (2) **Format invention** — Format 2
"দামের হিসাব" (The Price List): NUMBER hook → itemised receipt →
demo-scroll proof → payoff; no human, no bubbles, no absolution
beat (`lib/formats.py`, `studio format`, spec
`formats/pricelist-safar.json`, doc `docs/m7-format-pricelist.md`).
Test render QC PASS (25.07 s, 1080×1920), frames viewed for all
four beats; real data only (3 real demo prices, SAFAR publishes
zero prices). (3) **Learning from performance, honestly** — NEW
`lib/lessons_apply.py`: deterministic lesson rules (L1
absolution-dip, L2 no-HF-endcard, L3 Whisper small, L4
script-words timings, L5 draft-first) applied after the draft and
recorded as before/after in the plan. A/B proof: the WITH-lessons
direct run's plan carries 3 lesson applications + a production
block and critic 9/10 first try; the WITHOUT-lessons run has none
and blocked 6/10 first try (invented follower count). Honest
finding: the lesson PROMPT block did not change cut choices
(identical in the choose-cuts A/B) — the deterministic rules are
the reliable mechanism, not the prompt. And the honest limit:
there is still no real performance data (first Reel posted today),
so learning from views/comments can only start once real data
exists; nothing was faked. (4) **Render time — honest result: NOT
fixed.** The 16³ LUT (`assets/grade/workgent16.cube`) is visually
identical (gold pixels within 0.5%) but does NOT measurably speed
up rendering (scene 7: 22.0 s vs 21.7 s; scene 3's gap is one noisy
32³ run) — the LUT is not the bottleneck, so 32³ stays the
default; the M7 final took 224.0 s wall vs M6's 110.7–158.6 s,
with scenes 1 (127.2 s) and 5 (69.0 s) dominating. Bugs fixed
along the way (all in `docs/m7-notes.md`): a mono narration as
the sidechain key truncates the ducked stem (8.62 s / 3.51 s of
25.36 s — the first M7 final shipped without its SFX after 3.5 s
and was re-mixed; the truncation is intermittent and un-root-caused,
so `build_mix` now measures the stem and retries up to 3 times,
then raises instead of shipping); PIL textbbox anchor offset
clipping large Bengali glyphs; Video-1-specific duck-measurement
windows (now caller-supplied); standalone `studio qc` flagging the
declared dip (now transition-aware); the rewrite path losing
`draft_model`; a duplicate `call_gemini`. Gemini free-tier 503s
are transient — the director now falls back to
`gemini-3-flash-preview` and records the model used. Still manual:
render time (M8 must attack scenes 1 and 5, not the LUT); the
sidechaincompress truncation is contained, not root-caused;
director taste is still narrow (transitions + one ramp); real
performance learning waits on real data; GitHub push still blocked
(403) and the `studio-push/` snapshot is M7-stale.
