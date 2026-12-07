# M5 — Quality-gap diagnosis: automated batch-1 vs hand-built v4

**Date:** 2026-12-07. **Question:** why did Ratul judge the M4 batch-1
re-render of Video 1 (SAFAR) "একদম খুবই ফালতু মানের" while the
hand-built v4 is "সুপার"? **Method:** frame-by-frame side-by-side
comparison of `files/produced/safar-reel-v4.mp4` (approved) vs
`files/studio/projects/batch-1/out/demo-diary-ep1-final.mp4`
(automated), plus measurement of every intermediate (narration, Whisper
words, captures, segments, cards). All frame evidence was VIEWED, not
assumed. Comparison strips: `/tmp/m5diag/cmp_t*.png` (ephemeral).

Both videos: 27.66 s, 1080×1920, 30 fps, AAC mono. Same encoder
settings both sides (preset veryfast, crf 18). **Video bitrate: v4
2,506,704 bps vs batch-1 1,742,918 bps (−30%)** — same CRF, so the gap
is content-driven (flatter frames carry less detail): a symptom, not a
cause.

## Visible differences (frame evidence)

| Video time | v4 (approved) | batch-1 (automated) |
|---|---|---|
| t=2.0 hook | "ভাইয়া, দাম কত?" full | nearly identical (underline length differs slightly) |
| t=8.5 grid world, cap4 "এটা আপনার দোষ না" | FULL line, দোষ gold | only "এটা আপনার" — "দোষ না" missing, pill half-empty. The absolution beat lands late. |
| t=11 split cards | hand-built cards: PAGE = comments only; WEBSITE = product grid with prices; "একদিকে" pill visible | PAGE = whole fbmock squashed (green header + post + comments, small); WEBSITE = site HERO ("Crafted for Modern Gentlemen"), not products; NO caption pill |
| t=14 full PAGE | "আছে, উত্তর" pill | NO pill at all |
| t=17 website scroll | scroll is at the product grid | scroll is at the HERO — the scroll clip barely moves |
| t=20 proof | COD section ("Cash on Delivery", "Easy Size Exchange", steps 01–03) | SEASON SALE hero ("UP TO 30% OFF") — wrong section |
| t=24 end card | full CTA "আপনার পেজের ডেমো দেখতে" (ডেমো gold) | only "আপনার পেজের" (cap10 ~1 s late); end-card grid BRIGHTER / more saturated than v4's darker ffmpeg end card |

## Root causes (ranked by impact)

### 1. Whisper word timestamps are unreliable for Bengali — the dominant defect
- Same batch-1 narration audio, two Whisper models (base vs small, via
  `lib/transcribe.py`): both return 64 words, but **mean abs start diff
  0.543 s, max 1.98 s, 28/64 words differ by > 0.4 s**.
- The blueprint maps script words to Whisper tokens **by order**, so
  one merge/split shifts every later word ~1 slot (~0.5–1 s).
- Measured drift vs the v4 actuals (mean abs diff **0.347 s over 67
  words**, systematic clusters): cap5 ~+1.0 s late, cap8 ~−0.8…−1.0 s
  early, cap10/cap11 ~+0.9…+1.0 s late. Examples: cap10[0] v4
  [22.12, 22.6] vs batch-1 [23.02, 23.32]; cap5[0] v4 [8.0, 8.74] vs
  batch-1 [9.02, 9.28]; cap8[3] v4 [18.76, 19.01] vs batch-1
  [17.7, 17.92].
- The M2 "0.22 s" calibration was one run's luck, not a stable
  property. Effect: captions run ahead in some phrases, behind in
  others, and vanish at scene boundaries (t=8.5, t=14, t=24) — the
  "out of sync / cheap" feel Ratul saw.
- **Fix (M5):** (a) pin the approved narration + the pilot's hand-tuned
  timings for Video 1 (script meta `narration_pin` / `timings_pin` —
  skip TTS + Whisper when declared, provenance "pinned-approved");
  (b) for new scripts, a **Whisper determinism gate** — two-model
  cross-check, reject < 60% word coverage, re-run on failure — and
  **sequence-based alignment** (difflib on normalised words) in
  `blueprint.align_words` instead of raw index mapping, so a
  merge/split shifts only the merged words.

