# WorkGent Style File — Demo Diary (v3, built from Backbenchers technique, our own values)

**Purpose:** every Demo Diary episode is built from this file — same world, same caption system, same pace — so the series is instantly recognisable. Technique borrowed from Backbenchers University's reference → style-file workflow; palette, words, sites and presenter are all WorkGent's own. Do NOT copy their palette, lime highlight, bearded avatar, logo, topics or layouts.

## 1. Story shape (every episode)
Hook (owner's own inbox words, in the Flow human scene) → Tension (the unanswered pile) → Absolution (one still beat: "এটা আপনার দোষ না") → Proof (Page vs Website contrast → full page → full website scroll → ORDER NOW tap) → Payoff (staged end card, one CTA only: comment "DEMO").

## 2. Palette
- Deep green `#0C3B2E` (world), darker sky `#06110C`, cream `#F7F1E3`, gold `#C9A24B` (accents only — never a wall of gold).
- No flat colour ever fills the frame. The background is always a WORLD (see §3).

## 3. The world — "green grid world"
Three layers, every frame:
1. **Sky (top ~55%):** vertical gradient `#06110C` → `#0C3B2E`, ~40–50 tiny gold/white star dots (1–3px, opacity 0.3–0.8) drifting slowly upward.
2. **Horizon:** 2px gold line at ~55% height, blurred glow `rgba(201,162,75,0.5)`, opacity ~0.6.
3. **Floor (bottom ~45%):** 3D perspective grid, gold lines at ~10–14% opacity, vanishing point centred at the horizon, scrolling slowly toward the camera (loop).
- **Grounding rule:** every text block, bubble, card and phone gets a soft elliptical floor shadow; cards get a 1.5px gold border + outer glow. Nothing floats without a shadow.

## 4. Fonts
- Punch/headlines: **Anek Bangla** (ExtraBold).
- Body/captions: **Hind Siliguri**.
- Bengali is never animated character-by-character (shaping); word-by-word max.

## 5. Caption rule (the "falu" fix)
- **Caption = bottom-centre dark pill:** `rgba(0,0,0,0.55)`, 28px radius, 1px gold border at 40% opacity, white Hind Siliguri text, max 2 lines, max 6–8 words on screen.
- **Highlight = ONE word coloured gold (`#C9A24B`) INSIDE the caption text.** No giant gold pill around a word — ever.
- **Karaoke glide:** a small gold underline bar (8px, rounded) travels word to word under the active word, 0.12s ease. It is a line, never a box.
- **Text entry:** words pop/slide-up staggered 0.12–0.18s with ease-out; never the whole sentence at once.
- **Over footage:** white text on a dark scrim at the bottom of the frame (Flow clip / demo footage).

## 6. Scene pace
A new visual element every 3–5 seconds. Scene changes are cuts; elements slide/pop in. Dip-to-black into the absolution beat. SFX on every beat (ping / whoosh / cha-ching / ding). **No music.**

## 7. Card / chat placement
- **Chat bubbles:** white rounded bubbles, dark-green text, small gold number badge; stack with stagger, one ping each.
- **Page vs Website:** TWO floating glass cards standing on the grid floor, slight 3D tilt (left −4°, right +4°), gold neon borders, soft floor shadows, slow parallax (cards drift slightly faster than the grid). PAGE card = unanswered-comments mock; WEBSITE card = the demo site. Labels PAGE / WEBSITE above the cards. DEMO pill top-right on every proof frame.
- **Full page, then full website:** after the cards, show the PAGE once (full screen, static), then the FULL WEBSITE scrolling smoothly (Agent Wise X-style full scroll, with narration + captions over it — scroll alone is never enough). No zoom approach. The ORDER NOW tap is the payoff beat (tap ring + cha-ching).

## 8. Avatar / presenter rule
**No cartoon avatar.** The presenter is the real human in the Flow clip (the tired shop owner at 1 AM). The narration voice is "Measured Clock" (Fiqh's voice — low-pitched, warm, slow). Gemini TTS voices are rejected.

## 9. End card (staged, never all at once)
1. WorkGent logo reveals first (scale-up + gold glow pulse, 0.4s).
2. Text lines animate in word by word (as the voice speaks them).
3. Soft ding.
4. CTA button bounces once (scale 1.0 → 1.08 → 1.0) with "DEMO" pulsing gold.
Keep "DEMO DIARY — EP n" and the demo disclaimer ("এটা demo website — SAFAR-এর official website নয়।"), smaller and lower.

## 10. Proof & honesty
- Every demo is labelled DEMO on screen; the demo's real URL is on the end card.
- No invented numbers, no fake stats, no fake clients. Prices come from the demo site itself.
- QC rule: if any element looks even slightly cheap, broken, or out of sync — REMOVE it rather than shipping it.
