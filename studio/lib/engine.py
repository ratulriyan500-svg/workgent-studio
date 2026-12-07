#!/usr/bin/env python3
"""Studio render engine — generalized from the v4 Demo Diary build.

Takes a project folder (project.json + assets) and a style, renders the video
with zero manual ffmpeg commands. Two modes:
  final: 1080x1920, preset veryfast, crf 18 (delivery quality)
  draft:  720x1280, preset ultrafast, crf 28 (preview — same choreography,
          all geometry scaled by S=2/3 so the picture matches the final)

Speed systems (M1):
  * parallel scene rendering (ThreadPoolExecutor, 2 workers x 2 ffmpeg threads)
  * scene cache: per-scene content hash (engine + project.json + scene inputs);
    unchanged scenes are never re-rendered
  * reusable studio assets (grid loop, world build, SFX, brand) rendered once

The scene choreography is the approved v4 Demo Diary choreography. Full
data-driven choreography (arbitrary scene graphs from project.json) is M3;
this engine parameterizes paths, timings, captions and resolution.
"""
import concurrent.futures
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE_PATH = os.path.abspath(__file__)
ASSETS = os.path.join(STUDIO, "assets")

# The v4 Demo Diary choreography's reference windows. The engine's scene
# methods are written against these windows; when a project carries
# different windows (a director plan's windows, via project.json
# "scenes"), the choreography is re-timed by TSCALE (M4) instead of
# being cut off or bunched up.
V4_SCENES = {1: (0.0, 7.18), 2: (7.18, 10.80), 3: (10.80, 13.20),
             4: (13.20, 14.62), 5: (14.62, 19.61), 6: (19.61, 22.72),
             7: (22.72, 27.60)}


def load_project(project_dir):
    pj = os.path.join(project_dir, "project.json")
    with open(pj) as fh:
        proj = json.load(fh)
    proj["_dir"] = os.path.abspath(project_dir)
    proj["_assets"] = os.path.join(proj["_dir"], "assets")
    proj["_out"] = os.path.join(proj["_dir"], "out")
    os.makedirs(proj["_out"], exist_ok=True)
    os.makedirs(os.path.join(proj["_out"], "scenes"), exist_ok=True)
    return proj


