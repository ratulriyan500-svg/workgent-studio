#!/usr/bin/env python3
"""Reel 2 engine — WorkGent Reel 2 "ভয় দেখাচ্ছে / ৩ সেকেন্ড ট্রাস্ট টেস্ট".

Subclasses the studio Engine (lib/engine.py) and overrides all 7 scene
builders with the Reel 2 choreography. The v4 engine's scene methods do
NOT fit this reel (no Flow clip, no demo site, no grid world, no CTA),
so every scene is built from scratch here. Reuses the engine's proven
systems: caption() (kinetic pills + gold underline), pill_geom(),
rgba()/s()/tt() helpers, scene cache, concat_scenes(), mix_audio()
(narration + SFX + ducked ambience, loudnorm I=-16), grade LUT.

Every scene's base is its own designed world (night/inbox world, NOT a
flat colour or reused grid): scene 1 phone + hesitating finger, scene 2
night packing table -> morning, scene 3 profit-drop cards, scene 4
split-screen two worlds, scene 5 dark phone scroll, scene 6 mock chat +
timer, scene 7 halo end-card stage. Foreground changes every 2-4 s.

Choreography times below are ABSOLUTE scene-local seconds (plan-window
time) — NOT v4-relative, so tt() is deliberately not used here.
Caption word times come from project.json (Whisper on the FINAL
narration audio) and are narration-driven, as in v4.

Usage:
  python3 lib/reel2_engine.py --project projects/reel2-trust-test [--mode draft|final] [--only 1,3] [--force] [--noaudio]
"""
import argparse
import glob
import hashlib
import os
import sys

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))
from engine import Engine, ENGINE_PATH  # noqa: E402

REEL2_PATH = os.path.abspath(__file__)


