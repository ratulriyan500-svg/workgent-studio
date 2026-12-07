# Reel 2 — আপনার পেজ কাস্টমারকে ভয় দেখাচ্ছে (WorkGent Reel 2, ৩ সেকেন্ড ট্রাস্ট টেস্ট)
# VOICE: Helio (avocado_v2:MAI_03), MALE professional, speed 115 — Ratul's
# order 2026-12-07: male narration for this reel, NOT Measured Clock
# (feminine, Video 1 only). Voice verified male by pitch (median F0
# 121 Hz vs Measured Clock 184 Hz), F0 std 44 (expressive, not flat).
# NARRATION: /tmp/reel2/narr-final2.mp3 — trimmed script (121 words) +
# 0.8 s silence after the hook (the beat of silence — the hook line
# lands, finger taps BACK, then Beat 2 starts) + 2.5 s silence for the
# silent Beat 3 visual + 0.9 s silence at the "..." for the Beat 4
# freeze. Whisper re-run on the FINAL file (words:
# /tmp/reel2/whisper-final2/narr-final2.words.json) so timings match
# the shipped audio exactly. Scene windows below are derived from
# those final Whisper times (+0.6 s narration delay).
# TOTAL: 47.2 s. HOOK (Beat 1) is the REPLACED hook — the old
# "আটশো টাকার পাঞ্জাবি ছয়শোতে..." hook is DELETED entirely. The
# ৮০০→৬০০ story lives in Beats 2-3 (morning message + profit drop).
# No SAFAR, no real brand, no hard DEMO CTA, no music, SFX only.
# Captions: 3-5 words, ONE gold word per caption, only from the list
# ভয় / দামটাই(দাম) / ভরসা / তিন(তিন সেকেন্ড) — inside the small
# bottom-centre dark pill, never a giant gold pill.
meta:
  name: reel2-trust-test
  title: আপনার পেজ কাস্টমারকে ভয় দেখাচ্ছে (WorkGent Reel 2)
  style: workgent
  total: 47.9
  narration: assets/narration.mp3
  narration_delay_s: 0.6
  voice: avocado_v2:MAI_03
  voice_speed: 115
  ep_label: WorkGent
  grade: workgent

## scene 1 0.00-4.90 hook — phone + hesitating finger, BACK press
narration: আপনার পেজ কাস্টমারকে ভয় দেখাচ্ছে। আপনি টেরও পাচ্ছেন না।
caption cap1: আপনার পেজ কাস্টমারকে | font=Hind Siliguri size=64 weight=700
caption cap2: *ভয়* দেখাচ্ছে। | font=Anek Bangla size=84 weight=800
caption cap3: আপনি টেরও পাচ্ছেন না। | font=Hind Siliguri size=60 weight=600
sfx: click 4.30 0.5
media:
  s1_phone: assets/s1-phone.png
  s1_finger: assets/s1-finger.png

## scene 2 4.90-12.10 night packing table -> morning message
narration: ধরেন, সারা রাত জেগে প্যাক করলেন — সকালে একজন ওই মেসেজটা পাঠিয়েছে। থমকে নিজেকেই জিজ্ঞেস করলেন, আমার দামটাই কি বেশি?
caption cap4: ধরেন, সারা রাত জেগে | font=Hind Siliguri size=64 weight=700
caption cap5: প্যাক করলেন, সকালে | font=Hind Siliguri size=64 weight=700
caption cap6: একজন ওই মেসেজটা | font=Hind Siliguri size=64 weight=700
caption cap7: পাঠিয়েছে। থমকে নিজেকেই | font=Hind Siliguri size=60 weight=600
caption cap8: জিজ্ঞেস করলেন, আমার | font=Hind Siliguri size=64 weight=700
caption cap9: *দামটাই* কি বেশি? | font=Hind Siliguri size=72 weight=700
sfx: ding 8.30 0.55
media:
  s2_night: assets/s2-night.png
  s2_morning: assets/s2-morning.png

## scene 3 12.10-14.10 profit drop — SILENT visual beat (no narration)
sfx: ding 12.50 0.55 | thud 13.30 0.8
media:
  s3_world: assets/s3-world.png
  s3_order: assets/s3-order.png
  s3_profit200: assets/s3-profit200.png
  s3_profit0: assets/s3-profit0.png
  s3_msg: assets/s3-msg.png

