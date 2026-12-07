// studio capture — live site screen capture into the studio's asset flow.
// Usage:
//   node lib/capture.mjs --url https://safarpanjabi.netlify.app \
//       --out projects/demo-diary-ep1/assets/capture \
//       [--width 540] [--height 960] [--scale 2]
//       [--scroll-ms 3500] [--stops 4] [--wait-ms 3000]
//
// What it produces (1080x1920 at scale 2):
//   full.png      full-page screenshot (captureBeyondViewport)
//   top.png       viewport screenshot at scroll 0
//   stop-1..N.png viewport screenshots at evenly spaced scroll stops
//   scroll.mp4    smooth-scroll screencast (screencast frames -> ffmpeg)
//   scroll/       raw screencast frames + times.json (kept for debugging)
//   capture-report.json  url, page height, frames, timings, file list
//
// The Netlify deploy badge (#nl-badge-frame) is hidden — it is not part of
// the demo site's design. Nothing else on the page is touched.
// Requires network (the VM's egress proxy) — the site is fetched live.
import { launch, sleep } from './cdp.mjs';
import { writeFileSync, mkdirSync, readdirSync, readFileSync, existsSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';

function arg(name, def) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
const URL = arg('--url');
const OUT = path.resolve(arg('--out', 'capture-out'));
const W = parseInt(arg('--width', '540'), 10);
const H = parseInt(arg('--height', '960'), 10);
const SCALE = parseInt(arg('--scale', '2'), 10);
const SCROLL_MS = parseInt(arg('--scroll-ms', '3500'), 10);
const SCROLL_FRAC = parseFloat(arg('--scroll-end-frac', '1'));
const STOPS = parseInt(arg('--stops', '4'), 10);
const WAIT_MS = parseInt(arg('--wait-ms', '3000'), 10);
if (!URL) { console.error('usage: capture.mjs --url <url> --out <dir>'); process.exit(2); }
mkdirSync(OUT, { recursive: true });
const t0 = Date.now();
const log = (...a) => console.log(`[${((Date.now() - t0) / 1000).toFixed(1)}s]`, ...a);

const { send, evaluate, shot, events, close } = await launch({ width: W, height: H, scale: SCALE });
try {
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: SCALE, mobile: true });
  log('NAV', URL);
  await send('Page.navigate', { url: URL });
  await sleep(WAIT_MS);
  const info = await evaluate(`(() => {
    const st = document.createElement('style');
    // M5 fix C: the site's CSS sets scroll-behavior:smooth, which breaks
    // the rAF scroll drive below — every scrollTo starts a new smooth
    // animation and cancels the last, so the page barely moves during
    // the screencast (see docs/m5-quality-gap.md). Force instant.
    st.textContent = '#nl-badge-frame { display:none !important; } html { scroll-behavior: auto !important; }';
    document.head.appendChild(st);
    const kill = () => { const b = document.getElementById('nl-badge-frame'); if (b) b.style.setProperty('display','none','important'); };
    kill(); setInterval(kill, 500);
    window.__animScroll = (to, dur) => new Promise(res => {
      const from = window.scrollY; const t0 = performance.now();
      const ease = t => t < 0.5 ? 2*t*t : 1 - Math.pow(-2*t + 2, 2)/2;
      const step = (now) => { const p = Math.min(1, (now - t0)/dur); window.scrollTo({ top: from + (to - from)*ease(p), behavior: 'instant' }); if (p < 1) requestAnimationFrame(step); else res(); }
      requestAnimationFrame(step);
    });
    return { title: document.title, height: document.documentElement.scrollHeight,
             maxScroll: document.documentElement.scrollHeight - window.innerHeight,
             url: location.href };
  })()`);
  log('PAGE', JSON.stringify(info));
  if (!info || !info.height) throw new Error('page did not load (no height)');

  await shot(path.join(OUT, 'top.png'));
  log('SHOT top.png');

  // Scroll-stop screenshots (evenly spaced through the page).
  const stops = [];
  for (let i = 1; i <= STOPS; i++) {
    const y = Math.round(info.maxScroll * i / (STOPS + 1));
    await evaluate(`window.scrollTo(0, ${y})`);
    await sleep(600);
    const f = `stop-${i}.png`;
    await shot(path.join(OUT, f));
    stops.push({ y, file: f });
    log('SHOT', f, 'y=', y);
  }
  await evaluate('window.scrollTo(0, 0)');
  await sleep(400);

  // Full-page screenshot.
  await shot(path.join(OUT, 'full.png'), null, true);
  log('SHOT full.png');

  // Smooth-scroll screencast -> scroll.mp4
  const sdir = path.join(OUT, 'scroll');
  mkdirSync(sdir, { recursive: true });
  events.length = 0;
  await send('Page.startScreencast', { format: 'jpeg', quality: 82, maxWidth: W * SCALE, maxHeight: H * SCALE, everyNthFrame: 1 });
  // M5 fix G: the scroll ends at maxScroll * SCROLL_FRAC, not the page
  // bottom. The engine's scene-5 trims (1.2 s / 3.48 s) were tuned for
  // a clip covering hero -> products-bottom; a full-page scroll puts
  // the reviews/footer at those trim times instead of the product
  // grid (see docs/m5-quality-gap.md). The fraction is measured from
  // full.png (products bottom - viewport + margin) / maxScroll and
  // passed by produce.py from the script meta (scroll_end_frac).
  const scrollTarget = Math.round(info.maxScroll * SCROLL_FRAC);
  log('SCROLL target', scrollTarget, 'of maxScroll', info.maxScroll,
      `(frac ${SCROLL_FRAC})`);
  const driveP = (async () => { try { await evaluate(`window.__animScroll(${scrollTarget}, ${SCROLL_MS})`); } catch (e) { console.error('scroll drive err', e.message); } })();
  const frames = [];
  let seen = 0;
  const tS = Date.now();
  while (Date.now() - tS < SCROLL_MS + 600) {
    while (seen < events.length) {
      const ev = events[seen++];
      if (ev.method === 'Page.screencastFrame') {
        frames.push({ ts: ev.params.metadata.timestamp, data: ev.params.data });
        await send('Page.screencastFrameAck', { sessionId: ev.params.sessionId });
      }
    }
    await sleep(30);
  }
  await driveP;
  await send('Page.stopScreencast');
  frames.forEach((f, i) => writeFileSync(path.join(sdir, `f${String(i).padStart(4, '0')}.jpg`), Buffer.from(f.data, 'base64')));
  writeFileSync(path.join(sdir, 'times.json'), JSON.stringify(frames.map(f => f.ts)));
  log('SCROLL frames:', frames.length);
  let scrollMp4 = null;
  if (frames.length > 10) {
    const files = readdirSync(sdir).filter(f => f.endsWith('.jpg')).sort();
    const times = JSON.parse(readFileSync(path.join(sdir, 'times.json'), 'utf8'));
    let lines = '';
    for (let i = 0; i < files.length; i++) {
      let d = i < times.length - 1 ? times[i + 1] - times[i] : 0.1;
      d = Math.min(Math.max(d, 0.01), 0.5);
      lines += `file '${path.join(sdir, files[i])}'\nduration ${d.toFixed(3)}\n`;
    }
    lines += `file '${path.join(sdir, files[files.length - 1])}'\n`;
    writeFileSync(path.join(sdir, 'list.txt'), lines);
    const out = path.join(OUT, 'scroll.mp4');
    const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0',
      '-i', path.join(sdir, 'list.txt'), '-vf', `scale=${W * SCALE}:${H * SCALE},fps=30,format=yuv420p`,
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-an', out], { encoding: 'utf8' });
    if (r.status !== 0) { console.error('ffmpeg scroll.mp4 failed:', (r.stderr || '').slice(-500)); }
    else { scrollMp4 = 'scroll.mp4'; log('VIDEO scroll.mp4'); }
  }

  const report = { url: URL, captured_at: new Date().toISOString(),
    viewport: { w: W, h: H, scale: SCALE }, page: info,
    files: { top: 'top.png', full: 'full.png',
             stops: stops.map(s => s.file), scroll: scrollMp4 },
    scroll_frames: frames.length, scroll_ms: SCROLL_MS,
    scroll_end_frac: SCROLL_FRAC, scroll_target: scrollTarget,
    seconds: Math.round((Date.now() - t0) / 100) / 10 };
  writeFileSync(path.join(OUT, 'capture-report.json'), JSON.stringify(report, null, 1));
  console.log('REPORT', JSON.stringify(report, null, 1));
} finally {
  close();
}
process.exit(0);
