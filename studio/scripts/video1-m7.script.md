# Video 1 — Page vs Website (Demo Diary EP 1, SAFAR)
# The human source for the v4 build. The blueprint generator turns this
# + Whisper word timings into project.json. Scene windows, narration and
# caption words are the APPROVED v4 actuals (narration v3, "ভাইয়া").
# NOTE: the v2 script file's nominal 30 s / 6-section plan is NOT used here
# — this file encodes the v4 render that actually shipped (27.6 s, 7 scenes).
meta:
  name: demo-diary-ep1
  title: SAFAR — ভাইয়া, দাম কত? (Demo Diary EP 1)
  style: workgent
  demo_url: https://safarpanjabi.netlify.app
  ep_label: DEMO DIARY — EP 1
  total: 27.6
  narration: assets/narration-v3.mp3
  narration_delay_s: 0.6
  prefix_pills: cap4, cap5, cap6a, cap6b
  # M5 fix A pins — the APPROVED v4 actuals. narration_pin reuses the
  # approved narration audio (TTS re-renders at a different speed every
  # run); timings_pin reuses the pilot's hand-tuned caption timings
  # (Whisper word timestamps are ±0.5 s unreliable for Bengali).
  # Both are recorded as provenance "pinned-approved", never as fresh.
  narration_pin: /home/hatch/workspace/your_files/script-video1-narration-v3.mp3
  timings_pin: /home/hatch/workspace/goals/f-commerce-website-clients/files/studio/projects/demo-diary-ep1/project.json
  # M5 fix G: scroll_end_frac bounds the fresh scroll clip to
  # hero -> products-bottom, matching the v4 trim mapping (1.2 s /
  # 3.48 s). Measured 2026-12-07 from full.png: products bottom
  # ≈ 3700 CSS px; scroll end = 3700 - 1920 (viewport) + 400 ≈ 2180;
  # 2180 / 7171 (maxScroll) ≈ 0.31. Re-measure if the site layout
  # changes: the t=17 QC frame must show the product grid, not reviews.
  scroll_end_frac: 0.31
  # hf_scenes: NOT set — HF endcard is opt-in only. Default end card is
  # the ffmpeg end card (v4 look); the HF endcard renders brighter and
  # drifts from v4 (see docs/m5-quality-gap.md fix F).
  # M6 Pro Finish:
  #   grade: one cinematic grade for all scenes (assets/grade/<name>.cube)
  #   transitions: dip to black into the absolution beat (style file §6);
  #     gold curtain wipe out of the proof into the end card.
  #   ramps: Flow clip eye-rub (source 3.8-5.3 s, frame-diff verified)
  #     plays at 0.6x under "একই প্রশ্ন, প্রতিদিন, বারবার।"
  grade: workgent
  transitions: 1-2=dip:0.5, 2-3=cut:0.4, 3-4=zoom:0.5, 4-5=cut:0.4, 5-6=cut:0.4, 6-7=curtain:0.6
  ramps: flow=3.8-5.3@0.6

## scene 1 0.00-7.18 hook — black, bubble burst, Flow clip, bubbles stack
narration: ভাইয়া, দাম কত? এই প্রশ্নটার উত্তর দিতে দিতেই দিন শেষ। একই প্রশ্ন, প্রতিদিন, বারবার।
caption cap1: ভাইয়া, *দাম* কত? | font=Anek Bangla size=84 weight=800
caption cap2: এই প্রশ্নটার উত্তর দিতে দিতেই দিন *শেষ।* | font=Hind Siliguri size=60 weight=600
caption cap3: একই প্রশ্ন, প্রতিদিন, *বারবার।* | font=Hind Siliguri size=64 weight=700
sfx: ping 0.05 0.55 | whoosh 0.55 0.5 | ping 4.95 0.5 | ping 5.55 0.5 | ping 6.15 0.5 | ping 6.75 0.5 | whoosh 7.18 0.5
media:
  flow_cut: assets/flow-cut.mp4
  bubble: assets/bubble-1.png, assets/bubble-2.png, assets/bubble-3.png, assets/bubble-4.png
  scrim: ../../assets/brand/scrim.png
  grid_loop: ../../assets/grid/grid-loop.mp4
  world_build: ../../assets/grid/world-build.mp4
  shadow: ../../assets/brand/shadow.png
  glow: ../../assets/brand/glow.png
  logo: ../../assets/brand/logo.png
  ep: ../../assets/brand/ep.png
  cta_btn: ../../assets/brand/cta-btn.png
  card_demo: ../../assets/brand/card-demo.png

