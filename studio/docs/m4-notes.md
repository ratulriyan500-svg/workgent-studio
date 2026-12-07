# M4 — Autonomous Director: build notes (2026-12-07)

M4 adds the director's authority over the engine, the weekly batch, and
the GitHub push. All times measured on this VM unless noted.

## What was built

### 1. `studio batch` — weekly batch runner (L3 Scheduled)
- `lib/batch.py` + `studio batch <queue.json> [--mode final|draft]`.
- Queue format: `{"name": "week-1", "items": [{"script": "...",
  "project_dir": "...", "mode": "final"}]}`.
- Each item runs the full `studio produce` path in a subprocess, then
  checks the output video exists and reads its QC report. A failed item
  NEVER blocks the rest and is NEVER silently skipped or auto-passed —
  it is recorded with its error in `batch-report.json` and marked FAILED
  in `APPROVAL.md`.
- Outputs per batch in `batches/<name>/`: `batch-report.json`,
  `APPROVAL.md` (one-sitting approval sheet), plus `batches/history.json`
  (every batch ever run — the record the 2-consecutive-weekly-batches
  proof is judged from).
- Incremental reporting (added after a kill exposed the gap): the
  report + approval sheet + history are rewritten after EVERY item,
  with a `complete` flag and an INCOMPLETE banner if the batch was
  interrupted mid-queue. A killed batch leaves an honest partial record
  instead of nothing.

### 2. Plan → engine re-timing
- `lib/engine.py`: `V4_SCENES` reference windows + per-scene
  `TSCALE = plan window / v4 window` + `tt(n, t)` helper. Every
  scene-local choreography time (bubble pops, flow push-in, grid-world
  build, card slides, spark, comment rows, scroll trims, tap, ring,
  proof clips, CTA fade/bounce, flashes, disc/url fades) is scaled by
  the plan window. Caption word times are NOT scaled (narration-driven,
  absolute). Scene 2's world-build clip is time-remapped (setpts) to
  fit; scene 5/6 trims clamp to source length and log when clamped.
  `STUDIO_NO_RETIME=1` forces scale 1.0 (A/B baseline).
- `lib/make_retime_probe.py`: applies a director plan's windows to a
  copy of the pilot and remaps caption/SFX times proportionally within
  each scene (probe-only; real videos get TTS + Whisper alignment
  inside the plan windows via produce).
- Proof (flower-shop plan windows 4.2/4.3/3.5/5.5/4.5/3.0/2.6 vs v4
  7.18/3.62/2.40/1.42/4.99/3.11/4.88; scales 0.585/1.188/1.458/3.873/
  0.902/0.965/0.533):
  - Probe render (new engine) 73.9s, QC PASS, 27.6s, 7.98 MB;
    baseline (old engine) 72.8s, QC PASS, 27.6s, 7.86 MB.
  - Scene durations in BOTH equal the plan windows (durations already
    came from project.json); the difference is the choreography inside.
  - Frames viewed, new vs old engine at the same video times:
    - t=3.5s: new shows 2 chat bubbles ("দাম কত?" ১, ২); old shows none
      (bubbles at 4.95s+ cut off by the 4.2s scene end).
    - t=14.5s (scene 4): new shows 2 comment rows (staggered 0.58/2.13s);
      old shows all 3 bunched (0.15/0.55/0.95s).
    - t=21.5s (scene 5): new shows the gold tap ring (3.86s); old shows
      no ring yet (4.28s).
  - Probe frames: `projects/m4-retime-probe/out/retime-compare/`.

### 3. Director refuses to invent client names
- `lib/director.py`: schema requires client/demo_url/ep_label to be `''`
  / `client_missing: true` / `'DEMO DIARY — EP?'` unless the idea
  supplies them; prompt carries an explicit NEVER-invent rule;
  `enforce_no_invention()` post-validation (deterministic, code-level):
  demo_url forced to `--demo-url` or a URL actually in the idea text,
  client stripped unless its first token appears in the idea,
  episode forced to `EP?` unless the idea gives a number; everything
  stripped is recorded in `plan["director_notes"]`;
  `plan_to_script()` adds a "# MISSING: client name + demo URL" header
  when `client_missing`.
- `lib/critic.py`: rubric rule 7 — invented client/demo URL/episode =
  automatic fail (rules 2, 3 or 7 failing forces score below 7).