### 2. Fresh TTS re-render per produce adds pacing variance
- Same script + same voice "Measured Clock": **24.3 s / 25.36 s /
  26.2 s across runs**. v4's approved narration
  (`~/workspace/your_files/script-video1-narration-v3.mp3`) = **25.36 s**;
  batch-1's fresh TTS = **26.2 s**. Every produce gets a
  different-paced narration, so even perfect Whisper timings would land
  on different absolute times.
- **Fix (M5):** same pin as (1) — the approved narration file is reused
  for Video 1; new scripts keep TTS + the determinism gate.

### 3. `scroll-behavior:smooth` breaks the capture's scroll drive — the scroll clip is static
- The SAFAR site's CSS contains `scroll-behavior:smooth`.
- `capture.mjs` drives the scroll with a requestAnimationFrame loop
  calling `window.scrollTo(0, y)` ~60×/s. With smooth scrolling, every
  call starts a NEW smooth animation toward the new target and cancels
  the previous one — the page perpetually chases a moving target and
  barely moves. Only after the loop ends does the final smooth scroll
  run, and the screencast window ends ~0.6 s later.
- Proof: fresh re-run of `capture.mjs` (2026-12-07, 68 frames, evenly
  spread ~17 fps) — frames at 0/30/60/90 of 122 all show the hero;
  only the LAST frame shows the product grid. Batch-1's scroll strip:
  all four samples show the hero. The stop screenshots DO scroll
  (single scrollTo + 600 ms settle) — which is why this looked fine.
- **Fix (M5):** inject `html { scroll-behavior: auto !important; }`
  (and `behavior:'instant'` in the scroll calls) before driving the
  scroll in `capture.mjs`; add a **scroll-moved gate** in `produce.py`
  (first-vs-last frame difference of scroll.mp4; re-run capture once,
  fail loudly if still static).

### 4. Card crops: the studio cards show the wrong content
- **card-web:** `produce.py` passes `--site-top` =
  `assets/capture/top.png` (the site HERO) as the card source.
  v4's card-web was built from a hand-picked crop of the PRODUCTS
  grid. Result: batch-1's WEBSITE card shows the hero, v4's shows
  products with prices.
- **card-page:** `gen_v4_assets.build_card()` resizes the WHOLE
  fbmock (1080×1920) into the 500×530 card. v4's card-page was built
  from a crop of the COMMENTS region only. Result: batch-1's PAGE card
  is the whole mock squashed small; v4's is comments only, large and
  readable.
- **Fix (M5):** card-web from a crop of `full.png` around the products
  grid (anchored on the tap segment's recorded scroll position —
  the ORDER NOW button sits in the products area); card-page from a
  crop of the fbmock's comments region (y≈800–1600 of 1920).
  `gen_v4_assets.py` gains `--site-products` / `--fbmock-crop`.

### 5. Segment framing: `findY` matches big containers, not the section
- `capture_segments.mjs` `findY` returns the FIRST element in DOM
  order whose innerText contains the query (and which has children).
  For "Cash on Delivery" it matched a large container whose centre is
  at scroll 2899.75 — **the exact same y as the tap segment's
  "ORDER NOW" match** (segments-report.json). The COD viewport
  (2900–4820) shows the SEASON SALE hero, not the COD cards.
  The filter also REQUIRES children, so leaf headings (the actual
  "Cash on Delivery" heading) are excluded.
- Reviews: **UNVERIFIED in batch-1** (fallback fraction 0.85).
  "What Say Our Customers" IS in the page HTML, but the section is
  JS-rendered/lazy-mounted — `findY` runs at scroll 0 before the
  section mounts, so no element matches.
- **Fix (M5):** `findY` scrolls through the page first (mounts lazy
  sections), then picks the **smallest-area** matching element
  (leaf headings included) instead of the first in DOM order.

### 6. HF endcard drifts from v4's darker ffmpeg end card
- Batch-1's project.json has `hf_scenes: {"7": {"type": "endcard"}}`
  (from the script meta); the pilot has none. The HF endcard grid is
  brighter/more saturated than v4's ffmpeg end card (t=24).
