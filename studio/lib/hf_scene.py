#!/usr/bin/env python3
"""studio HyperFrames scenes — motion-graphics scenes rendered by HyperFrames
inside the studio pipeline (M2).

A scene type is a small HyperFrames composition generated from a template +
the style file, rendered locally (free, no account) and handed to the
ffmpeg engine as a video segment. The engine calls this from build_all()
when project.json contains an "hf_scenes" map, e.g.:

  "hf_scenes": {"7": {"type": "endcard", "duration": 4.88}

Scene types:
  endcard — staged end card: grid-world background, WorkGent logo scales
            up with a gold glow pulse, gold line draws itself under the
            logo, EP pill fades in. (The engine still overlays the brand
            lines, captions, CTA and disclaimer on top — same as v4.)
  title   — branded title card: gold kicker + big serif title + gold bar
            + caption line. (General-purpose opener for future videos.)

Rules carried over from M1 (docs/hyperframes-notes.md):
  * HyperFrames uses its OWN headless shell (291 MB, already downloaded);
    never point it at the studio's existing Chrome binary.
  * TMPDIR must be a big-disk directory (/tmp is a 512 MB tmpfs).
  * 1 worker only on this VM.
  * After any composition change: `npm run check`, then snapshot frames
    and LOOK at them before rendering (per the project's AGENTS.md).

Usage:
  python3 lib/hf_scene.py endcard --duration 4.88 --out out/endcard.mp4
  python3 lib/hf_scene.py title --kicker WORKGENT --title "Websites That Sell"
      --caption "Your shop, open 24/7" --duration 4 --out out/title.mp4
  studio hf-scene <type> [same options]
"""
import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import time

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(STUDIO, "vendor", "hyperframes")
# M4: gsap.min.js is a HyperFrames runtime dependency, not a test file —
# it lives in assets/vendor/ (was vendor/hyperframes/test-render/).
GSAP = os.path.join(STUDIO, "assets", "vendor", "gsap.min.js")
LOGO = os.path.join(STUDIO, "assets", "brand", "logo.png")
EP = os.path.join(STUDIO, "assets", "brand", "ep.png")
TMP = os.path.join(STUDIO, ".tmp", "hf")

