#!/usr/bin/env python3
"""Studio AI director — raw idea -> scene plan -> critic gate -> script.md.

The director DRAFTS with Gemini (gemini-3.5-flash-lite — a different model
family from the critic, so the review is independent) and the plan is
SCORED by the OpenRouter Nemotron critic (lib/critic.py, threshold 7).
Below threshold: one rewrite round with the critic's fixes, then a
rescore. Still below: BLOCKED — the plan is saved with status "blocked"
and no script.md is written. The gate never auto-passes.

The director reads the WorkGent style file + the lessons log, so plans
follow the house style and the measured lessons (metrics -> style file).

Usage:
  python3 lib/director.py "raw idea in one or two sentences"
      [--name slug] [--out directed/<slug>] [--demo-url URL]
  studio direct "<idea>" [--name slug] [--demo-url URL]
Outputs (in the out dir): plan.json (+ critic verdicts), script.md
(a DRAFT in the studio script format — media paths are placeholders for
the new video's real materials; fill them before `studio produce`).
"""
import argparse
import json
import os
import re
import subprocess
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))
import critic as criticmod  # noqa: E402

HELPER = os.path.expanduser("~/workspace/custom-connectors/custom.gemini/"
                            "bin/gemini_call.py")
# Verified 2026-12-07: gemini-2.5-flash / 2.0-flash now 404 ("no longer
# available to new users"); gemini-flash-latest 503s on demand. The API
# itself recommends gemini-3.5-flash-lite — verified working, as is
# gemini-3-flash-preview. Use 3.5-flash-lite (fast, free tier).
MODEL = "gemini-3.5-flash-lite"
# M7: fallback when the primary 503s (seen 2026-12-07: the long direct
# prompt 503'd twice while the shorter choose-cuts prompt worked).
BACKUP_MODEL = "gemini-3-flash-preview"
LAST_MODEL_USED = None


def call_gemini(prompt):
    """Call Gemini; on failure retry once with the backup model. The
    model actually used is recorded in LAST_MODEL_USED (and in the
    plan as draft_model) so a fallback is visible, never silent."""
    global LAST_MODEL_USED
    last_err = None
    for model in (MODEL, BACKUP_MODEL):
        r = subprocess.run([sys.executable, HELPER, "generate", model, prompt],
                           capture_output=True, text=True, timeout=300)
        if r.returncode == 0:
            try:
                data = json.loads(r.stdout)
                text = (data.get("text") or "").strip()
                m = re.search(r"\{.*\}", text, re.DOTALL)
                if m:
                    LAST_MODEL_USED = model
                    return json.loads(m.group(0))
                last_err = f"Gemini ({model}) returned no JSON: {text[-800:]}"
            except Exception as e:
                last_err = f"Gemini ({model}) unparsable: {e}"
        else:
            last_err = (f"Gemini ({model}) call failed: "
                        f"{(r.stderr or r.stdout)[-800:]}")
        print(f"DIRECTOR  {model} failed, trying fallback ..." if model == MODEL
              else f"DIRECTOR  {model} also failed", flush=True)
    raise RuntimeError(last_err)


PLAN_SCHEMA = """Reply with JSON ONLY, no other text, in exactly this shape:
{"title": "short Bengali title", "client": "the business/page name EXACTLY as given in the idea, or '' (empty — NEVER invent one)",
 "client_missing": true/false, "demo_url": "the demo site URL if given in the idea, or '' (empty — NEVER invent a URL)",
 "ep_label": "DEMO DIARY — EP ? (or the episode number ONLY if the idea gives one)",
 "total_s": 27.6,
 "hook": "the first-3-seconds hook, owner's own words",
 "beats": ["hook", "tension", "absolution", "proof", "payoff"],
 "scenes": [{"n": 1, "start": 0.0, "end": 7.18, "name": "hook",
   "narration": "Bengali narration, spoken words only",
   "captions": [{"id": "cap1", "text": "Bengali line with *one gold word*",
     "font": "Hind Siliguri", "size": 64, "weight": 700}],
   "sfx": [["ping", 0.05, 0.55]], "media_notes": "what footage this scene needs"},
  ... 7 scenes total, windows contiguous, last end == total_s],
 "cta": "the single CTA (comment DEMO)",
 "hf_endcard": true/false (true ONLY if the HyperFrames end card's extra motion is worth ~32s render + a brighter look than the approved v4 ffmpeg end card — default false),
 "cuts": {"transitions": [{"boundary": "1-2", "type": "dip|curtain|zoom|flash|cut", "duration": 0.5,
    "why": "one sentence, tied to the beat this cut serves",
    "lesson": "lesson id from the LESSONS list that drove this choice, or ''"} — one entry for EVERY boundary 1-2, 2-3, 3-4, 4-5, 5-6, 6-7],
  "ramps": [{"clip": "flow", "window": [3.8, 5.3], "factor": 0.6, "why": "one sentence", "lesson": ""} — at most ONE ramp; the scroll ramp is already built into the engine, never declare a scroll ramp; the flow window is source seconds of the 7.93s Flow clip, factor 0.4-0.9 (slower)"]}}"""


