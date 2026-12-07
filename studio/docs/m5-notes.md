# M5 — Pro Motion: build notes (2026-12-07)

M5 does two things, in order: (1) diagnose + fix the automated
pipeline's quality gap vs hand-built v4 (see `docs/m5-quality-gap.md`
— FIXED, verified side-by-side); (2) build After Effects-level motion
on the fixed base. This file is (2).

## What Pro Motion adds (all scale-aware via `tt()` / scene duration)

### 1. 3D camera moves — `lib/engine.py`
- **Scene 1 Flow clip, continuous slow push-in.** The v4 clip already
  pushed out 1.22 → 1.00 over 0.6 s and then froze. M5 keeps that
  push-through, then the camera keeps pushing in slowly, 1.00 → 1.04
  across the rest of the scene (smoothstep, scene-local time via
  `tt(1, …)` and the scene duration). At the t=2 QC frame the drift is
  ~0.2% (invisible); by the scene end it is 4% — a living frame.
- **Grid-world push-in (`grid_base`, scenes 3 + 7).** The grid floor
  scales 1.00 → 1.03 over the scene (smoothstep on scene duration)
  while the foreground (split cards in scene 3, logo/CTA in scene 7)
  stays fixed — that relative motion IS parallax depth, per the style
  file §7 ("cards drift slightly faster than the grid"). Scene 2's
  world-build clip is untouched (it already animates).
- Existing camera work kept: the bubble-burst push-through, the logo
  zoompan settle, the CTA bounce.

### 2. Particles — `lib/gen_particles.py` + `engine.particles_overlay()`
- Two gold-dust layers, generated once into `assets/brand/` (manifest
  now 20 files): `particles-far.png` (~70 tiny faint dots, 1–3 px) and
  `particles-near.png` (~35 larger brighter dots, 3–7 px, + 6 soft
  bokeh circles). WorkGent gold #C9A24B + warm white, fixed seed.
- The engine overlays both on the grid-world scenes only (2, 3, 7 —
  never over footage), drifting slowly in OPPOSITE directions (far
  down 40 px, near up 30 px, smoothstep over the scene duration) with
  a 0.5 s fade-in. The layers are 40 px taller than the frame, so the
  drift never exposes an edge. No per-dot animation — the two layers'
  drift + the grid's own motion carry the life. Restraint: sparse,
  faint; the picture does the shouting.

### 3. Advanced kinetic typography — `engine.caption(arc=True)`
- The hook captions (cap1/cap2/cap3, scene 1) now enter along a slight
  curve: each word scales up from 0.85 with overshoot
  (`ease_out_back`) while drifting in from the side (−24 px) and
  rising — a curved path, not a straight pop. The slam word keeps its
  own branch (scale + shake). Settled positions are IDENTICAL to the
  plain pop, so frames after the words settle are unchanged; only the
  0.25 s entry is different. Bengali shaping rule respected: whole
  words only, never per-character.

### 4. Pro easing — audit + fixes
- Audited every motion expression: `ease_u` is only ever used wrapped
  in `smooth()` (smoothstep) or `ease_out_back`; `slide_x` is an
  ease-out cubic; caption pops are cubic; the CTA bounce is a sine.
- The two genuinely LINEAR ramps were in scene 7: the logo settle
  zoompan (`1.15-0.15*clip(on/12,0,1)`) and the gold line draw
  (`clip(t/0.4,0,1)`). Both are now smoothstep — they decelerate into
  place instead of stopping dead. Neither changes the t=24 QC frame
  (both complete in 0.4 s; the frame is 1.28 s into the scene).
- Deliberately NOT changed: `slide_x`'s easing (the cards' slide is
  part of the approved v4 choreography — changing it would move the
  t=11 QC frame). Pro easing is additive here, not a re-time of the
  approved moves.

