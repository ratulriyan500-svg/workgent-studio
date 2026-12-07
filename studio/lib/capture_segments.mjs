// studio segment capture — fresh short screen recordings of specific
// sections of a live demo site, for the proof/tap scenes.
//   node lib/capture_segments.mjs --url <demo-url> --out <assets-dir>
// Produces (1080x1920, same viewport as capture.mjs):
//   seg-6.mp4   ORDER NOW button area (tap scene, ~1.6 s)
//   seg-8a.mp4  Cash-on-Delivery section (~1.5 s)
//   seg-7.mp4   reviews section (~1.6 s)
// Each target is found by visible text first ("ORDER NOW", "Cash on
// Delivery"/"COD", "Review"/"review"); if the text is not found the
// segment falls back to a scroll fraction of the page (still a fresh
// recording of the real site) and the report says so.
// The Netlify deploy badge is hidden, as in capture.mjs.
import { launch, sleep } from './cdp.mjs';
import { writeFileSync, mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';

function arg(name, def) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
const URL = arg('--url');
const OUT = path.resolve(arg('--out', 'capture-segments'));
const W = parseInt(arg('--width', '540'), 10);
const H = parseInt(arg('--height', '960'), 10);
const SCALE = parseInt(arg('--scale', '2'), 10);
const WAIT_MS = parseInt(arg('--wait-ms', '3000'), 10);
if (!URL) { console.error('usage: capture_segments.mjs --url <url> --out <dir>'); process.exit(2); }
mkdirSync(OUT, { recursive: true });
const t0 = Date.now();
const log = (...a) => console.log(`[${((Date.now() - t0) / 1000).toFixed(1)}s]`, ...a);

// name, output file, duration s, text queries (first hit wins), fallback fraction
const SEGMENTS = [
  { name: 'tap', file: 'seg-6.mp4', dur: 1.6,
    texts: ['ORDER NOW', 'Order Now', 'অর্ডার করুন'], frac: 0.45 },
  { name: 'cod', file: 'seg-8a.mp4', dur: 1.5,
    texts: ['Cash on Delivery', 'Cash On Delivery', 'COD', 'ক্যাশ অন ডেলিভারি'], frac: 0.70 },
  { name: 'reviews', file: 'seg-7.mp4', dur: 1.6,
    texts: ['Review', 'review', 'Reviews', 'রিভিউ', 'Testimonials',
            'Testimonial', 'What Say Our Customers', 'Our Customers',
            'Customer Review', 'Happy Customer', 'কাস্টমার', 'কাস্টমার রিভিউ',
            'What our customers say', 'Feedback'], frac: 0.85 },
];

const { send, evaluate, shot, events, close } = await launch({ width: W, height: H, scale: SCALE });
const report = { url: URL, captured_at: new Date().toISOString(), segments: {} };
try {
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: SCALE, mobile: true });
  await send('Page.navigate', { url: URL });
  await sleep(WAIT_MS);
  const info = await evaluate(`(() => {
    const st = document.createElement('style');
    st.textContent = '#nl-badge-frame { display:none !important; }';
    document.head.appendChild(st);
    return { title: document.title,
             height: document.documentElement.scrollHeight,
             maxScroll: document.documentElement.scrollHeight - window.innerHeight };
  })()`);
  log('PAGE', JSON.stringify(info));
  if (!info || !info.height) throw new Error('page did not load (no height)');

  // M5 fix E: scroll through the whole page first — sections below the
  // fold are JS-rendered / lazy-mounted (the reviews section was not in
  // the DOM at scroll 0, so findY fell back to a fraction). Stepping
  // down mounts them; then return to the top before searching.
  for (let i = 1; i <= 4; i++) {
    await evaluate(`window.scrollTo(0, ${Math.round(info.maxScroll * i / 4)})`);
    await sleep(400);
  }
  await evaluate('window.scrollTo(0, 0)');
  await sleep(500);
  log('MOUNTED lazy sections via full scroll');

  // Find a scroll target: the SMALLEST element whose own text contains
  // a query (M5 fix E). The old code took the FIRST element in DOM
  // order that had children — a big container (e.g. the whole products
  // section) whose centre is nowhere near the section: "Cash on
  // Delivery" matched the same y as "ORDER NOW". The smallest match is
  // the heading itself; leaf elements (no children) are now included.
  async function findY(texts) {
    for (const q of texts) {
      const y = await evaluate(`(() => {
        const q = ${JSON.stringify(q)}.toLowerCase();
        const els = [...document.querySelectorAll('body *')].filter(el => {
          const r = el.getBoundingClientRect();
          if (r.height < 10 || r.width < 10) return false;
          const t = (el.innerText || '').toLowerCase();
          return t.includes(q);
        });
        if (!els.length) return null;
        // smallest bounding area wins (leaf heading over container)
        els.sort((a, b) => {
          const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
          return (ra.width * ra.height) - (rb.width * rb.height);
        });
        const el = els[0];
        const r = el.getBoundingClientRect();
        return Math.max(0, window.scrollY + r.top + r.height / 2 - window.innerHeight / 2);
      })()`);
      if (y !== null && y !== undefined) return { y, query: q };
    }
    return null;
  }

  async function recordSegment(seg) {
    const found = await findY(seg.texts);
    const targetY = found ? found.y : Math.round(info.maxScroll * seg.frac);
    const how = found ? `text "${found.query}"` : `fallback fraction ${seg.frac}`;
    await evaluate(`window.scrollTo(0, ${targetY})`);
    await sleep(700);
    const sdir = path.join(OUT, `seg-${seg.name}`);
    mkdirSync(sdir, { recursive: true });
    events.length = 0;
    await send('Page.startScreencast', { format: 'jpeg', quality: 82, maxWidth: W * SCALE, maxHeight: H * SCALE, everyNthFrame: 1 });
    const tS = Date.now();
    const frames = [];
    let seen = 0;
    const wantMs = seg.dur * 1000;
    while (Date.now() - tS < wantMs + 400) {
      while (seen < events.length) {
        const ev = events[seen++];
        if (ev.method === 'Page.screencastFrame') {
          frames.push({ ts: ev.params.metadata.timestamp, data: ev.params.data });
          await send('Page.screencastFrameAck', { sessionId: ev.params.sessionId });
        }
      }
      await sleep(30);
    }
    await send('Page.stopScreencast');
    // M5 fix H: a fully static viewport (no animation) makes Chrome's
    // screencast send almost no frames — the COD segment got 1 frame
    // (0.23 s) twice, so the proof flash was unreadable. If fewer than
    // 5 frames arrived, the viewport is effectively a still: build the
    // segment clip from a single screenshot held for the full duration.
    // The content is identical (verified by text); only the motion is
    // absent, and there is no motion in that viewport to lose.
    let still = false;
    if (frames.length < 5) {
      const stillPath = path.join(sdir, 'still.png');
      await shot(stillPath);
      const out = path.join(OUT, seg.file);
      const r2 = spawnSync('ffmpeg', ['-v', 'error', '-y', '-loop', '1',
        '-t', String(seg.dur), '-i', stillPath,
        '-vf', `scale=${W * SCALE}:${H * SCALE},fps=30,format=yuv420p`,
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-an', out],
        { encoding: 'utf8' });
      if (r2.status !== 0) throw new Error(`ffmpeg ${seg.file} (still) failed: ${(r2.stderr || '').slice(-300)}`);
      still = true;
      log('SEG', seg.name, `-> ${seg.file} (STILL fallback, ${frames.length} screencast frames)`);
    } else {
      frames.forEach((f, i) => writeFileSync(path.join(sdir, `f${String(i).padStart(4, '0')}.jpg`), Buffer.from(f.data, 'base64')));
      writeFileSync(path.join(sdir, 'times.json'), JSON.stringify(frames.map(f => f.ts)));
    }
    if (!still) {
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
    const out = path.join(OUT, seg.file);
    const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0',
      '-i', path.join(sdir, 'list.txt'), '-vf', `scale=${W * SCALE}:${H * SCALE},fps=30,format=yuv420p`,
      '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-an', out], { encoding: 'utf8' });
    if (r.status !== 0) throw new Error(`ffmpeg ${seg.file} failed: ${(r.stderr || '').slice(-300)}`);
    }
    report.segments[seg.name] = { file: seg.file, y: targetY, how,
      // M4 honesty: a segment is VERIFIED only when found by its own
      // text on the page. A scroll-fraction fallback is a fresh recording
      // of the real site, but NOT a verified shot of that section —
      // callers (studio produce) must surface this, never silently
      // present it as the reviews/COD/tap shot.
      verified: !!found, method: found ? 'text' : 'fallback-fraction',
      frames: frames.length, still };
    log('SEG', seg.name, '->', seg.file, `(${frames.length} frames, ${how})`);
  }

  for (const seg of SEGMENTS) await recordSegment(seg);
  report.seconds = Math.round((Date.now() - t0) / 100) / 10;
  writeFileSync(path.join(OUT, 'segments-report.json'), JSON.stringify(report, null, 1));
  console.log('SEGMENTS DONE', JSON.stringify(report.segments, null, 1));
} finally {
  close();
}
process.exit(0);
