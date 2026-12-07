#!/usr/bin/env python3
"""studio blueprint — generate project.json from a human script + Whisper timings.

The script is the human source of truth; project.json is the machine
artifact the engine renders. The generator's job:
  1. parse a *.script.md file (meta + scenes + narration + captions + SFX + media)
  2. align the script's narration words to Whisper word timestamps
     (lib/transcribe.py output) — caption word timings come from the REAL
     narration audio, not hand-tuned numbers
  3. validate (media files exist, caption words appear in the narration in
     order, scenes are contiguous) and emit a project.json the engine accepts

Script format (see scripts/video1.script.md for the worked example):

  # Title
  meta:
    name: demo-diary-ep1
    title: ...
    style: workgent
    demo_url: https://...
    ep_label: DEMO DIARY — EP 1
    total: 27.6
    narration: assets/narration-v3.mp3
    narration_delay_s: 0.6
    prefix_pills: cap4, cap5, cap6a, cap6b

  ## scene 1 0.00-7.18 hook
  narration: ভাইয়া, দাম কত? এই প্রশ্নটার উত্তর দিতে দিতেই দিন শেষ।
  caption cap1: ভাইয়া, *দাম* কত? | font=Anek Bangla size=84 weight=800
  caption cap2: ... | font=Hind Siliguri size=60 weight=600
  sfx: ping 0.05 0.55 | whoosh 0.55 0.5
  media:
    flow_cut: assets/flow-cut.mp4
    bubble: assets/bubble-1.png, assets/bubble-2.png

  - `*word*` in a caption marks the gold word (g=1); all others g=0.
  - `caption <id> static:` declares a caption with no timings (end card
    disclaimer / URL lines) — words only, no timings key.
  - SFX names are short (`ping` -> `sfx-ping.wav`); `thud` is special-cased
    by the engine (synthesised sine) but is still listed as sfx-thud.wav.
  - Scene numbers must be 1..7 (the engine's v4 choreography); windows
    must be contiguous and end at `total`.

Word alignment: narration words (script order) are matched to Whisper
words (audio order). Text is normalised (punctuation/dashes stripped) for
matching; when texts differ the aligner still consumes the next Whisper
word in order and records a mismatch. If Whisper merged two script words
into one, the second script word reuses the same timestamp; if Whisper
has extra words, they are skipped. A "—" word gets a zero-duration
timing [t, t] (the pilot's convention).

Usage:
  python3 lib/blueprint.py scripts/video1.script.md --project-dir projects/x
      [--words path/to/narration-v3.words.json] [--narration path/to.mp3]
      [--transcribe-model base] [--out project.json]
  studio blueprint <script.md> --project-dir <dir> [same options]
"""
import argparse
import json
import os
import re
import subprocess
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))

PUNCT = ".,!?।\"'’“”()[]{}:;—–-"


def norm(w):
    return w.strip(PUNCT).strip()