def load_style():
    md = open(os.path.join(STUDIO, "styles", "workgent", "style.md"),
              encoding="utf-8").read()
    js = json.load(open(os.path.join(STUDIO, "styles", "workgent", "style.json"),
                        encoding="utf-8"))
    lessons = ""
    lp = os.path.join(STUDIO, "styles", "workgent", "lessons.json")
    if os.path.exists(lp):
        try:
            ls = json.load(open(lp, encoding="utf-8"))
            # M7: lesson IDs are listed explicitly — the director must
            # cite a REAL id from this list (never invent one) when a
            # lesson drove a choice.
            lessons = ("\nLESSONS FROM MEASURED RESULTS (follow these; "
                       "cite the id exactly as shown when one drives a "
                       "choice — never invent a lesson id):\n" + "\n".join(
                f"- [{x.get('id', '?')}] {x['text']}"
                for x in ls.get("lessons", [])[-8:]))
        except Exception:
            pass
    return md, js, lessons


def draft_plan(idea, demo_url, style_md, lessons, feedback=None):
    prompt = ("You are the AI director of WorkGent, a web-design studio for "
              "Facebook-born businesses in Bangladesh. You plan short vertical "
              "videos (Demo Diary series) in the house style below.\n\n"
              "HOUSE STYLE (follow exactly):\n" + style_md +
              lessons +
              "\n\nRAW IDEA (one or two sentences — this is all you get):\n" + idea +
              (f"\nDemo site URL (use it as the proof): {demo_url}" if demo_url else "") +
              "\n\nWrite the scene plan. Rules: 7 scenes, contiguous windows, "
              "total ~27.6 s. Story shape: hook (owner's own inbox words) -> "
              "tension (unanswered pile) -> absolution (\"এটা আপনার দোষ না\") -> "
              "proof (real demo/site, Page vs Website) -> payoff (staged end "
              "card, ONE CTA: comment DEMO). One idea per video. No invented "
              "numbers, no fake stats, no fake clients. NEVER invent a "
              "client/business name, demo URL, price, stat or episode "
              "number: if the idea does not name the business, client is '' "
              "and client_missing is true; if it gives no demo URL, demo_url "
              "is ''; if it gives no episode number, ep_label is "
              "'DEMO DIARY — EP ?'. Say what is missing — never fill a gap "
              "with an invention. Every caption has "
              "exactly ONE *gold* word. Narration in Bengali, human spoken "
              "voice, short lines.\n"
              "\nCUT PLAN (M7 — YOU choose the edit, not the script): for "
              "every scene boundary (1-2, 2-3, 3-4, 4-5, 5-6, 6-7) pick "
              "ONE transition and say WHY it serves that beat:\n"
              "  dip — dip to black; into stillness/absolution (style §6).\n"
              "  curtain — deep-green panel with a gold edge sweeps across;\n"
              "    into the end card.\n"
              "  zoom — punch cut, the frame scales up into the cut and\n"
              "    settles out of it; into proof, or where the picture\n"
              "    must hit harder.\n"
              "  flash — a gold flash at the cut; one shock moment only.\n"
              "  cut — an explicit hard cut, with a reason why a cut IS\n"
              "    the right answer there (never leave a boundary blank).\n"
              "Durations 0.4-0.6 s. At most ONE speed ramp (the Flow clip\n"
              "eye-rub or another human beat, 0.4-0.9x) — the scroll ramp\n"
              "is already built into the engine, never declare one. "
              "Cite a lesson id in 'lesson' whenever a lesson from the "
              "LESSONS list drove the choice. Taste rule: a transition "
              "that fights its beat (a flashy wipe into the absolution "
              "stillness, a dip into the payoff) is a wrong choice — "
              "restraint beats decoration.\n"
              + (f"\nCRITIC FEEDBACK ON YOUR LAST DRAFT — fix all of it:\n{feedback}\n"
                 if feedback else "") +
              "\n" + PLAN_SCHEMA)
    return call_gemini(prompt)


