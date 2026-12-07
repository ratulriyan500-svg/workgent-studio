# Reel formats

The studio's reel formats. Each one is a beat structure, not a skin:
a new format must change the hook → proof → payoff shape, not just
the colours or the client name. A format is proven only by a
QC-passing test render with viewed frames.

| # | Name | Shape | Doc | Spec | Status |
|---|------|-------|-----|------|--------|
| 1 | Demo Diary | Human hook → absolution → Page vs Website → demo proof → CTA | `docs/m2-notes.md`, `docs/m5-notes.md`, `docs/m6-notes.md` | `scripts/video1.script.md` | Proven (v4 + M5/M6/M7 re-renders) |
| 2 | দামের হিসাব (The Price List) | Number hook → itemised receipt → demo-scroll proof → payoff | `docs/m7-format-pricelist.md` | `formats/pricelist-safar.json` | Proven in M7 (QC PASS, 25.07s) |

## How to add a format

1. Write the spec JSON (hook, narration lines, rows/proof, CTA,
   disclaimer, provenance — real data only, with sources cited).
2. Build it in `lib/formats.py` (or a new builder) reusing the
   shared pieces: per-line TTS timings, PIL+RAQM text PNGs,
   one-filtergraph video, `lib/audio.py::build_mix` with the
   format's own measurement windows.
3. Render, QC, and VIEW the frames for every beat. Write the
   format doc (rules, how it works, the proof instance, bugs found).
4. Register it in this table. Do not register an unproven format.

## Rules for every format

- Real data only — no invented prices, names, or stats.
- Demo work is always labelled DEMO on screen and the disclaimer
  ("এটা demo website — …-এর official website নয়।") is in the payoff.
- No music, SFX only. Measured Clock narration.
- Bengali text via PIL+RAQM PNGs, never ffmpeg drawtext.