class Engine:
    def __init__(self, proj, mode="final", threads=2):
        self.proj = proj
        self.mode = mode
        self.S = 1.0 if mode == "final" else (2.0 / 3.0)
        self.W, self.H = int(round(1080 * self.S)), int(round(1920 * self.S))
        self.threads = threads
        self.FPS = proj.get("fps", 30)
        self.OFFSET = proj.get("narration_delay_s", 0.6)
        self.TOTAL = proj["total"]
        self.PA = proj["_assets"]
        self.OUT = proj["_out"]
        self.scene_dir = os.path.join(self.OUT, "scenes", mode)
        os.makedirs(self.scene_dir, exist_ok=True)
        # word timings: project.json base times + narration delay
        self.WORDS = {k: [(s + self.OFFSET, e + self.OFFSET) for (s, e) in v["timings"]]
                      for k, v in proj["captions"].items() if "timings" in v}
        self.SCENES = {int(k): (float(v[0]), float(v[1]))
                       for k, v in proj["scenes"].items()}
        # M4 re-timing: per-scene time scale = plan window / v4 window.
        # Scene-local choreography times are multiplied by this scale
        # (see tt()); caption word times are NOT scaled — they are
        # narration-driven absolute times (blueprint-aligned within the
        # plan windows). When the project uses the v4 windows the scale
        # is exactly 1.0 and nothing changes. STUDIO_NO_RETIME=1 forces
        # scale 1.0 (A/B baseline for the re-timing probe).
        self.TSCALE = {}
        for n, (v0, v1) in V4_SCENES.items():
            s0, s1 = self.SCENES[n]
            self.TSCALE[n] = (s1 - s0) / (v1 - v0)
        if os.environ.get("STUDIO_NO_RETIME"):
            self.TSCALE = {n: 1.0 for n in V4_SCENES}
        self._dur_cache = {}
        # boxes.json (word geometry), scaled by S
        with open(os.path.join(self.PA, "boxes.json")) as fh:
            boxes = json.load(fh)
        for line in boxes.values():
            line["w"] = self.s(line["w"])
            line["h"] = self.s(line["h"])
            for w in line["words"]:
                for k in ("x", "y", "w", "h"):
                    w[k] = self.s(w[k])
        self.boxes = boxes
        self.media = proj["media"]
        # HyperFrames scenes (M2): rendered on demand in build_all(), keyed by
        # scene number. Empty unless project.json declares "hf_scenes".
        self.hf_files = {}
        # M6 Pro Finish: grade LUT, transitions, speed ramps (project.json).
        self.GRADE = proj.get("grade")
        self.GRADE_LUT = (os.path.join(ASSETS, "grade", f"{self.GRADE}.cube")
                          if self.GRADE else None)
        if self.GRADE_LUT and not os.path.exists(self.GRADE_LUT):
            raise RuntimeError(f"grade LUT missing: {self.GRADE_LUT}")
        sys.path.insert(0, os.path.join(STUDIO, "lib"))
        import transitions as _tr
        self.TRANSITIONS = _tr.parse(proj.get("transitions", {}))
        self.RAMPS = proj.get("ramps", {})

    # ---- scale helpers ----
    def s(self, v):
        return max(1, int(round(v * self.S)))

    def tt(self, n, t):
        """M4 re-timing: scene-local time t (in v4-choreography time)
        under the director's plan window for scene n. Positions and
        segment lengths scale; short fade durations (d=) do not."""
        return t * self.TSCALE[n]

    def media_duration(self, path):
        """ffprobe duration of a media file (cached). None if unreadable."""
        if path in self._dur_cache:
            return self._dur_cache[path]
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "format=duration", "-of", "csv=p=0", path],
                               capture_output=True, text=True, timeout=30)
            d = float(r.stdout.strip())
        except Exception:
            d = None
        self._dur_cache[path] = d
        return d

    def rgba(self, idx):
        """filter prefix for a looped PNG input; scales the image by S at draft."""
        base = f"[{idx}:v]format=rgba"
        if self.S < 1:
            base += f",scale=w='iw*{self.S:.7f}':h='ih*{self.S:.7f}'"
        return base

    def run(self, cmd):
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("FAILED: " + " ".join(cmd[:10]) + " ...\n" + r.stderr[-3000:])
        return r

    def img_size(self, p):
        r = self.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                      "-show_entries", "stream=width,height", "-of", "csv=p=0", p])
        w, h = r.stdout.strip().split(",")
        return int(w), int(h)

    def a(self, *parts):
        """Resolve a media path: project dir first (project.json media paths
        are relative to the project folder), then studio assets."""
        p = os.path.join(*parts)
        if os.path.isabs(p):
            return p
        cand = os.path.join(self.proj["_dir"], p)
        if os.path.exists(cand):
            return cand
        cand2 = os.path.join(ASSETS, p)
        if os.path.exists(cand2):
            return cand2
        return cand  # let ffmpeg report the real missing file

    # ---- geometry / easing ----
    def pill_geom(self, line):
        ws = self.boxes[line]["words"]
        x0 = min(w["x"] for w in ws)
        x1 = max(w["x"] + w["w"] for w in ws)
        pw = (x1 - x0) + self.s(88)
        ph = self.boxes[line]["h"] + self.s(66)
        return pw, ph, (self.W - pw) // 2

    @staticmethod
    def ease_u(t0, dur):
        return f"(clip((t-{t0:.2f})/{dur:.2f},0,1))"

    @staticmethod
    def smooth(expr_u):
        return f"({expr_u}*{expr_u}*(3-2*{expr_u}))"

    def ease_out_back(self, t0, dur):
        u = self.ease_u(t0, dur)
        return f"(1+2.70158*pow({u}-1,3)+1.70158*pow({u}-1,2))"

    def caption(self, line, idxs, t0, dur, chain, base, top, pill=None,
                pill_fade_in=True, pill_fade_out=None, underline=True,
                word_fade=True, pill_stages=False, slam_idx=None,
                ubar_draw_idx=None, arc=False):
        """Kinetic caption: dark pill + word pops + travelling gold underline bar.
        (Same system as v4; geometry scaled by S, PNG inputs scaled via rgba().)
        M5 arc=True: each word travels in along a slight curve — it scales
        up from 0.85 with overshoot and drifts in from the side while
        rising, instead of a straight pop. The settled positions are
        identical to the plain pop, so frames after the words settle are
        unchanged; only the 0.25 s entry is different."""
        ws = [(idx, self.WORDS[line][idx][0] - t0, self.WORDS[line][idx][1] - t0)
              for idx in idxs]
        inputs, filters = [], []
        if pill_stages:
            py = top - self.s(26)
            first_idx = idxs[0]
            x0 = self.boxes[line]["words"][first_idx]["x"]
            line_end = max(ee for (_, _, ee) in ws)
            for k, (idx, s_, e) in enumerate(ws):
                x1 = max(w["x"] + w["w"] for w in
                         self.boxes[line]["words"][first_idx:idx + 1])
                pw = (x1 - x0) + self.s(88)
                px = x0 - self.s(44)
                is_last = (k == len(ws) - 1)
                end = (line_end + 0.05) if is_last else (ws[k + 1][1] + 0.04)
                pin = os.path.join(self.PA, f"pill-{line}-{first_idx}-{idx}.png")
                inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", pin])
                tag = f"ps_{line}_{idx}"
                parts = [self.rgba(base + len(inputs) - 1)]
                if is_last:
                    parts.append(f"fade=t=out:st={line_end + 0.05:.2f}:d=0.10:alpha=1")
                filters.append(",".join(parts) + f"[{tag}]")
                filters.append(
                    f"{chain}[{tag}]overlay=x={px}:y={py}:"
                    f"enable='between(t,{max(0, s_ - 0.02):.2f},{end:.2f})'[v_{tag}]")
                chain = f"[v_{tag}]"
        elif pill is not None:
            ppath, px, py = pill
            first_s = ws[0][1]
            last_e = ws[-1][2]
            if pill_fade_out is None:
                pill_fade_out = last_e + 0.05
            if pill_fade_out is not False:
                pill_fade_out = max(0.0, pill_fade_out)
            parts = [self.rgba(base + len(inputs))]
            if pill_fade_in:
                parts.append(f"fade=t=in:st={max(0, first_s - 0.02):.2f}:d=0.07:alpha=1")
            if pill_fade_out is not False:
                parts.append(f"fade=t=out:st={pill_fade_out:.2f}:d=0.10:alpha=1")
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", ppath])
            filters.append(",".join(parts) + f"[pill_{line}]")
            filters.append(f"{chain}[pill_{line}]overlay=x={px}:y={py}[v_pill_{line}]")
            chain = f"[v_pill_{line}]"
        if underline:
            real = [(idx, s_, e) for (idx, s_, e) in ws if e > s_]
            prev = None
            for idx, s_, e in real:
                b = self.boxes[line]["words"][idx]
                bx = b["x"] - self.s(8)
                by = top + b["y"] + b["h"] + self.s(4)
                nxt = next(((i2, s2) for (i2, s2, e2) in real if s2 > s_), None)
                en_end = (nxt[1] + 0.02) if nxt else (e + 0.05)
                pin = os.path.join(self.PA, f"ubar-{line}-{idx}.png")
                inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", pin])
                tag = f"ub_{line}_{idx}"
                if prev is None:
                    x_expr = f"{bx}"
                else:
                    ppx, _ = prev
                    u = self.ease_u(s_, 0.12)
                    x_expr = f"{ppx}+({bx}-{ppx})*{self.smooth(u)}"
                if ubar_draw_idx is not None and idx == ubar_draw_idx:
                    # underline draws itself left -> right; explicit scale
                    # (do NOT use rgba()'s S-scale here — the draw width is
                    # already in final-canvas pixels)
                    fstr = (f"[{base + len(inputs) - 1}:v]format=rgba,"
                            f"scale=w='max(1,{(b['w'] + self.s(16))}*clip((t-{s_:.2f})/0.15,0,1))':h={self.s(10)}:eval=frame,"
                            f"fade=t=in:st={max(0, s_ - 0.02):.2f}:d=0.07:alpha=1,"
                            f"fade=t=out:st={en_end - 0.07:.2f}:d=0.07:alpha=1[{tag}]")
                else:
                    fstr = (f"{self.rgba(base + len(inputs) - 1)},"
                            f"fade=t=in:st={max(0, s_ - 0.02):.2f}:d=0.07:alpha=1,"
                            f"fade=t=out:st={en_end - 0.07:.2f}:d=0.07:alpha=1[{tag}]")
                filters.append(fstr)
                filters.append(
                    f"{chain}[{tag}]overlay=x='{x_expr}':y={by}:"
                    f"enable='between(t,{max(0, s_ - 0.02):.2f},{en_end:.2f})'[v_{tag}]")
                chain = f"[v_{tag}]"
                prev = (bx, by)
        line_end = max(e for (_, _, e) in ws) + 0.05 if word_fade else None
        for idx, s_, e in ws:
            b = self.boxes[line]["words"][idx]
            win = os.path.join(self.PA, f"word-{line}-{idx}.png")
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", win])
            tag = f"w_{line}_{idx}"
            wx, wy = b["x"], top + b["y"]
            fo = f",fade=t=out:st={max(0.0, line_end):.2f}:d=0.10:alpha=1" if line_end is not None else ""
            if slam_idx is not None and idx == slam_idx:
                ww, hh = b["w"], b["h"]
                eb = self.ease_out_back(s_, 0.25)
                z = f"(1.35-0.35*({eb}))"
                filters.append(
                    f"{self.rgba(base + len(inputs) - 1)},"
                    f"scale=w='{ww}*({z})':h='{hh}*({z})':eval=frame,"
                    f"fade=t=in:st={max(0.0, s_):.2f}:d=0.08:alpha=1{fo}[{tag}]")
                x_expr = (f"{wx}+({ww}-{ww}*({z}))/2"
                          f"+{self.s(5)}*sin((t-{s_:.2f})*55)*exp(-18*max(0,t-{s_:.2f}))")
                y_expr = f"{wy}+({hh}-{hh}*({z}))/2"
                filters.append(
                    f"{chain}[{tag}]overlay=x='{x_expr}':y='{y_expr}':"
                    f"enable='between(t,{s_:.2f},{dur:.2f})'[v_{tag}]")
            elif arc:
                # M5 arc entry: scale up from 0.85 with overshoot while
                # drifting in from the side and rising — a curved path,
                # not a straight pop. (Slam words keep their own branch.)
                eb = self.ease_out_back(s_, 0.25)
                z = f"(0.85+0.15*({eb}))"
                ww, hh = b["w"], b["h"]
                ua = self.ease_u(s_, 0.25)
                xa = f"{wx}-{self.s(24)}*(1-({self.smooth(ua)}))"
                filters.append(
                    f"{self.rgba(base + len(inputs) - 1)},"
                    f"scale=w='{ww}*({z})':h='{hh}*({z})':eval=frame,"
                    f"fade=t=in:st={max(0.0, s_):.2f}:d=0.08:alpha=1{fo}[{tag}]")
                y_expr = (f"{wy}+({hh}-{hh}*({z}))/2"
                          f"+{self.s(40)}*pow(max(0,1-(t-{s_:.2f})/0.18),3)")
                filters.append(
                    f"{chain}[{tag}]overlay=x='{xa}+({ww}-{ww}*({z}))/2':y='{y_expr}':"
                    f"enable='between(t,{s_:.2f},{dur:.2f})'[v_{tag}]")
            else:
                filters.append(
                    f"{self.rgba(base + len(inputs) - 1)},"
                    f"fade=t=in:st={max(0.0, s_):.2f}:d=0.10:alpha=1{fo}[{tag}]")
                y_expr = f"{wy}+{self.s(40)}*pow(max(0,1-(t-{s_:.2f})/0.18),3)"
                filters.append(
                    f"{chain}[{tag}]overlay=x={wx}:y='{y_expr}':"
                    f"enable='between(t,{s_:.2f},{dur:.2f})'[v_{tag}]")
            chain = f"[v_{tag}]"
        return inputs, filters, chain

    # ---------------- scenes (v4 choreography, geometry scaled by S) ----------------
    def flow_cut(self):
        return self.a(self.media["flow_cut"])

    def scene1(self):
        """0.00-7.18: opening hook (black -> bubble pop -> burst -> push-through
        into Flow clip) + captions + bubbles stacking from the sides."""
        s0, s1 = self.SCENES[1]
        dur = s1 - s0
        fc = self.flow_cut()
        W, H = self.W, self.H
        inputs = [
            ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"color=c=black:s={W}x{H}:r=30"],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/hook-bubble.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/burst-bubble.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/burst-bubble.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/burst-bubble.png")],
            ["-t", f"{dur:.2f}", "-i", fc],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/scrim.png")],
        ]
        f = [f"[0:v]setpts=PTS-STARTPTS,format=yuv420p[vbg]"]
        chain = "[vbg]"
        t_hook, t_burst, t_flow = self.tt(1, 0.05), self.tt(1, 0.35), self.tt(1, 0.55)
        eb = self.ease_out_back(t_hook, self.tt(1, 0.30))
        sz = self.s(300)
        f.append(f"[1:v]format=rgba,"
                 f"scale=w='{sz}*max(0.01,({eb}))':h='{sz}*max(0.01,({eb}))':eval=frame,"
                 f"fade=t=in:st={t_hook:.2f}:d=0.05:alpha=1,"
                 f"fade=t=out:st={self.tt(1, 0.40):.2f}:d=0.12:alpha=1[hook]")
        f.append(f"{chain}[hook]overlay=x='{self.s(540)}-w/2':y='{self.s(900)}-h/2':"
                 f"enable='between(t,{t_hook:.2f},{self.tt(1, 0.55):.2f})'[v_hook]")
        chain = "[v_hook]"
        for n, (dx, dy) in enumerate(((-1, -1), (1, -1), (0, 1)), 1):
            idx = 1 + n
            u = self.ease_u(t_burst, self.tt(1, 0.25))
            e = self.smooth(u)
            f.append(f"{self.rgba(idx)},"
                     f"fade=t=in:st={t_burst:.2f}:d=0.05:alpha=1,"
                     f"fade=t=out:st={self.tt(1, 0.55):.2f}:d=0.08:alpha=1[burst{n}]")
            f.append(f"{chain}[burst{n}]overlay="
                     f"x='{self.s(540)}+({dx})*{self.s(380)}*({e})-{self.s(75)}':"
                     f"y='{self.s(900)}+({dy})*{self.s(380)}*({e})-{self.s(75)}':"
                     f"enable='between(t,{t_burst:.2f},{self.tt(1, 0.65):.2f})'[v_burst{n}]")
            chain = f"[v_burst{n}]"
        u = self.ease_u(t_flow, self.tt(1, 0.60))
        sm = self.smooth(u)
        # M5 camera: after the push-through settles (1.22 -> 1.00), the
        # camera keeps pushing in slowly, 1.00 -> 1.04 across the rest
        # of the scene — a living frame, not a frozen one. At the t=2
        # QC frame the drift is ~0.2% (invisible); by the scene end it
        # is 4% (a clear slow push-in).
        t_settle = t_flow + self.tt(1, 0.60)
        u2 = f"clip((t-{t_settle:.2f})/{max(0.1, dur - t_settle):.2f},0,1)"
        sm2 = f"({u2}*{u2}*(3-2*{u2}))"
        z = (f"if(lt(t,{t_settle:.2f}),1.22-0.22*({sm}),"
             f"1.00+0.04*({sm2}))")
        # M6 speed ramp: the Flow clip's eye-rub (source ~3.8-5.3 s,
        # verified by frame-diffing the clip) plays at 0.6x — the
        # repetition beat ("একই প্রশ্ন, প্রতিদিন, বারবার।") slows down
        # while the chat bubbles keep popping at full speed. The ramp
        # is data-driven: project.json "ramps": {"flow": [3.8, 5.3, 0.6]}
        # maps source seconds [a, b] to 1/fac speed. Output timestamps
        # stay continuous at both joints, so nothing after the ramp
        # shifts. No ramp declared -> the v4 behaviour (plain +0.55).
        ramp = self.RAMPS.get("flow")
        if ramp:
            a, b, fac = (float(ramp[0]), float(ramp[1]), float(ramp[2]))
            q1 = t_flow + a
            q2 = q1 + (b - a) / fac
            # setpts expressions are in TIMEBASE units, not seconds:
            # PTS is in TB units and a literal 0.55 means 0.55 TB-units
            # (~0.00004 s) — the first attempt wrote seconds and collapsed
            # the clip to 3 frames / 0.1 s. Every second-value is divided
            # by TB, exactly like the v4 "PTS+0.55/TB" form.
            setpts = (f"'if(lt(PTS,{a:.2f}/TB),PTS+{t_flow:.2f}/TB,"
                      f"if(lt(PTS,{b:.2f}/TB),{q1:.2f}/TB+(PTS-{a:.2f}/TB)/{fac:.2f},"
                      f"{q2:.2f}/TB+(PTS-{b:.2f}/TB)))'")
        else:
            setpts = f"PTS+{t_flow:.2f}/TB"
        f.append(f"[5:v]setpts={setpts},"
                 f"scale=w='{W}*({z})':h='{H}*({z})':eval=frame,"
                 f"crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})/2',"
                 f"fade=t=in:st={t_flow:.2f}:d=0.40,format=yuv420p[fl]")
        f.append(f"{chain}[fl]overlay=0:0:enable='gte(t,{t_flow:.2f})'[v_fl]")
        chain = "[v_fl]"
        f.append(f"{self.rgba(6)},fade=t=in:st={t_flow:.2f}:d=0.35:alpha=1[sc]")
        f.append(f"{chain}[sc]overlay=0:{self.s(1160)}:enable='gte(t,{t_flow:.2f})'[v_sc]")
        chain = "[v_sc]"
        for line, idxs, slam, draw in (("cap1", [0, 1, 2], 0, 0),
                                        ("cap2", [0, 1, 2, 3, 4, 5, 6], None, None),
                                        ("cap3", [0, 1, 2, 3], None, None)):
            pw, ph, px = self.pill_geom(line)
            py = self.s(1800) - ph
            ins, flt, chain = self.caption(line, idxs, s0, dur, chain, len(inputs),
                                           top=py + self.s(26),
                                           pill=(os.path.join(self.PA, f"pill-{line}.png"), px, py),
                                           slam_idx=slam, ubar_draw_idx=draw,
                                           arc=True)
            inputs += ins
            f += flt
        bub_times = [self.tt(1, t) for t in (4.95, 5.55, 6.15, 6.75)]
        bub_y = [self.s(960), self.s(1130), self.s(1300), self.s(1470)]
        bub_side = [1, -1, 1, -1]
        for n, (bt, by, side) in enumerate(zip(bub_times, bub_y, bub_side), 1):
            p = self.a(self.media["bubble"][n - 1])
            bw, bh = self.img_size(p)
            bx = (W - self.s(bw)) // 2
            eb = self.ease_out_back(bt, self.tt(1, 0.35))
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", p])
            tag = f"bub{n}"
            f.append(f"{self.rgba(len(inputs) - 1)},"
                     f"fade=t=in:st={bt:.2f}:d=0.12:alpha=1[{tag}]")
            f.append(
                f"{chain}[{tag}]overlay=x='{bx}+({side})*{self.s(650)}*(1-({eb}))':y={by}:"
                f"enable='between(t,{bt:.2f},{dur:.2f})'[v_{tag}]")
            chain = f"[v_{tag}]"
        # M7: the closing transition is the director's choice now —
        # finish() applies the declared "out" half (dip lengthens the
        # fade-out, curtain/zoom/flash add their effect) + the v4
        # 0.10 s fade-out. No transition declared -> v4 behaviour.
        inputs, f = self.finish(chain, f, inputs, 1, dur, s0, fade_out=0.10)
        return inputs, f

    def grid_base(self, dur):
        """Grid-world base with an M5 slow camera push-in (1.00 -> 1.03
        over the scene, smoothstep): the background breathes while the
        foreground (cards/logo) stays fixed, which reads as parallax
        depth. Scale-aware: the push follows the scene duration (the
        director's plan window), not hardcoded seconds. Used by scenes
        3 and 7.
        M6: the base clip is grid-loop-particles.mp4 — the M5 particle
        drift pre-composed into the loop once (13.7 s bake) instead of
        two per-frame PNG overlays in every scene render. Same drift
        (far down 40 px, near up 30 px, smoothstep over 4.88 s); scenes
        shorter than 4.88 s see the first part of it."""
        inputs = [["-stream_loop", "-1", "-t", f"{dur:.2f}", "-i",
                   self.a("grid/grid-loop-particles.mp4")]]
        u = f"clip(t/{dur:.2f},0,1)"
        sm = f"({u}*{u}*(3-2*{u}))"
        z = f"(1+0.03*({sm}))"
        f = [f"[0:v]setpts=PTS-STARTPTS,"
             f"scale=w='{self.W}*({z})':h='{self.H}*({z})':eval=frame,"
             f"crop={self.W}:{self.H}:x='(iw-{self.W})/2':y='(ih-{self.H})/2',"
             f"format=yuv420p[vbg]"]
        return inputs, f, "[vbg]"

    def flash_overlay(self, inputs, filters, chain, dur, side, half_dur):
        """M7 gold flash: a solid gold frame flashes at the cut.
        side "out": fades gold IN over the last min(half, 0.25) s of
        this scene. side "in": fades gold OUT over the first
        min(half, 0.25) s. The two halves meet at full gold exactly
        at the cut, so the flash is one continuous blink."""
        w = min(half_dur, 0.25)
        idx = len(inputs)
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i",
                       self.a("brand/flash-gold.png")])
        tag = f"flash_{side}"
        if side == "out":
            filters.append(f"{self.rgba(idx)},"
                           f"fade=t=in:st={dur - w:.2f}:d={w:.2f}:alpha=1[{tag}]")
            filters.append(f"{chain}[{tag}]overlay=0:0:"
                           f"enable='between(t,{dur - w:.2f},{dur:.2f})'[v_{tag}]")
        else:
            filters.append(f"{self.rgba(idx)},"
                           f"fade=t=out:st=0:d={w:.2f}:alpha=1[{tag}]")
            filters.append(f"{chain}[{tag}]overlay=0:0:"
                           f"enable='between(t,0,{w:.2f})'[v_{tag}]")
        return inputs, filters, f"[v_{tag}]"

    def finish(self, chain, filters, inputs, n, dur, s0, fade_out=0.12):
        """M7 generic scene finish — the director's transition choice,
        not a hardcoded one. Applies the "in" half of TRANSITIONS[n]
        and the "out" half, then the closing fade, and ends the filter
        chain with [vout]. Types: dip (fade), curtain (panel sweep),
        zoom (punch scale), flash (gold flash), cut (nothing).
        fade_out is this scene's v4 closing fade (0.10 scene 1, 0.12
        most scenes, 0.20 scene 7); None means the scene ends with no
        fade (scene 3's v4 behaviour) — a dip-out still lengthens it.
        Order: zoom scale first (the whole composited frame punches),
        then curtain/flash overlays on top, then fades last."""
        import transitions as _tr
        tr = self.TRANSITIONS.get(n, {})
        tin, tout = tr.get("in"), tr.get("out")
        # zoom: one scale+crop on the composited frame, before overlays
        in_z = tin[1] if tin and tin[0] == "zoom" else 0.0
        out_z = tout[1] if tout and tout[0] == "zoom" else 0.0
        if in_z or out_z:
            z = _tr.zoom_z(dur, in_z, out_z)
            tag = f"zm{n}"
            filters.append(f"{chain}scale=w='{self.W}*({z})':h='{self.H}*({z})':eval=frame,"
                           f"crop={self.W}:{self.H}:x='(iw-{self.W})/2':y='(ih-{self.H})/2'[{tag}]")
            chain = f"[{tag}]"
        # curtain / flash overlays on top of the (possibly zoomed) frame
        if tin and tin[0] == "curtain":
            inputs, filters, chain = self.curtain_overlay(
                inputs, filters, chain, dur, s0, "in", tin[1])
        if tout and tout[0] == "curtain":
            inputs, filters, chain = self.curtain_overlay(
                inputs, filters, chain, dur, s0, "out", tout[1])
        if tin and tin[0] == "flash":
            inputs, filters, chain = self.flash_overlay(
                inputs, filters, chain, dur, "in", tin[1])
        if tout and tout[0] == "flash":
            inputs, filters, chain = self.flash_overlay(
                inputs, filters, chain, dur, "out", tout[1])
        # fades: dip-in lengthens the opening fade, dip-out the closing
        fi = ""
        if tin and tin[0] == "dip":
            fi = f"fade=t=in:st=0:d={tin[1]:.2f},"
        if fade_out is None:
            fo = ""
        else:
            fo_d = tout[1] if (tout and tout[0] == "dip") else fade_out
            fo = f"fade=t=out:st={dur - fo_d:.2f}:d={fo_d:.2f},"
        filters.append(f"{chain}{fi}{fo}format=yuv420p[vout]")
        return inputs, filters

    def curtain_overlay(self, inputs, filters, chain, dur, s0, side, half_dur):
        """M6 curtain transition: a deep-green panel with a gold leading
        edge sweeps across the frame, centred on the cut between two
        scenes (half the total duration in each scene). The panel's x is
        ONE continuous function of GLOBAL time (x = W - 2W*p, p = how
        far through the total duration), so the outgoing and incoming
        halves join seamlessly at the cut: at the cut the panel exactly
        covers the frame, gold stripe on the frame's left edge.
        side "out": this scene ends at the cut (boundary = s0 + dur).
        side "in":  this scene starts at the cut (boundary = s0).
        half_dur is half the total curtain duration (the other half is
        in the neighbouring scene)."""
        total = half_dur * 2.0
        boundary = (s0 + dur) if side == "out" else s0
        W = self.W
        if side == "out":
            w0, w1 = dur - half_dur, dur
        else:
            w0, w1 = 0.0, half_dur
        idx = len(inputs)
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i",
                       self.a("brand/curtain-panel.png")])
        # x = W - 2W * ((t_global - (boundary - total/2)) / total),
        # t_global = s0 + t (scene-local t). Evaluated per frame.
        x_expr = (f"{W}-2*{W}*((t+{s0:.2f}-({boundary:.2f}-{total / 2:.2f}))"
                  f"/{total:.2f})")
        tag = f"curtain_{side}"
        filters.append(f"{self.rgba(idx)}[{tag}]")
        filters.append(f"{chain}[{tag}]overlay=x='{x_expr}':y=0:"
                       f"enable='between(t,{w0:.2f},{w1:.2f})'[v_{tag}]")
        return inputs, filters, f"[v_{tag}]"

    # M5 particles_overlay REMOVED in M6: the two gold-dust layers are
    # pre-composed into assets/grid/grid-loop-particles.mp4 (baked
    # once, 13.7 s) instead of being composited per frame in every
    # grid-world scene render. Same drift, ~half the render cost.
    # The PNGs (assets/brand/particles-far.png / particles-near.png)
    # and lib/gen_particles.py are kept as the bake source.

    def scene2(self):
        """7.18-10.80: grid world BUILDS LIVE (2.2s) then the loop continues.
        M4 re-timing: the build clip is time-remapped to fit the plan
        window (2.2s at v4 scale); the grid loop takes the rest."""
        s0, s1 = self.SCENES[2]
        dur = s1 - s0
        wb_len = min(self.tt(2, 2.2), 2.2)
        wb_rate = 2.2 / wb_len if wb_len < 2.2 else 1.0
        inputs = [["-t", "2.2", "-i", self.a(self.media["world_build"])],
                  # M6: baked particle loop (particles pre-composed; the
                  # per-scene PNG overlays are gone)
                  ["-stream_loop", "-1", "-t", f"{dur - wb_len:.2f}", "-i",
                   self.a("grid/grid-loop-particles.mp4")]]
        f = [f"[0:v]setpts=PTS-STARTPTS,setpts=PTS*{wb_rate:.4f},"
             f"scale={self.W}:{self.H},format=yuv420p[wb]",
             f"[1:v]setpts=PTS-STARTPTS,scale={self.W}:{self.H},format=yuv420p[gl]",
             f"[wb][gl]concat=n=2:v=1:a=0[vbg]"]
        chain = "[vbg]"
        for line, idxs in (("cap4", [0, 1, 2, 3]), ("cap5", [0, 1, 2, 3])):
            pw, ph, px = self.pill_geom(line)
            py = self.s(1800) - ph
            ins, flt, chain = self.caption(line, idxs, s0, dur, chain, len(inputs),
                                           top=py + self.s(26), pill=None, pill_stages=True)
            inputs += ins
            f += flt
        # M7: finish() applies the declared "in" half (dip = fade in
        # from black over half the dip duration; no dip -> v4 behaviour)
        # + the v4 0.12 s fade-out.
        inputs, f = self.finish(chain, f, inputs, 2, dur, s0, fade_out=0.12)
        return inputs, f

    def slide_x(self, final, start, t0=0.0, dur=0.5):
        u = f"clip((t-{t0:.2f})/{dur:.2f},0,1)"
        return f"({final}+({start}-{final})*pow(1-{u},3)+{self.s(6)}*sin(t*0.6))"

    def scene3(self):
        """10.80-13.20: split cards slide in and meet with thud + gold spark."""
        s0, s1 = self.SCENES[3]
        dur = s1 - s0
        inputs, f, chain = self.grid_base(dur)
        cw, ch = self.s(544), self.s(674)
        page_x = self.slide_x(self.s(8), -cw, dur=self.tt(3, 0.5))
        web_x = self.slide_x(self.s(528), self.W, dur=self.tt(3, 0.5))
        card_y = self.s(520)
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/shadow.png")])
        f.append(f"{self.rgba(len(inputs) - 1)},fade=t=in:st=0:d=0.20:alpha=1[sh1]")
        f.append(f"{chain}[sh1]overlay=x='{page_x}+{self.s(272)}-{self.s(280)}':y={self.s(1190)}:enable='gte(t,0)'[v_sh1]")
        chain = "[v_sh1]"
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/shadow.png")])
        f.append(f"{self.rgba(len(inputs) - 1)},fade=t=in:st=0:d=0.20:alpha=1[sh2]")
        f.append(f"{chain}[sh2]overlay=x='{web_x}+{self.s(272)}-{self.s(280)}':y={self.s(1190)}:enable='gte(t,0)'[v_sh2]")
        chain = "[v_sh2]"
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["card_page"])])
        f.append(f"{self.rgba(len(inputs) - 1)}[cp]")
        f.append(f"{chain}[cp]overlay=x='{page_x}':y={card_y}[v_cp]")
        chain = "[v_cp]"
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["card_web"])])
        f.append(f"{self.rgba(len(inputs) - 1)}[cw]")
        f.append(f"{chain}[cw]overlay=x='{web_x}':y={card_y}[v_cw]")
        chain = "[v_cw]"
        dw, dh = self.img_size(self.a(self.media["card_demo"]))
        dw2, dh2 = self.s(int(dw * 1.2)), self.s(int(dh * 1.2))
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["card_demo"])])
        f.append(f"[{len(inputs) - 1}:v]format=rgba,scale={dw2}:{dh2}[demo]")
        f.append(f"{chain}[demo]overlay=x='{web_x}+{self.s(544)}-{dw2}-{self.s(12)}':y={card_y + self.s(12)}[v_demo]")
        chain = "[v_demo]"
        eb = self.ease_out_back(self.tt(3, 0.50), self.tt(3, 0.25))
        sp = self.s(240)
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a("brand/spark.png")])
        f.append(f"[{len(inputs) - 1}:v]format=rgba,"
                 f"scale=w='{sp}*max(0.01,({eb}))':h='{sp}*max(0.01,({eb}))':eval=frame,"
                 f"fade=t=in:st={self.tt(3, 0.50):.2f}:d=0.05:alpha=1,"
                 f"fade=t=out:st={self.tt(3, 0.75):.2f}:d=0.20:alpha=1[spk]")
        f.append(f"{chain}[spk]overlay=x='{self.s(540)}-w/2':y='{self.s(800)}-h/2':"
                 f"enable='between(t,{self.tt(3, 0.50):.2f},{self.tt(3, 0.95):.2f})'[v_spk]")
        chain = "[v_spk]"
        for line, idxs in (("cap6a", [0, 1, 2]), ("cap6b", [0, 1, 2])):
            pw, ph, px = self.pill_geom(line)
            py = self.s(1700) - ph
            ins, flt, chain = self.caption(line, idxs, s0, dur, chain, len(inputs),
                                           top=py + self.s(26), pill=None, pill_stages=True)
            inputs += ins
            f += flt
        # M7: finish() with fade_out=None — scene 3 ends with NO fade
        # in v4 (hard cut into scene 4). A declared "out" transition
        # still applies its effect; otherwise the ending is unchanged.
        inputs, f = self.finish(chain, f, inputs, 3, dur, s0, fade_out=None)
        return inputs, f

    def scene4(self):
        """13.20-14.62: full PAGE — 3 unanswered comments appear one by one."""
        s0, s1 = self.SCENES[4]
        dur = s1 - s0
        inputs = [["-loop", "1", "-framerate", str(self.FPS), "-t", f"{dur:.2f}",
                   "-i", self.a(self.media["fbmock_base"])]]
        f = [f"[0:v]setpts=PTS-STARTPTS,scale={self.W}:{self.H},format=yuv420p[vfb]"]
        chain = "[vfb]"
        for n, (T, y0) in enumerate(((self.tt(4, 0.15), self.s(860)),
                                     (self.tt(4, 0.55), self.s(1085)),
                                     (self.tt(4, 0.95), self.s(1305))), 1):
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i",
                           self.a(self.media["fbrow"][n - 1])])
            tag = f"row{n}"
            f.append(f"{self.rgba(len(inputs) - 1)},"
                     f"fade=t=in:st={T:.2f}:d=0.12:alpha=1[{tag}]")
            f.append(f"{chain}[{tag}]overlay="
                     f"x='{self.s(8)}*sin((t-{T:.2f})*50)*exp(-10*max(0,t-{T:.2f}))':y={y0}:"
                     f"enable='between(t,{T:.2f},{dur:.2f})'[v_{tag}]")
            chain = f"[v_{tag}]"
        pw, ph, px = self.pill_geom("cap6b")
        py = self.s(1700) - ph
        ins, flt, chain = self.caption("cap6b", [3, 4, 5], s0, dur, chain, len(inputs),
                                       top=py + self.s(26), pill=None, pill_stages=True)
        inputs += ins
        f += flt
        # M7: finish() applies the declared "in"/"out" halves + the v4
        # 0.12 s fade-out. No transition declared -> v4 behaviour.
        inputs, f = self.finish(chain, f, inputs, 4, dur, s0, fade_out=0.12)
        return inputs, f

    def demo_pill_overlay(self, inputs, filters, chain):
        """DEMO pill at y=210 — below the sticky header, never over its icons."""
        dw, dh = self.img_size(self.a(self.media["card_demo"]))
        dw2, dh2 = self.s(int(dw * 1.2)), self.s(int(dh * 1.2))
        idx = len(inputs)
        inputs.append(["-loop", "1", "-t", "10", "-i", self.a(self.media["card_demo"])])
        tag = f"demo{idx}"
        filters.append(f"[{idx}:v]format=rgba,scale={dw2}:{dh2}[{tag}]")
        filters.append(f"{chain}[{tag}]overlay=x={self.W - dw2 - self.s(20)}:y={self.s(210)}[v_{tag}]")
        return inputs, filters, f"[v_{tag}]"

    def scene5(self):
        """14.62-19.61: website scroll with speed ramp (1.5x then 0.75x) + tap.
        M4 re-timing: scroll trim points, tap length and ring time scale
        with the plan window. Trim ends are clamped to the source clip
        length (a plan window much longer than the v4 one needs a longer
        scroll source — the clamp is logged, never silent)."""
        s0, s1 = self.SCENES[5]
        dur = s1 - s0
        W, H = self.W, self.H
        scroll_src = self.a(self.media["seg_scroll"])
        scroll_dur = self.media_duration(scroll_src) or 99.0
        trim1 = self.tt(5, 1.2)
        trim2 = min(self.tt(5, 3.48), scroll_dur)
        if trim2 < self.tt(5, 3.48):
            print(f"RETIME  scene 5: scroll trim clamped {self.tt(5, 3.48):.2f}s -> "
                  f"{trim2:.2f}s (source is {scroll_dur:.2f}s)")
        tap_len = self.tt(5, 1.15)
        inputs = [["-t", "3.5", "-i", scroll_src],
                  ["-t", "3.5", "-i", scroll_src],
                  ["-ss", "0.36", "-t", f"{tap_len:.2f}", "-i", self.a(self.media["seg_tap"])]]
        f = [f"[0:v]trim=0:{trim1:.2f},setpts=PTS-STARTPTS,setpts=PTS/1.5,fps=30,scale={W}:{H},format=yuv420p[a1]",
             f"[1:v]trim={trim1:.2f}:{trim2:.2f},setpts=PTS-STARTPTS,setpts=PTS/0.75,fps=30,scale={W}:{H},format=yuv420p[a2]",
             f"[a1][a2]concat=n=2:v=1:a=0,"
             f"eq=saturation=1.08:contrast=1.03:brightness=0.01,setsar=1[scroll]",
             f"[2:v]setpts=PTS-STARTPTS,scale={W}:{H},"
             f"eq=saturation=1.08:contrast=1.03:brightness=0.01,setsar=1[tap]",
             f"[scroll][tap]concat=n=2:v=1:a=0[vscroll]"]
        chain = "[vscroll]"
        inputs, f, chain = self.demo_pill_overlay(inputs, f, chain)
        t_ring = self.tt(5, 4.28)
        inputs.append(["-framerate", "30", "-i", os.path.join(self.PA, "ring_anim", "%02d.png")])
        f.append(f"[{len(inputs) - 1}:v]setpts=PTS+{t_ring:.2f}/TB,scale={W}:{H},format=rgba[ring]")
        f.append(f"{chain}[ring]overlay=x={self.s(170)}:y={self.s(760)}:enable='between(t,{t_ring:.2f},{self.tt(5, 4.65):.2f})'[v_r]")
        chain = "[v_r]"
        for line, idxs, fout in (("cap7a", [0, 1, 2], self.tt(5, 0.98)),
                                 ("cap7b", [0, 1, 2, 3, 4, 5], self.tt(5, 3.56)),
                                 ("cap8", [0, 1, 2, 3], None)):
            pw, ph, px = self.pill_geom(line)
            py = self.s(1800) - ph
            ins, flt, chain = self.caption(line, idxs, s0, dur, chain, len(inputs),
                                           top=py + self.s(26),
                                           pill=(os.path.join(self.PA, f"pill-{line}.png"), px, py),
                                           pill_fade_out=fout)
            inputs += ins
            f += flt
        # M7: finish() applies the declared "in"/"out" halves + the v4
        # 0.12 s fade-out. No transition declared -> v4 behaviour.
        inputs, f = self.finish(chain, f, inputs, 5, dur, s0, fade_out=0.12)
        return inputs, f

    def scene6(self):
        """19.61-22.72: proof (COD card + reviews), DEMO pill at y=210.
        M4 re-timing: clip lengths scale with the plan window, clamped
        to the source lengths (logged if clamped)."""
        s0, s1 = self.SCENES[6]
        dur = s1 - s0
        W, H = self.W, self.H
        pa, pb = self.a(self.media["seg_proof_a"]), self.a(self.media["seg_proof_b"])
        da = min(self.tt(6, 1.50), self.media_duration(pa) or 99.0)
        db = min(self.tt(6, 1.61), self.media_duration(pb) or 99.0)
        if da < self.tt(6, 1.50) or db < self.tt(6, 1.61):
            print(f"RETIME  scene 6: proof clips clamped to {da:.2f}s + {db:.2f}s "
                  f"(sources are short for this window)")
        inputs = [["-t", f"{da:.2f}", "-i", pa],
                  ["-t", f"{db:.2f}", "-i", pb]]
        f = [f"[0:v]setpts=PTS-STARTPTS,scale={W}:{H},eq=saturation=1.08:contrast=1.03:brightness=0.01,setsar=1[a]",
             f"[1:v]setpts=PTS-STARTPTS,scale={W}:{H},eq=saturation=1.08:contrast=1.03:brightness=0.01,setsar=1[b]",
             f"[a][b]concat=n=2:v=1:a=0[vproof]"]
        chain = "[vproof]"
        inputs, f, chain = self.demo_pill_overlay(inputs, f, chain)
        pw, ph, px = self.pill_geom("cap9")
        py = self.s(1800) - ph
        ins, flt, chain = self.caption("cap9", [0, 1, 2, 3, 4, 5], s0, dur, chain, len(inputs),
                                       top=py + self.s(26),
                                       pill=(os.path.join(self.PA, "pill-cap9.png"), px, py))
        inputs += ins
        f += flt
        # M7: finish() applies the declared "out" half (the curtain's
        # first half, or zoom/flash/dip) + the v4 0.12 s fade-out.
        inputs, f = self.finish(chain, f, inputs, 6, dur, s0, fade_out=0.12)
        return inputs, f

    def scene7(self):
        """22.72-27.60: staged end card — logo reveal + gold line draws itself
        under the logo, brand lines word by word, CTA bounce, disclaimer + URL.
        M2: if project.json declares hf_scenes.7, the logo/glow/line/EP part
        comes from a HyperFrames render instead of the ffmpeg grid+logo
        choreography; the brand words, captions, CTA and disclaimer overlays
        stay exactly the same."""
        s0, s1 = self.SCENES[7]
        dur = s1 - s0
        W, H = self.W, self.H
        if 7 in self.hf_files:
            inputs = [["-t", f"{dur:.2f}", "-i", self.hf_files[7]]]
            f = [f"[0:v]setpts=PTS-STARTPTS,scale={W}:{H},format=yuv420p[vbg]"]
            chain = "[vbg]"
        else:
            inputs, f, chain = self.grid_base(dur)
            lw, lh = self.img_size(self.a(self.media["logo"]))
            lw, lh = self.s(lw), self.s(lh)
            lx, ly = (W - lw) // 2, self.s(400)
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["glow"])])
            f.append(f"{self.rgba(len(inputs) - 1)},"
                     f"fade=t=in:st=0:d=0.15:alpha=1,"
                     f"fade=t=out:st=0.70:d=0.50:alpha=1[glow]")
            f.append(f"{chain}[glow]overlay=x=0:y={self.s(140)}[v_glow]")
            chain = "[v_glow]"
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["logo"])])
            # M5 pro easing: the logo settle was a LINEAR zoom
            # (1.15 -> 1.00 over 12 frames) — now smoothstep, so it
            # decelerates into place instead of stopping dead.
            _lu = "clip(on/12,0,1)"
            _ls = f"({_lu}*{_lu}*(3-2*{_lu}))"
            f.append(f"[{len(inputs) - 1}:v]format=rgba,"
                     f"zoompan=z='1.15-0.15*{_ls}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                     f"s={lw}x{lh}:fps=30,setsar=1,"
                     f"fade=t=in:st=0:d=0.10:alpha=1[logo]")
            f.append(f"{chain}[logo]overlay=x={lx}:y={ly}[v_logo]")
            chain = "[v_logo]"
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["logo_line"])])
            # M5 pro easing: the gold line draw was LINEAR (clip(t/0.4))
            # — now smoothstep, so it draws fast then settles.
            _du = "clip(t/0.4,0,1)"
            _ds = f"({_du}*{_du}*(3-2*{_du}))"
            f.append(f"[{len(inputs) - 1}:v]format=rgba,"
                     f"scale=w='max(1,{self.s(460)}*{_ds})':h={self.s(8)}:eval=frame,"
                     f"fade=t=in:st=0:d=0.10:alpha=1[ll]")
            f.append(f"{chain}[ll]overlay=x='{self.s(540)}-w/2':y={self.s(620)}[v_ll]")
            chain = "[v_ll]"
            ew, eh = self.img_size(self.a(self.media["ep"]))
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["ep"])])
            f.append(f"{self.rgba(len(inputs) - 1)},fade=t=in:st=0:d=0.20:alpha=1[ep]")
            f.append(f"{chain}[ep]overlay=x={(W - self.s(ew)) // 2}:y={self.s(280)}[v_ep]")
            chain = "[v_ep]"
        for line, y in (("brand1", self.s(640)), ("brand2", self.s(740))):
            ws = [(idx, self.WORDS[line][idx][0] - s0, self.WORDS[line][idx][1] - s0)
                  for idx in range(len(self.WORDS[line]))]
            for idx, s_, e in ws:
                b = self.boxes[line]["words"][idx]
                win = os.path.join(self.PA, f"word-{line}-{idx}.png")
                inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", win])
                tag = f"w_{line}_{idx}"
                f.append(f"{self.rgba(len(inputs) - 1)},fade=t=in:st={max(0.0, s_):.2f}:d=0.10:alpha=1[{tag}]")
                y_expr = f"{y + b['y']}+{self.s(40)}*pow(max(0,1-(t-{s_:.2f})/0.18),3)"
                f.append(f"{chain}[{tag}]overlay=x={b['x']}:y='{y_expr}':"
                         f"enable='between(t,{s_:.2f},{dur:.2f})'[v_{tag}]")
                chain = f"[v_{tag}]"
        pw, ph, px = self.pill_geom("cap10")
        py = self.s(1060) - ph
        ins, flt, chain = self.caption("cap10", [0, 1, 2, 3, 4], s0, dur, chain, len(inputs),
                                       top=py + self.s(26),
                                       pill=(os.path.join(self.PA, "pill-cap10.png"), px, py),
                                       pill_fade_out=False, word_fade=False)
        inputs += ins
        f += flt
        bw2, bh2 = self.img_size(self.a(self.media["cta_btn"]))
        bw2, bh2 = self.s(bw2), self.s(bh2)
        bx, by = (W - bw2) // 2, self.s(1150)
        # M4 re-timing: the CTA bounce is frame-based in v4 (bounce at
        # frame 97, ~3.23s, over 17 frames). Scale those frame numbers
        # with the plan window so the bounce stays in the same relative
        # place; the fade-in time scales too.
        t_cta = self.tt(7, 1.72)
        bounce_start = int(round(self.tt(7, 3.23) * 30))
        bounce_dur = max(1, int(round(self.tt(7, 0.57) * 30)))
        inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["cta_btn"])])
        f.append(f"[{len(inputs) - 1}:v]format=rgba,"
                 f"zoompan=z='1+0.08*sin(3.14159*clip((on-{bounce_start})/{bounce_dur},0,1))':d=1:"
                 f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={bw2}x{bh2}:fps=30,setsar=1,"
                 f"fade=t=in:st={t_cta:.2f}:d=0.15:alpha=1[btn]")
        f.append(f"{chain}[btn]overlay=x={bx}:y={by}:enable='gte(t,{t_cta:.2f})'[v_btn]")
        chain = "[v_btn]"
        ins, flt, chain = self.caption("cap11", [0, 1, 2], s0, dur, chain, len(inputs),
                                       top=by + self.s(30), pill=None, word_fade=False)
        inputs += ins
        f += flt
        b = self.boxes["cap11"]["words"][2]
        for k, (fs, fe) in enumerate(((self.tt(7, 3.22), self.tt(7, 3.50)),
                                      (self.tt(7, 3.78), self.tt(7, 4.06)))):
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i",
                           os.path.join(self.PA, "word-cap11-2.png")])
            tag = f"flash{k}"
            f.append(f"{self.rgba(len(inputs) - 1)},"
                     f"fade=t=in:st={fs:.2f}:d=0.15:alpha=1,"
                     f"fade=t=out:st={fe:.2f}:d=0.15:alpha=1[{tag}]")
            f.append(f"{chain}[{tag}]overlay=x={b['x']}:y={by + self.s(30) + b['y']}:"
                     f"enable='between(t,{fs:.2f},{fe + 0.15:.2f})'[v_{tag}]")
            chain = f"[v_{tag}]"
        for line, y, fs in (("disc", self.s(1420), self.tt(7, 1.88)),
                            ("url", self.s(1490), self.tt(7, 2.08))):
            inputs.append(["-loop", "1", "-t", f"{dur:.2f}", "-i",
                           os.path.join(self.PA, f"line-{line}.png")])
            tag = f"f_{line}"
            f.append(f"{self.rgba(len(inputs) - 1)},fade=t=in:st={fs:.2f}:d=0.25:alpha=1[{tag}]")
            f.append(f"{chain}[{tag}]overlay=0:{y}[v_{tag}]")
            chain = f"[v_{tag}]"
        # M7: finish() applies the declared "in" half (the curtain's
        # second half, or zoom/flash/dip) + the v4 0.20 s fade-out.
        inputs, f = self.finish(chain, f, inputs, 7, dur, s0, fade_out=0.20)
        return inputs, f

    BUILDERS = None  # set after class definition (methods reference self)

    # ---------------- cache ----------------
    def _file_hash(self, path):
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    def _manifest(self):
        p = os.path.join(self.proj["_dir"], ".cache", "manifest.json")
        if os.path.exists(p):
            try:
                return json.load(open(p))
            except Exception:
                return {}
        return {}

    def _save_manifest(self, m):
        d = os.path.join(self.proj["_dir"], ".cache")
        os.makedirs(d, exist_ok=True)
        json.dump(m, open(os.path.join(d, "manifest.json"), "w"), indent=1)

    def scene_inputs(self, n):
        """Files whose content affects scene n (absolute paths)."""
        PA, A = self.PA, ASSETS
        def g(pattern):
            return sorted(glob.glob(os.path.join(PA, pattern)))
        common = [os.path.join(PA, "boxes.json")]
        if self.GRADE_LUT:
            common.append(self.GRADE_LUT)
        baked = os.path.join(A, "grid/grid-loop-particles.mp4")
        panel = os.path.join(A, "brand/curtain-panel.png")
        flash = os.path.join(A, "brand/flash-gold.png")
        # M7: transition assets for ANY scene that declares them — the
        # director may put a curtain/flash on any boundary now, not
        # just 6-7, so the cache must see the asset on that scene.
        def trans_assets(n):
            types = {v[0] for v in
                     self.TRANSITIONS.get(n, {}).values() if v}
            out = []
            if "curtain" in types:
                out.append(panel)
            if "flash" in types:
                out.append(flash)
            return out
        m = self.media
        table = {
            1: [self.a(m["flow_cut"]), os.path.join(A, "brand/hook-bubble.png"),
                os.path.join(A, "brand/burst-bubble.png"), os.path.join(A, "brand/scrim.png")]
               + [self.a(x) for x in m["bubble"]]
               + g("word-cap[123]-*.png") + g("pill-cap[123].png") + g("ubar-cap[123]-*.png"),
            2: [os.path.join(A, "grid/world-build.mp4"), baked]
               + g("pill-cap[45]-*.png") + g("word-cap[45]-*.png") + g("ubar-cap[45]-*.png"),
            3: [baked, os.path.join(A, "brand/shadow.png"),
                self.a(m["card_page"]), self.a(m["card_web"]),
                os.path.join(A, "brand/card-demo.png"), os.path.join(A, "brand/spark.png")]
               + g("word-cap6*.png") + g("pill-cap6*.png") + g("ubar-cap6*.png"),
            4: [self.a(m["fbmock_base"])] + [self.a(x) for x in m["fbrow"]]
               + g("word-cap6b-*.png") + g("pill-cap6b*.png") + g("ubar-cap6b-*.png"),
            5: [self.a(m["seg_scroll"]), self.a(m["seg_tap"]),
                os.path.join(A, "brand/card-demo.png")]
               + sorted(glob.glob(os.path.join(PA, "ring_anim", "*.png")))
               + g("word-cap[78]*.png") + g("pill-cap[78]*.png") + g("ubar-cap[78]*.png"),
            6: [self.a(m["seg_proof_a"]), self.a(m["seg_proof_b"]),
                os.path.join(A, "brand/card-demo.png")]
               + g("word-cap9-*.png") + g("pill-cap9.png") + g("ubar-cap9-*.png"),
            7: [baked, os.path.join(A, "brand/logo.png"),
                os.path.join(A, "brand/glow.png"), self.a(m["logo_line"]),
                os.path.join(A, "brand/ep.png"), os.path.join(A, "brand/cta-btn.png")]
               + g("word-brand*.png") + g("word-cap1[01]-*.png")
               + g("pill-cap10.png") + g("line-disc.png") + g("line-url.png")
               + ([self.hf_files[7]] if 7 in self.hf_files else []),
        }
        # M7: append the transition assets for this scene (curtain
        # panel / flash frame when declared on any of its boundaries).
        return [p for p in table[n] + trans_assets(n)
                if os.path.exists(p)] + common

    def scene_hash(self, n):
        h = hashlib.sha256()
        h.update(open(ENGINE_PATH, "rb").read())
        h.update(open(os.path.join(self.proj["_dir"], "project.json"), "rb").read())
        if "hf_scenes" in self.proj:
            h.update(open(os.path.join(STUDIO, "lib", "hf_scene.py"), "rb").read())
        h.update(f"{n}|{self.mode}".encode())
        for p in self.scene_inputs(n):
            h.update(p.encode())
            h.update(self._file_hash(p).encode())
        return h.hexdigest()

    # ---------------- render / concat / mix ----------------
    def render_scene(self, n, force=False):
        out = os.path.join(self.scene_dir, f"scene{n}.mp4")
        manifest = self._manifest()
        key = f"{n}:{self.mode}"
        h = self.scene_hash(n)
        if not force and manifest.get(key, {}).get("hash") == h and os.path.exists(out):
            return out, True, 0.0  # cache hit
        t0 = time.time()
        inputs, filters = self.BUILDERS[n](self)
        # M6 grade: one consistent cinematic grade across ALL scenes —
        # the WorkGent LUT applied as the LAST video step of every scene
        # (after fades: black stays black, so dip/fade-to-black still
        # reaches true black). project.json "grade": "workgent".
        # (Tried once in concat_scenes() as a single finishing pass:
        # scenes got 40-60% faster, but the extra full-video re-encode
        # cost ~35 s and the total was WORSE — 128.5 s vs 110.7/120.3 s
        # per-scene. Reverted. M7 idea: bake the LUT into the
        # intermediate encodes, or a 16^3 LUT.)
        map_label = "[vout]"
        if self.GRADE_LUT:
            filters.append(f"[vout]lut3d=file={self.GRADE_LUT}[voutg]")
            map_label = "[voutg]"
        preset = "veryfast" if self.mode == "final" else "ultrafast"
        crf = "18" if self.mode == "final" else "28"
        cmd = ["ffmpeg", "-v", "error", "-y", "-threads", str(self.threads)]
        for inp in inputs:
            cmd += inp
        cmd += ["-filter_complex", ";".join(filters),
                "-map", map_label, "-t", f"{self.SCENES[n][1] - self.SCENES[n][0]:.2f}",
                "-r", str(self.FPS), "-c:v", "libx264", "-preset", preset,
                "-crf", crf, "-pix_fmt", "yuv420p", "-an", out]
        self.run(cmd)
        dt = time.time() - t0
        manifest[key] = {"hash": h, "file": out, "seconds": round(dt, 1)}
        self._save_manifest(manifest)
        return out, False, dt

    def render_all_scenes(self, only=None, force=False, workers=2):
        only = only or [1, 2, 3, 4, 5, 6, 7]
        results = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(self.render_scene, n, force): n for n in only}
            for fut in concurrent.futures.as_completed(futs):
                n = futs[fut]
                results[n] = fut.result()
        return results

    def concat_scenes(self):
        outs = [os.path.join(self.scene_dir, f"scene{n}.mp4") for n in range(1, 8)]
        cpath = os.path.join(self.OUT, f"concat-{self.mode}.txt")
        with open(cpath, "w") as fh:
            for o in outs:
                fh.write(f"file '{o}'\n")
        out = os.path.join(self.OUT, f"video_novoice-{self.mode}.mp4")
        self.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
                  "-i", cpath, "-c", "copy", out])
        return out

    def mix_audio(self, video):
        """M6 multi-track mix (lib/audio.py): narration + SFX + room-tone
        ambience as separate tracks, the SFX/ambience bed ducked by a
        sidechain compressor keyed on the narration, so the voice is
        never drowned. Returns (final_mp4, audio_report). No music —
        SFX only, per the style file."""
        sys.path.insert(0, os.path.join(STUDIO, "lib"))
        import audio as _audio
        sfx_dir = os.path.join(ASSETS, "sfx")
        thud = os.path.join(self.OUT, "sfx-thud.wav")
        self.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                  "-i", "sine=frequency=70:duration=0.30",
                  "-af", "volume=0.9,afade=t=out:st=0.10:d=0.20", thud])
        events = []
        for fname, d, v in self.proj["sfx_events"]:
            src = thud if fname == "sfx-thud.wav" else os.path.join(sfx_dir, fname)
            events.append((src, d, v))
        narr = os.path.join(self.proj["_dir"], self.proj["narration"])
        out = os.path.join(self.OUT, f"{self.proj['name']}-{self.mode}.mp4")
        return _audio.build_mix(video, narr, events, sfx_dir, thud,
                                self.TOTAL, self.OFFSET, out, self.OUT)

    def build_hf_scenes(self, force=False):
        """Render any HyperFrames scenes declared in project.json ("hf_scenes").
        Cached: a scene is re-rendered only when its spec or hf_scene.py
        changed (spec hash in a sidecar .json). Slow (~2-3 min per scene on
        this VM) — the cache is what keeps re-renders fast."""
        specs = self.proj.get("hf_scenes", {})
        if not specs:
            return {}
        sys.path.insert(0, os.path.join(STUDIO, "lib"))
        import hf_scene
        hf_dir = os.path.join(self.OUT, "scenes", "hf")
        os.makedirs(hf_dir, exist_ok=True)
        out = {}
        hf_py = os.path.join(STUDIO, "lib", "hf_scene.py")
        for n, spec in specs.items():
            n = int(n)
            target = os.path.join(hf_dir, f"scene{n}.mp4")
            sidecar = os.path.join(hf_dir, f"scene{n}.json")
            h = hashlib.sha256()
            h.update(json.dumps(spec, sort_keys=True).encode())
            h.update(open(hf_py, "rb").read())
            h.update(f"{n}|{self.mode}".encode())
            digest = h.hexdigest()
            if not force and os.path.exists(target) and os.path.exists(sidecar):
                try:
                    if json.load(open(sidecar)).get("hash") == digest:
                        out[n] = target
                        print(f"HF SCENE {n}: cached {target}")
                        continue
                except Exception:
                    pass
            dur = self.SCENES[n][1] - self.SCENES[n][0]
            print(f"HF SCENE {n}: rendering {spec.get('type', 'endcard')} "
                  f"({dur:.2f}s) via HyperFrames ...")
            rep = hf_scene.render(spec.get("type", "endcard"), target,
                                  duration=dur,
                                  kicker=spec.get("kicker", "WorkGent"),
                                  title=spec.get("title", "Websites<br />That Sell"),
                                  caption=spec.get("caption", ""),
                                  name=f"{self.proj['name']}-scene{n}")
            json.dump({"hash": digest, "spec": spec, "report": rep},
                      open(sidecar, "w"), indent=1)
            print(f"HF SCENE {n}: done in {rep['render_seconds']}s -> {target}")
            out[n] = target
        self.hf_files = out
        return out

    def build_all(self, only=None, force=False, noaudio=False, workers=2):
        """Render scenes (parallel + cached) -> concat -> mix audio.
        Returns (final_mp4_or_novoice, timings dict)."""
        t0 = time.time()
        self.build_hf_scenes(force=force)
        scales = {n: round(s, 3) for n, s in self.TSCALE.items()}
        if any(abs(s - 1.0) > 0.001 for s in scales.values()):
            print(f"RETIME  plan windows active — scene time scales: {scales}")
        results = self.render_all_scenes(only=only, force=force, workers=workers)
        timings = {"scenes": {str(n): {"cached": c, "seconds": round(dt, 1)}
                              for n, (_, c, dt) in results.items()}}
        if set(only or [1, 2, 3, 4, 5, 6, 7]) == {1, 2, 3, 4, 5, 6, 7}:
            vid = self.concat_scenes()
            if noaudio:
                out = vid
            else:
                out, audio_report = self.mix_audio(vid)
                timings["audio"] = audio_report
        else:
            out = None
        timings["total_seconds"] = round(time.time() - t0, 1)
        timings["output"] = out
        return out, timings


Engine.BUILDERS = {1: Engine.scene1, 2: Engine.scene2, 3: Engine.scene3,
                   4: Engine.scene4, 5: Engine.scene5, 6: Engine.scene6,
                   7: Engine.scene7}