def parse_script(path):
    meta, scenes, sfx, media = {}, [], [], {}
    cur = None
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        s = line.strip()
        if not s or s.startswith("# ") and not s.startswith("## "):
            continue
        if s.startswith("meta:"):
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                k, _, v = lines[i].strip().partition(":")
                meta[k.strip()] = v.strip()
                i += 1
            continue
        m = re.match(r"##\s+scene\s+(\d+)\s+([\d.]+)-([\d.]+)(?:\s+(.*))?$", s)
        if m:
            cur = {"n": int(m.group(1)), "start": float(m.group(2)),
                   "end": float(m.group(3)), "name": (m.group(4) or "").strip(),
                   "narration": [], "captions": [], "sfx": [], "media": {}}
            scenes.append(cur)
            continue
        if cur is None:
            continue
        if s.startswith("narration:"):
            cur["narration"].append(s[len("narration:"):].strip())
        elif s.startswith("caption "):
            m2 = re.match(r"caption\s+(\S+?)(?:\s+static)?:\s*(.*?)\s*(?:\|\s*(.*))?$", s)
            if not m2:
                raise ValueError(f"bad caption line: {s}")
            cid, text, opts = m2.group(1), m2.group(2), m2.group(3) or ""
            cap = {"id": cid, "static": " static:" in s, "words": [],
                   "font": "Hind Siliguri", "size": 64, "weight": 700}
            for tok in text.split():
                gold = tok.startswith("*") and tok.endswith("*") and len(tok) > 2
                cap["words"].append({"t": tok.strip("*") if gold else tok,
                                     "g": 1 if gold else 0})
            # options: font=<name with spaces> size=<int> weight=<int>
            #          at=<comma times> (explicit timings, e.g. end-card lines
            #          that are timed to the voice but are not spoken words)
            mfont = re.search(r"font=([A-Za-z ]+?)(?=\s+(?:size|weight|at)=|$)", opts)
            if mfont:
                cap["font"] = mfont.group(1).strip()
            msize = re.search(r"size=(\d+)", opts)
            if msize:
                cap["size"] = int(msize.group(1))
            mw = re.search(r"weight=(\d+)", opts)
            if mw:
                cap["weight"] = int(mw.group(1))
            mat = re.search(r"at=([\d.,]+)", opts)
            if mat:
                cap["at"] = [float(x) for x in mat.group(1).split(",") if x]
            cur["captions"].append(cap)
        elif s.startswith("sfx:"):
            for ev in s[len("sfx:"):].split("|"):
                ev = ev.strip()
                if not ev:
                    continue
                name, t, v = ev.split()
                cur["sfx"].append((name.strip(), float(t), float(v)))
        elif s.startswith("media:"):
            while i < len(lines) and lines[i].startswith("  ") and lines[i].strip():
                k, _, v = lines[i].strip().partition(":")
                k, v = k.strip(), v.strip()
                if "," in v:
                    cur["media"][k] = [x.strip() for x in v.split(",")]
                else:
                    cur["media"][k] = v
                i += 1
            continue
    return {"meta": meta, "scenes": scenes}


def align_words(script_words, whisper_words):
    """Align script words (in order) to Whisper words (in order).
    Returns [(script_word, start, end, matched, reused)] + stats.
    `reused` marks words that got no Whisper word of their own (pool
    exhausted) — the caller must interpolate those, never ship the
    reused timestamp (M4: reusing collapses whole captions to one
    instant, and (0,0) when the pool is empty).

    M5: sequence alignment (difflib on normalised words) instead of raw
    index mapping. When Whisper merges/splits a word mid-scene, raw
    index mapping shifts EVERY later word by one slot (~0.5–1 s); the
    sequence aligner anchors on the words that DO match textually
    (English loanwords, numbers, repeated words) so a merge/split
    shifts only the merged words and the words after the next anchor
    re-align. Honest limit: Whisper transcribes Bengali audio into
    Devanagari/Roman script, so pure-Bengali words never match
    textually and the aligner degrades to positional pairing inside a
    replace block — the determinism gate in produce.py (two-model
    cross-check) is the real protection there, and approved scripts
    should use a timings pin instead (see build())."""
    import difflib
    out = [None] * len(script_words)
    # Real (non-punctuation) script words are aligned; punctuation-only
    # tokens ("—") get the zero-duration pin convention below.
    real_idx = [i for i, w in enumerate(script_words) if norm(w) != ""]
    real_script = [norm(script_words[i]) for i in real_idx]
    real_whisper = [norm(w["word"]) for w in whisper_words]
    sm = difflib.SequenceMatcher(a=real_script, b=real_whisper,
                                 autojunk=False)
    mismatches, reused = 0, 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                w = whisper_words[j1 + k]
                out[real_idx[i1 + k]] = (script_words[real_idx[i1 + k]],
                                         w["start"], w["end"], True, False)
        elif tag == "replace":
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                w = whisper_words[j1 + k]
                out[real_idx[i1 + k]] = (script_words[real_idx[i1 + k]],
                                         w["start"], w["end"], False, False)
                mismatches += 1
            for k in range(n, i2 - i1):
                out[real_idx[i1 + k]] = (script_words[real_idx[i1 + k]],
                                         None, None, False, True)
                reused += 1
            # extra Whisper words in the block are skipped
        elif tag == "delete":
            for k in range(i1, i2):
                out[real_idx[k]] = (script_words[real_idx[k]],
                                    None, None, False, True)
                reused += 1
        # "insert": extra Whisper words are skipped
    for i, w in enumerate(script_words):
        if out[i] is not None:
            continue
        if norm(w) == "":
            # Punctuation-only token (e.g. the "—" dash): no spoken word.
            # Pin it to the previous word's end with zero duration
            # (the pilot's convention for the dash word). M4: the pin
            # inherits the previous word's reused flag — if everything
            # before it was reused (Whisper missed the scene), the pin
            # is (0,0) garbage unless interpolation covers it too.
            st = out[i - 1][2] if i > 0 and out[i - 1] is not None else 0.0
            prev_reused = out[i - 1][4] if i > 0 and out[i - 1] is not None else True
            out[i] = (w, st, st, True, prev_reused)
        else:
            st, en = (out[i - 1][1], out[i - 1][2]) if i > 0 and out[i - 1] is not None else (0.0, 0.0)
            out[i] = (w, st, en, False, True)
            reused += 1
    # Reused words carry the last real timestamp as a placeholder; the
    # caller interpolates them across the scene window (see align_scenes).
    for i, (w, s, e, m, ru) in enumerate(out):
        if ru and s is None:
            st, en = (out[i - 1][1], out[i - 1][2]) if i > 0 else (0.0, 0.0)
            out[i] = (w, st, en, m, True)
    return out, {"mismatches": mismatches, "reused": reused,
                 "whisper_words": len(whisper_words),
                 "script_words": len(script_words),
                 "whisper_unused": max(0, len(whisper_words) - sum(
                     1 for (_, _, _, _, ru) in out if not ru))}