def slugify(s):
    s = re.sub(r"[^\w\s-]", "", s.lower()).strip()
    return re.sub(r"[\s_]+", "-", s)[:40] or "untitled"


URL_RE = re.compile(r"(?:https?://)?[\w.-]+\.(?:com|net|site|app|bd|shop|store)\b[\w./-]*", re.I)


def enforce_no_invention(plan, idea, demo_url):
    """M4: code-level gate — the director must NEVER invent a client, a
    demo URL or an episode number. The LLM is asked not to, but the
    enforcement is done here, deterministically, because a model can
    still invent (M3's flower-shop plan invented 'GolapGhor BD' and
    'golapghor.workgent.site' and passed the critic 9/10 — the critic
    cannot verify a URL exists). Returns the plan with a
    director_notes list of everything that was stripped."""
    notes = []
    idea_l = idea.lower()
    # --- demo URL: only what the user supplied (flag or idea text) ---
    supplied = (demo_url or "").strip()
    if supplied:
        if plan.get("demo_url") != supplied:
            notes.append(f"demo_url set to user-supplied {supplied!r}")
        plan["demo_url"] = supplied
    else:
        mentioned = URL_RE.findall(idea)
        mine = (plan.get("demo_url") or "").strip()
        if mine and not any(mine.lower().rstrip("/") in m.lower().rstrip("/")
                            for m in mentioned):
            notes.append(f"removed invented demo_url {mine!r} (no URL was supplied)")
            plan["demo_url"] = ""
    # --- client: the first token of the name must appear in the idea ---
    client = (plan.get("client") or "").strip()
    if client:
        first = re.split(r"\s+", client)[0].strip().lower()
        if first not in idea_l and client.lower() not in idea_l:
            notes.append(f"removed invented client {client!r} (not named in the idea)")
            plan["client"] = ""
            client = ""
    plan["client_missing"] = not bool(client)
    if plan["client_missing"]:
        notes.append("client is missing — ask the user for the business name + demo URL before producing")
    # --- episode number: only if the idea gives one ---
    ep = plan.get("ep_label", "")
    if re.search(r"EP\s*\d+", ep or "") and not re.search(r"EP\s*\d+", idea, re.I):
        notes.append(f"removed invented episode label {ep!r} (no episode number was given)")
        plan["ep_label"] = "DEMO DIARY — EP ?"
    plan["director_notes"] = notes
    return plan