- **Fix (M5):** remove `hf_scenes: 7=endcard` from
  `scripts/video1.script.md`; HF endcard stays opt-in via explicit
  script meta. Default Video 1 end card = ffmpeg (v4).

### 7. The scroll clip covers the WRONG page range (found while fixing 3)
- Even with the scroll moving, a FULL-page scroll (hero → footer)
  puts the reviews/footer at the engine's trim times (source 2.39 s =
  68% of the clip → ease(0.68) = 0.80 of the page), while v4's clip
  covers only hero → products-bottom (its t=17 frame shows the
  product grid). The engine's trims (1.2 s / 3.48 s) were tuned for
  that range. Proof: fresh full-page scroll strip — frame 60 (49%)
  already shows the reviews section, frame 90 (74%) the footer.
- Measured from the fresh `full.png` (8131 CSS px tall): products
  grid CSS ~1950–3650, "View More" ~3700, SEASON SALE banner ~3800.
  Scroll end for products-bottom = 3700 − 1920 (viewport) + 400
  ≈ 2180 → 2180 / 7171 (maxScroll) ≈ **0.31**.
- **Fix (M5):** `capture.mjs --scroll-end-frac` bounds the scroll to
  maxScroll × frac; the script meta declares `scroll_end_frac: 0.31`
  (re-measure from full.png if the site layout changes; the t=17 QC
  frame must show the product grid). **My bug on first implementation:
  I wrote the comment but forgot the actual `scroll_end_frac: 0.31`
  meta line — the first m5-test run scrolled full-page (frac 1.0).
  Fixed by adding the value line; second run verified frac 0.31,
  target 2223.**

### 8. A static viewport starves the segment screencast (found in QC)
- The COD segment got **1 screencast frame (0.23 s) twice** — Chrome
  sends almost no frames for a fully static viewport, so the COD proof
  flashed for 0.23 s and scene 6 showed the reviews clip instead
  (m5-test run 1, t=20). Tap (18 frames) and reviews (33 frames) were
  fine — their viewports have moving content (carousels).
- **Fix (M5, fix H):** `capture_segments.mjs` — if a segment gets
  < 5 frames, build its clip from a single screenshot held for the
  full duration (`still: true` in the report). The content is identical
  (verified by text); there is no motion in that viewport to lose.
  Verified: COD seg-8a is now 1.53 s.

### Not defects (checked, identical both sides)
- Card slide math is IDENTICAL (`slide_x(8,-cw)` / `slide_x(528,W)`,
  dur 0.5 — `produced/work/v4/build.py` vs `lib/engine.py`).
  The DEMO pill cut off mid-slide happens in BOTH — same behaviour.
- Flow clip: stage copies the full 7.93 s clip; scene 1 shows its
  first 6.63 s either way (v4 trimmed to 6.6 s) — no visible defect.
- Segment durations differ (seg-6 tap 5.00 s vs 1.83 s; seg-7 4.00 s
  vs 1.97 s; seg-2 scroll 3.50 s vs 3.63 s) — the engine re-times them
  to the scene windows; not a visible defect by itself.

## What M4's QC missed (process lesson)
M4's batch-1 QC viewed 4 frames **without the v4 reference beside
them** and called them "all clean, matching the approved v4 look".
The drift above is only visible in SIDE-BY-SIDE comparison. **M5 QC
rule: every QC frame is compared against the v4 frame at the same
video time; a frame is not "clean" unless it matches v4's content.**

