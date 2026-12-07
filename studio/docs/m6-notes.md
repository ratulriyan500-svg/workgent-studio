# M6 — Pro Finish (2026-12-07)

Premiere Pro-level finishing on top of M5: one consistent cinematic
grade, multi-track audio with ducking, real transitions, story-driven
speed ramps, and the M5 render-cost optimisation (particle bake).
Test bed: the Video 1 (SAFAR) script again (`projects/m6-test`),
frame-compared against approved v4 and the M5 test render.

## What was built

### 1. Colour grading — `lib/grade.py`, `assets/grade/workgent.cube`
A real 3D LUT (32^3), generated from the WorkGent palette, applied as
the last video step of every scene (`lut3d` after the fade in
`Engine.render_scene`, driven by project.json `"grade": "workgent"`):
- gentle S-curve contrast (±0.0225 at 0.25/0.75)
- saturation 1.07 around luma
- deep-green shadow tint (−0.012R/+0.030G/−0.005B below luma 0.35)
- warm-gold highlight tint (+0.025R/+0.008G/−0.030B above luma 0.6)
- black maps to exactly (0,0,0) — asserted — so dip/fade-to-black
  still reaches true black; white stays ~252.

**Frame evidence (viewed):** t=11 grid world vs M5 — gold elements
preserved and warmer (gold-pixel mean RGB (185,167,84) vs M5
(182,164,93); 22,102 gold-ish pixels vs 21,497); sky deeper green
(frame mean B 62.4 → 56.1). t=2 Flow — teal footage now has warm
amber bokeh against deep green-teal shadows. t=24 end card — warm
cream logo, gold EP 1 pill and line over the deep-green grid world.

**The .cube order bug (caught by frame-viewing, not by the mean
shift):** the first LUT was written B-fastest, which swaps R and B
under ffmpeg's .cube reader — gold turned CYAN (21,497 gold pixels
→ 43; cyan pixels 3,340 → 27,864). The frame mean shift looked fine
(R+4.6/B−11.6) because most of the frame is dark; only counting the
gold pixels exposed it. Fixed: R fastest (B outer, G middle, R
inner). `grade.py --verify` now includes a swatch check (pure red
stays red, pure gold stays gold R>G>B) so this class of bug is caught
at generation time. Lesson: **a mean colour shift does not prove a
grade is correct — check saturated pixels by name.**

### 2. Multi-track audio + ducking — `lib/audio.py`
`Engine.mix_audio` now delegates to `lib/audio.py::build_mix`:
three separate tracks — narration (Measured Clock, on top), SFX bus
(14 events, `amix`), ambience (brown noise, lowpass 400 Hz, −29 dB
so the video never sounds dead-quiet) — and the SFX+ambience bed
runs through a `sidechaincompress` keyed on the narration
(threshold −26 dB, ratio 6, 5 ms attack, 250 ms release). Stems are
written next to the video (`out/bed_noduck.wav`, `out/bed_ducked.wav`)
and the ducking is MEASURED from them, not estimated.

**Measured (final render, deterministic across runs):**
- duck depth 1–7 s window (narration + pings): bed −34.2 dB →
  −40.8 dB = **6.6 dB duck**
- duck depth at the cash moment (18.9 s): −18.2 dB → −28.3 dB =
  **10.1 dB duck**
- narration mean −22.3 dB vs ducked bed −40.8 dB in the same window =
  **voice 18.5 dB above the bed**
- final mix mean −17.5 dB, max −1.5 dB (loudnorm I=−16, TP=−1.5)

No music — SFX only, per the style file.

### 3. Transitions — `lib/transitions.py`
Two sync-safe techniques (no overlap, so narration/caption timing
never moves — total duration preserved exactly), declared in the
script meta / project.json `"transitions"`:
- **dip** (`1-2=dip:0.5`): scene 1 fade-out lengthens to 0.25 s,
  scene 2 fade-in 0.25 s — a dip to black across the cut, into the
  absolution beat (style file §6). Frame evidence (viewed): t=7.18
  is pure black; QC black 7.17–7.47 s sits inside the declared dip
  window (QC is transition-aware — see below).
