#!/usr/bin/env python3
"""M7 — format invention: the studio's format registry + the first
invented format, "pricelist" (দামের হিসাব).

Format 1 (demo-diary) is the Video 1 shape: hook (human Flow clip) ->
tension -> absolution -> proof (Page vs Website) -> payoff. Format 2
(pricelist) is a DIFFERENT shape, invented by the studio in M7:
NUMBER hook -> ITEMISED receipt -> PROOF (demo scroll) -> payoff.
No Flow human, no bubbles, no absolution beat, no Page-vs-Website
split — the number does the hooking and the receipt does the proving.
The receipt's contrast (demo price in gold vs "পেজে দাম: ইনবক্স" in
grey) is the story; the demo scroll is the proof that the prices exist
somewhere. Every number in the format is real demo data (see the spec's
"provenance" — 19 real demo products, 3 real demo prices, SAFAR's
zero-public-prices page state from the audit). Nothing is invented.

The builder is data-driven: a spec JSON (formats/<name>.json) holds the
numbers, products, narration lines and timings. A new format is a new
spec + a builder function, not a rebuild of the engine. Text PNGs are
rendered with PIL + RAQM (Bengali shaping is correct — verified by the
caption system, which uses the same path).

Usage:
  python3 lib/formats.py formats/pricelist-safar.json --out projects/m7-format-pricelist
  studio format formats/pricelist-safar.json --out <dir>
"""
import argparse
import json
import os
import subprocess
import sys
import time

STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(STUDIO, "lib"))
ASSETS = os.path.join(STUDIO, "assets")

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

W, H = 1080, 1920
CREAM = (247, 241, 227)
GOLD = (201, 162, 75)
GREY = (154, 165, 160)
DARK = (6, 17, 12)
FONT_BN = "/home/hatch/.fonts/HindSiliguri-Regular.ttf"
FONT_BN_B = "/home/hatch/.fonts/HindSiliguri-Bold.ttf"
FONT_HEAD = "/home/hatch/.fonts/AnekBangla.ttf"
FONT_LATIN_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TTS = "/opt/hatch/bin/tts"


def font(path, size):
    return ImageFont.truetype(path, size)


def text_png(parts, path, pad=8):
    """Render horizontally-laid-out text parts [(text, font, color)] to
    a transparent PNG. Parts are shaped separately (splits are at word
    boundaries, so no conjunct is ever cut). Returns (w, h).
    The draw position accounts for each part's bbox TOP offset: large
    Bengali fonts (Anek Bangla at 430px) put the ink far below the
    anchor, so drawing at the anchor clips the glyphs (found live:
    the "১৯" PNG showed only the glyphs' bottom slivers)."""
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    boxes = [probe.textbbox((0, 0), text, font=fnt)
             for text, fnt, _c in parts]
    widths = [b[2] - b[0] for b in boxes]
    heights = [b[3] - b[1] for b in boxes]
    w = sum(widths) + pad * 2 + 12 * (len(parts) - 1)
    h = max(heights) + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = pad
    for (text, fnt, color), b, tw, th in zip(parts, boxes, widths, heights):
        d.text((x - b[0], pad - b[1] + (max(heights) - th) // 2), text,
               font=fnt, fill=color + (255,))
        x += tw + 12
    img.save(path)
    return w, h


def pill_png(parts, path, border=GOLD, bg=(0, 0, 0, 140), radius=28,
             border_w=2, padx=44, pady=30):
    """Caption pill (style file §5): dark pill, gold border, text inside.
    Same bbox-top fix as text_png (see there)."""
    tw, th = 0, 0
    boxes = []
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    for text, fnt, _c in parts:
        box = probe.textbbox((0, 0), text, font=fnt)
        boxes.append(box)
        tw += box[2] - box[0]
        th = max(th, box[3] - box[1])
    tw += 12 * (len(parts) - 1)
    w, h = tw + padx * 2, th + pady * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=bg,
                        outline=border + (102,), width=border_w)
    x = padx
    for (text, fnt, color), b in zip(parts, boxes):
        bh = b[3] - b[1]
        d.text((x - b[0], pady - b[1] + (th - bh) // 2), text, font=fnt,
               fill=color + (255,))
        x += b[2] - b[0] + 12
    img.save(path)
    return w, h


def receipt_row_png(name, price_bn, label, path):
    """One receipt row, 1080 wide: product name (Latin, cream) left,
    demo price (Bengali digits, gold) right, 'পেজে দাম: ইনবক্স' grey
    under the name. Returns (w, h)."""
    w, h = 1080, 176
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # card: faint dark panel + thin gold edge on the left
    d.rounded_rectangle([16, 8, w - 16, h - 8], radius=18,
                        fill=(6, 17, 12, 178), outline=GOLD + (90,), width=2)
    d.text((48, 26), name, font=font(FONT_LATIN_B, 40), fill=CREAM + (255,))
    d.text((48, 92), label, font=font(FONT_BN, 32), fill=GREY + (255,))
    pb = d.textbbox((0, 0), price_bn, font=font(FONT_BN_B, 56))
    pw = pb[2] - pb[0]
    d.text((w - 48 - pw, 22), price_bn, font=font(FONT_BN_B, 56),
           fill=GOLD + (255,))
    d.text((w - 48 - 210, 100), "ডেমো দাম", font=font(FONT_BN, 28),
           fill=GREY + (255,))
    img.save(path)
    return w, h


def ffprobe_dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True, timeout=30)
    return float(r.stdout.strip())


