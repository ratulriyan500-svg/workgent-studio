# M3 notes — Advanced Editing Engine + AI Director (2026-12-07)

## What M3 added

1. **`studio produce`** (lib/produce.py) — one command, script → finished
   video. 10 steps: stage source footage → TTS narration → Whisper
   transcribe → live capture → segment capture → v4 per-project assets →
   blueprint → caption assets → render+QC → Bengali subtitles.
   Writes `produce-report.json` with step times + provenance
   (generated-fresh vs source-footage). `--skip-*` flags exist for
   re-runs (narration/transcribe/capture/segments/assets/blueprint/
   captions/render/subtitles).
2. **AI director** (lib/director.py + lib/critic.py) — `studio direct
   "<idea>" --name <slug>`: Gemini drafts a 7-scene plan in the WorkGent
   style (style file + lessons.json in the prompt) → Nemotron critic
   (OpenRouter free, threshold 7) scores it → one rewrite round on
   BLOCK → rescore → still BLOCK = saved as blocked, no script.md.
   `studio critic <plan.json>` scores any plan on demand.
3. **Bengali subtitles** (lib/subtitles.py + lib/subtitle_proof.mjs) —
   script words + Whisper timings → `.srt` + `.vtt` + proof sheet
   (browser-rendered, same shaping path as captions).
4. **Metrics → style-file learning** (lib/learn.py) — `studio learn`
   scans `projects/*/out/` build/produce reports → lessons.md +
   lessons.json (deduped by id).
5. **GitHub Actions workflow** (workflows/render.yml + dry-run.sh) —
   7 parallel scene jobs + 1 concat job, Actions cache, 1-day scene
   artifacts, 7-day finished video. YAML-validated; dry-run PASSED on
   the third attempt (87 s: npm ci + scene 5 rendered fresh in a
   checkout copy + concat from the 7 scene files → QC PASS, output
   6,767,546 bytes — same size as the produce output). NOT yet run on
   a real runner.

## Measured times (Video 1, this VM)

| Step | Time |
|---|---|
| `studio produce` total, cold | **340 s** |
| narration (TTS Measured Clock, speed 100) | 26 s (audio 26.12 s, limit 26.5 s) |
| Whisper transcribe (small, 62 words) | 70 s |
| live capture + segment capture | 38 + 24 s |
| v4 assets + blueprint + caption assets | 3 + 0 + 19 s |
| render + QC (HF 37 s + 7 scenes) | 151 s |
| Bengali subtitles | 3 s |
| `studio direct` (draft + critic, round 1 PASS) | ~90 s |
| critic gate test (bad plan → BLOCKED 2/10) | ~60 s |

Produce output: `projects/m3-e2e/out/demo-diary-ep1-final.mp4` —
27.66 s, 1080×1920, 30 fps, 6.8 MB, audio −17.3 dB mean, QC PASS.
383 assets generated fresh; 5 source-footage inputs (Flow clip +
4 bubble PNGs — the same source material v4 used). Nothing copied
from `projects/demo-diary-ep1` or `projects/m2-e2e`.

## Director test results

- Throwaway idea (flower shop, inbox price questions): plan
  "ফুলের দোকানের ইনবক্স জট", 7 scenes, **critic 9/10 PASS round 1**,
  `directed/throwaway-flower-shop/` (plan.json + script.md). The plan
  follows the style (hook = owner's own words, absolution beat, proof,
  single DEMO CTA, one gold word per caption).
- Deliberately bad plan (owner-blame hook "আপনি অলস", invented
  "300% বেশি বিক্রি" / "5000 clients" / "10 lakh visitors", multiple
  CTAs): **BLOCKED 2/10** for exactly the right reasons,
  `directed/_test-bad/plan.json`.

## Subtitles verification

`projects/m3-e2e/out/subtitles.bn.srt` — 13 cues, 0 problems, timings
monotonic, first cue 0.60–1.92 "ভাইয়া, দাম কত?", last cue 24.68–26.02
"কমেন্টে লিখুন ডেমো।" Proof sheet viewed: all 13 cues render with
correct Bengali shaping (conjuncts প্রশ্ন/কাস্টমার/সিস্টেমটাই) and gold
words highlighted. Skipped (correctly): brand1, brand2 (at-captions),
disc, url (static).

## Bugs found and fixed in M3

1. **Gemini model rot.** The director's first call failed: gemini-2.5-flash
   now 404s ("no longer available to new users"); gemini-2.0-flash 404s
   too; gemini-flash-latest 503s under load. The API's own error message
   recommends gemini-3.5-flash-lite — verified working, as is
   gemini-3-flash-preview. Director now uses 3.5-flash-lite. The Gemini
   connector doc was updated with this (its `generate` path had never
   actually been exercised before — the earlier "verified" was only the
   `models` list).