def plan_to_script(plan, name):
    """Plan JSON -> studio .script.md draft. Media paths are placeholders:
    the new video's real materials (Flow clip, site capture) must be
    filled in before `studio produce` can run."""
    L = [f"# {plan.get('title', name)} — DIRECTOR DRAFT (not yet producible)",
         "# Generated by the AI director + passed the critic gate.",
         "# Media paths are placeholders — fill with the new video's real",
         "# materials (Flow clip, live site capture) before `studio produce`.",
         *(["# MISSING: client name + demo URL — ask the user for them before",
            "# producing this video. The director refused to invent them."]
           if plan.get("client_missing") else []),
         "meta:",
         f"  name: {name}",
         f"  title: {plan.get('title', '')}",
         "  style: workgent",
         f"  demo_url: {plan.get('demo_url', '')}",
         f"  ep_label: {plan.get('ep_label', '')}",
         f"  total: {plan.get('total_s', 27.6)}",
         "  narration: assets/narration.mp3",
         "  narration_delay_s: 0.6",
         "  grade: workgent",
         *(["  hf_scenes: 7=endcard"] if plan.get("hf_endcard") else
           ["  # hf_scenes: NOT set — the ffmpeg end card is the approved",
            "  # v4 look (lesson hf-endcard-costs-32s + M5 fix F)"]),
         *(_cuts_meta_lines(plan.get("cuts") or {})),
         ""]
    shared = {
        "scrim": "../../assets/brand/scrim.png",
        "grid_loop": "../../assets/grid/grid-loop.mp4",
        "world_build": "../../assets/grid/world-build.mp4",
        "shadow": "../../assets/brand/shadow.png",
        "glow": "../../assets/brand/glow.png",
        "logo": "../../assets/brand/logo.png",
        "ep": "../../assets/brand/ep.png",
        "cta_btn": "../../assets/brand/cta-btn.png",
        "card_demo": "../../assets/brand/card-demo.png",
    }
    for sc in plan["scenes"]:
        L.append(f"## scene {sc['n']} {sc['start']:.2f}-{sc['end']:.2f} {sc.get('name', '')}")
        if sc.get("narration"):
            L.append(f"narration: {sc['narration']}")
        for cap in sc.get("captions", []):
            text = cap["text"]
            # gold word is already *marked* in the plan text; keep as-is
            opts = f"font={cap.get('font', 'Hind Siliguri')} size={cap.get('size', 64)} weight={cap.get('weight', 700)}"
            L.append(f"caption {cap['id']}: {text} | {opts}")
        if sc.get("sfx"):
            L.append("sfx: " + " | ".join(f"{n} {t} {v}" for n, t, v in sc["sfx"]))
        L.append("media:")
        L.append("  flow_cut: assets/flow-cut.mp4  # TODO: this video's Flow clip")
        L.append("  bubble: assets/bubble-1.png, assets/bubble-2.png, assets/bubble-3.png, assets/bubble-4.png")
        for k, v in shared.items():
            L.append(f"  {k}: {v}")
        L.append("  card_page: assets/card-page.png  # TODO: from this video's materials")
        L.append("  card_web: assets/card-web.png  # TODO: from this video's materials")
        L.append("  fbmock_base: assets/fbmock-base.png")
        L.append("  fbrow: assets/fbrow-1.png, assets/fbrow-2.png, assets/fbrow-3.png")
        L.append("  seg_scroll: assets/seg-2.mp4  # TODO: fresh capture of demo_url")
        L.append("  seg_tap: assets/seg-6.mp4  # TODO: fresh segment capture")
        L.append("  ring_anim: assets/ring_anim")
        L.append("  seg_proof_a: assets/seg-8a.mp4  # TODO: fresh segment capture")
        L.append("  seg_proof_b: assets/seg-7.mp4  # TODO: fresh segment capture")
        L.append("  logo_line: assets/logo-line.png")
        if sc.get("media_notes"):
            L.append(f"  # media notes: {sc['media_notes']}")
        L.append("")
    return "\n".join(L) + "\n"


def _real_lesson_ids():
    """The real lesson ids from lessons.json — anything else cited by
    the director is an invention and is stripped (M7 honesty rule)."""
    lp = os.path.join(STUDIO, "styles", "workgent", "lessons.json")
    try:
        ls = json.load(open(lp, encoding="utf-8"))
        return {x.get("id") for x in ls.get("lessons", []) if x.get("id")}
    except Exception:
        return set()


def _validate_lesson_citations(cuts):
    """Strip invented lesson ids from cut choices (set to ''). A cited
    id must exist in lessons.json."""
    real = _real_lesson_ids()
    for t in (cuts.get("transitions") or []) + (cuts.get("ramps") or []):
        cited = (t.get("lesson") or "").strip().strip("[]").strip()
        if cited and cited not in real:
            print(f"DIRECTOR  WARNING: dropped invented lesson citation "
                  f"{cited!r} (not in lessons.json)")
            t["lesson"] = ""
        else:
            t["lesson"] = cited  # normalise ("[id]" -> "id")