def tts_line(text, out_path):
    r = subprocess.run([TTS, "speak", "--voice", "avocado_v2:vdc_6534",
                        "--language", "bn", "--output", out_path,
                        "--text-stdin"], input=text, capture_output=True,
                       text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"TTS failed: {(r.stderr or r.stdout)[-500:]}")
    return ffprobe_dur(out_path)


def build_pricelist(spec_path, out_dir):
    """Render the pricelist format from a spec JSON. Returns the report."""
    t_start = time.time()
    spec = json.load(open(spec_path, encoding="utf-8"))
    out_dir = os.path.abspath(out_dir)
    assets = os.path.join(out_dir, "assets")
    out = os.path.join(out_dir, "out")
    os.makedirs(assets, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    steps = []

    def step(name, fn):
        t0 = time.time()
        detail = fn()
        dt = round(time.time() - t0, 1)
        steps.append({"step": name, "seconds": dt, "detail": detail})
        print(f"== {name} ... {dt}s  {detail}", flush=True)
        return detail

    # ---- 1. narration: one TTS call per line -> EXACT line timings ----
    lines = spec["narration_lines"]
    gap = float(spec.get("gap_s", 0.15))
    line_durs, line_starts = [], []
    t = 0.0
    for i, text in enumerate(lines):
        p = os.path.join(assets, f"narr-line{i + 1}.mp3")
        d = tts_line(text, p)
        line_starts.append(round(t, 2))
        line_durs.append(round(d, 2))
        t += d + gap
    total = round(t - gap + float(spec.get("tail_s", 0.4)), 2)
    narr_wav = os.path.join(assets, "narration.wav")
    # concat the line mp3s with silence gaps into one narration track
    filt = "".join(f"[{i}:a]adelay={int(round(s * 1000))}[a{i}];"
                   for i, s in enumerate(line_starts))
    filt += "".join(f"[a{i}]" for i in range(len(lines)))
    filt += f"amix=inputs={len(lines)}:normalize=0[aout]"
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for i in range(len(lines)):
        cmd += ["-i", os.path.join(assets, f"narr-line{i + 1}.mp3")]
    # stereo: the audio mixer needs a stereo sidechain key (a mono
    # narration truncates the ducked stem — see lib/audio.py).
    cmd += ["-filter_complex", filt, "-map", "[aout]", "-ac", "2",
            "-t", f"{total:.2f}", narr_wav]
    subprocess.run(cmd, check=True)
    step("narration (7 lines, Measured Clock)", lambda:
         f"{len(lines)} lines, total {total:.2f}s, starts {line_starts}")

    # ---- 2. beats from the measured line timings ----
    hook_end = line_starts[1]                    # line 2 starts the receipt
    receipt_end = line_starts[5]                 # line 6 starts the proof
    proof_end = line_starts[6]                   # line 7 starts the payoff
    beats = {"hook": (0.0, hook_end), "receipt": (line_starts[1], receipt_end),
             "proof": (receipt_end, proof_end), "payoff": (proof_end, total)}
    step("beats from narration", lambda:
         f"hook {beats['hook']}, receipt {beats['receipt']}, "
         f"proof {beats['proof']}, payoff {beats['payoff']}")

    # ---- 3. text PNGs ----
    def _texts():
        # hook number with a soft gold glow behind it
        nw, nh = text_png([(spec["hook_number"], font(FONT_HEAD, 430), GOLD)],
                          os.path.join(assets, "hook-num.png"))
        glow = Image.new("RGBA", (nw + 120, nh + 120), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.text((60, 60), spec["hook_number"], font=font(FONT_HEAD, 430),
                fill=GOLD + (70,))
        glow = glow.filter(ImageFilter.GaussianBlur(28))
        glow.save(os.path.join(assets, "hook-num-glow.png"))
        sub = spec["hook_sub"]
        gold_w = spec.get("hook_sub_gold", "")
        if gold_w and gold_w in sub:
            a, b = sub.split(gold_w, 1)
            parts = [(a, font(FONT_BN, 56), CREAM),
                     (gold_w, font(FONT_BN_B, 56), GOLD),
                     (b, font(FONT_BN, 56), CREAM)]
        else:
            parts = [(sub, font(FONT_BN, 56), CREAM)]
        text_png(parts, os.path.join(assets, "hook-sub.png"))
        for i, row in enumerate(spec["receipt"]):
            receipt_row_png(row["name"], row["price_bn"],
                            spec["receipt_label"],
                            os.path.join(assets, f"row-{i + 1}.png"))
        cap = spec["proof_caption"]
        if "*" in cap:
            pre, rest = cap.split("*", 1)
            gold_w, post = rest.split("*", 1)
            parts = [(pre, font(FONT_BN_B, 58), CREAM),
                     (gold_w, font(FONT_BN_B, 58), GOLD),
                     (post, font(FONT_BN_B, 58), CREAM)]
        else:
            parts = [(cap, font(FONT_BN_B, 58), CREAM)]
        pill_png(parts, os.path.join(assets, "proof-pill.png"))
        cta = spec["cta"]
        if "*" in cta:
            pre, rest = cta.split("*", 1)
            gold_w, post = rest.split("*", 1)
            parts = [(pre, font(FONT_HEAD, 76), CREAM),
                     (gold_w, font(FONT_HEAD, 76), GOLD),
                     (post, font(FONT_HEAD, 76), CREAM)]
        else:
            parts = [(cta, font(FONT_HEAD, 76), CREAM)]
        text_png(parts, os.path.join(assets, "cta.png"))
        text_png([(spec["disclaimer"], font(FONT_BN, 38), CREAM)],
                 os.path.join(assets, "line-disc.png"))
        text_png([(spec["demo_url_text"], font(FONT_BN, 40), GOLD)],
                 os.path.join(assets, "line-url.png"))
        return "hook number + sub, 3 receipt rows, proof pill, CTA, disclaimer, URL"
    step("text PNGs (PIL+RAQM)", _texts)

    # ---- 4. proof clip: the demo scroll (copy from the m6-test assets) ----
    proof_src = os.path.join(STUDIO, "projects", "m6-test", "assets",
                             "seg-2.mp4")
    proof_clip = os.path.join(assets, "seg-scroll.mp4")
    import shutil
    shutil.copy2(proof_src, proof_clip)
    proof_dur = ffprobe_dur(proof_clip)
    step("proof clip (demo scroll)", lambda:
         f"seg-2.mp4 {proof_dur:.1f}s copied from m6-test assets")

    # ---- 5. one filtergraph: grid world + hook + receipt + proof + payoff ----
    grid = os.path.join(ASSETS, "grid", "grid-loop-particles.mp4")
    logo = os.path.join(ASSETS, "brand", "logo.png")
    demo_pill = os.path.join(ASSETS, "brand", "card-demo.png")
    lut = os.path.join(ASSETS, "grade", "workgent.cube")
    hook_s, hook_e = beats["hook"]
    rec_s, rec_e = beats["receipt"]
    prf_s, prf_e = beats["proof"]
    pay_s = beats["payoff"][0]
    # row slide-ins: rows appear at narration lines 3/4/5 (one per row)
    row_times = [line_starts[2], line_starts[3], line_starts[4]]
    u = f"clip(t/{total:.2f},0,1)"
    sm = f"({u}*{u}*(3-2*{u}))"
    z = f"(1+0.03*({sm}))"
    inputs = [
        ["-stream_loop", "-1", "-t", f"{total:.2f}", "-i", grid],
        ["-stream_loop", "-1", "-t", f"{prf_e - prf_s:.2f}", "-i", proof_clip],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "hook-num-glow.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "hook-num.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "hook-sub.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "row-1.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "row-2.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "row-3.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "proof-pill.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", logo],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "cta.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "line-disc.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", os.path.join(assets, "line-url.png")],
        ["-loop", "1", "-t", f"{total:.2f}", "-i", demo_pill],
    ]
    f = [f"[0:v]setpts=PTS-STARTPTS,"
         f"scale=w='{W}*({z})':h='{H}*({z})':eval=frame,"
         f"crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})/2',format=yuv420p[vbg]"]
    chain = "[vbg]"
    # hook number: fades in + settles (scale 0.9 -> 1.0, ease-out), glow behind
    num_w, num_h = Image.open(os.path.join(assets, "hook-num.png")).size
    nx, ny = (W - num_w) // 2, 300
    for idx, (inp, scale, fade_st) in enumerate(
            ((2, 1.0, 0.0), (3, 1.0, 0.05))):
        tag = f"hook{idx}"
        f.append(f"[{inp}:v]format=rgba,"
                 f"fade=t=in:st={fade_st:.2f}:d=0.25:alpha=1[{tag}]")
        f.append(f"{chain}[{tag}]overlay=x={nx - 60 if idx == 0 else nx}:"
                 f"y={ny - 60 if idx == 0 else ny}:"
                 f"enable='between(t,0,{hook_e:.2f})'[v_{tag}]")
        chain = f"[v_{tag}]"
    sub_w, _sh = Image.open(os.path.join(assets, "hook-sub.png")).size
    f.append(f"[4:v]format=rgba,fade=t=in:st=0.6:d=0.3:alpha=1[sub]")
    f.append(f"{chain}[sub]overlay=x={(W - sub_w) // 2}:y=980:"
             f"enable='between(t,0.6,{hook_e:.2f})'[v_sub]")
    chain = "[v_sub]"
    # receipt rows: slide in from the right, one per narration line
    for i, rt in enumerate(row_times):
        tag = f"row{i + 1}"
        # ease-out cubic slide: x goes W -> 0 over 0.35 s
        uu = f"clip((t-{rt:.2f})/0.35,0,1)"
        xx = f"({W}+(0-{W})*(1-pow(1-{uu},3)))"
        f.append(f"[{5 + i}:v]format=rgba,"
                 f"fade=t=in:st={rt:.2f}:d=0.12:alpha=1[{tag}]")
        f.append(f"{chain}[{tag}]overlay=x='{xx}':y={560 + i * 200}:"
                 f"enable='between(t,{rt:.2f},{rec_e:.2f})'[v_{tag}]")
        chain = f"[v_{tag}]"
    # proof: the demo scroll covers the frame, DEMO pill + caption pill
    f.append(f"[1:v]setpts=PTS-STARTPTS,scale={W}:{H},format=yuv420p[prf]")
    f.append(f"{chain}[prf]overlay=0:0:"
             f"enable='between(t,{prf_s:.2f},{prf_e:.2f})'[v_prf]")
    chain = "[v_prf]"
    dp_w, dp_h = Image.open(demo_pill).size
    dp_w, dp_h = int(dp_w * 1.2), int(dp_h * 1.2)
    f.append(f"[13:v]format=rgba,scale={dp_w}:{dp_h}[dp]")
    f.append(f"{chain}[dp]overlay=x={W - dp_w - 20}:y=210:"
             f"enable='between(t,{prf_s:.2f},{prf_e:.2f})'[v_dp]")
    chain = "[v_dp]"
    pw, _ph = Image.open(os.path.join(assets, "proof-pill.png")).size
    f.append(f"[8:v]format=rgba,fade=t=in:st={prf_s:.2f}:d=0.2:alpha=1[pp]")
    f.append(f"{chain}[pp]overlay=x={(W - pw) // 2}:y=1560:"
             f"enable='between(t,{prf_s:.2f},{prf_e:.2f})'[v_pp]")
    chain = "[v_pp]"
    # payoff: logo + CTA + disclaimer + URL over the grid world
    lw, lh = Image.open(logo).size
    f.append(f"[9:v]format=rgba,fade=t=in:st={pay_s:.2f}:d=0.25:alpha=1[lg]")
    f.append(f"{chain}[lg]overlay=x={(W - lw) // 2}:y=420:"
             f"enable='gte(t,{pay_s:.2f})'[v_lg]")
    chain = "[v_lg]"
    cw, _ch = Image.open(os.path.join(assets, "cta.png")).size
    f.append(f"[10:v]format=rgba,fade=t=in:st={pay_s + 0.3:.2f}:d=0.25:alpha=1[cta]")
    f.append(f"{chain}[cta]overlay=x={(W - cw) // 2}:y=1020:"
             f"enable='gte(t,{pay_s + 0.3:.2f})'[v_cta]")
    chain = "[v_cta]"
    for idx, (inp, y) in enumerate(((11, 1420), (12, 1490))):
        iw, _ih = Image.open(os.path.join(
            assets, "line-disc.png" if idx == 0 else "line-url.png")).size
        tag = f"ln{idx}"
        f.append(f"[{inp}:v]format=rgba,"
                 f"fade=t=in:st={pay_s + 0.5 + idx * 0.2:.2f}:d=0.25:alpha=1[{tag}]")
        f.append(f"{chain}[{tag}]overlay=x={(W - iw) // 2}:y={y}:"
                 f"enable='gte(t,{pay_s + 0.5 + idx * 0.2:.2f})'[v_{tag}]")
        chain = f"[v_{tag}]"
    # M6 grade, applied once at the end of the whole video (single LUT
    # pass — the concat-grade idea, cheap here because the video is
    # one filtergraph, not 7 scene re-encodes).
    f.append(f"{chain}lut3d=file={lut},format=yuv420p[vout]")
    video_novoice = os.path.join(out, "video_novoice-final.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-threads", "2"]
    for inp in inputs:
        cmd += inp
    cmd += ["-filter_complex", ";".join(f), "-map", "[vout]",
            "-t", f"{total:.2f}", "-r", "30", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-an", video_novoice]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("format render failed:\n" + r.stderr[-3000:])
    render_s = round(time.time() - t0, 1)
    steps.append({"step": "render video", "seconds": render_s,
                  "detail": f"{total:.2f}s 1080x1920, grade LUT as final pass"})

    # ---- 6. audio: narration + SFX + ambience, ducked (lib/audio.py) ----
    import audio as _audio
    thud = os.path.join(out, "sfx-thud.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
                    "-i", "sine=frequency=70:duration=0.30",
                    "-af", "volume=0.9,afade=t=out:st=0.10:d=0.20", thud],
                   check=True)
    sfx_dir = os.path.join(ASSETS, "sfx")
    events = [(os.path.join(sfx_dir, "sfx-ping.wav"), row_times[0], 0.55),
              (os.path.join(sfx_dir, "sfx-ping.wav"), row_times[1], 0.55),
              (os.path.join(sfx_dir, "sfx-ping.wav"), row_times[2], 0.55),
              (os.path.join(sfx_dir, "sfx-whoosh.wav"), prf_s, 0.5),
              (os.path.join(sfx_dir, "sfx-ding.wav"), pay_s + 0.3, 0.55)]
    # M7: measure the duck at THIS format's SFX moments (not Video 1's).
    measure_windows = [(row_times[0], 1.0, "ping row 1 + narration"),
                       (prf_s, 1.0, "whoosh proof + narration"),
                       (pay_s + 0.3, 1.0, "ding payoff + narration")]
    final_mp4, audio_rep = _audio.build_mix(
        video_novoice, narr_wav, events, sfx_dir, thud, total, 0.0,
        os.path.join(out, "pricelist-safar-final.mp4"), out,
        measure_windows=measure_windows)
    steps.append({"step": "audio mix", "seconds": 0,
                  "detail": f"ducking {audio_rep.get('ducking')}"})
    report = {"format": "pricelist", "spec": os.path.abspath(spec_path),
              "total": total, "beats": beats,
              "line_starts": line_starts, "line_durations": line_durs,
              "steps": steps, "audio": audio_rep,
              "output": final_mp4,
              "seconds": round(time.time() - t_start, 1),
              "provenance": spec.get("provenance", {})}
    json.dump(report, open(os.path.join(out, "format-report.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"FORMAT   {final_mp4} ({total:.2f}s)")
    return report


def main():
    ap = argparse.ArgumentParser(prog="studio format")
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    spec = json.load(open(args.spec, encoding="utf-8"))
    if spec.get("format") != "pricelist":
        raise SystemExit(f"unknown format {spec.get('format')!r} "
                         f"(only 'pricelist' is built in M7)")
    build_pricelist(args.spec, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