2. **Subtitles cue overlap (produce failure).** The first `studio produce`
   run rendered + QC-passed, then failed at the subtitles step:
   "cue overlap: cap10 ends 24.68, brand2 starts 23.60". Root cause:
   brand1/brand2 are `at` captions — staged end-card text that appears
   WHILE other lines are spoken, not speech. Fix: blueprint now marks
   every caption `kind` (spoken/at/static); subtitles only includes
   kind=spoken (with a legacy fallback for old project.json files:
   ids starting brand/disc/url are non-spoken). Re-ran only
   blueprint+subtitles; 13 cues, 0 problems.
3. **Produce lost its report on failure.** The failed run wrote no
   produce-report.json. Fix: `step()` now writes a partial report
   (status=failed, failed_step, error) before re-raising.
4. **Dry-run excluded a runtime asset.** `workflows/dry-run.sh` excluded
   `vendor/hyperframes/test-render` from the checkout copy — but
   `lib/hf_scene.py` copies `test-render/gsap.min.js` into every HF
   scene render. Fixed: no longer excluded; documented in the script.
5. **Dry-run used /tmp (512 MB tmpfs).** The HF render failed with
   "Low disk space — 0.1 GB free" because TMPDIR pointed under /tmp.
   Fixed: work dir is `$STUDIO/.dry-run-work` on disk (142 GB free),
   excluded from the rsync copy. The workflow YAML itself was already
   correct (`TMPDIR: ${{ github.workspace }}/.tmp` — a real runner's
   workspace is disk, not tmpfs).

## Frame QC (M3 render vs approved v4)

All 8 QC frames viewed (t0.5/t2/t8.5/t11/t14/t17/t20/t24) + 2 extra
(t2.5, t20.6) + v4 comparison frames. Verdict: the M3 video matches
v4's approved design frame-for-frame in structure. Differences are the
expected fresh-build ones:
- Fresh narration paces the opening faster: cap1→cap2 transition at
  ~1.92 s (v4: ~2.54 s). At t2.0 the frame catches the brief pill
  crossfade (cap1 fading out, cap2 fading in); by t2.5 it is a clean
  single pill. v4 at t2.6 shows the same single-pill-with-one-word
  staging — same engine, same transition, different timing.
- Fresh capture shows the site's current hero/products on the WEBSITE
  card (v4's card showed a product grid from its older capture).
- The half-cut DEMO pill at the split scene's top-right edge and the
  double gold line under the end-card logo are identical in v4 — the
  approved look, not regressions.
- The wide pill with one word visible (t20 "এটা") is the karaoke
  staging: the pill is full-line width (pill-cap9.png is 1058 px) and
  words fade in one by one. v4 does the same.

## Segment capture honesty

`segments-report.json`: tap found by text "ORDER NOW" (y=2899.75);
COD found by text "Cash on Delivery" (same y — the badge sits next to
the button); reviews NOT found by text — fell back to scroll fraction
0.85 (y=6095). The reviews clip is therefore a fresh clip of the
page's lower section, not a verified reviews shot. If a future video
needs a guaranteed reviews shot, the text list needs the site's actual
wording (it may use "রিভিউ" or "Testimonials").

## Known limitations / M4

- The director invents placeholder client/demo names when the idea
  gives none (it invented "GolapGhor" / golapghor.workgent.site for
  the throwaway test). For a real video the demo URL must come from
  the user; M4 should make the director refuse to invent a client.
- The director's scene windows are advisory: the engine renders the
  fixed v4 7-scene choreography. Plan windows → engine re-timing is M4.
- The Actions workflow has never run on a real runner. First run on
  the pilot project is the proof. Repo decision still needed from
  Ratul: which public repo, where the studio code lives in it, who
  pushes. No repo created, no login used in M3.
- `vendor/hyperframes/test-render/gsap.min.js` is a runtime dependency
  with a misleading name — move it to a proper assets location in M4.
- 56 of 58 narration words did not text-match Whisper (order fallback
  used) — expected: Whisper emits Romanized/Devanagari text, never
  Bengali script, so normalized matching fails and the aligner falls
  back to word order. Timings are still correct (mean abs diff 0.22 s
  vs the hand-tuned pilot, M2).
- The dry-run proves the workflow's steps locally (YAML + npm ci +
  fresh scene render + concat + QC). It does NOT prove the real
  runner (ffmpeg version on ubuntu-24.04, network, Actions cache,
  artifact upload/download).