def _cuts_meta_lines(cuts):
    """M7: plan cuts -> script meta lines (transitions / ramps), the
    same format blueprint.py parses. Only validated entries are
    written; anything invalid is dropped with a printed warning."""
    import transitions as _tr
    lines = []
    trans = [t for t in (cuts.get("transitions") or [])
             if isinstance(t, dict) and t.get("boundary") in
             {"1-2", "2-3", "3-4", "4-5", "5-6", "6-7"}
             and t.get("type") in _tr.KNOWN_TYPES]
    if trans:
        spec = ", ".join(f"{t['boundary']}={t['type']}:{float(t.get('duration', 0.5))}"
                         for t in trans)
        lines.append(f"  transitions: {spec}")
    ramps = [r for r in (cuts.get("ramps") or [])
             if isinstance(r, dict) and r.get("clip") == "flow"
             and isinstance(r.get("window"), list) and len(r["window"]) == 2
             and 0 <= float(r["window"][0]) < float(r["window"][1]) <= 7.93
             and 0.4 <= float(r.get("factor", 0.6)) <= 0.9]
    if ramps:
        r = ramps[0]
        lines.append(f"  ramps: flow={float(r['window'][0])}-{float(r['window'][1])}"
                     f"@{float(r.get('factor', 0.6))}")
    if len(trans) != len(cuts.get("transitions") or []):
        print("DIRECTOR  WARNING: some transition choices were invalid and dropped")
    return lines