## Fix status (M5)
- [x] Diagnosis written (this file) with frame evidence.
- [x] Fix A — narration + timings pin (produce.py, blueprint.py, script meta). Pin unit-tested: 13 captions pinned, 0 timing diffs vs pilot, no Whisper run.
- [x] Fix B — Whisper determinism gate + sequence alignment (produce.py, blueprint.py). Gate is live for unpinned scripts; Video 1 skips Whisper via the pin. Honest limit noted: for pure-Bengali words the aligner degrades to positional pairing — the pin + gate are the real protection.
- [x] Fix C — scroll-behavior override + scroll-moved gate (capture.mjs, produce.py). Verified: fresh scroll moves hero→footer; gate tested both ways (fixed scroll True/-174, b1 static False/0, v4 True/164).
- [x] Fix D — card crops (gen_v4_assets.py, produce.py). Products crop anchored on the tap segment's verified scroll position; PAGE card from the fbmock comments band (800–1600). Pending the produce run's visual check.
- [x] Fix E — segment findY smallest-match + scroll-first mount (capture_segments.mjs). Verified live: tap y=1176.75, cod y=5199.28 (different!), reviews VERIFIED via "What Say Our Customers" (was fallback 0.85).
- [x] Fix F — HF endcard off for Video 1 (script meta). Pin test output has no hf_scenes.
- [x] Fix G — scroll range bound to hero→products-bottom (capture.mjs --scroll-end-frac, script meta scroll_end_frac 0.31). Verified: 0.31 strip shows hero→products, ending at "View More"; at 68% of the clip the product grid shows, matching v4's t=17. (First implementation missed the meta value line — caught by QC, fixed, re-verified.)
- [x] Fix H — static-viewport segment still-fallback (capture_segments.mjs). Verified: COD seg-8a is now 1.53 s (was 0.23 s).
- [x] Base re-render on the Video 1 script (projects/m5-test, run 2, 118.4 s); side-by-side QC vs v4 — see "Verification (run 2)" below; bitrate 2,552,408 bps vs v4 2,506,704 bps (within 2%).
- [x] Pro Motion (M5 proper) on the fixed base — see `docs/m5-notes.md`.
  Pro Motion run (2026-12-07, 179.0 s produce, render 87.3 s): QC PASS,
  27.66 s, 9.0 MB, **bitrate 2,614,732 bps vs v4 2,506,704 (+4.3%)**.
  Base regression re-checked side-by-side vs v4 at all 8 checkpoints —
  t=2 / 8.5 / 11 / 14 / 17 / 20 / 24 all still match, t=21.5 still the
  known improvement. The motion layer did not move the base. Render
  cost of the motion layer: +44% cold (60.5 s → 87.3 s).

## Verification (m5-test run 2, 2026-12-07 — side-by-side vs v4)
| Video time | Verdict |
|---|---|
| t=2.0 hook | IDENTICAL — same Flow frame, same caption |
| t=8.5 grid world | IDENTICAL — full "এটা আপনার দোষ না", দোষ gold (batch-1 showed only "এটা আপনার") |
| t=11 split cards | MATCHES — PAGE = comments only, WEBSITE = products with prices, same slide, same "একদিকে" pill |
| t=14 full PAGE | IDENTICAL — fbmock + "আছে, উত্তর" pill (batch-1 had no pill) |
| t=17 scroll | MATCHES — both show the product grid with prices (v4: Maroon/Dusty/Teal/Ivory; m5: Teal/Ivory/Blush/Mint — same grid, scrolled slightly further); same caption |
| t=20 proof | MATCHES — both show the COD section (Cash on Delivery, Easy Size Exchange, steps 01–03); m5's viewport is a little further down the same section |
| t=21.5 reviews | IMPROVEMENT, not a defect — v4 shows a mostly WHITE frame (its seg-7 starts while the reviews carousel is still loading, then scrolls); m5 shows the real reviews section (product video + "What Say Our Customers" + a customer review). Reproducing v4's white loading frame would be reproducing a flaw. |
| t=24 end card | NEARLY identical — one word ("brand") appears ~0.1 s earlier in m5; the pilot's `at` timings are a reconstruction of v4's hand-built end card, tolerance ~0.1 s. Not a fix item. |

**Verdict: the quality gap is FIXED.** The automated pipeline now
produces v4-quality output for Video 1 (7/8 checkpoints identical or
matching content; the 8th is an improvement). Produce time dropped
from ~10 min (M4 batch-1) to ~2 min (pins skip TTS + Whisper);
render 33.1 s (scenes 1+7 cached) / 60.5 s cold. QC PASS, 27.66 s,
8.8 MB, 13 subtitle cues, 0 problems. All 3 segments verified by
text (tap / COD / reviews) for the first time in a produce run.
