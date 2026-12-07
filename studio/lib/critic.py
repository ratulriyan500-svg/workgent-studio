#!/usr/bin/env python3
"""Studio critic gate — the OpenRouter Nemotron critic, inside the studio.

The critic is INDEPENDENT of the writer: plans are drafted by Gemini
(lib/director.py) and scored here by nvidia/nemotron-3-ultra-550b-a55b:free
(the calibrated critic model — meta-llama/llama-3.3-70b-instruct:free
returns 404 now, see the OpenRouter connector doc). The gate is a
FAIL-SAFE: a plan below threshold is BLOCKED, never auto-passed, and the
caller must rework it or drop it.

Rubric (Agency Bar + WorkGent style file, 1-10, threshold 7):
  1. Hook lands in the first 3 seconds, in the owner's own words
     ("দাম কত?"-style), not a generic claim.
  2. Absolution, never blame — the pain is the missing system, not the
     owner's fault.
  3. Real proof: a real demo / real site / real numbers. No invented
     numbers, no fake stats, no fake clients.
  4. One idea per video; one CTA only (comment DEMO).
  5. Bengali human voice; captions follow the style rule (ONE gold word
     inside the text, word-by-word max, never a giant gold pill).
  6. Fits the WorkGent story shape: hook -> tension -> absolution ->
     proof -> payoff.
  7. Client and demo URL must be supplied by the user (in the idea or
     with --demo-url). A client name, demo URL or episode number the idea
     never gave — e.g. a made-up brand name, a *.workgent.site URL, an
     "EP 3" the user never mentioned — is an invention and an automatic
     fail. A plan that honestly says the client is missing passes this
     rule; a plan that invents one fails it.
  8. (M7) Cuts serve the story: each transition and ramp in the plan's
     "cuts" must serve its beat — dip into stillness, curtain into the
     end card, zoom to punch into proof, flash for one shock moment,
     a hard cut where the cut IS the answer, slow-mo on a human beat.
     A transition that fights its beat (a flashy wipe into the
     absolution stillness, a dip into the payoff) fails this rule.

Usage:
  python3 lib/critic.py plan.json [--threshold 7]
  studio critic <plan.json>
Exit 0 = PASS, 2 = BLOCKED, 1 = critic call failed (also a block: when the
critic is unavailable, nothing passes — fail-safe).
"""
import argparse
import json
import os
import re
import subprocess
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HELPER = os.path.expanduser("~/workspace/custom-connectors/custom.openrouter/"
                            "bin/openrouter_call.py")
MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
THRESHOLD = 7

RUBRIC = """You are the WorkGent content critic — an independent reviewer, not the writer.
Score the video scene plan below 1-10 (integer). PASS needs >= 7.

Score on these, and say which ones fail:
1. Hook in the first 3 seconds, in the owner's own words (their inbox question), not a generic claim.
2. Absolution, never blame: the pain is the missing system, never the owner's fault. No flaw lists.
3. Real proof: a real demo / real site / real numbers. Any invented number, fake stat or fake client = automatic fail.
4. One idea per video; exactly one CTA (comment DEMO). No second ask.
5. Bengali human voice; captions follow the rule: ONE gold word INSIDE the text, word-by-word max.
6. Story shape: hook -> tension -> absolution -> proof -> payoff. Nothing missing, nothing extra.
7. Client / demo URL / episode number: they must come from the idea or the user. A client name, demo URL or episode number the idea never gave (made-up brand, *.workgent.site, "EP 3" out of nowhere) = invention = automatic fail. A plan that honestly marks the client missing passes this rule.
8. Cuts serve the story: each transition and ramp in the plan's "cuts" must serve its beat — dip into stillness, curtain into the end card, zoom to punch into proof, flash for one shock moment, a hard cut where the cut IS the answer, slow-mo on a human beat. A transition that fights its beat (a flashy wipe into the absolution stillness, a dip into the payoff) fails this rule.

Reply with JSON ONLY, no other text:
{"score": <int 1-10>, "verdict": "PASS" or "BLOCK", "reasons": ["..."], "fixes": ["concrete fix 1", ...]}
If any of rules 2, 3 or 7 fail, the score must be below 7."""


def score_plan(plan, threshold=THRESHOLD):
    """Call the Nemotron critic on a plan dict. Returns the verdict dict."""
    prompt = RUBRIC + "\n\nPLAN TO SCORE:\n" + json.dumps(plan, ensure_ascii=False, indent=1)
    r = subprocess.run([sys.executable, HELPER, "chat", MODEL, prompt],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"critic call failed: {(r.stderr or r.stdout)[-800:]}")
    try:
        data = json.loads(r.stdout)
    except Exception:
        raise RuntimeError(f"critic returned unparseable output: {r.stdout[-800:]}")
    text = (data.get("text") or "").strip()
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise RuntimeError(f"critic returned no JSON: {text[-800:]}")
    verdict = json.loads(m.group(0))
    score = int(verdict.get("score", 0))
    verdict["score"] = score
    verdict["threshold"] = threshold
    verdict["model"] = MODEL
    if verdict.get("verdict") not in ("PASS", "BLOCK"):
        verdict["verdict"] = "PASS" if score >= threshold else "BLOCK"
    if score < threshold:
        verdict["verdict"] = "BLOCK"  # score rules; a PASS label cannot override it
    return verdict


def main():
    ap = argparse.ArgumentParser(prog="studio critic")
    ap.add_argument("plan")
    ap.add_argument("--threshold", type=int, default=THRESHOLD)
    args = ap.parse_args()
    plan = json.load(open(args.plan, encoding="utf-8"))
    try:
        verdict = score_plan(plan, args.threshold)
    except Exception as e:
        print(f"CRITIC UNAVAILABLE — fail-safe: plan BLOCKED ({e})")
        return 1
    print(json.dumps(verdict, ensure_ascii=False, indent=1))
    print(f"CRITIC  {verdict['score']}/10  {verdict['verdict']} "
          f"(threshold {args.threshold})")
    return 0 if verdict["verdict"] == "PASS" else 2


if __name__ == "__main__":
    sys.exit(main())