## scene 4 14.10-21.40 split screen — bargain left, direct order right, 1s freeze
narration: ওই একই পাঞ্জাবি, একই দামে, অন্য পেজ থেকে মানুষ না বলে কিনে নিচ্ছে। ... তাহলে ঝামেলাটা কি সত্যিই দামে?
caption cap10: ওই একই পাঞ্জাবি, | font=Hind Siliguri size=64 weight=700
caption cap11: একই দামে, অন্য পেজ | font=Hind Siliguri size=64 weight=700
caption cap12: থেকে মানুষ না বলে | font=Hind Siliguri size=64 weight=700
caption cap13: কিনে নিচ্ছে। | font=Hind Siliguri size=64 weight=700
caption cap14: তাহলে ঝামেলাটা কি | font=Hind Siliguri size=64 weight=700
caption cap15: সত্যিই দামে? | font=Hind Siliguri size=72 weight=700
sfx: ding 18.30 0.55
media:
  s4_left: assets/s4-left.png
  s4_right: assets/s4-right.png

## scene 5 21.40-32.80 dark phone scroll — messy page, scroll, stop, BACK
narration: কাস্টমার তো কাপড়টা ছুঁয়ে দেখতে পারছে না। সে শুধু আপনার পেজটা দেখছে — প্রথম তিন-চার সেকেন্ডেই ঠিক করছে, এই মানুষটাকে টাকা পাঠালে জিনিসটা আসবে তো? ভরসা না পেলে দাম কমিয়ে পুষিয়ে নিতে চায়।
caption cap16: কাস্টমার তো কাপড়টা | font=Hind Siliguri size=64 weight=700
caption cap17: ছুঁয়ে দেখতে পারছে না। | font=Hind Siliguri size=60 weight=600
caption cap18: সে শুধু আপনার পেজটা | font=Hind Siliguri size=64 weight=700
caption cap19: দেখছে, প্রথম তিন-চার | font=Hind Siliguri size=64 weight=700
caption cap20: সেকেন্ডেই ঠিক করছে, | font=Hind Siliguri size=64 weight=700
caption cap21: এই মানুষটাকে টাকা পাঠালে | font=Hind Siliguri size=60 weight=600
caption cap22: জিনিসটা আসবে তো? | font=Hind Siliguri size=64 weight=700
caption cap23: *ভরসা* না পেলে দাম | font=Hind Siliguri size=64 weight=700
caption cap24: কমিয়ে পুষিয়ে নিতে চায়। | font=Hind Siliguri size=60 weight=600
sfx: click 31.50 0.5
media:
  s5_page: assets/s5-page.png

## scene 6 32.80-41.52 mock chat + 3-2-1 timer
narration: একটা কাজ করে দেখুন। আজ পেজের লিংকটা এক বন্ধুকে দিন — তিন সেকেন্ড দেখে বলতে, এরা কী বিক্রি করে, ভরসা করা যায় কি না। আটকে গেলে বুঝবেন সমস্যাটা কোথায়।
caption cap25: একটা কাজ করে দেখুন। | font=Hind Siliguri size=64 weight=700
caption cap26: আজ পেজের লিংকটা | font=Hind Siliguri size=64 weight=700
caption cap27: এক বন্ধুকে দিন, | font=Hind Siliguri size=64 weight=700
caption cap28: *তিন* সেকেন্ড দেখে বলতে, | font=Hind Siliguri size=60 weight=600
caption cap29: এরা কী বিক্রি করে, | font=Hind Siliguri size=64 weight=700
caption cap30: *ভরসা* করা যায় কি না। | font=Hind Siliguri size=60 weight=600
caption cap31: আটকে গেলে বুঝবেন | font=Hind Siliguri size=64 weight=700
caption cap32: সমস্যাটা কোথায়। | font=Hind Siliguri size=64 weight=700
sfx: ding 39.30 0.55
media:
  s6_chat0: assets/s6-chat0.png
  s6_chat1: assets/s6-chat1.png
  s6_chat2: assets/s6-chat2.png
  timer_3: assets/timer-3.png
  timer_2: assets/timer-2.png
  timer_1: assets/timer-1.png

## scene 7 41.52-47.90 end card — logo + tagline + save/share pulse (soft CTA only)
narration: সেভ করে রাখুন, আজ রাতেই টেস্টটা করবেন। চেনা সেলার এই মেসেজটাই পেলে, কথাটা ওঁকে পাঠিয়ে দিন।
caption cap33: সেভ করে রাখুন, | font=Hind Siliguri size=64 weight=700
caption cap34: আজ রাতেই টেস্টটা করবেন। | font=Hind Siliguri size=60 weight=600
caption cap35: চেনা সেলার এই | font=Hind Siliguri size=64 weight=700
caption cap36: মেসেজটাই পেলে, | font=Hind Siliguri size=64 weight=700
caption cap37: কথাটা ওঁকে পাঠিয়ে দিন। | font=Hind Siliguri size=60 weight=600
caption tagline static: ভরসা আগে, বিক্রি পরে | font=Hind Siliguri size=56 weight=700
sfx: ding 42.22 0.55
media:
  s7_world: assets/s7-world.png
  logo: ../../assets/brand/logo.png
  glow: ../../assets/brand/glow.png
