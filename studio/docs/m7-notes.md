# M7 — Master Studio (2026-12-07)

**Status: DONE.** The studio now edits with taste instead of following
declarations: the director chooses transitions/ramps and says why, it
invented a second reel format, and it consults past lessons when
planning — with the learning mechanism proven by A/B. ৳0 spent,
nothing published or sent, no keys in chat or files, no music (SFX
only).

## 1. The director chooses, not the script

**New transitions** (`lib/transitions.py`): `zoom` (punch cut —
whole frame scales 1.00→1.12 over the last half-duration, cap 0.35s,
smoothstep both ends), `flash` (solid gold frame flashes at the cut —
fades gold IN over the last min(half, 0.25)s, OUT over the first
min(half, 0.25)s, meeting at full gold at the cut; asset
`assets/brand/flash-gold.png`, solid gold #C9A24B), `cut` (explicit
hard cut — a choice, not an omission). `KNOWN_TYPES = {dip, curtain,
zoom, flash, cut}`; `parse()` drops unknown types with a warning
(proven: `whip` dropped). `lib/engine.py` gained a generic
`finish()` — applies the declared in/out halves for ANY scene (zoom
scale first, then curtain/flash overlays, then fades last) — and
`flash_overlay()`; `scene_inputs()` now adds the curtain panel /
flash frame to ANY scene that declares them (was hardcoded to
scenes 6/7).

**Director cut plan** (`lib/director.py`): PLAN_SCHEMA gained `cuts`
(transitions for all 6 boundaries, each with `why` + `lesson`
citation; at most ONE ramp, Flow clip only, window inside the 7.93s
Flow clip, factor 0.4–0.9) and `hf_endcard` (true only if the HF
motion is worth ~32s + a brighter look; default false). `plan_to_script`
writes `transitions:` / `ramps:` / `grade: workgent` from the plan's
cuts, and `hf_scenes: 7=endcard` ONLY when `hf_endcard` is true.
`load_style()` lists lesson IDs explicitly so the director cites
real IDs. NEW `_real_lesson_ids()` + `_validate_lesson_citations()`
— invented lesson citations are stripped with a warning (proven:
the no-lessons run invented `style-file-v3-sec6` ×7 and all 7 were
stripped; a `[black-at-scene-boundary-is-a-fade]` citation with
literal brackets was also caught — the validator now strips
surrounding `[]` and normalises). NEW `choose_cuts(script_path,
idea, use_lessons)` — the director chooses cuts for an EXISTING
script (words unchanged): validates boundaries/types/durations
(0.3–0.8s), Flow ramp window, factor; fills missing boundaries
with explicit cuts; applies L1; writes the choices into the script
meta and a `cuts.json` next to the script with full reasons +
lesson_applications. `direct()` gained `use_lessons` + `--no-lessons`
flag. `call_gemini` gained a fallback: primary
`gemini-3.5-flash-lite`, on failure one retry with backup
`gemini-3-flash-preview`; the model actually used is recorded in
`LAST_MODEL_USED` and in the plan as `draft_model` (fallback is
visible, never silent). **Critic** (`lib/critic.py`): rubric rule 8
added — cuts serve the story; a transition that fights its beat
fails. **Blueprint** (`lib/blueprint.py`): transition-type
validation — unknown types dropped with a warning. **CLI**
(`studio.py`): `studio choose-cuts <script.md> [--idea...]
[--no-lessons]` and `studio direct ... [--no-lessons]`.

**Gemini 503s during this phase:** the first choose-cuts call 503'd
once, then succeeded after a 20s sleep; the long `direct` prompt
503'd three times in a row (even after a 45s sleep) until the
backup-model fallback was added — then the primary failed and the
backup `gemini-3-flash-preview` succeeded. Gemini free-tier 503s
are transient; the fallback is now the standing mechanism.