- **curtain** (`6-7=curtain:0.4`): a deep-green panel
  (`assets/brand/curtain-panel.png`, 12 px gold stripe on its leading
  edge) sweeps across the frame, centred on the cut — half in scene 6,
  half in scene 7. The panel x is ONE continuous function of GLOBAL
  time (x = W − 2W·p), so the halves join seamlessly. Frame evidence
  (viewed, draft): t=22.6 — panel covering the right ~40%, gold stripe
  at 60% width exactly as computed; t=22.85 — panel sweeping off left,
  end card revealed on the right.

### 4. Speed ramps — engine `setpts`, project.json `"ramps"`
- **Flow slow-mo** (`ramps: flow=3.8-5.3@0.6`): the eye-rub in the
  Flow clip (source 3.8–5.3 s, located by frame-diffing the clip:
  hand down ~3 s, rising ~4 s, rubbing ~5 s) plays at 0.6× under
  "একই প্রশ্ন, প্রতিদিন, বারবার।" — the repetition beat slows down
  while the chat bubbles keep popping at full speed. Piecewise
  `setpts`, continuous at both joints, so nothing after the ramp
  shifts. Frame evidence (viewed): at output t=5.5, M6 shows source
  4.49 s (hand just reaching the eye, head upright) vs M5's source
  4.95 s (hand fully covering the face) — an earlier pose at the same
  output time. The tap slow-mo was REJECTED (the tap clip is
  completely static — all frames identical — so slow-mo on it is
  meaningless).
- **Scroll fast ramp**: the existing scene-5 scroll ramp (1.5×→0.75×,
  tt-scaled) is kept as the fast ramp. Frame evidence: t=17 shows the
  product grid (scroll_end_frac 0.31 still holds).

### 5. Particle optimisation — baked grid loop
`assets/grid/grid-loop-particles.mp4` (4.88 s, baked once in 13.7 s):
the M5 two-layer particle drift (far down 40 px, near up 30 px,
smoothstep over 4.88 s, 0.5 s fade-in) pre-composed into the loop.
`grid_base` + scene 2 now use it; the per-scene `particles_overlay`
calls in scenes 2/3/7 are removed (method deleted from the engine;
PNGs + `lib/gen_particles.py` kept as the bake source). Baked clip
verified: +1,572 bright pixels vs the raw loop at t=2.0.

## Render time — honest result: the optimisation goal was NOT met