ENDCARD_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./gsap.min.js"></script>
    <style>
      :root { --ground: #0c3b2e; --dark: #06110c; --gold: #c9a24b; --cream: #f7f1e3; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: var(--dark); }
      #root { width: 100%; height: 100%; position: relative;
        background: linear-gradient(180deg, #06110c 0%, #0c3b2e 55%, #072a20 100%); }
      .clip { width: 100%; height: 100%; position: relative; }
      #sky { position: absolute; inset: 0 0 45% 0; }
      .star { position: absolute; border-radius: 50%; background: #F7F1E3; }
      #horizon { position: absolute; left: 0; right: 0; top: 55%; height: 2px;
        background: var(--gold); opacity: 0.6; box-shadow: 0 0 24px rgba(201,162,75,0.5); }
      #floor { position: absolute; left: -25%; right: -25%; top: 55%; bottom: 0;
        background-image:
          linear-gradient(rgba(201,162,75,0.14) 1px, transparent 1px),
          linear-gradient(90deg, rgba(201,162,75,0.14) 1px, transparent 1px);
        background-size: 90px 90px;
        transform: perspective(600px) rotateX(62deg); transform-origin: top center; }
      #glow { position: absolute; left: 50%; top: 140px; width: 900px; height: 900px;
        transform: translateX(-50%); border-radius: 50%;
        background: radial-gradient(circle, rgba(201,162,75,0.35) 0%, rgba(201,162,75,0) 65%); }
      #logo { position: absolute; left: 50%; top: 400px; transform: translateX(-50%); }
      #logo img { display: block; }
      #line { position: absolute; left: 50%; top: 620px; width: 460px; height: 8px;
        transform: translateX(-50%); background: var(--gold); border-radius: 4px; }
      #ep { position: absolute; left: 50%; top: 280px; transform: translateX(-50%); }
      #ep img { display: block; }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
      <div class="clip" data-start="0" data-duration="{DUR}" data-track-index="0">
        <div id="sky">
          <div class="star" style="left: 120px; top: 90px; width: 4px; height: 4px; opacity: .8"></div>
          <div class="star" style="left: 300px; top: 210px; width: 3px; height: 3px; opacity: .5"></div>
          <div class="star" style="left: 480px; top: 60px; width: 3px; height: 3px; opacity: .7"></div>
          <div class="star" style="left: 640px; top: 160px; width: 5px; height: 5px; opacity: .9"></div>
          <div class="star" style="left: 820px; top: 80px; width: 3px; height: 3px; opacity: .6"></div>
          <div class="star" style="left: 950px; top: 240px; width: 4px; height: 4px; opacity: .8"></div>
          <div class="star" style="left: 200px; top: 420px; width: 3px; height: 3px; opacity: .5"></div>
          <div class="star" style="left: 540px; top: 330px; width: 4px; height: 4px; opacity: .7"></div>
          <div class="star" style="left: 760px; top: 460px; width: 3px; height: 3px; opacity: .5"></div>
          <div class="star" style="left: 90px; top: 640px; width: 4px; height: 4px; opacity: .7"></div>
          <div class="star" style="left: 400px; top: 560px; width: 3px; height: 3px; opacity: .6"></div>
          <div class="star" style="left: 880px; top: 700px; width: 4px; height: 4px; opacity: .8"></div>
          <div class="star" style="left: 60px; top: 900px; width: 3px; height: 3px; opacity: .5"></div>
          <div class="star" style="left: 1000px; top: 880px; width: 3px; height: 3px; opacity: .6"></div>
        </div>
        <div id="floor"></div>
        <div id="horizon"></div>
        <div id="glow"></div>
        <div id="ep"><img src="./ep.png" alt="" /></div>
        <div id="logo"><img src="./logo.png" alt="" /></div>
        <div id="line"></div>
      </div>
    </div>
    <script>
      window.__timelines = window.__timelines || {};
      const tl = gsap.timeline({ paused: true });
      tl.fromTo("#glow", { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out" }, 0);
      tl.fromTo("#ep", { opacity: 0 }, { opacity: 1, duration: 0.5, ease: "power2.out" }, 0);
      tl.fromTo("#logo", { scale: 1.15, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.5, ease: "power3.out" }, 0);
      tl.to("#glow", { opacity: 0.4, duration: 0.8, ease: "power2.inOut" }, 0.5);
      tl.fromTo("#line", { scaleX: 0 }, { scaleX: 1, duration: 0.4, ease: "power3.inOut" }, 0.1);
      tl.to("#root", { opacity: 0.95, duration: 0.3 }, {DUR} - 0.3);
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""

TITLE_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./gsap.min.js"></script>
    <style>
      :root { --ground: #0c3b2e; --gold: #c9a24b; --cream: #f7f1e3; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: var(--ground); }
      #root { width: 100%; height: 100%; display: flex; flex-direction: column;
        align-items: center; justify-content: center;
        font-family: Georgia, "Times New Roman", serif;
        background: radial-gradient(circle at 50% 30%, #14543f 0%, #0c3b2e 62%, #072a20 100%); }
      .clip { width: 100%; display: flex; flex-direction: column; align-items: center; }
      #kicker { color: var(--gold); font-size: 34px; letter-spacing: 0.55em;
        text-transform: uppercase; font-family: Arial, Helvetica, sans-serif; margin-bottom: 48px; }
      #title { color: var(--cream); font-size: 150px; font-weight: 700;
        letter-spacing: -0.02em; line-height: 1.05; text-align: center; }
      #goldbar { width: 220px; height: 6px; background: var(--gold); margin: 64px 0 56px; }
      #caption { color: var(--cream); font-size: 52px; font-weight: 400;
        font-family: Arial, Helvetica, sans-serif; text-align: center; line-height: 1.35; max-width: 820px; }
      #caption .hl { color: var(--gold); font-weight: 700; }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="1080" data-height="1920">
      <div class="clip" data-start="0" data-duration="{DUR}" data-track-index="0">
        <div id="kicker">{KICKER}</div>
        <h1 id="title">{TITLE}</h1>
        <div id="goldbar"></div>
        <p id="caption">{CAPTION}</p>
      </div>
    </div>
    <script>
      window.__timelines = window.__timelines || {};
      const tl = gsap.timeline({ paused: true });
      tl.fromTo("#kicker", { opacity: 0, y: -24 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }, 0);
      tl.fromTo("#title", { opacity: 0, y: 90 }, { opacity: 1, y: 0, duration: 0.9, ease: "power4.out" }, 0.25);
      tl.fromTo("#goldbar", { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "power3.inOut" }, 1.1);
      tl.fromTo("#caption", { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.7, ease: "power3.out" }, 1.6);
      tl.to("#root", { opacity: 0.95, duration: 0.3 }, {DUR} - 0.3);
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


def _run(cmd, cwd, env=None, timeout=900):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                       timeout=timeout)
    return r


def _ensure_private_cache_chain():
    """HyperFrames refuses its cached Chrome when any parent dir of the
    cache is writable by another account (it then tries to re-download
    and fails on the same grounds). The home dir's permissions drift
    back to group-writable on this VM (observed 2026-12-07: /home/hatch
    went group-writable at 09:01 UTC and killed a batch render at
    09:37, while an identical render at 09:30 had passed). The fix is
    the one HyperFrames itself prescribes: remove group/other write
    from the cache chain. Safe + reversible; only touches the HF cache
    parents, and only removes write bits, never adds them."""
    chain = [os.path.expanduser("~"),
             os.path.expanduser("~/.cache"),
             os.path.expanduser("~/.cache/hyperframes"),
             os.path.expanduser("~/.cache/hyperframes/chrome"),
             os.path.expanduser("~/.cache/hyperframes/chrome/chrome-headless-shell")]
    for d in chain:
        try:
            st = os.stat(d)
            if st.st_mode & 0o022:
                os.chmod(d, stat.S_IMODE(st.st_mode) & ~0o022)
                print(f"HF        made private (was group/other-writable): {d}")
        except FileNotFoundError:
            pass