**Proof render** (`projects/m7-test`, Video 1 SAFAR script with the
director's cuts from `scripts/video1-m7.script.md` + `scripts/cuts.json`):
director's choices — 1-2 dip 0.5, 2-3 cut 0.4, **3-4 zoom 0.5**
(M6 had a hard cut here), 4-5 cut 0.4, 5-6 cut 0.4, 6-7 curtain
**0.6** (M6: 0.4), ramp flow [3.8, 5.3]@0.6. Draft 160.2s wall /
152.7s render, QC PASS (720×1280). Final 224.0s wall / 213.8s
render, QC PASS (27.64s, 1080×1920, 30fps, 10.0 MB, audio
−19.7/−1.5 dB after the re-mix below; black only opening 0.2s +
dip 7.17–7.47s). **Frames viewed (final):** zoom at t=13.15
(DEMO pill cropped to "DEM…", frame visibly tighter than t=12.95)
settling into scene 4 at t=13.7; curtain 0.6 mid-sweep at t=22.5
(deep-green panel + gold edge at the computed position) and
t=22.9; scroll checkpoint t=17.0 and end card t=24.0 match M6/v4.
The 8 v4 checkpoints hold except at the transition moments, where
the director's choices differ by design.

## 2. Format invention — "দামের হিসাব" (The Price List)

Full doc: `docs/m7-format-pricelist.md`; registry:
`formats/README.md`; spec: `formats/pricelist-safar.json`;
builder: `lib/formats.py` (`studio format <spec> --out <dir>`).
Shape: **NUMBER hook → ITEMISED receipt → PROOF (demo scroll) →
payoff.** No Flow human, no bubbles, no absolution beat, no
Page-vs-Website split — the number hooks, the receipt proves.
Real data only: 19 unique demo products; receipt uses 3 real demo
prices (Mystic Teal ৳২,১৯০, Ivory White ৳১,৬৯০, Classic White
৳১,৪৯০ — labelled DEMO on screen); SAFAR publishes ZERO public
prices, so "পেজে দাম: ইনবক্স" is the page's real state. Test render
`projects/m7-format-pricelist/out/pricelist-safar-final.mp4`:
25.07s, 1080×1920, 30fps, 3.4 MB, QC PASS; video render 87.8s.
Beats measured from per-line TTS: hook 0–3.11s, receipt
3.11–19.15s, proof 19.15–22.78s, payoff 22.78–25.06s. Frames
viewed: giant gold ১৯ hook, two receipt rows clean (৳ glyph
correct), proof = demo scroll with prices + DEMO pill + "ডেমোতে
দাম লেখা আছে" pill, payoff = logo + "কমেন্টে লিখুন ডেমো।" +
disclaimer + URL. Audio duck measured at this format's own windows:
2.8 / 7.0 / 5.0 dB; voice 13.5 dB above the ducked bed; final mix
−19.4/−1.4 dB.

## 3. Learning from performance — the mechanism, honestly

**NEW `lib/lessons_apply.py`:** deterministic lesson rules applied
after the draft, each recorded as (lesson, before, after, reason).
L1 absolution-dip (boundary into the scene named "absolution" must
be dip 0.5 — overrides a different choice); L2 hf-endcard (Demo
Diary must NOT declare an HF endcard — HF renders brighter and
drifts from the approved v4 ffmpeg end card, and costs ~32s); L3
transcribe-small (production.transcribe_model = "small"); L4
timings-script-words (production.timings =
"script-words-retimed, never Whisper text"); L5 draft-first
(production.iterate = "draft-first-then-final"). `apply_to_plan()`
(L1–L5) and `apply_to_cuts()` (L1 only). The module's docstring
records the honest limit: the rules encode RENDER measurements
only; no audience-performance learning exists yet.

**A/B evidence (full `direct`, SAFAR idea, same demo URL):**

| | WITH lessons (`directed/m7-ab-lessons/`) | WITHOUT lessons (`directed/m7-ab-nolessons/`) |
|---|---|---|
| Critic round 1 | **9/10 PASS** | **6/10 BLOCK** (invented "আট হাজার ফলোয়ার" vs the idea's 8.6K) → rewrite → 10/10 PASS |
| `hf_endcard` | False | False (the LLM chose false on its own — the deterministic L2 rule is the guarantee, not the prompt) |
| `production` | transcribe_model=small, timings=script-words-retimed, iterate=draft-first-then-final | null |
| `lesson_applications` | 3 entries with before/after (L3, L4, L5) | none |
| Cuts | 1-2 cut, 2-3 dip, 3-4 zoom, 4-5 cut, 5-6 zoom, 6-7 curtain; ramp [3.8,5.3]@0.6 | 1-2 cut, 2-3 dip, 3-4 zoom, 4-5 cut, 5-6 cut, 6-7 curtain; ramp [4.0,5.5]@0.7 |
| `draft_model` | gemini-3-flash-preview (fallback — primary 503'd) | (missing — the rewrite path lost it; fixed after, see Bugs) |

**Choose-cuts A/B** (Video 1 script, stripped of transitions first):
WITH lessons and WITHOUT lessons chose **identical** cuts
(dip 1-2, cut 2-3, zoom 3-4, cut 4-5, cut 5-6, curtain 0.6,
ramp [3.8,5.3]@0.6); the no-lessons run invented 7 lesson
citations, all stripped. **Honest finding: the lesson prompt
block did NOT change the director's cut choices** — the choices
are stable across runs, and the LLM's run-to-run variation (run 1
vs run 2: zooms at 2-3/4-5 vs cuts) is larger than any lesson
effect. The style file itself (§6 dip, §9 end card) already drives
the same decisions. **The deterministic lesson rules are the
reliable learning mechanism, not the prompt block** — and the
production-block diff (present with lessons, absent without) is
the demonstrable evidence. L1 never fired in any run because the
director chose dip at the absolution boundary on its own every
time; the rule stands as a guardrail for the day it doesn't.
The director independently re-found the M6 ramp window
[3.8,5.3]@0.6 in all three choose-cuts runs and in the lessons
direct run.

**Honest limit (unchanged):** there is still almost no real
performance data — the first Reel was posted today (2026-12-07)
and no view/comment data has been collected. Learning from real
views/comments can only start once real data exists. Nothing here
is faked: no performance numbers were invented, and the lessons
indexed are render measurements (10 total after `studio learn`:
9 old + 1 new M7 draft-render lesson).

## 4. Render time (M6 open item) — honest result: NOT fixed

**16³ LUT experiment:** generated with `python3 lib/grade.py
--size 16 --out assets/grade/workgent16.cube` (110 KB vs 885 KB
for 32³). Swatches pass (black stays 0, gold R>G>B). On the same
M6 frame: gold pixels 22,100 (32³) vs 22,106 (16³); mean RGB
(51.9,67.4,52.6) vs (51.8,67.4,52.7) — visually identical.
Per-scene timing, 2 runs each, isolated (`--only`, `--force`):

| Scene | 32³ | 16³ |
|---|---|---|
| 3 | 17.6s, 9.9s (mean 13.8s) | 9.5s, 9.4s (mean 9.5s) |
| 7 | 22.0s, 22.0s (mean 22.0s) | 22.3s, 21.1s (mean 21.7s) |

Frame comparison 32³ vs 16³: scene 3 gold 25,207 vs 25,193,
mean (57.5,71.5,61.1) vs (58.0,71.4,61.1); scene 7 gold 24,665
vs 24,551, mean (14.6,33.4,21.0) vs (15.2,33.3,21.0) — identical.
**Verdict: the 16³ LUT does NOT measurably speed up rendering.**
Scene 3's apparent gap is one noisy 32³ run (17.6s vs 9.9s on
identical input — VM noise, not LUT cost); scene 7 is identical.
The LUT is not the bottleneck — scene render time is dominated by
the HyperFrames/browser compositing and encoding, not the lut3d
filter. **Decision: keep 32³ as the default** (no proven benefit
to switching); `workgent16.cube` stays available. The M7 final
itself was slower than M6's range (224.0s wall / 213.8s render vs
M6's 110.7–158.6s) — per-scene: 1: 127.2s, 2: 42.8s, 3: 33.9s,
4: 16.3s, 5: 69.0s, 6: 34.2s, 7: 40.3s. Scenes 1 (Flow clip) and
5 (scroll) dominate. The director's zoom/curtain add a little
cost, but a single run cannot separate that from VM noise.
**M8 must attack scenes 1 and 5, not the LUT.**

## Bugs found and fixed in M7

1. **Ducked stem truncation (serious — caught before shipping,
   then caught AGAIN by the guard).** A mono narration as the
   sidechain key made `bed_ducked.wav` 8.62s long in the format
   build (the final mix's bed went silent after 8.62s). First fix:
   `aformat=channel_layouts=stereo` on the narration in
   `lib/audio.py::build_mix` + stereo narration in `lib/formats.py`.
   Then the M7 FINAL render's stem came out **3.51s** anyway — its
   video shipped without SFX/bed after 3.5s (cash moment −20.6 dB
   vs M6's −15.3 dB; the cha-ching was missing). The truncation is
   INTERMITTENT and never root-caused: the same code/inputs gave
   25.36s on one attempt and 3.46s on the immediate retry, and
   12/12 standalone runs (even 4-way parallel) came out
   full-length. Fix that stands: **guard + retry in `build_mix`**
   — after the mix, the stem duration is measured with ffprobe;
   up to 3 attempts; if still short, it RAISES instead of shipping
   a broken mix. The threshold is the NARRATION length
   (25.36s), not the video total (27.6s) — the ducked stem ends
   when its sidechain (the narration) ends, so a correct stem is
   ~narration-length; the first version of the guard used
   total−1.0 and wrongly retried a GOOD 25.36s mix (and the retry
   produced the 3.46s truncation — the guard caught its own
   miscalibration). The defective final was re-mixed standalone
   (video stream copied, audio replaced) and now measures: stem
   25.36s, duck 4.6 dB (1–7s), voice 16.5 dB above the bed, final
   mix −19.7/−1.5 dB, cash moment −12.3 dB (loud — the cha-ching
   is back). The defective original is kept at
   `/tmp/m7/m7-final-DEFECTIVE-audio.mp4` for comparison. **Note
   for M8:** the 18.9s duck window is noisy run-to-run (0.1–10.1 dB
   across M6/M7 runs) because the narration sits at −26.1 dB there
   — just below the −26 dB threshold, a pause — so report the 1–7s
   window as the headline duck and the 18.9s window with its
   caveat.
2. **PIL textbbox anchor offset.** Drawing Bengali text at the
   anchor clipped large glyphs (the "১৯" at 430px showed only the
   glyphs' bottom slivers). Fixed in `text_png` and `pill_png`:
   draw at `(x - box[0], pad - box[1] + centering)` so the INK
   sits inside the canvas. Verified: "১৯" and "কমেন্টে লিখুন
   ডেমো।" render fully.
3. **Duck-measurement windows were Video-1-specific.**
   `build_mix` now takes `measure_windows`; a format must pass its
   own SFX moments (the format's first report measured duck at
   Video 1's 1–7s/18.9s windows, where nothing plays in the new
   format).
4. **Standalone `studio qc` flagged the declared dip as
   unexpected black.** The render-time QC passes scene/transition
   bounds; the CLI didn't. Fixed: `cmd_qc` reads the project.json
   next to the mp4 and passes the same bounds.
5. **Rewrite path lost `draft_model`.** After a critic BLOCK →
   rewrite, the plan was written without the model that drafted
   it. Fixed in `direct()` (set after the rewrite).
6. **Duplicate `call_gemini`.** The new definition was inserted
   before PLAN_SCHEMA while the OLD definition still existed later
   in the file and won — the duplicate was deleted; only one
   `call_gemini` now.
7. **Editing caution (learned live):** `muse.edit` calls whose
   `old_text` included the following `def` line silently deleted
   that method header (happened three times in engine.py). All
   restored and verified; check method presence after edits.

## Still manual / M8 needs

- **Render time is still the open item** — and now we know the
  LUT is not the lever. M8 must attack scene 1 (Flow clip,
  127.2s in the M7 final) and scene 5 (scroll, 69.0s): candidates
  are pre-rendering the Flow scene once and reusing it (it never
  changes between episodes), caching the scroll clip, and/or
  rendering scenes at lower internal resolution and upscaling.
  Measure on a quieter machine if possible — VM noise is large
  (identical scene 3 runs: 17.6s vs 9.9s).
- **The sidechaincompress truncation is un-root-caused.** The
  guard + retry contains it (a bad mix now fails loudly instead
  of shipping), but M8 should replace the flaky mechanism or find
  the real trigger (candidates: the `-shortest` flag interacting
  with the multi-output ffmpeg command; the mono mp3's decoder
  priming vs the stereo bed).
- **Director taste is still narrow:** it chooses transitions and
  one ramp. It does not yet choose music/SFX placement, caption
  timing emphasis, or scene order — and its cut choices are
  stable to the point of sameness (the A/B showed the prompt
  block adds nothing over the style file). M8: widen the choice
  surface (SFX placement, per-scene particle density, caption
  emphasis) and re-test whether lessons change THOSE decisions.
- **Real performance learning is blocked on real data.** The
  mechanism exists (deterministic rules + `studio learn`); the
  data doesn't. Once the Reel has view/comment data, add a
  collector (views, DEMO comments, saves) and a lesson rule that
  consumes it. Do not fake it.
- **L1 (absolution-dip) has never fired.** It is a guardrail
  only until the director chooses a non-dip at an absolution
  boundary. Keep it; don't claim it as proven learning.
- **GitHub push still blocked (403, provider-side);**
  `files/studio-push/` snapshot is now M4/M5/M6/M7-stale — needs
  re-snapshotting before any push. Actions proof run not done
  (needs push first). Two-consecutive-weekly-batches proof pending
  by calendar. First real weekly batch with two different videos
  still to come.
- **Video 2 ("রাত ১টা") is still HELD** — do not start without
  Ratul's say. Do not touch the other chat's Reel 2 work.

## Files changed in M7

- NEW `lib/lessons_apply.py`, `lib/formats.py`,
  `formats/pricelist-safar.json`, `formats/README.md`,
  `docs/m7-format-pricelist.md`, `docs/m7-notes.md` (this file),
  `assets/grade/workgent16.cube`, `assets/brand/flash-gold.png`
- CHANGED `lib/transitions.py` (zoom/flash/cut), `lib/engine.py`
  (`finish()`, `flash_overlay()`), `lib/director.py` (cuts,
  choose-cuts, Gemini fallback, citation validation, draft_model
  fix), `lib/critic.py` (rule 8), `lib/blueprint.py`
  (transition-type validation), `lib/audio.py` (stereo upmix,
  measure_windows, truncation guard + retry), `studio.py`
  (choose-cuts/format subcommands, transition-aware standalone QC),
  `assets/manifest.json` (25 files), `README.md` (M7 section)
- TEST RENDERS `projects/m7-smoke/` (transition smoke test),
  `projects/m7-test/` (director's cuts, draft + final),
  `projects/m7-format-pricelist/` (Format 2),
  `projects/m7-lut16/` (16³ LUT experiment), `directed/m7-ab-lessons/`,
  `directed/m7-ab-nolessons/`, `scripts/video1-m7.script.md` (+
  `scripts/cuts.json`), `scripts/video1-m7-nolessons.script.md`