def word_agreement(words_a, words_b):
    """M5 determinism gate helper: compare two Whisper runs of the SAME
    audio. Returns (mean_abs_start_diff_s, matched_pairs, words_a_n,
    words_b_n). Matched pairs come from difflib 'equal' blocks on
    normalised words. Two runs of a stable transcription agree to
    ~0.1 s; the measured Bengali base-vs-small disagreement was
    0.543 s mean (max 1.98 s, 28/64 words > 0.4 s) — that run must
    never be trusted on its own."""
    import difflib
    na = [norm(w["word"]) for w in words_a]
    nb = [norm(w["word"]) for w in words_b]
    sm = difflib.SequenceMatcher(a=na, b=nb, autojunk=False)
    diffs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            continue
        for k in range(i2 - i1):
            diffs.append(abs(words_a[i1 + k]["start"] - words_b[j1 + k]["start"]))
    mean_diff = round(sum(diffs) / len(diffs), 3) if diffs else 999.0
    return mean_diff, len(diffs), len(words_a), len(words_b)


def align_scenes(scenes, whisper_words, delay):
    """Scene-anchored alignment (M2 fix for global-order drift).

    Whisper splits/merges words (base found 62 words for 56 spoken here),
    so a single global order alignment drifts ~2 s by the last scene.
    Instead each scene's narration words align ONLY to the Whisper words
    whose start falls inside that scene's base-time window
    ([start-delay, end-delay]); drift is bounded inside one scene and
    every scene re-anchors. Scenes with no Whisper words in their window
    fall back to the next unused Whisper words in global order.
    Returns {global_script_pos: (start, end)} + stats.
    """
    timing_by_pos, stats = {}, {"mismatches": 0, "reused": 0,
                                "interpolated": 0,
                                "whisper_words": len(whisper_words),
                                "script_words": 0, "whisper_unused": 0}
    wi = 0  # global Whisper cursor for the fallback path
    pos = 0
    for sc in scenes:
        words = []
        for line in sc["narration"]:
            words.extend(line.split())
        stats["script_words"] += len(words)
        if not words:
            continue
        w0 = max(0.0, sc["start"] - delay)
        w1 = sc["end"] - delay
        # STRICT window: a word belongs to the scene whose [w0, w1) holds
        # its start. The earlier ±0.3 s tolerance leaked the previous
        # scene's last word into the next scene (e.g. "করে." at 18.74 base
        # landed in scene 6, whose window starts at 19.01) — that put a
        # caption word 0.27 s before its scene and crashed ffmpeg's fade
        # filter (st must be >= 0). Scenes are contiguous, so strict
        # windows partition the words exactly.
        in_win = [w for w in whisper_words if w0 <= w["start"] < w1]
        if len(in_win) >= len([w for w in words if norm(w) != ""]):
            pool = in_win
            # advance the global cursor past the words we consumed
            wi = max(wi, whisper_words.index(in_win[-1]) + 1) if in_win else wi
        else:
            # Fallback: take the next unused Whisper words in global order.
            pool = whisper_words[wi:wi + len(words)]
            wi += len(pool)
        aligned, st = align_words(words, pool)
        stats["mismatches"] += st["mismatches"]
        stats["reused"] += st["reused"]
        # M4 interpolation: words Whisper missed (pool exhausted) get
        # evenly spread across the scene window instead of reusing the
        # last timestamp or (0,0). Root cause seen 2026-12-07: the TTS
        # narration renders at a different speed each run (26.2s once,
        # 24.3s another time, same script + voice) and Whisper merges
        # words on the faster audio (46 words for 58 script words) —
        # without this, whole captions collapsed to [0,0] and the
        # subtitles gate blocked the video. Interpolated timings are
        # approximate but monotonic and inside the scene; produce.py
        # retries once with fresh narration when any were needed.
        times = [[s_, e] for (_, s_, e, _, _) in aligned]
        reused_idx = [i for i, (_, _, _, _, ru) in enumerate(aligned) if ru]
        if reused_idx:
            runs, start, prev = [], reused_idx[0], reused_idx[0]
            for i in reused_idx[1:]:
                if i == prev + 1:
                    prev = i
                else:
                    runs.append((start, prev))
                    start, prev = i, i
            runs.append((start, prev))
            for (a, b) in runs:
                lo = times[a - 1][1] if a > 0 else w0
                hi = times[b + 1][0] if b + 1 < len(times) else w1
                if hi <= lo:
                    hi = lo + 0.1 * (b - a + 1)
                n = b - a + 1
                slot = (hi - lo) / n
                for k in range(n):
                    times[a + k] = [round(lo + k * slot, 2),
                                    round(lo + (k + 1) * slot, 2)]
                stats["interpolated"] += n
        for k, (s_, e) in enumerate(times):
            timing_by_pos[pos] = (s_, e)
            pos += 1
    stats["whisper_unused"] = max(0, len(whisper_words) - wi)
    return timing_by_pos, stats