def choose_cuts(script_path, idea="", use_lessons=True):
    """M7: the director chooses the cuts for an EXISTING script (whose
    narration/captions are already approved) — transitions for all 6
    boundaries + at most one Flow ramp, each with a reason and a lesson
    citation. Lesson rules (lib/lessons_apply.py) are applied after the
    draft and recorded. Writes the choices into the script's meta
    (transitions/ramps lines) and a cuts.json next to the script with
    the full reasons + lesson applications. Returns (cuts, script_path).
    The script's words never change here — only the edit decisions."""
    import blueprint as bpmod
    import lessons_apply as la
    spec = bpmod.parse_script(script_path)
    scenes = spec["scenes"]
    meta = spec["meta"]
    style_md, _js, lessons = load_style()
    if not use_lessons:
        lessons = ""
    scene_lines = "\n".join(
        f"- scene {sc['n']} {sc['start']:.2f}-{sc['end']:.2f} "
        f"({sc.get('name', '')}): " +
        " ".join(sc.get("narration", []))
        for sc in scenes)
    prompt = ("You are the AI director of WorkGent, a web-design studio "
              "for Facebook-born businesses in Bangladesh. Choose the CUT "
              "PLAN for this already-approved video — you choose the edit, "
              "the script's words never change.\n\n"
              "HOUSE STYLE (follow exactly):\n" + style_md + lessons +
              "\n\nSCENES (windows + narration):\n" + scene_lines +
              "\n\nIDEA (context only): " + (idea or "(not given)") +
              "\n\nFor EVERY boundary (1-2, 2-3, 3-4, 4-5, 5-6, 6-7) pick "
              "ONE transition and say WHY it serves that beat:\n"
              "  dip — dip to black; into stillness/absolution (style §6).\n"
              "  curtain — deep-green panel with a gold edge; into the end card.\n"
              "  zoom — punch cut, the frame scales up into the cut and "
              "settles out; into proof, or where the picture must hit harder.\n"
              "  flash — a gold flash at the cut; one shock moment only.\n"
              "  cut — an explicit hard cut, with a reason why a cut IS "
              "the right answer there (never leave a boundary blank).\n"
              "Durations 0.4-0.6 s. At most ONE speed ramp on the Flow "
              "clip (source seconds of the 7.93 s clip, factor 0.4-0.9) "
              "for a human beat worth slowing — the scroll ramp is "
              "already built into the engine, never declare one. Cite a "
              "lesson id in 'lesson' whenever a lesson drove the choice. "
              "Taste rule: a transition that fights its beat is a wrong "
              "choice — restraint beats decoration.\n\n"
              "Reply with JSON ONLY, no other text:\n"
              "{\"transitions\": [{\"boundary\": \"1-2\", \"type\": \"dip\", "
              "\"duration\": 0.5, \"why\": \"...\", \"lesson\": \"...\"} x 6], "
              "\"ramps\": [{\"clip\": \"flow\", \"window\": [3.8, 5.3], "
              "\"factor\": 0.6, \"why\": \"...\", \"lesson\": \"\"}]}")
    cuts = call_gemini(prompt)
    cuts.setdefault("transitions", [])
    cuts.setdefault("ramps", [])
    # validate + normalise (unknown types / bad windows are dropped)
    import transitions as _tr
    good_t = []
    for t in cuts["transitions"]:
        if not isinstance(t, dict):
            continue
        if t.get("boundary") not in {"1-2", "2-3", "3-4", "4-5", "5-6", "6-7"}:
            continue
        if t.get("type") not in _tr.KNOWN_TYPES:
            print(f"DIRECTOR  WARNING: dropped unknown transition type "
                  f"{t.get('type')!r} at {t.get('boundary')}")
            continue
        try:
            d = float(t.get("duration", 0.5))
        except (TypeError, ValueError):
            d = 0.5
        good_t.append({"boundary": t["boundary"], "type": t["type"],
                       "duration": min(0.8, max(0.3, d)),
                       "why": t.get("why", ""),
                       "lesson": t.get("lesson", "")})
    cuts["transitions"] = good_t
    # every boundary must have a choice — fill gaps with explicit cuts
    have = {t["boundary"] for t in good_t}
    for b in ("1-2", "2-3", "3-4", "4-5", "5-6", "6-7"):
        if b not in have:
            good_t.append({"boundary": b, "type": "cut", "duration": 0.4,
                           "why": "hard cut — the director left this "
                                  "boundary as a cut (no transition earned "
                                  "here)", "lesson": ""})
    good_r = []
    for r in cuts["ramps"][:1]:
        if not isinstance(r, dict) or r.get("clip") != "flow":
            continue
        try:
            a, b = float(r["window"][0]), float(r["window"][1])
            fac = float(r.get("factor", 0.6))
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if 0 <= a < b <= 7.93 and 0.4 <= fac <= 0.9:
            good_r.append({"clip": "flow", "window": [a, b], "factor": fac,
                           "why": r.get("why", ""), "lesson": r.get("lesson", "")})
    cuts["ramps"] = good_r
    # M7 honesty: a cited lesson id must exist in lessons.json.
    _validate_lesson_citations(cuts)
    # lesson rules (deterministic, recorded with before/after)
    if use_lessons:
        la.apply_to_cuts(cuts, scenes)
    else:
        cuts["lesson_applications"] = []
    # write the choices into the script meta (replace existing lines)
    lines = open(script_path, encoding="utf-8").read().splitlines()
    out, in_meta, inserted = [], False, False
    for ln in lines:
        if ln.strip() == "meta:":
            in_meta = True
            out.append(ln)
            continue
        if in_meta and not ln.startswith("  ") and ln.strip():
            if not inserted:
                out.extend(_cuts_meta_lines(cuts))
                inserted = True
            in_meta = False
        if in_meta and re.match(r"\s+(transitions|ramps):", ln):
            continue  # old choice lines are replaced by the new ones
        if in_meta and ln.strip().startswith("grade:") and not inserted:
            out.append(ln)
            out.extend(_cuts_meta_lines(cuts))
            inserted = True
            continue
        out.append(ln)
    if in_meta and not inserted:
        out.extend(_cuts_meta_lines(cuts))
    open(script_path, "w", encoding="utf-8").write("\n".join(out) + "\n")
    cuts_path = os.path.join(os.path.dirname(os.path.abspath(script_path)),
                             "cuts.json")
    json.dump(cuts, open(cuts_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return cuts, script_path


def direct(idea, name=None, demo_url="", out_dir=None, use_lessons=True):
    import lessons_apply as la
    style_md, _style_js, lessons = load_style()
    if not use_lessons:
        lessons = ""
    name = name or slugify(idea)
    out_dir = out_dir or os.path.join(STUDIO, "directed", name)
    os.makedirs(out_dir, exist_ok=True)
    plan = draft_plan(idea, demo_url, style_md, lessons)
    plan["idea"] = idea
    plan["draft_model"] = LAST_MODEL_USED  # M7: which Gemini model drafted (fallback is visible, never silent)
    plan = enforce_no_invention(plan, idea, demo_url)
    # M7 honesty: a cited lesson id must exist in lessons.json.
    _validate_lesson_citations(plan.get("cuts") or {})
    # M7: measured lessons applied deterministically (before/after
    # recorded in plan["lesson_applications"]). Without lessons the
    # plan keeps the old behaviour (HF endcard declared) so the A/B
    # comparison shows exactly what the lessons changed.
    if use_lessons:
        la.apply_to_plan(plan)
    else:
        plan.setdefault("hf_endcard", True)
        plan["lesson_applications"] = []
    verdicts = []
    v = criticmod.score_plan(plan)
    verdicts.append(v)
    print(f"CRITIC  round 1: {v['score']}/10 {v['verdict']}")
    if v["verdict"] == "BLOCK":
        fixes = "; ".join(v.get("fixes", []) or v.get("reasons", []))
        plan = draft_plan(idea, demo_url, style_md, lessons, feedback=fixes)
        plan["idea"] = idea
        plan = enforce_no_invention(plan, idea, demo_url)
        # M7: re-apply the lesson rules after a rewrite — the new draft
        # must not silently drop them.
        if use_lessons:
            la.apply_to_plan(plan)
        plan["draft_model"] = LAST_MODEL_USED  # M7: the rewrite's model
        v = criticmod.score_plan(plan)
        verdicts.append(v)
        print(f"CRITIC  round 2: {v['score']}/10 {v['verdict']}")
    plan["critic"] = verdicts
    plan["status"] = "approved" if v["verdict"] == "PASS" else "blocked"
    json.dump(plan, open(os.path.join(out_dir, "plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    if v["verdict"] == "PASS":
        script = plan_to_script(plan, name)
        with open(os.path.join(out_dir, "script.md"), "w", encoding="utf-8") as fh:
            fh.write(script)
        print(f"DIRECTOR  approved {v['score']}/10 -> {out_dir}/script.md")
        return 0, out_dir, plan
    print(f"DIRECTOR  BLOCKED after 2 rounds ({v['score']}/10) — no script.md written")
    return 2, out_dir, plan


def main():
    ap = argparse.ArgumentParser(prog="studio direct")
    ap.add_argument("idea", nargs="?", default="")
    ap.add_argument("--name", default=None)
    ap.add_argument("--demo-url", default="")
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-lessons", action="store_true",
                    help="M7 A/B baseline: draft without the lessons block "
                         "and without the deterministic lesson rules")
    ap.add_argument("--choose-cuts", default=None, metavar="SCRIPT.md",
                    help="M7: choose transitions/ramps for an EXISTING "
                         "script (words unchanged) instead of drafting a "
                         "new plan")
    args = ap.parse_args()
    if args.choose_cuts:
        cuts, path = choose_cuts(args.choose_cuts, args.idea,
                                 use_lessons=not args.no_lessons)
        print("CUTS    ", json.dumps(cuts, ensure_ascii=False, indent=1))
        print("WROTE   ", path)
        for t in cuts.get("transitions", []):
            print(f"  {t['boundary']}: {t['type']} {t['duration']} — {t['why']}")
        for r in cuts.get("ramps", []):
            print(f"  ramp flow {r['window']}@{r['factor']} — {r['why']}")
        for a in cuts.get("lesson_applications", []):
            print(f"  LESSON {a['lesson']}: {a['before']} -> {a['after']}")
        return 0
    if not args.idea:
        ap.error("idea is required (unless --choose-cuts is given)")
    rc, out_dir, _plan = direct(args.idea, args.name, args.demo_url, args.out,
                                use_lessons=not args.no_lessons)
    print("OUT    ", out_dir)
    return rc


if __name__ == "__main__":
    sys.exit(main())