- Tests (2026-12-07):
  - Nameless flower-shop idea: client `''`, demo_url `''`, ep `EP?`,
    `client_missing: true`; critic BLOCKED 5/10 then 6/10 for exactly
    the right reasons (no real demo/site/numbers; "the demo is
    invented") — no script written. Fail-closed, as designed.
    (`directed/throwaway-flower-shop-fixed/plan.json`)
  - Named SAFAR idea + `--demo-url https://safarpanjabi.netlify.app`:
    client `'SAFAR'` kept, demo_url kept, `client_missing: false`;
    critic PASS 7/10 round 1, script written. Only the invented
    episode label (`EP 1`) was stripped. No false positive.
    (`directed/safar-named-test/`)

### 4. GitHub push — BLOCKED, push-ready (see § "Push state")
### 5. M3 leftovers
- `test-render/gsap.min.js` → `assets/vendor/gsap.min.js` (72,435 B);
  manifest now 18 files; `studio assets --verify` passes; HF check
  passed after the move.
- Segment-capture honesty: `lib/capture_segments.mjs` records
  `verified` + `method` (`text` | `fallback-fraction`) per segment;
  `lib/produce.py` surfaces it in provenance and warns loudly about
  unverified segments. Live re-test on the SAFAR site (2026-12-07):
  tap verified (text "ORDER NOW"), cod verified (text "Cash on
  Delivery"), reviews initially UNVERIFIED (fallback 0.85) — the frame
  showed the page footer, no reviews section there. Root cause: the
  reviews heading is "What Say Our Customers", which matched none of
  the search terms. Added `'What Say Our Customers'`, `'Our Customers'`,
  `'Testimonial'` to the search list; re-test: **all 3 verified**
  (reviews via text "What Say Our Customers").

## Bugs found and fixed during M4 testing

1. **HyperFrames cache permission drift.** The home/cache parent dirs
   went group-writable again (observed 2026-12-07 09:01 UTC), and
   HyperFrames refused its cached Chrome ("can be changed by another
   user account") — killed a batch render mid-run while an identical
   render 6 minutes earlier had passed. Fix: `chmod go-w` on
   `/home/hatch` + the cache chain (the CLI's own prescribed fix).
   Hardened in `lib/hf_scene.py`: `_ensure_private_cache_chain()`
   runs before every HF render and removes group/other write bits from
   the cache chain if they drifted back, logging it. Verified: HF check
   passes in 9.4s after the fix.
2. **Blueprint collapsed captions when Whisper missed words.** TTS
   narration renders at a different speed each run (same script+voice:
   26.2s once, 24.3s another time) and Whisper merges words on the
   faster audio (46 words for 58 script words in one run; 11 garbage
   Telugu-script blobs in another — re-running Whisper on the SAME
   audio gave 67 clean words, so the transcriber itself is flaky under
   CPU load). The old fallback reused the last timestamp or (0,0) —
   whole captions collapsed and the subtitles gate blocked the video.
   Fix in `lib/blueprint.py`: missed words are INTERPOLATED evenly
   across their scene window (monotonic, inside the scene, flagged in
   stats/warnings); new monotonicity validation backstop in `build()`.
   Verified on the bad 46-word and 11-word inputs: blueprint VALID,
   cap9/10/11 spread across their windows instead of [0,0].
3. **Dash-pin (0,0) bug in the interpolation (my own bug, caught by
   the new validation).** The "—" punctuation pin inherited (0,0)
   when everything before it in its scene was reused, and wasn't
   flagged reused so interpolation skipped it. Fix: the pin now
   inherits the previous word's reused flag. Verified on the 11-word
   input: cap6a/cap7a dashes get real interpolated slots; the normal
   zero-duration dash convention is unchanged when Whisper aligns.
4. **Produce subtitles JSON parse (latent M3 bug).** `produce.py`
   parsed the subtitles report from the LAST "{" in stdout — always
   the last word dict deep inside the report, so `json.loads` died
   with "Extra data". Fix: `JSONDecoder().raw_decode()` from the
   first "{" (tolerates a "PROOF SHEET FAILED:" line before the JSON).
5. **Batch reporting lost on kill.** First test batch was SIGTERM'd
   at ~12 min (unknown cause — runtime or parent; no output captured
   because of a `tail` pipe) with no report written. Fix: incremental
   reporting after every item (see §1) + `complete` flag.

## Batch test history (test-1 / test-1b)
- test-1 run 1: batch-1 (final) PASSED end-to-end — 27.66s, 1080×1920,
  30fps, QC PASS, audio −16.8 dB mean, 6.7 MB, subtitles 13 cues.
  4 QC frames viewed by hand (t2 hook, t11 PAGE/WEBSITE split, t17
  scroll, t24 end card) — all clean, matching the approved v4 look.
  Batch killed by SIGTERM during item 2 (draft) — no report (fixed by
  incremental reporting).
- test-1b run 1: bad item failed in 0s as designed; batch-2 failed on
  the HF permission drift (bug 1).
- test-1b run 2: bad item failed as designed; batch-2 failed on the
  blueprint collapse (bug 2) — subtitles gate correctly blocked it.
- test-1b run 3: bad item failed as designed; batch-2 failed on the
  subtitles JSON parse (bug 4).
- test-1b run 4: bad item failed as designed; batch-2 failed at the
  blueprint on the dash-pin bug (bug 3) — first blueprint never
  reached the retry because validation raised first. Whisper that run:
  11 words in 441.7s (starved — a segment capture was run concurrently
  by mistake; do not run heavy jobs during a batch).
- test-1b run 5 (final, after the dash-pin + subtitles-parse fixes):
  bad item failed in 0s as designed; **batch-2 draft PASSED in 580s**
  — output `demo-diary-ep1-draft.mp4`, 27.66s, 720×1280, 30fps, QC
  PASS, audio −17.3 dB mean, subtitles 13 cues 0 problems. 2 QC
  frames viewed by hand (t2 hook, t20 proof) — both clean.
  Total batch 579.8s, 1/2 passed (the 1 failure is the deliberate bad
  item). Batch acceptance (a) is met: 2 projects end-to-end with QC
  per item (batch-1 final + batch-2 draft), failures isolated and
  reported. Note the 580s: the run included a narration retry (fresh
  TTS + Whisper) after the first blueprint interpolated words.

## Batch test result (final)
- test-1 (run 1): batch-1 final PASSED (27.66s, 1080×1920, QC PASS,
  4 QC frames viewed — all clean). Batch killed by SIGTERM during
  item 2; no report (fixed by incremental reporting).
- test-1b (run 5): batch-2 draft PASSED (27.66s, 720×1280, QC PASS,
  2 QC frames viewed — both clean); bad item failed in 0s as designed.
  Combined: the batch runner is proven end-to-end with failure
  isolation. `batches/test-1b/batch-report.json` (complete: true) +
  `batches/test-1b/APPROVAL.md` + `batches/history.json` hold the record.

## Push state (2026-12-07, honest)
- Secret scan: CLEAN (no keys/tokens/.env/credentials in the staging
  tree or the studio; two scans, both empty).
- Repo confirmed empty before pushing: `list_commits` returned
  "409 Git Repository is empty."
- Snapshot push FAILED: `github push-files` (42 text files, 392 KB)
  returned `403 Resource not accessible by integration` on creating
  the initial README.md — the GitHub MCP integration cannot write to
  this repo. Per the snapshot guide this is a provider-side permission
  limit, not a fixable code issue; no separate auth flow was started
  (per the rules: no `gh auth login`, no PATs, no tokens in chat).
- Push-ready instead: local git repo at
  `files/studio-push/` (root README + .gitignore + `studio/` +
  `.github/workflows/render.yml`), commit `8fd06c5` ("WorkGent
  Autonomous Video Editing Studio M4 — Autonomous Director"), 282
  files, 15 MB, clean tree. It includes the binary assets (241 files,
  14.3 MB: studio assets + pilot project assets) that the snapshot
  cannot carry.
- EXACT missing step for the push: `git push` needs authentication
  this VM does not have. From a machine/browser signed in as
  ratulriyan500-svg: `cd <repo> && git remote add origin
  https://github.com/ratulriyan500-svg/workgent-studio.git &&
  git push -u origin main` (or grant the Muse GitHub integration
  write access to the repo and re-run the snapshot). Only after that
  can the Actions proof run be dispatched (workflow_dispatch on the
  pilot project) and its frames compared against the local render.
- Actions proof run: NOT run (blocked on the push). The workflow file
  itself is unchanged from M3 (YAML-valid, dry-run passed).

## What is still manual / pending
- The live 2-consecutive-weekly-batches proof is calendar-time and
  CANNOT be completed in one session. The runner + history exist; the
  proof needs two real weekly batches, 7 days apart, with zero failed
  renders and Ratul approving in one sitting.
- First real Actions run (blocked on the push — see above).
- `studio batch` currently re-runs produce per item from scratch;
  a weekly batch of 2 videos takes ~10–12 min of VM time (fine), but
  a 4-video week would take ~20+ min — acceptable, watch it.

## What M5 needs
- Pro Motion (AE-level): 3D camera moves, particles, advanced kinetic
  type — the engine's scene methods are the place; the re-timing
  scales (`tt()`) already make choreography data-driven, so M5
  techniques should be written as scale-aware from the start.
- Whisper flakiness is the batch's biggest reliability risk: same
  audio gave 11 garbage words once and 67 clean words on re-run.
  The retry + interpolation contain it, but M5 should consider a
  determinism check (e.g. reject a transcription with < 60% of the
  script's word count and re-run Whisper before blueprinting).
- The `test-1`/`test-1b` queues are throwaway proofs; real weekly
  queues go in `batches/week-<n>/queue.json` with real scripts.
- Batch runtime budget: log per-item seconds into history (done) and
  alert if a weekly batch exceeds ~30 min of VM time.
