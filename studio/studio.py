#!/usr/bin/env python3
"""studio — one-command video renders for the Autonomous Video Editing Studio.

Usage:
  studio render <project-dir> [--mode final|draft] [--force] [--only 1,2]
          [--noaudio] [--workers 2]
  studio qc <mp4> [--expected-duration 27.6]
  studio assets [--verify]
  studio transcribe <audio> [--model base] [--lang bn] [--out-dir DIR]
  studio blueprint <script.md> --project-dir <dir> [--words words.json]
  studio capture --url <url> --out <dir>
  studio hf-scene <endcard|title> --out <mp4> [--duration 4.88]
  studio info

Pipeline per render: intake validation -> blueprint -> render (parallel
scenes + cache) -> concat -> audio mix -> QC (ffprobe + blackframes + audio
levels + thumbnails). Nothing is published or sent anywhere.
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))

from engine import Engine, load_project, STUDIO, ASSETS  # noqa: E402
import qc as qcmod  # noqa: E402


def _check_file(p, label, missing):
    if not os.path.exists(p):
        missing.append(f"{label}: {p}")


def validate(proj):
    missing = []
    _check_file(os.path.join(proj["_dir"], proj["narration"]), "narration", missing)
    for key, val in proj["media"].items():
        if isinstance(val, list):
            for v in val:
                _check_file(os.path.join(proj["_dir"], v), f"media.{key}", missing)
        elif key == "ring_anim":
            _check_file(os.path.join(proj["_dir"], val), "media.ring_anim", missing)
        else:
            _check_file(os.path.join(proj["_dir"], val), f"media.{key}", missing)
    _check_file(os.path.join(proj["_assets"], "boxes.json"), "boxes.json", missing)
    return missing


def blueprint(proj):
    lines = [f"PROJECT  {proj['name']} — {proj.get('title', '')}",
             f"STYLE    {proj['style']}  |  {proj['width']}x{proj['height']} @{proj['fps']}fps",
             f"LENGTH   {proj['total']}s  |  narration: {proj['narration']} "
             f"(delay +{proj['narration_delay_s']}s)",
             f"SCENES   "]
    names = {1: "opening hook (bubble burst -> Flow clip)",
             2: "grid world builds live + absolution",
             3: "split cards meet (thud + spark)",
             4: "full PAGE, comments appear",
             5: "website scroll + ORDER NOW tap",
             6: "proof (COD / exchange / steps)",
             7: "staged end card"}
    for n in sorted(proj["scenes"]):
        s, e = proj["scenes"][n]
        lines.append(f"  {n}. {s:5.2f}-{e:5.2f}s  {names.get(n, '')}")
    caps = [k for k in proj["captions"] if k.startswith("cap")]
    lines.append(f"CAPTIONS {len(caps)} lines, words timed to narration; "
                 f"style: {proj['style']}")
    return "\n".join(lines)


def transition_windows(proj):
    """(start, end) windows of declared dip transitions, from project.json
    "transitions" (M6). Only dip transitions produce black; curtain
    transitions cover the frame with deep green, not black, so they
    need no QC allowance. The dip window is centred on the scene
    boundary: [boundary - dur/2, boundary + dur/2]."""
    wins = []
    for key, val in (proj.get("transitions") or {}).items():
        if val.get("type") != "dip":
            continue
        try:
            a, _b = [int(x) for x in key.split("-")]
            dur = float(val.get("duration", 0.4))
        except Exception:
            continue
        boundary = proj["scenes"][str(a)][1]
        wins.append((round(boundary - dur / 2, 3), round(boundary + dur / 2, 3)))
    return wins


def cmd_render(args):
    proj = load_project(args.project)
    missing = validate(proj)
    if missing:
        print("INTAKE FAILED — missing files:")
        for m in missing:
            print("  -", m)
        return 1
    print(blueprint(proj))
    print(f"MODE     {args.mode}  ({'1080x1920' if args.mode == 'final' else '720x1280'})")
    t0 = time.time()
    eng = Engine(proj, mode=args.mode)
    only = [int(x) for x in args.only.split(",") if x] if args.only else None
    out, timings = eng.build_all(only=only, force=args.force,
                                 noaudio=args.noaudio, workers=args.workers)
    print(f"RENDER   {timings['total_seconds']}s total")
    for n in sorted(timings["scenes"], key=int):
        s = timings["scenes"][n]
        print(f"  scene {n}: {'CACHED' if s['cached'] else 'rendered'} {s['seconds']}s")
    if out:
        print("OUTPUT  ", out)
        bounds = [proj["scenes"][str(n)][0] for n in range(2, 8)]
        rep = qcmod.qc(out, expected_duration=proj["total"], scene_bounds=bounds,
                       transition_bounds=transition_windows(proj))
        print("QC      ", "PASS" if rep["pass"] else "FAIL", json.dumps(rep["checks"]))
        print("FRAMES   view:", os.path.join(os.path.dirname(out), "qc"))
        with open(os.path.join(proj["_out"], f"build-report-{args.mode}.json"), "w") as fh:
            json.dump({"project": proj["name"], "mode": args.mode,
                       "seconds": round(time.time() - t0, 1),
                       "timings": timings, "qc": rep}, fh, indent=1)
        return 0 if rep["pass"] else 2
    return 0


def cmd_qc(args):
    # M7: the standalone QC used to flag the declared dip as unexpected
    # black (it ran without scene/transition bounds, so the intentional
    # 7.17-7.47s dip failed). When the mp4 lives under a project dir,
    # read that project's project.json and pass the same bounds the
    # render-time QC uses; without a project.json it behaves as before.
    bounds, wins = (), ()
    proj_json = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(args.mp4))), "project.json")
    if os.path.exists(proj_json):
        try:
            with open(proj_json) as fh:
                proj = json.load(fh)
            bounds = [proj["scenes"][str(n)][0] for n in range(2, 8)]
            wins = transition_windows(proj)
        except Exception:
            bounds, wins = (), ()
    rep = qcmod.qc(args.mp4, expected_duration=args.expected_duration,
                   scene_bounds=bounds, transition_bounds=wins)
    print("QC", "PASS" if rep["pass"] else "FAIL")
    print(json.dumps(rep["checks"], indent=1))
    print("thumbnails:", os.path.join(os.path.dirname(args.mp4), "qc"))
    return 0 if rep["pass"] else 2


def cmd_assets(args):
    if args.regen_captions:
        proj_dir = os.path.abspath(args.regen_captions)
        out = os.path.join(proj_dir, "assets")
        lib = os.path.join(STUDIO, "lib")
        print("CAPTIONS  regenerating word/line PNGs + boxes.json (headless Chrome)...")
        r = subprocess.run(["node", os.path.join(lib, "gen_captions.mjs"),
                            "--project", proj_dir, "--out", out])
        if r.returncode != 0:
            return r.returncode
        print("PIL       regenerating pills / underline bars / CTA / shadow / scrim...")
        r = subprocess.run([sys.executable, os.path.join(lib, "gen_pil.py"),
                            "--project", proj_dir, "--out", out])
        return r.returncode
    man_path = os.path.join(ASSETS, "manifest.json")
    if not os.path.exists(man_path):
        print("No manifest yet — run: studio assets --write-manifest")
        return 1
    import hashlib
    man = json.load(open(man_path))
    bad = []
    for rel, meta in man["files"].items():
        p = os.path.join(ASSETS, rel)
        if not os.path.exists(p):
            bad.append(f"MISSING {rel}")
            continue
        h = hashlib.sha256(open(p, "rb").read()).hexdigest()
        if h != meta["sha256"]:
            bad.append(f"CHANGED {rel}")
    print(f"assets: {len(man['files'])} files, "
          f"{'OK' if not bad else 'PROBLEMS: ' + '; '.join(bad)}")
    return 0 if not bad else 2


def cmd_info(_args):
    def v(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=15).stdout.strip().split("\n")[0]
        except Exception as e:
            return f"unavailable ({e})"
    print("STUDIO  ", STUDIO)
    print("node    ", v(["node", "--version"]))
    print("npm     ", v(["npm", "--version"]))
    print("ffmpeg  ", v(["ffmpeg", "-version"]))
    print("python  ", v(["python3", "--version"]))
    print("chrome  ", "/home/hatch/workspace/tools/browsers/chrome/"
          "linux-158.0.8127.107/chrome-linux64/chrome")
    hf = os.path.join(STUDIO, "vendor", "hyperframes")
    print("hyperframes:", hf if os.path.exists(hf) else "not installed yet (see vendor/)")
    venv_py = os.path.join(STUDIO, ".venv", "bin", "python")
    if os.path.exists(venv_py):
        print("whisper ", v([venv_py, "-c",
                             "import faster_whisper; print('faster-whisper', faster_whisper.__version__)"]))
    else:
        print("whisper  not installed (studio/.venv missing — see docs/whisper-notes.md)")
    return 0


def _venv_python():
    venv_py = os.path.join(STUDIO, ".venv", "bin", "python")
    return venv_py if os.path.exists(venv_py) else sys.executable


def cmd_transcribe(args):
    cmd = [_venv_python(), os.path.join(STUDIO, "lib", "transcribe.py"),
           args.audio, "--model", args.model, "--lang", args.lang]
    if args.out_dir:
        cmd += ["--out-dir", args.out_dir]
    if args.no_download:
        cmd += ["--no-download"]
    return subprocess.run(cmd).returncode


def cmd_blueprint(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "blueprint.py"),
           args.script, "--project-dir", args.project_dir,
           "--transcribe-model", args.transcribe_model]
    if args.words:
        cmd += ["--words", args.words]
    if args.narration:
        cmd += ["--narration", args.narration]
    if args.out:
        cmd += ["--out", args.out]
    return subprocess.run(cmd).returncode


def cmd_capture(args):
    cmd = ["node", os.path.join(STUDIO, "lib", "capture.mjs"),
           "--url", args.url, "--out", args.out]
    if args.width:
        cmd += ["--width", str(args.width)]
    if args.height:
        cmd += ["--height", str(args.height)]
    if args.scale:
        cmd += ["--scale", str(args.scale)]
    if args.scroll_ms:
        cmd += ["--scroll-ms", str(args.scroll_ms)]
    if args.stops:
        cmd += ["--stops", str(args.stops)]
    return subprocess.run(cmd).returncode


def cmd_hf_scene(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "hf_scene.py"),
           args.type, "--out", args.out, "--duration", str(args.duration)]
    if args.kicker:
        cmd += ["--kicker", args.kicker]
    if args.title:
        cmd += ["--title", args.title]
    if args.caption:
        cmd += ["--caption", args.caption]
    if args.name:
        cmd += ["--name", args.name]
    if args.check_only:
        cmd += ["--check-only"]
    return subprocess.run(cmd).returncode


def cmd_produce(args):
    """One command: script.md -> finished video, everything fresh."""
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "produce.py"),
           args.script, "--project-dir", args.project_dir,
           "--mode", args.mode, "--transcribe-model", args.transcribe_model]
    if args.skip_capture:
        cmd += ["--skip-capture"]
    if args.skip_segments:
        cmd += ["--skip-segments"]
    return subprocess.run(cmd).returncode


def cmd_concat(args):
    """Concat-only (GitHub Actions concat job): expects all 7 scene MP4s
    already rendered into out/scenes/<mode>/ (e.g. downloaded artifacts).
    Runs concat + audio mix + QC, writes a concat report."""
    proj = load_project(args.project)
    eng = Engine(proj, mode=args.mode)
    missing = [n for n in range(1, 8)
               if not os.path.exists(os.path.join(eng.scene_dir, f"scene{n}.mp4"))]
    if missing:
        print("CONCAT FAILED — missing scene files:", missing)
        print("  scene dir:", eng.scene_dir)
        return 1
    t0 = time.time()
    vid = eng.concat_scenes()
    out, audio_report = eng.mix_audio(vid)
    print("CONCAT  ", vid)
    print("MIXED   ", out)
    print("AUDIO   ", json.dumps(audio_report["ducking"]))
    bounds = [proj["scenes"][str(n)][0] for n in range(2, 8)]
    rep = qcmod.qc(out, expected_duration=proj["total"], scene_bounds=bounds,
                   transition_bounds=transition_windows(proj))
    print("QC      ", "PASS" if rep["pass"] else "FAIL", json.dumps(rep["checks"]))
    with open(os.path.join(proj["_out"], f"concat-report-{args.mode}.json"), "w") as fh:
        json.dump({"project": proj["name"], "mode": args.mode,
                   "seconds": round(time.time() - t0, 1),
                   "output": out, "audio": audio_report, "qc": rep}, fh, indent=1)
    return 0 if rep["pass"] else 2


def cmd_subtitles(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "subtitles.py"),
           args.project]
    if args.out_dir:
        cmd += ["--out-dir", args.out_dir]
    return subprocess.run(cmd).returncode


def cmd_direct(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "director.py"),
           args.idea]
    if args.name:
        cmd += ["--name", args.name]
    if args.demo_url:
        cmd += ["--demo-url", args.demo_url]
    if args.out:
        cmd += ["--out", args.out]
    if args.no_lessons:
        cmd += ["--no-lessons"]
    return subprocess.run(cmd).returncode


def cmd_choose_cuts(args):
    """M7: director chooses transitions/ramps for an existing script."""
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "director.py"),
           "--choose-cuts", args.script]
    if args.idea:
        cmd += [args.idea]
    if args.no_lessons:
        cmd += ["--no-lessons"]
    return subprocess.run(cmd).returncode


def cmd_format(args):
    """M7: render an invented format from a spec JSON."""
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "formats.py"),
           args.spec, "--out", args.out]
    return subprocess.run(cmd).returncode


def cmd_critic(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "critic.py"),
           args.plan]
    if args.threshold:
        cmd += ["--threshold", str(args.threshold)]
    return subprocess.run(cmd).returncode


def cmd_learn(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "learn.py")]
    if args.seed:
        cmd += ["--seed"]
    return subprocess.run(cmd).returncode


def cmd_batch(args):
    cmd = [sys.executable, os.path.join(STUDIO, "lib", "batch.py"),
           args.queue, "--mode", args.mode]
    return subprocess.run(cmd).returncode


def main():
    ap = argparse.ArgumentParser(prog="studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("project")
    r.add_argument("--mode", choices=["final", "draft"], default="final")
    r.add_argument("--force", action="store_true")
    r.add_argument("--only", default="")
    r.add_argument("--noaudio", action="store_true")
    r.add_argument("--workers", type=int, default=2)
    r.set_defaults(fn=cmd_render)
    q = sub.add_parser("qc")
    q.add_argument("mp4")
    q.add_argument("--expected-duration", type=float, default=None)
    q.set_defaults(fn=cmd_qc)
    a = sub.add_parser("assets")
    a.add_argument("--verify", action="store_true")
    a.add_argument("--regen-captions", metavar="PROJECT_DIR",
                   help="regenerate caption PNGs + PIL assets for a project")
    a.set_defaults(fn=cmd_assets)
    i = sub.add_parser("info")
    i.set_defaults(fn=cmd_info)
    t = sub.add_parser("transcribe", help="Whisper transcription -> SRT/VTT/word timings")
    t.add_argument("audio")
    t.add_argument("--model", default="small")
    t.add_argument("--lang", default="bn")
    t.add_argument("--out-dir", default=None)
    t.add_argument("--no-download", action="store_true")
    t.set_defaults(fn=cmd_transcribe)
    b = sub.add_parser("blueprint", help="script.md + Whisper timings -> project.json")
    b.add_argument("script")
    b.add_argument("--project-dir", required=True)
    b.add_argument("--words", default=None)
    b.add_argument("--narration", default=None)
    b.add_argument("--transcribe-model", default="small")
    b.add_argument("--out", default=None)
    b.set_defaults(fn=cmd_blueprint)
    c = sub.add_parser("capture", help="live site screen capture -> assets")
    c.add_argument("--url", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--width", type=int, default=None)
    c.add_argument("--height", type=int, default=None)
    c.add_argument("--scale", type=int, default=None)
    c.add_argument("--scroll-ms", type=int, default=None)
    c.add_argument("--stops", type=int, default=None)
    c.set_defaults(fn=cmd_capture)
    h = sub.add_parser("hf-scene", help="render one HyperFrames motion-graphics scene")
    h.add_argument("type", choices=["endcard", "title"])
    h.add_argument("--out", required=True)
    h.add_argument("--duration", type=float, default=4.0)
    h.add_argument("--kicker", default=None)
    h.add_argument("--title", default=None)
    h.add_argument("--caption", default=None)
    h.add_argument("--name", default=None)
    h.add_argument("--check-only", action="store_true")
    h.set_defaults(fn=cmd_hf_scene)
    p = sub.add_parser("produce", help="script.md -> finished video, all assets fresh")
    p.add_argument("script")
    p.add_argument("--project-dir", required=True)
    p.add_argument("--mode", choices=["final", "draft"], default="final")
    p.add_argument("--transcribe-model", default="small")
    p.add_argument("--skip-capture", action="store_true")
    p.add_argument("--skip-segments", action="store_true")
    p.set_defaults(fn=cmd_produce)
    cc = sub.add_parser("concat", help="concat 7 rendered scenes + mix + QC (Actions job)")
    cc.add_argument("project")
    cc.add_argument("--mode", choices=["final", "draft"], default="final")
    cc.set_defaults(fn=cmd_concat)
    s = sub.add_parser("subtitles", help="Bengali SRT/VTT from script words + Whisper timings")
    s.add_argument("project")
    s.add_argument("--out-dir", default=None)
    s.set_defaults(fn=cmd_subtitles)
    d = sub.add_parser("direct", help="AI director: raw idea -> critic-gated scene plan + script.md")
    d.add_argument("idea")
    d.add_argument("--name", default=None)
    d.add_argument("--demo-url", default="")
    d.add_argument("--out", default=None)
    d.add_argument("--no-lessons", action="store_true",
                   help="M7 A/B baseline: draft without lessons")
    d.set_defaults(fn=cmd_direct)
    ch = sub.add_parser("choose-cuts", help="M7: director chooses transitions/ramps for an existing script (words unchanged)")
    ch.add_argument("script")
    ch.add_argument("--idea", default="")
    ch.add_argument("--no-lessons", action="store_true",
                    help="M7 A/B baseline: choose without lessons")
    ch.set_defaults(fn=cmd_choose_cuts)
    fm = sub.add_parser("format", help="M7: render an invented format from a spec JSON (e.g. pricelist)")
    fm.add_argument("spec")
    fm.add_argument("--out", required=True)
    fm.set_defaults(fn=cmd_format)
    cr = sub.add_parser("critic", help="score a plan.json with the Nemotron critic (fail-safe gate)")
    cr.add_argument("plan")
    cr.add_argument("--threshold", type=int, default=7)
    cr.set_defaults(fn=cmd_critic)
    ln = sub.add_parser("learn", help="metrics -> style-file lessons")
    ln.add_argument("--seed", action="store_true")
    ln.set_defaults(fn=cmd_learn)
    bt = sub.add_parser("batch", help="L3 weekly batch: queue of scripts -> finished videos + approval sheet")
    bt.add_argument("queue")
    bt.add_argument("--mode", choices=["final", "draft"], default="final")
    bt.set_defaults(fn=cmd_batch)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()