class Reel2Engine(Engine):
    # ---- helpers ----
    def _zoom(self, idx, dur, z1, cx=0.5, cy=0.5, t0=0.0, zdur=None, extra=""):
        """Slow push-in on a full-frame base image (input idx).
        Returns the filter string (tag [z{idx}]). z: 1.00 -> z1, smoothstep
        over [t0, t0+zdur]. Crop centre drifts from (0.5, 0.5) to (cx, cy).
        `extra` (e.g. a fade) is appended before the output tag."""
        if zdur is None:
            zdur = max(0.1, dur - t0)
        u = self.ease_u(t0, zdur)
        sm = self.smooth(u)
        z = f"(1+({z1:.3f}-1)*({sm}))"
        W, H = self.W, self.H
        return (f"{self.rgba(idx)},"
                f"scale=w='{W}*({z})':h='{H}*({z})':eval=frame,"
                f"crop={W}:{H}:x='(iw-{W})*(0.5+({cx:.2f}-0.5)*({sm}))':"
                f"y='(ih-{H})*(0.5+({cy:.2f}-0.5)*({sm}))'{extra}[z{idx}]")

    def _captions(self, lines, s0, dur, chain, inputs, f, slam=None):
        """Add the kinetic caption pills for `lines` (list of caption
        names). slam: {line: word_idx} for the gold-word slam pop."""
        slam = slam or {}
        for line in lines:
            n = len(self.proj["captions"][line]["words"])
            pw, ph, px = self.pill_geom(line)
            py = self.s(1800) - ph
            ins, flt, chain = self.caption(
                line, list(range(n)), s0, dur, chain, len(inputs),
                top=py + self.s(26),
                pill=(os.path.join(self.PA, f"pill-{line}.png"), px, py),
                slam_idx=slam.get(line), arc=True)
            inputs += ins
            f += flt
        return chain

    def _fadeout(self, chain, dur, d=0.10):
        return f"{chain}fade=t=out:st={dur - d:.2f}:d={d:.2f},format=yuv420p[vout]"

    # ---------------- scene 1: hook — phone + hesitating finger ----------------
    def scene1(self):
        s0, s1 = self.SCENES[1]
        dur = s1 - s0
        W, H = self.W, self.H
        inputs = [
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s1_phone"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s1_finger"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "ring.png")],
        ]
        f = [self._zoom(0, dur, 1.03)]
        chain = "[z0]"
        # --- finger: approach the মেসেজ button (tip at 404,915), hesitate,
        # --- retreat to BACK (tip at 304,427), tap at 4.30 (click SFX).
        # PNG is 110x270, fingertip at local (55,30): hover pos = (349,885),
        # back pos = (249,397).
        fx0, fy0 = self.s(349), self.s(885)   # hover over মেসেজ
        fx1, fy1 = self.s(249), self.s(397)   # BACK button
        u1 = self.ease_u(0.6, 1.2)
        s1e = self.smooth(u1)
        u2 = self.ease_u(3.4, 0.9)
        s2e = self.smooth(u2)
        wig_gate = f"clip((t-1.8)/0.1,0,1)"
        wig = (f"{self.s(10)}*sin((t-1.8)*10)*exp(-1.0*max(0,t-1.8))"
               f"*({wig_gate})*(1-({s2e}))")
        u3 = self.ease_u(4.3, 0.2)
        dip = f"{self.s(14)}*sin(3.14159*({u3}))"
        x_expr = f"{fx0}+({fx1}-{fx0})*({s2e})+({wig})"
        y_expr = (f"{self.s(765)}+({fy0}-{self.s(765)})*({s1e})"
                  f"+({fy1}-{fy0})*({s2e})+({dip})")
        f.append(f"{self.rgba(1)},"
                 f"fade=t=in:st=0.60:d=0.15:alpha=1,"
                 f"fade=t=out:st=4.50:d=0.20:alpha=1[fing]")
        f.append(f"{chain}[fing]overlay=x='{x_expr}':y='{y_expr}':"
                 f"enable='between(t,0.60,4.70)'[v_fing]")
        chain = "[v_fing]"
        # --- ring pulse on the BACK button at the tap (4.30)
        rx, ry = self.s(304 - 110), self.s(427 - 110)
        uz = self.ease_u(4.3, 0.3)
        rz = f"(0.5+0.6*({uz}))"
        f.append(f"{self.rgba(2)},"
                 f"scale=w='{self.s(220)}*({rz})':h='{self.s(220)}*({rz})':eval=frame,"
                 f"fade=t=out:st=4.60:d=0.25:alpha=1[ring]")
        f.append(f"{chain}[ring]overlay=x='{rx}+({self.s(220)}-{self.s(220)}*({rz}))/2':"
                 f"y='{ry}+({self.s(220)}-{self.s(220)}*({rz}))/2':"
                 f"enable='between(t,4.30,4.85)'[v_ring]")
        chain = "[v_ring]"
        chain = self._captions(["cap1", "cap2", "cap3"], s0, dur, chain,
                               inputs, f, slam={"cap2": 0})
        f.append(self._fadeout(chain, dur))
        return inputs, f

    # ---------------- scene 2: night packing -> morning message ----------------
    def scene2(self):
        s0, s1 = self.SCENES[2]
        dur = s1 - s0
        inputs = [
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s2_night"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s2_morning"])],
        ]
        f = [self._zoom(0, dur, 1.02)]
        chain = "[z0]"
        # morning crossfades in 2.20-2.70 (ding at 3.40), then the camera
        # pushes in toward the phone (bottom-right) 2.70 -> end.
        f.append(self._zoom(1, dur, 1.10, cx=0.78, cy=0.58, t0=2.7,
                            extra=",fade=t=in:st=2.2:d=0.5:alpha=1"))
        f.append(f"{chain}[z1]overlay=0:0:enable='gte(t,2.2)'[v_morn]")
        chain = "[v_morn]"
        chain = self._captions(["cap4", "cap5", "cap6", "cap7", "cap8", "cap9"],
                               s0, dur, chain, inputs, f, slam={"cap9": 0})
        f.append(self._fadeout(chain, dur))
        return inputs, f

    # ---------------- scene 3: profit drop — SILENT visual beat ----------------
    def scene3(self):
        s0, s1 = self.SCENES[3]
        dur = s1 - s0
        inputs = [
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s3_world"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s3_order"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s3_profit200"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s3_profit0"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s3_msg"])],
        ]
        f = [self._zoom(0, dur, 1.02)]
        chain = "[z0]"
        # order card pops in (ding 0.40), holds, out at 0.75
        cx, cy, cw, ch = self.s(90), self.s(620), self.s(900), self.s(440)
        eb = self.ease_out_back(0.05, 0.30)
        z = f"(0.8+0.2*({eb}))"
        f.append(f"{self.rgba(1)},"
                 f"scale=w='{cw}*({z})':h='{ch}*({z})':eval=frame,"
                 f"fade=t=in:st=0.05:d=0.10:alpha=1,"
                 f"fade=t=out:st=0.75:d=0.10:alpha=1[ord]")
        f.append(f"{chain}[ord]overlay=x='{cx}+({cw}-{cw}*({z}))/2':"
                 f"y='{cy}+({ch}-{ch}*({z}))/2':"
                 f"enable='between(t,0.05,0.85)'[v_ord]")
        chain = "[v_ord]"
        # profit ৳২০০ crossfades in 0.65-0.80, out 1.05-1.15
        f.append(f"{self.rgba(2)},"
                 f"fade=t=in:st=0.65:d=0.15:alpha=1,"
                 f"fade=t=out:st=1.05:d=0.10:alpha=1[p200]")
        f.append(f"{chain}[p200]overlay=x={cx}:y={cy}:"
                 f"enable='between(t,0.65,1.15)'[v_p200]")
        chain = "[v_p200]"
        # profit ৳০ drops in with the thud (1.15) — small downward settle
        uy = self.ease_u(1.15, 0.25)
        y0 = f"{cy}-{self.s(20)}*(1-({self.smooth(uy)}))"
        f.append(f"{self.rgba(3)},"
                 f"fade=t=in:st=1.15:d=0.10:alpha=1,"
                 f"fade=t=out:st=1.50:d=0.10:alpha=1[p0]")
        f.append(f"{chain}[p0]overlay=x={cx}:y='{y0}':"
                 f"enable='between(t,1.15,1.60)'[v_p0]")
        chain = "[v_p0]"
        # new message slides up from the bottom 1.50-1.75
        mx = self.s((1080 - 324) // 2)
        um = self.ease_u(1.50, 0.25)
        my = f"{self.s(1350)}+({self.s(1150)}-{self.s(1350)})*({self.smooth(um)})"
        f.append(f"{self.rgba(4)},fade=t=in:st=1.50:d=0.12:alpha=1[msg]")
        f.append(f"{chain}[msg]overlay=x={mx}:y='{my}':"
                 f"enable='between(t,1.50,{dur:.2f})'[v_msg]")
        chain = "[v_msg]"
        f.append(self._fadeout(chain, dur))
        return inputs, f

    # ---------------- scene 4: split screen + 1 s freeze ----------------
    def scene4(self):
        s0, s1 = self.SCENES[4]
        dur = s1 - s0
        W, H = self.W, self.H
        inputs = [
            ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"color=c=black:s={W}x{H}:r=30"],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s4_left"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s4_right"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "divider.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "ring.png")],
        ]
        f = [f"[0:v]setpts=PTS-STARTPTS,format=yuv420p[vbg]"]
        chain = "[vbg]"
        # left half slides in from the left (0-0.5), right from the right (0.2-0.7)
        for idx, tag, t0, x0, x1 in ((1, "left", 0.0, self.s(-540), 0),
                                     (2, "right", 0.2, self.s(1080), self.s(540))):
            u = self.ease_u(t0, 0.5)
            xe = f"{x0}+({x1}-{x0})*({self.smooth(u)})"
            f.append(f"{self.rgba(idx)}[{tag}]")
            f.append(f"{chain}[{tag}]overlay=x='{xe}':y=0:"
                     f"enable='gte(t,{t0:.2f})'[v_{tag}]")
            chain = f"[v_{tag}]"
        # gold divider fades in at the seam
        f.append(f"{self.rgba(3)},fade=t=in:st=0.7:d=0.2:alpha=1[div]")
        f.append(f"{chain}[div]overlay=x={self.s(535)}:y=0:"
                 f"enable='gte(t,0.7)'[v_div]")
        chain = "[v_div]"
        # ring pulse on the right-side order card at the ding (4.20)
        rx, ry = self.s(810 - 110), self.s(700 - 110)
        uz = self.ease_u(4.20, 0.3)
        rz = f"(0.6+0.4*({uz}))"
        f.append(f"{self.rgba(4)},"
                 f"scale=w='{self.s(220)}*({rz})':h='{self.s(220)}*({rz})':eval=frame,"
                 f"fade=t=out:st=4.50:d=0.25:alpha=1[ring]")
        f.append(f"{chain}[ring]overlay=x='{rx}+({self.s(220)}-{self.s(220)}*({rz}))/2':"
                 f"y='{ry}+({self.s(220)}-{self.s(220)}*({rz}))/2':"
                 f"enable='between(t,4.20,4.75)'[v_ring]")
        chain = "[v_ring]"
        # FREEZE: nothing moves between local 4.58-5.40 (the inserted 0.9 s
        # silence) — cap13 ends 4.58, cap14 starts 5.40. By construction.
        chain = self._captions(["cap10", "cap11", "cap12", "cap13", "cap14", "cap15"],
                               s0, dur, chain, inputs, f)
        f.append(self._fadeout(chain, dur))
        return inputs, f

    # ---------------- scene 5: dark phone scroll — messy page, BACK tap ----------------
    def scene5(self):
        s0, s1 = self.SCENES[5]
        dur = s1 - s0
        W, H = self.W, self.H
        inputs = [
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s3_world"])],
            ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"color=c=black:s={W}x{H}:r=30"],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s5_page"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "phone-frame-s5.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s1_finger"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "ring.png")],
        ]
        f = [self._zoom(0, dur, 1.02)]
        chain = "[z0]"
        # darken the world — only the phone light stays bright
        f.append(f"[1:v]format=rgba,colorchannelmixer=aa=0.30[dim]")
        f.append(f"{chain}[dim]overlay=0:0[v_dim]")
        chain = "[v_dim]"
        # scrolling page: scaled to the screen width, cropped to the screen
        # rect; the crop window slides down 0 -> 400 px over 1.0-7.0 s.
        sw, sh, scr_w, scr_h = self.s(592), self.s(1672), self.s(592), self.s(1212)
        scroll_max = self.s(400)
        u = self.ease_u(1.0, 6.0)
        scroll = f"{scroll_max}*({self.smooth(u)})"
        f.append(f"[2:v]format=rgba,scale={sw}:{sh},"
                 f"crop={scr_w}:{scr_h}:0:'{scroll}'[page]")
        # phone shake at the BACK tap (10.10): a 0.4 s damped shiver
        shake = (f"{self.s(4)}*sin((t-10.10)*40)*exp(-8*max(0,t-10.10))"
                 f"*clip((t-10.10)/0.05,0,1)")
        px, py = self.s(244), self.s(344)
        f.append(f"{chain}[page]overlay=x='{px}+({shake})':y={py}[v_page]")
        chain = "[v_page]"
        # phone bezel + sticky top bar + back chevron (on top of the page)
        f.append(f"{self.rgba(3)}[frame]")
        f.append(f"{chain}[frame]overlay=x='({shake})':y=0[v_frame]")
        chain = "[v_frame]"
        # finger drags down the screen as the page scrolls (1.0-7.0), lifts
        ffx = self.s(485)
        ffy = f"{self.s(950 - 30)}+{self.s(300)}*({self.smooth(u)})"
        f.append(f"{self.rgba(4)},"
                 f"fade=t=in:st=0.80:d=0.20:alpha=1,"
                 f"fade=t=out:st=7.20:d=0.30:alpha=1[fing]")
        f.append(f"{chain}[fing]overlay=x={ffx}:y='{ffy}':"
                 f"enable='between(t,0.80,7.50)'[v_fing]")
        chain = "[v_fing]"
        # ring pulse on the back button at the tap (10.10, click SFX)
        rx, ry = self.s(302 - 110), self.s(384 - 110)
        uz = self.ease_u(10.10, 0.3)
        rz = f"(0.6+0.45*({uz}))"
        f.append(f"{self.rgba(5)},"
                 f"scale=w='{self.s(220)}*({rz})':h='{self.s(220)}*({rz})':eval=frame,"
                 f"fade=t=out:st=10.40:d=0.25:alpha=1[ring]")
        f.append(f"{chain}[ring]overlay=x='{rx}+({self.s(220)}-{self.s(220)}*({rz}))/2':"
                 f"y='{ry}+({self.s(220)}-{self.s(220)}*({rz}))/2':"
                 f"enable='between(t,10.10,10.65)'[v_ring]")
        chain = "[v_ring]"
        chain = self._captions(["cap16", "cap17", "cap18", "cap19", "cap20",
                                "cap21", "cap22", "cap23", "cap24"],
                               s0, dur, chain, inputs, f, slam={"cap23": 0})
        f.append(self._fadeout(chain, dur))
        return inputs, f

    # ---------------- scene 6: mock chat + 3-2-1 timer ----------------
    def scene6(self):
        s0, s1 = self.SCENES[6]
        dur = s1 - s0
        inputs = [
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s6_chat0"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s6_chat1"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s6_chat2"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["timer_3"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["timer_2"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["timer_1"])],
        ]
        f = [self._zoom(0, dur, 1.02)]
        chain = "[z0]"
        # my message appears (2.00), friend's reply with the ding (6.50)
        f.append(f"{self.rgba(1)},fade=t=in:st=2.00:d=0.20:alpha=1,"
                 f"fade=t=out:st=6.50:d=0.15:alpha=1[c1]")
        f.append(f"{chain}[c1]overlay=0:0:enable='between(t,2.00,6.65)'[v_c1]")
        chain = "[v_c1]"
        f.append(f"{self.rgba(2)},fade=t=in:st=6.50:d=0.20:alpha=1[c2]")
        f.append(f"{chain}[c2]overlay=0:0:enable='gte(t,6.50)'[v_c2]")
        chain = "[v_c2]"
        # 3-2-1 timer, top-right corner, one second each (3.80 / 4.80 / 5.80)
        tx, ty, ts = self.s(790), self.s(370), self.s(192)
        for n, (idx, t0) in enumerate(((3, 3.8), (4, 4.8), (5, 5.8)), 3):
            eb = self.ease_out_back(t0, 0.25)
            z = f"(0.7+0.3*({eb}))"
            tag = f"tm{n}"
            f.append(f"{self.rgba(idx)},"
                     f"scale=w='{ts}*({z})':h='{ts}*({z})':eval=frame,"
                     f"fade=t=in:st={t0:.2f}:d=0.08:alpha=1,"
                     f"fade=t=out:st={t0 + 0.85:.2f}:d=0.15:alpha=1[{tag}]")
            f.append(f"{chain}[{tag}]overlay="
                     f"x='{tx}+({ts}-{ts}*({z}))/2':"
                     f"y='{ty}+({ts}-{ts}*({z}))/2':"
                     f"enable='between(t,{t0:.2f},{t0 + 1.0:.2f})'[v_{tag}]")
            chain = f"[v_{tag}]"
        chain = self._captions(["cap25", "cap26", "cap27", "cap28", "cap29",
                                "cap30", "cap31", "cap32"],
                               s0, dur, chain, inputs, f, slam={"cap28": 0, "cap30": 0})
        f.append(self._fadeout(chain, dur))
        return inputs, f

    # ---------------- scene 7: halo end card — logo + tagline + save/share ----------------
    def scene7(self):
        s0, s1 = self.SCENES[7]
        dur = s1 - s0
        inputs = [
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["s7_world"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["glow"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", self.a(self.media["logo"])],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "line-tagline.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "icon-save.png")],
            ["-loop", "1", "-t", f"{dur:.2f}", "-i", os.path.join(self.PA, "icon-share.png")],
        ]
        f = [self._zoom(0, dur, 1.02)]
        chain = "[z0]"
        # glow behind the logo
        f.append(f"{self.rgba(1)},"
                 f"fade=t=in:st=0:d=0.30:alpha=1,"
                 f"fade=t=out:st=0.70:d=0.50:alpha=1[glow]")
        f.append(f"{chain}[glow]overlay=x=0:y={self.s(140)}[v_glow]")
        chain = "[v_glow]"
        # logo scales up into the halo (ding 0.70)
        lw, lh = self.s(480), self.s(136)
        lx, ly = self.s((1080 - 480) // 2), self.s(492)
        eb = self.ease_out_back(0.2, 0.5)
        z = f"(0.85+0.15*({eb}))"
        f.append(f"{self.rgba(2)},"
                 f"scale=w='{lw}*({z})':h='{lh}*({z})':eval=frame,"
                 f"fade=t=in:st=0.20:d=0.10:alpha=1[logo]")
        f.append(f"{chain}[logo]overlay=x='{lx}+({lw}-{lw}*({z}))/2':"
                 f"y='{ly}+({lh}-{lh}*({z}))/2':"
                 f"enable='gte(t,0.20)'[v_logo]")
        chain = "[v_logo]"
        # tagline fades in under the logo
        tlw, tlh = self.img_size(os.path.join(self.PA, "line-tagline.png"))
        tlw, tlh = self.s(tlw), self.s(tlh)
        tx, ty = (self.W - tlw) // 2, self.s(950)
        f.append(f"{self.rgba(3)},fade=t=in:st=1.20:d=0.30:alpha=1[tag]")
        f.append(f"{chain}[tag]overlay=x={tx}:y={ty}:enable='gte(t,1.20)'[v_tag]")
        chain = "[v_tag]"
        # save + share icons, soft pulse on the stage glow
        for idx, tag, ix in ((4, "save", self.s(370)), (5, "share", self.s(560))):
            iw, ih = self.img_size(os.path.join(
                self.PA, f"icon-{tag}.png"))
            iw, ih = self.s(iw), self.s(ih)
            iy = self.s(1140)
            pz = f"(1+0.05*sin((t-1.5)*5.24)*clip((t-1.5)/0.2,0,1))"
            f.append(f"{self.rgba(idx)},"
                     f"scale=w='{iw}*({pz})':h='{ih}*({pz})':eval=frame,"
                     f"fade=t=in:st=1.50:d=0.20:alpha=1[{tag}]")
            f.append(f"{chain}[{tag}]overlay="
                     f"x='{ix}+({iw}-{iw}*({pz}))/2':"
                     f"y='{iy}+({ih}-{ih}*({pz}))/2':"
                     f"enable='gte(t,1.50)'[v_{tag}]")
            chain = f"[v_{tag}]"
        chain = self._captions(["cap33", "cap34", "cap35", "cap36", "cap37"],
                               s0, dur, chain, inputs, f)
        f.append(self._fadeout(chain, dur, d=0.30))
        return inputs, f

    # ---------------- cache: reel2 inputs + hash (engine.py's hash only
    # covers engine.py — a reel2_engine.py change must invalidate too) ----
    def scene_inputs(self, n):
        PA = self.PA
        def g(pat):
            return sorted(glob.glob(os.path.join(PA, pat)))
        common = [os.path.join(PA, "boxes.json")]
        if self.GRADE_LUT:
            common.append(self.GRADE_LUT)
        m = self.media
        table = {
            1: [self.a(m["s1_phone"]), self.a(m["s1_finger"]),
                os.path.join(PA, "ring.png")]
               + g("word-cap[123]-*.png") + g("pill-cap[123].png")
               + g("ubar-cap[123]-*.png"),
            2: [self.a(m["s2_night"]), self.a(m["s2_morning"])]
               + g("word-cap[4-9]-*.png") + g("pill-cap[4-9].png")
               + g("ubar-cap[4-9]-*.png"),
            3: [self.a(m["s3_world"]), self.a(m["s3_order"]),
                self.a(m["s3_profit200"]), self.a(m["s3_profit0"]),
                self.a(m["s3_msg"])],
            4: [self.a(m["s4_left"]), self.a(m["s4_right"]),
                os.path.join(PA, "divider.png"), os.path.join(PA, "ring.png")]
               + g("word-cap1[0-5]-*.png") + g("pill-cap1[0-5].png")
               + g("ubar-cap1[0-5]-*.png"),
            5: [self.a(m["s3_world"]), self.a(m["s5_page"]),
                os.path.join(PA, "phone-frame-s5.png"),
                self.a(m["s1_finger"]), os.path.join(PA, "ring.png")]
               + g("word-cap1[6-9]-*.png") + g("word-cap2[0-4]-*.png")
               + g("pill-cap1[6-9].png") + g("pill-cap2[0-4].png")
               + g("ubar-cap1[6-9]-*.png") + g("ubar-cap2[0-4]-*.png"),
            6: [self.a(m["s6_chat0"]), self.a(m["s6_chat1"]), self.a(m["s6_chat2"]),
                self.a(m["timer_3"]), self.a(m["timer_2"]), self.a(m["timer_1"])]
               + g("word-cap2[5-9]-*.png") + g("word-cap3[0-2]-*.png")
               + g("pill-cap2[5-9].png") + g("pill-cap3[0-2].png")
               + g("ubar-cap2[5-9]-*.png") + g("ubar-cap3[0-2]-*.png"),
            7: [self.a(m["s7_world"]), self.a(m["glow"]), self.a(m["logo"]),
                os.path.join(PA, "line-tagline.png"),
                os.path.join(PA, "icon-save.png"), os.path.join(PA, "icon-share.png")]
               + g("word-cap3[3-7]-*.png") + g("pill-cap3[3-7].png")
               + g("ubar-cap3[3-7]-*.png"),
        }
        return [p for p in table[n] if os.path.exists(p)] + common

    def scene_hash(self, n):
        h = hashlib.sha256()
        h.update(open(REEL2_PATH, "rb").read())
        h.update(open(ENGINE_PATH, "rb").read())
        h.update(open(os.path.join(self.proj["_dir"], "project.json"), "rb").read())
        h.update(f"{n}|{self.mode}".encode())
        for p in self.scene_inputs(n):
            h.update(p.encode())
            h.update(self._file_hash(p).encode())
        return h.hexdigest()


Reel2Engine.BUILDERS = {1: Reel2Engine.scene1, 2: Reel2Engine.scene2,
                        3: Reel2Engine.scene3, 4: Reel2Engine.scene4,
                        5: Reel2Engine.scene5, 6: Reel2Engine.scene6,
                        7: Reel2Engine.scene7}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--mode", default="final", choices=["draft", "final"])
    ap.add_argument("--only", default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--noaudio", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    sys.path.insert(0, os.path.join(STUDIO, "lib"))
    from engine import load_project
    proj = load_project(os.path.abspath(args.project))
    eng = Reel2Engine(proj, mode=args.mode)
    only = ([int(x) for x in args.only.split(",")] if args.only else None)
    out, timings = eng.build_all(only=only, force=args.force,
                                 noaudio=args.noaudio, workers=args.workers)
    import json
    print(json.dumps(timings, indent=1, ensure_ascii=False))
    print("OUTPUT:", out)


if __name__ == "__main__":
    main()
