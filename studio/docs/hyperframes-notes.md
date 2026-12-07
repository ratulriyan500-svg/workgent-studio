# HyperFrames — install + test-render evidence (M1)

Installed and verified end-to-end 2026-12-07 by a subagent. Local
rendering works, free, no account. The studio's ffmpeg engine does NOT
depend on HyperFrames; this is the motion-graphics route for M2/M3.

## Installed

- **Version: 0.10.18** (`npx hyperframes --version`)
- **Path:** `studio/vendor/hyperframes/` — local `npm install
  hyperframes@0.10.18` (79 packages, `node_modules` 123 MB). No global
  install, no accounts, no payments — ৳0.
- Upstream: github.com/heygen-com/hyperframes, Apache 2.0, 96,820 stars.
  CLI: `npx hyperframes init`, `preview`, `render`. Requires Node 22.19+
  and FFmpeg (VM has Node v24.22.1, ffmpeg 8.1.2).

## Test render — PASSED

- Project: `vendor/hyperframes/test-render/` (`index.html`, 4 s,
  1080×1920, 30 fps). WorkGent palette; gold "WORKGENT" kicker,
  serif title, gold bar, kinetic caption with pulsing gold "24/7".
  GSAP vendored locally (no CDN dependency at render time).
- `npm run check`: passed (0 errors, 2 lint warnings only).
- **MP4:** `test-render/renders/test-render.mp4`, 368.4 KB, H.264,
  1080×1920, 30 fps, 4.000 s, 120 frames.
- **Render time:** 1m 33.3 s CLI-reported (1m 58.8 s wall incl. startup);
  capture 1m 17.9 s, 1 worker, software GPU, screenshot-capture path.
  Rule of thumb on this VM: ~4 s of 1080×1920 ≈ 1.5–2 min.
- **Frames viewed (real and correct):** t=1.0 s — deep-green radial bg,
  gold kicker, cream title, bar/caption not yet in (matches timeline);
  t=3.5 s — full composition with caption and gold "24/7". Motion
  visibly progressed between the two frames.

## Quirks found (all resolved, none faked)

1. **Existing Chrome binary does NOT work with HyperFrames.** The
   pre-existing Chrome at
   `~/workspace/tools/browsers/chrome/linux-158.0.8127.107/chrome-linux64/chrome`
   was tried via `HYPERFRAMES_BROWSER_PATH` / `PUPPETEER_EXECUTABLE_PATH`
   and crashed at launch (`Protocol error (Target.setDiscoverTargets):
   Target closed — Chrome was stopped by SIGABRT`). HyperFrames
   downloaded its own `chrome-headless-shell` (linux-158.0.8127.88)
   into `~/.cache/hyperframes/chrome` — **291 MB** — and the successful
   render used that. Budget ~300 MB for the managed shell; do not try
   to substitute the existing Chrome.
2. **`/tmp` too small.** First render failed: `Low disk space — 0.3 GB
   free at /tmp` (the CLI requires ≥1 GB free; `/tmp` is a 512 MB
   tmpfs). Fix: `TMPDIR=$PWD/.tmp` (a dir on the 143 GB disk).
   **Future HyperFrames renders must set TMPDIR to a big-disk
   directory or they fail the same way.**
3. **Home-dir permissions.** `check` failed with `check_runtime_failure`
   because `/home/hatch` was group-writable (`drwxrws---`), which
   HyperFrames refuses to run code from. Fix per the CLI's own
   instruction: `chmod g-w /home/hatch` (now `drwxr-x---`).
   Reversible; no files touched.

## Working render command

From the project dir:

```bash
TMPDIR=$PWD/.tmp npx hyperframes render -o renders/<name>.mp4 --workers 1
```

1 worker is the safe choice on this VM (~580 MB RAM free at check;
each worker ≈ 256 MB).

## Cloud render — needs an account (NOT used)

`hyperframes cloud render` authenticates via `hyperframes auth login`
(HeyGen OAuth in browser, or `--api-key`); 4K is "billed at 1.5x".
A `--dry-run` runs "without authenticating or uploading". **No login
was performed, no account created.** Local rendering is fully free
and works without any account.

## Disk cost so far

`vendor/` node_modules 123 MB + headless-shell cache 298 MB + test
project ~7 MB ≈ 428 MB total.
