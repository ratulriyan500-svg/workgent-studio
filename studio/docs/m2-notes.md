# Live capture + HyperFrames scenes — M2 notes

## Live capture (`studio capture` / `lib/capture.mjs` + `lib/cdp.mjs`)

- Generic CDP driver adapted from the proven v3/v4 capture scripts
  (`files/produced/work/cdp.mjs`, `capture.mjs`): headless Chrome at
  540×960 @2× (= 1080×1920), the VM's egress proxy, mobile emulation.
- **One bug found live and fixed:** the first capture finished all its
  work in 38.6 s but the node process never exited — the in-process
  forwarding proxy server held the event loop open. Fix: `cdp.mjs`
  `close()` now closes the proxy server, and `capture.mjs` ends with
  `process.exit(0)`. Re-run after the fix: clean exit, 38.7 s wall.
- **Verified on the live SAFAR demo site** (`https://safarpanjabi.netlify.app`,
  2026-12-07): page 8131 px tall, title "SAFAR | Crafted for Modern
  Gentlemen". Outputs: `full.png` (1080×16262), `top.png`, `stop-1..4.png`,
  `scroll.mp4` (1080×1920 H.264, 3.87 s, 25–41 screencast frames),
  `capture-report.json`. The `top.png` frame was viewed — real site,
  hero + categories + bottom nav. One cosmetic note: the hero carousel
  was mid-transition in the shot, showing two overlapping SHOP NOW
  buttons — that is the live site's own carousel, not a capture bug.
- Only the Netlify deploy badge (`#nl-badge-frame`) is hidden; nothing
  else on the page is touched.
- The capture's `scroll.mp4` drops straight into a project as
  `seg_scroll` (the m2-e2e test render uses the fresh capture in place
  of the old v3/v4 `seg-2.mp4`).

## HyperFrames scenes (`studio hf-scene` / `lib/hf_scene.py`)

- Two scene types, both generated from the WorkGent style file:
  `endcard` (grid world + logo scale-up + glow pulse + gold line draw
  + EP pill) and `title` (gold kicker + big serif title + gold bar +
  caption). Compositions follow the project's AGENTS.md rules
  (paused root timeline on `window.__timelines`, `data-start`/`data-duration`,
  `class="clip"`, deterministic only) — `npm run check` runs before
  every render, and snapshot frames are written next to the output.
- **Verified:** `endcard` 4.88 s, check PASS, render 32.1 s, total 56.2 s,
  MP4 1080×1920 30 fps, 499 KB. Both snapshot frames viewed: deep-green
  grid world, gold horizon, EP pill, WorkGent wordmark, gold line.
- **Two bugs found and fixed:**
  1. The templates were written with doubled `{{ }}` braces (Python
     `.format()` habit) while the code uses `.replace()` — HyperFrames'
     StaticGuard rejected the script (`Unexpected token (2:50)`).
     Fixed by un-doubling the braces.
  2. A blanket `sed` fix for (1) also collapsed a legitimate `}}` in a
     Python nested-dict literal and broke `hf_scene.py` (SyntaxError).
     Fixed the one line by hand; lesson: never blanket-sed a file that
     mixes Python and JS templates.
- **Faithfulness check:** the rendered endcard shows TWO gold lines
  under the logo. That is not a defect — `logo.png` itself has a gold
  underline baked into its bottom rows, and the drawn line is the
  second one. The approved v4 end card (t24.0 QC frame) shows the
  exact same double line. The HF version originally lacked the v4 sky's
  star field (plain gradient instead) — **fixed in M2**: 14 fixed-position
  star dots were added to the template's `#sky` layer, and the final
  e2e render's t24 frame now matches v4's end card (stars + CTA pill).
- **Third bug (found by frame-viewing the first e2e render):** the CTA
  pill was missing from the end card — the words rendered bare on the
  green background. Root cause was in `lib/engine.py`, not HyperFrames:
  the M2 fade-safety clamp `pill_fade_out = max(0.0, pill_fade_out)`
  turned the scene-7 value `pill_fade_out=False` into `0.0`, and the
  downstream `if pill_fade_out is not False:` then added a fade-out at
  t=0, so the pill vanished immediately. Fix: clamp only when the value
  is not `False`. Re-rendered and re-verified (t24 frame now shows the
  black CTA pill). Lesson recorded in the engine: `False` is a
  meaningful value here, not a number.
- **Engine integration:** `project.json` may declare
  `"hf_scenes": {"7": {"type": "endcard"}}` (the blueprint generator
  emits it from `hf_scenes: 7=endcard` in the script meta). The engine
  renders HF scenes first (cached by spec hash), and scene 7 uses the
  HF clip as its base layer while keeping all brand-word / caption /
  CTA / disclaimer overlays identical to v4. Opt-in per project; the
  pilot project has no `hf_scenes` and renders exactly as before.
- **Skill note:** the `/hyperframes` skill named in the test-render
  `AGENTS.md` is not installed in this environment (skill search finds
  no match; the AGENTS.md says installing it is the user's step). M2
  followed the AGENTS.md key rules + the M1 test-render as the template
  instead. If Ratul installs the skill later, the templates should be
  re-checked against it.
