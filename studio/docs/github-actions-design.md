# GitHub Actions parallel render — workflow BUILT (not yet run on a real runner)

Status (updated 2026-12-07, M3): the workflow file EXISTS at
`workflows/render.yml` (7 parallel scene jobs + 1 concat job, Actions
cache, 1-day scene artifacts, 7-day finished video) and is
YAML-validated; `workflows/dry-run.sh` simulates its steps locally
(YAML check → fresh checkout copy → npm ci → one scene rendered fresh
→ concat from the 7 scene files → QC). **Not yet run on a real GitHub
runner** — ffmpeg version, network, Actions cache and artifact
upload/download are unproven. No repo created, no login used, nothing
spent.

## Repo decision still needed from Ratul (M4)

1. **Which public repo?** A new public repo for the studio, or an
   existing one? It must be PUBLIC for free unlimited runners.
2. **Where does the studio code live in it?** The workflow assumes
   the studio at `studio/` (env `STUDIO_DIR`, adjustable) and the
   project at `studio/projects/<name>/`, with the project's generated
   assets (caption PNGs, boxes.json, narration, captures) COMMITTED —
   `studio produce` generates them on the VM; commit the project
   folder before dispatching.
3. **Who pushes?** Ratul from his phone, or Muse via a repo he
   creates? No login has been used so far.
4. First run = proof run on the pilot project (`projects/demo-diary-ep1`)
   with frame comparison against the local final (same PSNR check as
   M1: static scenes ≥ 40 dB).

## What GitHub's own docs say (checked 2026-12-07, docs.github.com)

- **Public repositories: standard GitHub-hosted runners are FREE and
  unlimited.** ("Use of the standard GitHub-hosted runners is free and
  unlimited on public repositories.")
- Public-repo `ubuntu-latest` / `ubuntu-24.04` runner: **4 CPU, 16 GB RAM,
  14 GB SSD** — better than this VM (4 CPU, ~7.9 GB, ~580 MB free).
  (Private repos get 2 CPU / 8 GB on the same labels.)
- Free plan: **20 total concurrent jobs**; a job matrix allows up to
  **256 jobs per workflow run**; max job execution time **6 hours**
  (GitHub-hosted).
- Free plan storage: **500 MB artifact storage** (shared with Packages),
  **10 GB cache storage per repo**. A rendered video's scene MP4s total
  ~8 MB, so one video fits easily — but artifacts must be cleaned
  (short retention) to stay under 500 MB across many videos.
- No card is needed for public-repo Actions usage. (Private-repo compute
  beyond the $12 included allowance would bill — not applicable here.)

## The design

One workflow, triggered manually (`workflow_dispatch`) with the project
name as input:

```
jobs:
  render-scenes:            # matrix, 7 jobs in parallel
    strategy:
      matrix: { scene: [1,2,3,4,5,6,7] }
    runs-on: ubuntu-latest
    steps:
      - checkout repo (project + studio code + assets)
      - setup ffmpeg + node + python
      - run: studio render <project> --only ${{ matrix.scene }} --mode final
      - upload-artifact: scene${{ matrix.scene }}.mp4  (retention: 1 day)
  concat:
    needs: render-scenes
    runs-on: ubuntu-latest
    steps:
      - download all 7 scene artifacts
      - run: studio concat + mix (the engine's concat_scenes/mix_audio)
      - upload-artifact: finished MP4 (retention: 7 days)
```

- Each scene job renders ONE scene at 1080p — the same code as local,
  so results should match the local render (modulo x264 thread
  nondeterminism, same as local parallel runs).
- The 7 scene jobs run in parallel within the 20-job free concurrency
  limit; wall time becomes roughly the slowest single scene (~50 s for
  scene 1) + concat (~30 s) instead of ~85 s locally.
- Scene cache: the repo's `.cache/manifest.json` can be committed, or
  Actions cache (10 GB) can hold scene MP4s keyed by the same SHA-256 —
  unchanged scenes skip re-rendering across runs.
- Draft renders: same workflow with `--mode draft` for fast previews.

## What must be checked before building it

1. **Repo placement:** the workflow lives in a public GitHub repo
   (Ratul's `ratulriyan500-svg` account). The studio code + project
   assets (~15 MB for the pilot) must be committed there. Nothing
   private may go in (no API keys — the studio uses none).
2. **FFmpeg version on ubuntu-24.04** must be checked against the
   engine's requirements (ffmpeg 8.1.2 locally; the runner's version
   may differ — filters used are all long-stable, but verify).
3. **HyperFrames in Actions (optional, M2+):** if a scene uses
   HyperFrames, the runner needs Node 22+ and `TMPDIR` set to a
   workspace dir (the CLI refuses to run with <1 GB free in $TMPDIR;
   see `docs/hyperframes-notes.md`). Not needed for the ffmpeg engine.
4. **First-run proof:** run the workflow once on the pilot project and
   compare its output frames against the local final (same PSNR check
   used in M1: static scenes ≥40 dB).
5. **Artifact hygiene:** retention days set low; a cleanup step or
   manual purge keeps the 500 MB free allowance from filling.

## Cost summary

৳0. Public repos: unlimited standard-runner minutes. The only scarce
resources are the 20 concurrent jobs (we use 7) and 500 MB artifact
storage (managed by retention). No login of Ratul's is needed to design
this; creating the workflow file and pushing it to his repo is the
later step that needs his say-so.
