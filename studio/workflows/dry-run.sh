#!/usr/bin/env bash
# Dry-run of .github/workflows/render.yml — locally, without GitHub.
# Simulates the workflow's steps in order:
#   1. YAML validation (PyYAML)
#   2. "checkout": rsync studio + project to a temp dir (excluding the
#      venv, node_modules, caches and render outputs — as a fresh clone
#      would look)
#   3. scene job: npm ci (HyperFrames setup) + render ONE scene fresh
#      (--only 5) in the copy
#   4. concat job: take the 7 scene files as downloaded artifacts would,
#      run `studio concat`, QC the finished video
# Usage: workflows/dry-run.sh [project-dir] [mode]
#   default project: projects/m3-e2e (the M3 fresh produce), mode: final
set -e
STUDIO="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT="${1:-projects/m3-e2e}"
MODE="${2:-final}"
# On-disk work dir, NOT /tmp: /tmp is a 512 MB tmpfs and the HyperFrames
# render needs >1 GB free in $TMPDIR (M1 notes). /home/hatch has 142 GB.
WORK="$STUDIO/.dry-run-work"
echo "== [1/4] YAML validation"
python3 -c "import yaml; d=yaml.safe_load(open('$STUDIO/workflows/render.yml')); assert 'render-scenes' in d['jobs'] and 'concat' in d['jobs']; print('YAML OK:', list(d['jobs'].keys()))"
echo "== [2/4] checkout simulation -> $WORK"
rm -rf "$WORK"; mkdir -p "$WORK"
rsync -a --exclude '.venv' --exclude 'node_modules' --exclude '.tmp' \
  --exclude '__pycache__' --exclude 'projects/*/out' --exclude 'projects/*/.cache' \
  --exclude '.dry-run-work' --exclude 'vendor/hyperframes/test-render' \
  "$STUDIO/" "$WORK/studio/"
# NOTE (M4): vendor/hyperframes/test-render is excluded — it is only the
# M1 test project. Its one runtime file, gsap.min.js, moved to
# assets/vendor/gsap.min.js (see lib/hf_scene.py); nothing else in
# test-render is needed at render time.
echo "== [3/4] scene job simulation: HyperFrames setup + render --only 5 (fresh)"
cd "$WORK/studio"
export TMPDIR="$WORK/.tmp"; mkdir -p "$TMPDIR"
(cd vendor/hyperframes && npm ci --no-audit --no-fund 2>&1 | tail -2)
./bin/studio render "$PROJECT" --only 5 --mode "$MODE" --force
echo "== [4/4] concat job simulation"
# In the real workflow the 7 scene MP4s arrive as downloaded artifacts.
# Here they come from the already-finished produce run (same files).
mkdir -p "$PROJECT/out/scenes/$MODE"
for n in 1 2 3 4 5 6 7; do
  src="$STUDIO/$PROJECT/out/scenes/$MODE/scene$n.mp4"
  [ -f "$src" ] || { echo "MISSING scene file (produce run first?): $src"; exit 1; }
  cp "$src" "$PROJECT/out/scenes/$MODE/scene$n.mp4"
done
./bin/studio concat "$PROJECT" --mode "$MODE"
echo "DRY-RUN OK — the workflow's steps work locally."
echo "What this does NOT prove: the real GitHub runner (ffmpeg version,"
echo "network, Actions cache, artifact upload/download). First real run"
echo "on the pilot project is still the proof (see docs/github-actions-design.md)."
