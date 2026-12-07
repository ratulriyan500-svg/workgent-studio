# Format 2 — "দামের হিসাব" (The Price List)

**Status:** built and proven in M7 (2026-12-07). Test render QC PASS.
**Spec:** `formats/pricelist-safar.json` · **Builder:** `lib/formats.py` (`studio format`)
**Test render:** `projects/m7-format-pricelist/out/pricelist-safar-final.mp4`
(25.07s, 1080×1920, 30fps, 3.4 MB)

## What it is

A number-led receipt format. No human footage, no bubbles, no
absolution beat, no Page-vs-Website split — the NUMBER does the
hooking and the RECEIPT does the proving. It is a different structure
from Format 1 (Demo Diary) in every beat:

| Beat | Format 1 (Demo Diary) | Format 2 (Price List) |
|------|----------------------|----------------------|
| Hook | A human asks "দাম কত?" | A giant number: **১৯** |
| Middle | Page vs Website contrast | An itemised receipt: demo price vs "পেজে দাম: ইনবক্স" |
| Proof | Demo scroll + reviews | The same demo scroll, captioned "ডেমোতে দাম লেখা আছে" |
| Payoff | Logo + "কমেন্টে DEMO" | Logo + "কমেন্টে লিখুন ডেমো।" + demo disclaimer |

## When to use it

For a page that publishes **zero prices** (inbox-for-price) but has a
real product list. The receipt turns the invisible price gap into a
visible, countable fact — "১৯টা পাঞ্জাবি, একটারও দাম লেখা নাই" is a
stronger hook than any opinion about the page. Do NOT use it for a
page that already publishes prices (there is no receipt to write).

## Rules (binding)

1. **Real data only.** Every price on screen must be a real price
   from the demo site (labelled DEMO) or the page's real state
   ("ইনবক্স" where the page publishes nothing). Never invent a price.
2. **The demo disclaimer is part of the payoff, not an afterthought:**
   "এটা demo website — SAFAR-এর official website নয়।" + the demo URL.
3. **3 rows maximum.** More rows and the receipt becomes a catalogue;
   the third row is the last proof, the proof beat does the rest.
4. **No music.** SFX only (ping per row, whoosh at proof, ding at
   payoff) — same rule as Format 1.

## How the builder works (`lib/formats.py`)

1. **Narration per line.** Each narration line is TTS'd separately
   (Measured Clock voice) so the timings are exact — no Whisper
   needed. Beats are cut from the measured line starts.
2. **Text as PNGs.** Bengali text is rendered with PIL + RAQM
   (Anek Bangla / Hind Siliguri) — never ffmpeg drawtext, which
   cannot shape Bengali. Large glyphs need the textbbox anchor fix:
   draw at `(x - box[0], pad - box[1] + centering)` or the tops of
   glyphs are clipped (caught on the "১৯" at 430px).
3. **One ffmpeg filtergraph.** Grid-loop-particles background with a
   1.00→1.03 push-in; the hook number with glow; receipt rows sliding
   in from the right (ease-out cubic) at their narration lines; the
   proof clip is the demo scroll; the payoff is the logo + CTA +
   disclaimer. The grade LUT is applied ONCE as the final filter
   (the M6 concat-grade idea — cheap here because it is one graph).
4. **Audio via `lib/audio.py::build_mix`** with the format's own
   measurement windows (ping / whoosh / ding moments) — Video 1's
   fixed windows would measure duck at moments where nothing plays.

## SAFAR proof (the first instance)

- **Real data verified 2026-12-07:** 19 unique demo products
  (`files/Safar.html`); SAFAR publishes ZERO public prices
  (100% inbox-for-price, from the 2026-12-05 audit); the live demo
  site's crawled text shows no product prices.
- **Receipt rows (real demo prices, labelled DEMO on screen):**
  Mystic Teal Cotton Panjabi ৳২,১৯০ · Ivory White Cotton Panjabi
  ৳১,৬৯০ · Classic White Cotton Panjabi ৳১,৪৯০.
- **Beats (measured):** hook 0.0–3.11s, receipt 3.11–19.15s,
  proof 19.15–22.78s, payoff 22.78–25.06s.
- **Render:** video 87.8s + audio mix; QC PASS (25.07s, 1080×1920).
  Frames viewed: hook (giant gold ১৯), receipt (2 rows clean, ৳
  glyph correct), proof (demo scroll with prices + DEMO pill +
  "ডেমোতে দাম লেখা আছে" pill), payoff (logo + CTA + disclaimer +
  URL). Audio duck measured at this format's windows: 2.8 / 7.0 /
  5.0 dB; voice 13.5 dB above the ducked bed; final mix −19.4/−1.4 dB.

## Bugs found while building it

- **PIL textbbox anchor offset** (see §How the builder works, step 2).
  Fixed in `text_png` and `pill_png`.
- **Mono narration truncates the ducked stem.** A mono narration as
  the sidechain key made `bed_ducked.wav` 8.62s long (the final mix's
  bed went silent after 8.62s). Fixed defensively in
  `lib/audio.py::build_mix` (`aformat=channel_layouts=stereo` on the
  narration before the compressor) and in `formats.py` (narration
  written stereo). Proved: mono in → full-length 24.66s stem after
  the fix. The Video 1 narration is already stereo, so nothing
  changes there.
- **`lib/audio.py` duck-measurement windows were Video-1-specific.**
  `build_mix` now takes `measure_windows`; a format must pass its
  own SFX moments.