## scene 2 7.18-10.80 absolution — grid world builds live, stillness beat
narration: এটা আপনার দোষ না। উত্তর দেওয়ার সিস্টেমটাই নেই।
caption cap4: এটা আপনার *দোষ* না | font=Hind Siliguri size=72 weight=700
caption cap5: উত্তর দেওয়ার সিস্টেমটাই *নেই।* | font=Hind Siliguri size=64 weight=700
sfx: whoosh 10.8 0.6

## scene 3 10.80-13.20 split — PAGE card left, WEBSITE card right, thud + spark
narration: একদিকে পেজ — কমেন্টে প্রশ্ন জমে আছে, উত্তর নেই।
caption cap6a: একদিকে *পেজ* — | font=Hind Siliguri size=64 weight=700
caption cap6b: কমেন্টে প্রশ্ন জমে আছে, উত্তর *নেই।* | font=Hind Siliguri size=60 weight=600
sfx: thud 11.3 0.8 | whoosh 13.2 0.4
media:
  card_page: assets/card-page.png
  card_web: assets/card-web.png

## scene 4 13.20-14.62 full PAGE — unanswered comments appear one by one
media:
  fbmock_base: assets/fbmock-base.png
  fbrow: assets/fbrow-1.png, assets/fbrow-2.png, assets/fbrow-3.png

## scene 5 14.62-19.61 website scroll + ORDER NOW tap
narration: অন্যদিকে ওয়েবসাইট — দাম লেখা আছে, অর্ডার বোতাম আছে। কাস্টমার নিজেই অর্ডার করে।
caption cap7a: অন্যদিকে *ওয়েবসাইট* — | font=Hind Siliguri size=64 weight=700
caption cap7b: *দাম* লেখা আছে, অর্ডার বোতাম আছে। | font=Hind Siliguri size=60 weight=600
caption cap8: কাস্টমার নিজেই *অর্ডার* করে। | font=Hind Siliguri size=64 weight=700
sfx: whoosh 14.62 0.45 | cash 18.9 0.6
media:
  seg_scroll: assets/seg-2.mp4
  seg_tap: assets/seg-6.mp4
  ring_anim: assets/ring_anim

## scene 6 19.61-22.72 proof — COD card + reviews
narration: এটা সাফার-এর জন্য বানানো একটা ডেমো।
caption cap9: এটা সাফার-এর জন্য বানানো একটা *ডেমো।* | font=Hind Siliguri size=60 weight=600
sfx: whoosh 22.72 0.35
media:
  seg_proof_a: assets/seg-8a.mp4
  seg_proof_b: assets/seg-7.mp4

## scene 7 22.72-27.60 end card — logo, brand lines, CTA bounce, disclaimer
narration: আপনার পেজের ডেমো দেখতে চান? কমেন্টে লিখুন ডেমো।
caption cap10: আপনার পেজের *ডেমো* দেখতে চান? | font=Hind Siliguri size=64 weight=700
caption cap11: কমেন্টে লিখুন *ডেমো।* | font=Anek Bangla size=72 weight=800
caption brand1: Page দিয়ে শুরু হয়েছে। | font=Hind Siliguri size=56 weight=600 | at=22.6,22.72,22.84,22.96
caption brand2: এবার নিজের website-এ *brand* হোক। | font=Hind Siliguri size=56 weight=600 | at=23.0,23.12,23.24,23.36,23.48
caption disc static: এটা demo website — SAFAR-এর official website নয়। | font=Hind Siliguri size=36 weight=700
caption url static: safarpanjabi.netlify.app | font=Hind Siliguri size=38 weight=600
sfx: ding 25.94 0.55
media:
  logo_line: assets/logo-line.png