## Scale-awareness
Every new motion time goes through `tt(n, …)` (scene-local, scaled by
the director's plan window) or the scene duration — never hardcoded
seconds. A director plan with different scene windows re-times the
push-ins, the particle drifts, and the arc entries with the scene.

## Test render + QC — MEASURED (2026-12-07, Pro Motion run, `projects/m5-test`)
- Produce: **`studio produce scripts/video1.script.md --project-dir projects/m5-test --mode final` → 179.0 s total.** Pins skipped TTS + Whisper (narration PINNED 25.4 s, timings PINNED from the pilot's v4 actuals). Render 87.3 s; scenes: 1: 54.5 s, 2: 26.8 s, 3: 19.7 s, 4: 5.2 s, 5: 17.1 s, 6: 8.1 s, 7: 22.9 s. Subtitles 3.6 s (13 cues, 0 problems).
- **Render cost of Pro Motion: +44% cold** vs the fixed-base run 1 (60.5 s → 87.3 s). The Flow push-in's per-frame `scale` (scene 1: ~35 s → 54.5 s) and the two full-frame particle overlays (scenes 2/3/7 roughly doubled) are the cost. Candidate M6 optimisation: pre-compose the particle drift into the grid-loop video once per scene instead of per-frame overlays.
- Output: **27.66 s, 1080×1920, 30 fps, H.264 + AAC mono, QC PASS**, 9,040,437 bytes. **Bitrate 2,614,732 bps vs v4's 2,506,704 (+4.3%)** — the added particle detail at the same CRF 18; the M4 batch-1 deficit (30% low) is gone.
- **Base regression — all 8 v4 checkpoints hold** (side-by-side vs v4, viewed): t=2 identical; t=8.5 identical (full "এটা আপনার দোষ না", দোষ gold); t=11 matches (comments-only PAGE, products WEBSITE, same slide, "একদিকে" pill); t=14 identical ("আছে, উত্তর" pill); t=17 matches (product grid, same caption); t=20 matches (COD section); t=24 identical (full end card); t=21.5 is the known IMPROVEMENT (v4 shows a mostly-white loading frame; m5 shows the real reviews section). The Pro Motion layer did not move the base.
- **Pro Motion evidence (each viewed in frames, named timestamps):**
  1. **Camera push-in — t=6.5, v4 vs m5 same instant:** the m5 frame is visibly tighter (man's head larger, background cropped ~4% closer); v4's framing is wider. Within the m5 video, t=0.8 → t=6.5 also tightens. (The Flow clip itself has a slow push-in from the footage; M5's 1.00→1.04 adds on top of it.)
  2. **Particles — t≈9–9.5 (scene 2 sky) and t=25 (scene 7 sky):** side-by-side sky crops show clearly denser gold dust in m5. Measured (sky strip y 0–700, luminance > 50): t=9.0 v4 688 bright px → m5 1,352 (**1.97×**); t=9.5 v4 752 → m5 1,413 (**1.88×**). Subtle by design — extra dust, not a blizzard.
  3. **Arc kinetic type — t=1.44 and t=1.58 (cap1 words "দাম"/"কত?" entering):** zoomed crops show m5's entering word visibly SMALLER and offset (mid-arc, ~0.87 scale, drifted left) vs v4's same-instant word at full size mid-fade. By t=1.70 both are settled and IDENTICAL, as designed.
  4. **Pro easing — gold line draw, scene 7 (22.72–23.12 s):** measured line widths 0 → 199 → 301 → 367 → 425 → 459 px at 0.04 s steps — increments shrink monotonically (199, 102, 66, 58, 34), i.e. the draw decelerates into its stop instead of moving linearly. Honest caveat: the early-sample absolute widths are contaminated by the settling logo's gold pixels in the same row band, so this is evidence of an eased draw with a soft stop, not a clean smoothstep curve fit. Full width (459 ≈ 460 px) reached by 23.16 s as designed; the t=24 frame is unchanged.
- **Verdict: M5 acceptance met.** Quality gap FIXED (run 2) and still fixed under the motion layer; ≥3 distinct new techniques visible in viewed frames (4, counting easing); QC passed with frames actually viewed; times measured above.

## What is still manual / pending
- The particles are two fixed layers (far/near). Per-dot twinkle and
  per-scene particle density are NOT built — the two-layer drift was
  judged enough for M5; twinkle is an M6/M7 candidate if a video
  ever reads as still.
- The camera push-ins are scale-only (zoom + centred crop). True 3D
  perspective (keystone/rotation in depth) is NOT possible with the
  ffmpeg filters used — that is an M7+ research item (HyperFrames
  CSS 3D transforms are the likely route).
- M6 (Pro Finish: colour grading, multi-track audio + ducking,
  transitions, speed ramps) follows after M5 proves itself.

## Files changed (M5)
- `lib/engine.py` — grid_base push-in, particles_overlay, scene 1
  Flow push-in, caption arc, scene 7 easing, scene_inputs for the
  particle PNGs (cache invalidation).
- `lib/gen_particles.py` (new) — generates the two particle layers.
- `assets/brand/particles-far.png`, `assets/brand/particles-near.png`
  (new), `assets/manifest.json` (18 → 20 files).
- `lib/blueprint.py` — sequence alignment (difflib), timings pin.
- `lib/produce.py` — narration/timings pins, Whisper determinism
  gate, scroll-moved gate, products crop, scroll_end_frac.
- `lib/gen_v4_assets.py` — `--site-products`, `--fbmock-crop`.
- `lib/capture.mjs` — scroll-behavior override, `--scroll-end-frac`.
- `lib/capture_segments.mjs` — smallest-match findY, scroll-first
  mount, still fallback for static viewports.
- `scripts/video1.script.md` — pins, scroll_end_frac 0.31, HF
  endcard off.
- `docs/m5-quality-gap.md` (new) — the full diagnosis + verification.