def render(scene_type, out_mp4, duration=4.0, kicker="WorkGent",
           title="Websites<br />That Sell",
           caption="Your shop, open <span class=\"hl\">24/7</span> —<br />on every phone.",
           name=None, check_only=False):
    """Render one HyperFrames scene to MP4. Returns a report dict."""
    name = name or f"hf-{scene_type}"
    _ensure_private_cache_chain()
    proj_dir = os.path.join(TMP, name)
    os.makedirs(proj_dir, exist_ok=True)
    t0 = time.time()
    if scene_type == "endcard":
        html = ENDCARD_HTML.replace("{DUR}", str(duration))
        for src, dst in ((GSAP, "gsap.min.js"), (LOGO, "logo.png"), (EP, "ep.png")):
            shutil.copy(src, os.path.join(proj_dir, dst))
    elif scene_type == "title":
        html = (TITLE_HTML.replace("{DUR}", str(duration))
                .replace("{KICKER}", kicker).replace("{TITLE}", title)
                .replace("{CAPTION}", caption))
        shutil.copy(GSAP, os.path.join(proj_dir, "gsap.min.js"))
    else:
        raise ValueError(f"unknown HyperFrames scene type: {scene_type}")
    open(os.path.join(proj_dir, "index.html"), "w").write(html)
    json.dump({"name": name, "private": True, "type": "module",
               "scripts": {"check": "npx --yes hyperframes@0.10.18 check",
                           "render": "npx --yes hyperframes@0.10.18 render"}},
              open(os.path.join(proj_dir, "package.json"), "w"), indent=1)
    json.dump({"id": name, "name": name}, open(os.path.join(proj_dir, "meta.json"), "w"))
    env = dict(os.environ)
    env["TMPDIR"] = os.path.join(proj_dir, ".tmp")
    os.makedirs(env["TMPDIR"], exist_ok=True)
    # 1. lint + runtime check (per the project's AGENTS.md)
    r = _run(["npx", "--yes", "hyperframes@0.10.18", "check"], cwd=proj_dir, env=env)
    check_out = (r.stdout + r.stderr)[-1500:]
    if r.returncode != 0:
        raise RuntimeError(f"hyperframes check failed:\n{check_out}")
    if check_only:
        return {"scene": scene_type, "check": "pass", "check_output": check_out,
                "seconds": round(time.time() - t0, 1)}
    # 2. snapshot two frames and let the caller view them (written next to the mp4)
    snap_dir = os.path.join(os.path.dirname(os.path.abspath(out_mp4)), "hf-frames")
    os.makedirs(snap_dir, exist_ok=True)
    r = _run(["npx", "--yes", "hyperframes@0.10.18", "snapshot",
              "--at", f"0.5,{max(0.5, duration - 0.5)}",
              "--out", snap_dir], cwd=proj_dir, env=env)
    # 3. render (1 worker — the safe choice on this VM)
    t1 = time.time()
    r = _run(["npx", "--yes", "hyperframes@0.10.18", "render",
              "-o", "renders/scene.mp4", "--workers", "1"],
             cwd=proj_dir, env=env)
    if r.returncode != 0:
        raise RuntimeError("hyperframes render failed:\n" + (r.stdout + r.stderr)[-2000:])
    rendered = os.path.join(proj_dir, "renders", "scene.mp4")
    if not os.path.exists(rendered):
        raise RuntimeError("hyperframes render reported success but no MP4 exists")
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    shutil.copy(rendered, out_mp4)
    probe = _run(["ffprobe", "-v", "error", "-show_entries",
                  "format=duration,size", "-show_entries", "stream=width,height,codec_name,r_frame_rate",
                  "-of", "json", out_mp4], cwd=proj_dir)
    info = json.loads(probe.stdout) if probe.returncode == 0 else {}
    return {"scene": scene_type, "check": "pass",
            "check_output": check_out[-300:],
            "render_seconds": round(time.time() - t1, 1),
            "total_seconds": round(time.time() - t0, 1),
            "output": out_mp4, "probe": info,
            "snapshots": snap_dir}


def main():
    ap = argparse.ArgumentParser(prog="studio hf-scene")
    ap.add_argument("type", choices=["endcard", "title"])
    ap.add_argument("--duration", type=float, default=4.0)
    ap.add_argument("--kicker", default="WorkGent")
    ap.add_argument("--title", default="Websites<br />That Sell")
    ap.add_argument("--caption", default="Your shop, open <span class=\"hl\">24/7</span> —<br />on every phone.")
    ap.add_argument("--name", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    rep = render(args.type, args.out, duration=args.duration, kicker=args.kicker,
                 title=args.title, caption=args.caption, name=args.name,
                 check_only=args.check_only)
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