def build(script_path, project_dir, words_path=None, narration=None,
          transcribe_model="base", timings_pin=None):
    spec = parse_script(script_path)
    meta, scenes = spec["meta"], spec["scenes"]
    if not scenes:
        raise ValueError("no scenes parsed from script")
    # --- narration words in script order (scene order) ---
    narr_words = []
    for sc in scenes:
        for line in sc["narration"]:
            narr_words.extend(line.split())
    # --- pinned timings (M5 fix A): approved reference timings ---
    # A script may declare timings_pin: <project.json> in its meta.
    # The pin's caption timings (base seconds, before narration_delay_s)
    # are the APPROVED v4 actuals for that script — they replace Whisper
    # alignment for every caption the pin covers. This is the only exact
    # route for Bengali: Whisper word timestamps are ±0.5 s unreliable
    # (see docs/m5-quality-gap.md). Provenance: pinned timings are
    # recorded as "pinned-approved", never as measured-fresh.
    pin_timings, pinned_ids = {}, []
    warnings = []  # collected during build; validation adds to it below
    if timings_pin:
        if not os.path.exists(timings_pin):
            raise ValueError(f"timings pin not found: {timings_pin}")
        pin = json.load(open(timings_pin, encoding="utf-8"))
        for cid, cap in pin.get("captions", {}).items():
            if cap.get("timings"):
                pin_timings[cid] = cap["timings"]
    spoken_ids = [cap["id"] for sc in scenes for cap in sc["captions"]
                  if not cap["static"] and "at" not in cap]
    pin_covers_all = bool(pin_timings) and all(
        cid in pin_timings for cid in spoken_ids)
    # --- Whisper timings ---
    if pin_covers_all:
        # No Whisper run at all — every spoken caption comes from the pin.
        timing_by_pos, stats = {}, {
            "mismatches": 0, "reused": 0, "interpolated": 0,
            "whisper_words": 0, "script_words": len(narr_words),
            "whisper_unused": 0}
    else:
        if words_path is None:
            if narration is None:
                narration = os.path.join(project_dir, meta.get("narration", ""))
            if not os.path.exists(narration):
                raise ValueError(f"narration audio not found: {narration} "
                                 f"(pass --words or --narration)")
            words_path = narration.rsplit(".", 1)[0] + ".words.json"
            if not os.path.exists(words_path):
                venv_py = os.path.join(STUDIO, ".venv", "bin", "python")
                py = venv_py if os.path.exists(venv_py) else sys.executable
                print(f"TRANSCRIBE running Whisper ({transcribe_model}) on {narration} ...")
                r = subprocess.run([py, os.path.join(STUDIO, "lib", "transcribe.py"),
                                    narration, "--model", transcribe_model,
                                    "--out-dir", os.path.dirname(narration)],
                                   capture_output=True, text=True)
                print(r.stdout[-2000:])
                if r.returncode != 0:
                    print(r.stderr[-2000:])
                    raise RuntimeError("transcribe failed — pass --words with an "
                                       "existing words.json instead")
        whisper_words = json.load(open(words_path, encoding="utf-8"))
        delay = float(meta.get("narration_delay_s", 0.6))
        timing_by_pos, stats = align_scenes(scenes, whisper_words, delay)
    delay = float(meta.get("narration_delay_s", 0.6))
    # --- captions: walk narration positions in scene order ---
    captions = {}
    cap_scene = {}
    pos = 0
    for sc in scenes:
        n_words = sum(len(l.split()) for l in sc["narration"])
        scene_start_pos = pos
        pos += n_words
        for cap in sc["captions"]:
            cap_scene[cap["id"]] = sc["n"]
            words = cap["words"]
            if cap["static"]:
                captions[cap["id"]] = {"font": cap["font"], "size": cap["size"],
                                       "weight": cap["weight"],
                                       "kind": "static",
                                       "words": [{"g": w["g"], "t": w["t"]} for w in words]}
                continue
            if "at" in cap:
                # explicit hand timings (end-card lines timed to the voice)
                # — these are STAGED on-screen text, not spoken words, so
                # they are marked kind="at" and excluded from subtitles.
                starts = cap["at"]
                timings = []
                for k, st in enumerate(starts):
                    en = starts[k + 1] if k + 1 < len(starts) else st + 0.12
                    timings.append([round(st, 2), round(en, 2)])
                captions[cap["id"]] = {"font": cap["font"], "size": cap["size"],
                                       "weight": cap["weight"],
                                       "kind": "at",
                                       "timings": timings,
                                       "words": [{"g": w["g"], "t": w["t"]} for w in words]}
                continue
            # caption words must be a subsequence of this scene's narration
            # words, in order. Find them by normalised text, scanning forward.
            if cap["id"] in pin_timings and \
                    len(pin_timings[cap["id"]]) == len(words):
                # M5 fix A: approved reference timings — exact, no Whisper.
                timings = [[round(s, 2), round(e, 2)]
                           for s, e in pin_timings[cap["id"]]]
                pinned_ids.append(cap["id"])
                captions[cap["id"]] = {"font": cap["font"], "size": cap["size"],
                                       "weight": cap["weight"],
                                       "kind": "spoken",
                                       "timings": timings,
                                       "words": [{"g": w["g"], "t": w["t"]} for w in words]}
                continue
            if cap["id"] in pin_timings:
                warnings.append(f"caption {cap['id']}: pin has "
                                f"{len(pin_timings[cap['id']])} timings for "
                                f"{len(words)} words — pin ignored, Whisper "
                                f"timings used")
            timings = []
            scan = scene_start_pos
            scene_end = scene_start_pos + n_words
            for w in words:
                found = None
                while scan < scene_end:
                    sw = narr_words[scan]
                    if norm(sw) == norm(w["t"]):
                        found = scan
                        scan += 1
                        break
                    scan += 1
                if found is None:
                    # word not in this scene's narration (e.g. the "—" dash):
                    # pin it to the previous word's end with zero duration.
                    prev = timings[-1] if timings else None
                    t = prev[1] if prev else sc["start"]
                    timings.append([round(t, 2), round(t, 2)])
                else:
                    st, en = timing_by_pos[found]
                    timings.append([round(st, 2), round(en, 2)])
            captions[cap["id"]] = {"font": cap["font"], "size": cap["size"],
                                   "weight": cap["weight"],
                                   "kind": "spoken",
                                   "timings": timings,
                                   "words": [{"g": w["g"], "t": w["t"]} for w in words]}
    # --- media / sfx ---
    media = {}
    for sc in scenes:
        media.update(sc["media"])
    sfx_events = []
    for sc in scenes:
        for name, t, v in sc["sfx"]:
            sfx_events.append([f"sfx-{name}.wav", t, v])
    sfx_events.sort(key=lambda e: e[1])
    total = float(meta.get("total", scenes[-1]["end"]))
    proj = {
        "name": meta.get("name", os.path.basename(project_dir.rstrip("/"))),
        "title": meta.get("title", ""),
        "style": meta.get("style", "workgent"),
        "demo_url": meta.get("demo_url", ""),
        "ep_label": meta.get("ep_label", ""),
        "width": int(meta.get("width", 1080)),
        "height": int(meta.get("height", 1920)),
        "fps": int(meta.get("fps", 30)),
        "total": total,
        "narration": meta.get("narration", ""),
        "narration_delay_s": float(meta.get("narration_delay_s", 0.6)),
        "scenes": {str(sc["n"]): [sc["start"], sc["end"]] for sc in scenes},
        "captions": captions,
        "media": media,
        "sfx_events": sfx_events,
        "prefix_pills": [x.strip() for x in meta.get("prefix_pills", "").split(",") if x.strip()],
    }
    # hf_scenes: "7=endcard, 3=title" -> {"7": {"type": "endcard"}, ...}
    hf = {}
    for part in meta.get("hf_scenes", "").split(","):
        part = part.strip()
        if not part:
            continue
        n, _, typ = part.partition("=")
        hf[n.strip()] = {"type": (typ.strip() or "endcard")}
    if hf:
        proj["hf_scenes"] = hf
    # M6 grade: "workgent" -> "grade": "workgent" (engine loads the
    # matching LUT from assets/grade/<name>.cube).
    if meta.get("grade"):
        proj["grade"] = meta["grade"].strip()
    # M6 transitions: "1-2=dip:0.5, 6-7=curtain:0.4" ->
    # {"1-2": {"type": "dip", "duration": 0.5}, ...}
    # M7: unknown types are dropped with a warning (the engine only
    # renders dip/curtain/zoom/flash/cut — see lib/transitions.py).
    import transitions as _tr
    trans = {}
    for part in meta.get("transitions", "").split(","):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, _, spec = part.partition("=")
        typ, _, dur = spec.partition(":")
        typ = typ.strip()
        if typ not in _tr.KNOWN_TYPES:
            warnings.append(f"transition {key.strip()}: unknown type "
                            f"{typ!r} — dropped (known: "
                            f"{sorted(_tr.KNOWN_TYPES)})")
            continue
        try:
            trans[key.strip()] = {"type": typ,
                                  "duration": float(dur or 0.4)}
        except ValueError:
            continue
    if trans:
        proj["transitions"] = trans
    # M6 speed ramps: "flow=3.8-5.3@0.6" ->
    # {"flow": [3.8, 5.3, 0.6]} (source seconds [a, b] at 1/fac speed)
    ramps = {}
    for part in meta.get("ramps", "").split(","):
        part = part.strip()
        if not part or "=" not in part or "@" not in part:
            continue
        key, _, spec = part.partition("=")
        window, _, fac = spec.partition("@")
        try:
            a, _, b = window.partition("-")
            ramps[key.strip()] = [float(a), float(b), float(fac)]
        except ValueError:
            continue
    if ramps:
        proj["ramps"] = ramps
    # --- validation ---
    problems = []
    nums = [sc["n"] for sc in scenes]
    if nums != list(range(1, len(scenes) + 1)):
        problems.append(f"scene numbers must be 1..{len(scenes)} contiguous, got {nums}")
    for a, b in zip(scenes, scenes[1:]):
        if abs(a["end"] - b["start"]) > 0.01:
            problems.append(f"scene {a['n']} ends {a['end']} but scene {b['n']} starts {b['start']}")
    if abs(scenes[-1]["end"] - total) > 0.01:
        problems.append(f"last scene ends {scenes[-1]['end']} but total={total}")
    for key, val in media.items():
        vals = val if isinstance(val, list) else [val]
        for v in vals:
            p = v if os.path.isabs(v) else os.path.join(project_dir, v)
            if not os.path.exists(p) and not v.startswith("../../"):
                problems.append(f"media.{key} missing: {v}")
    narr_path = os.path.join(project_dir, proj["narration"]) if proj["narration"] else ""
    if proj["narration"] and not os.path.exists(narr_path):
        problems.append(f"narration missing: {proj['narration']}")
    if stats["mismatches"]:
        warnings.append(f"{stats['mismatches']} of {stats['script_words']} narration "
                        f"words did not text-match Whisper (order fallback used)")
    if stats["reused"]:
        warnings.append(f"{stats['reused']} script words reused the last Whisper "
                        f"timestamp (Whisper found fewer words)")
    if stats.get("interpolated"):
        warnings.append(f"{stats['interpolated']} script words INTERPOLATED "
                        f"(Whisper missed them — timings estimated across "
                        f"the scene window, not measured)")
    # Monotonicity backstop: no spoken caption may go backwards or
    # collapse to zero duration (the "—" dash pin [t,t] is the one
    # intentional zero-duration word, mid-caption, so only the
    # caption's overall span is checked here).
    for cid, cap in captions.items():
        if cap.get("kind") != "spoken" or "timings" not in cap:
            continue
        ts = cap["timings"]
        for (s0_, e0), (s1_, e1) in zip(ts, ts[1:]):
            if s1_ < s0_ - 0.01 or e1 < e0 - 0.01:
                problems.append(f"caption {cid} timings go backwards: {ts}")
                break
        if ts and ts[-1][1] <= ts[0][0]:
            problems.append(f"caption {cid} has non-positive duration: {ts}")
    if stats["whisper_unused"]:
        warnings.append(f"{stats['whisper_unused']} Whisper words unused "
                        f"(Whisper found more words than the script)")
    # Leakage check: a caption word timed before its own scene starts
    # would have crashed the engine's fade filter before M2's clamp fix.
    scene_win = {sc["n"]: (sc["start"], sc["end"]) for sc in scenes}
    delay = float(meta.get("narration_delay_s", 0.6))
    for cid, cap in captions.items():
        if "timings" not in cap:
            continue
        s0, s1 = scene_win[cap_scene[cid]]
        for st, en in cap["timings"]:
            if st + delay < s0 - 0.01:
                warnings.append(f"caption {cid} word at {st + delay:.2f}s "
                                f"falls before its scene {cap_scene[cid]} "
                                f"starts ({s0:.2f}s) — alignment leak")
                break
    return proj, {"align": stats, "problems": problems, "warnings": warnings,
                  "captions": len(captions), "scenes": len(scenes),
                  "sfx_events": len(sfx_events), "pinned": pinned_ids}