M5 final: **87.3 s**. M6 final (per-scene grade), four forced runs:
**110.7 s, 120.3 s, 158.6 s, 152.2 s** (draft: 51 s). The particle
bake DID help where it applies — scene 2: 26.8 s (M5) → 9.1–24.6 s
across M6 runs; scene 3 mixed — but the grade LUT costs more than
the bake saves, and the VM's shared-CPU noise is large (scene 7
ranged 15.1–41.8 s across identical runs; scene 3 10.2–31.5 s), so
single-run per-scene comparisons are unreliable. The wall-time gap
is real (all four M6 runs slower than M5's 87.3 s), the exact size
is not pinnable on this VM.

**Concat-grade experiment (tried, reverted):** moving the LUT to a
single finishing pass in `concat_scenes()` made every scene 40–60%
faster (scene 1: 78.2 → 38.1 s) — proving the per-scene LUT cost —
but the extra full-video re-encode cost ~35 s and the total was
WORSE: 128.5 s vs 110.7/120.3 s per-scene. Reverted to per-scene
grading (faster measured total; concat stays a copy). M7 ideas: a
16^3 LUT, baking the LUT into the intermediate encodes, or
measuring on a quieter machine to separate signal from VM noise.

## Bugs found and fixed during M6 (all in this build)
1. **setpts commas** — an unquoted `if(lt(...),...)` inside `setpts`
   breaks the filtergraph parser ("No such filter: '3.80)'"). The
   expression must be single-quoted (the existing zoom expressions
   survive only because they sit inside quoted `scale=w='...'`).
2. **setpts units** — setpts expressions are in TIMEBASE units, not
   seconds. Writing seconds collapsed the Flow clip to 3 frames /
   0.1 s and blacked out scene 1 for 4.5 s (QC caught it). Every
   second-value must be divided by TB (`PTS+0.55/TB` form).
3. **Filter name** — the ducking filter is `sidechaincompress`, not
   `sidechaincompressor`; attack/release are in ms; no `detection`
   option.
4. **Filter labels are single-use** — a label feeding two consumers
   ("Output with label 'bed' does not exist...") needs `asplit`
   (`[bed]asplit=2[bedstem][bedduck]`, same for `[narr]` and
   `[ducked]`).
5. **.cube order** — see §1: R fastest, not B fastest. Gold → cyan
   until fixed.
6. **A service restart mid-render** left a 48-byte partial scene6.mp4;
   the cache manifest (written only after a successful render) did not
   claim it, so the next run re-rendered it. Cache design held.

## QC
Final render QC PASS (27.64 s, 1080×1920, 30 fps, 9.9 MB,
audio mean −17.5 dB / max −1.5 dB). Black frames: opening 0.2 s +
dip 7.17–7.47 s only, both expected (QC now takes
`transition_bounds` — declared dip windows — via
`studio.py::transition_windows`). Frames actually viewed: t=2
(Flow + grade), t=5.5 (slow-mo pose vs M5), t=7.18 (dip black),
t=11 (grade on grid world vs M5), t=17 (scroll + ramp), t=22.6 /
t=22.85 (curtain both halves), t=24 (end card). Draft QC PASS too.

## Files
- NEW `lib/grade.py` (LUT generator + `--verify` with swatch check),
  `lib/transitions.py` (curtain panel + parse + `curtain_x`),
  `lib/audio.py` (multi-track mix + ducking + measurement),
  `assets/grade/workgent.cube`, `assets/grid/grid-loop-particles.mp4`,
  `assets/brand/curtain-panel.png`, `docs/m6-notes.md` (this file).
- CHANGED `lib/engine.py` (grade LUT per scene, dip + curtain,
  Flow ramp, baked grid loop, `mix_audio` → `lib/audio.py`,
  `scene_inputs` for LUT/baked clip/panel), `lib/qc.py`
  (transition-aware black check), `lib/blueprint.py` (meta parsing
  for `grade` / `transitions` / `ramps`), `studio.py`
  (`transition_windows`, audio report in build/concat reports),
  `scripts/video1.script.md` (M6 meta), `assets/manifest.json`
  (23 files, verified OK).
- `projects/m6-test/`: draft + final renders, build reports,
  `out/bed_noduck.wav` + `out/bed_ducked.wav` stems.
- Script meta (the M6 contract, data-driven — no hardcoded times in
  the engine): `grade: workgent`, `transitions: 1-2=dip:0.5,
  6-7=curtain:0.4`, `ramps: flow=3.8-5.3@0.6`.

## Still manual / not done
- Render time: M6 is slower than M5 (see above) — the M5
  optimisation goal is unmet; M7 must address it (16^3 LUT, bake
  the grade, quieter measurement).
- Transitions/ramps are declared per project in the script meta —
  the director does not yet CHOOSE them (M7: director picks the
  transition and ramp from the story, with the critic gating it).
- No new transition types beyond dip + curtain (whip pan, blur wipe
  are M7 candidates).
- The grade is one LUT for all scenes — no per-scene grade variants
  (e.g. warmer on the end card) yet.
- GitHub push still blocked (403, M4 state) — the snapshot at
  `files/studio-push/` is now M4-stale AND M5/M6-stale; needs
  re-snapshotting before any push.