def main():
    ap = argparse.ArgumentParser(prog="studio blueprint")
    ap.add_argument("script")
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--words", default=None)
    ap.add_argument("--narration", default=None)
    ap.add_argument("--transcribe-model", default="small")
    ap.add_argument("--timings-pin", default=None,
                    help="approved reference project.json whose caption "
                         "timings replace Whisper alignment (M5 fix A)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    proj, rep = build(args.script, args.project_dir, words_path=args.words,
                      narration=args.narration,
                      transcribe_model=args.transcribe_model,
                      timings_pin=args.timings_pin)
    out = args.out or os.path.join(args.project_dir, "project.json")
    json.dump(proj, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"WROTE    {out}")
    print(f"SCENES   {rep['scenes']}  CAPTIONS {rep['captions']}  SFX {rep['sfx_events']}")
    if rep.get("pinned"):
        print(f"PINNED   {len(rep['pinned'])} captions from {args.timings_pin} "
              f"(approved timings, Whisper skipped for these)")
    print(f"ALIGN    {rep['align']}")
    for w in rep["warnings"]:
        print("WARN    ", w)
    if rep["problems"]:
        print("PROBLEMS:")
        for p in rep["problems"]:
            print("  -", p)
        sys.exit(2)
    print("VALID    project.json OK")


if __name__ == "__main__":
    main()
