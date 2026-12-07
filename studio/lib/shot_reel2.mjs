// Reel 2 scene screenshots — drives headless Chrome (CDP, same driver
// as gen_captions.mjs) over the HTML mock scenes in
// projects/reel2-trust-test/assets/html/ and writes PNGs to
// projects/reel2-trust-test/assets/.
// Usage: node lib/shot_reel2.mjs [--only s1-phone,s2-night]
import { launch, sleep } from '/home/hatch/workspace/goals/f-commerce-website-clients/files/produced/work/cdp.mjs';
import { writeFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const STUDIO = '/home/hatch/workspace/goals/f-commerce-website-clients/files/studio';
const A = join(STUDIO, 'projects', 'reel2-trust-test', 'assets');
const HTML = join(A, 'html');

// [html file, out png, width, height, clip element id or null]
const SHOTS = [
  ['s1-phone.html', 's1-phone.png', 1080, 1920, null],
  ['finger.html', 's1-finger.png', 240, 340, 'finger'],
  ['s2-night.html', 's2-night.png', 1080, 1920, null],
  ['s2-morning.html', 's2-morning.png', 1080, 1920, null],
  ['s3-world.html', 's3-world.png', 1080, 1920, null],
  ['s3-order.html', 's3-order.png', 1080, 520, 'card'],
  ['s3-profit200.html', 's3-profit200.png', 1080, 520, 'card'],
  ['s3-profit0.html', 's3-profit0.png', 1080, 520, 'card'],
  ['s3-msg.html', 's3-msg.png', 1080, 300, 'bubble'],
  ['s4-left.html', 's4-left.png', 540, 1920, null],
  ['s4-right.html', 's4-right.png', 540, 1920, null],
  ['s5-page.html', 's5-page.png', 1080, 3050, null],
  ['s6-chat0.html', 's6-chat0.png', 1080, 1920, null],
  ['s6-chat1.html', 's6-chat1.png', 1080, 1920, null],
  ['s6-chat2.html', 's6-chat2.png', 1080, 1920, null],
  ['timer-3.html', 'timer-3.png', 260, 260, 'timer'],
  ['timer-2.html', 'timer-2.png', 260, 260, 'timer'],
  ['timer-1.html', 'timer-1.png', 260, 260, 'timer'],
  ['s7-world.html', 's7-world.png', 1080, 1920, null],
];

const argv = process.argv.slice(2);
const onlyArg = argv.indexOf('--only');
const only = onlyArg >= 0 ? argv[onlyArg + 1].split(',') : null;

const { proc, send, evaluate, shot } = await launch();
async function setupPage(w, h) {
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await send('Page.enable'); await send('Runtime.enable');
}
try {
  for (const [file, out, w, h, clipEl] of SHOTS) {
    if (only && !only.some((o) => out.startsWith(o))) continue;
    const path = join(HTML, file);
    if (!existsSync(path)) { console.log('SKIP (missing html)', file); continue; }
    await setupPage(w, h);
    await send('Page.navigate', { url: 'file://' + path });
    await sleep(750);
    if (clipEl) {
      const box = await evaluate(`(() => { const el = document.getElementById('${clipEl}'); const r = el.getBoundingClientRect();
        return { x: Math.max(0, Math.floor(r.x)), y: Math.max(0, Math.floor(r.y)), w: Math.ceil(r.width), h: Math.ceil(r.height) }; })()`);
      await shot(join(A, out), { x: box.x, y: box.y, width: box.w, height: box.h, scale: 1 });
    } else {
      await shot(join(A, out));
    }
    console.log('shot', out, `${w}x${h}`);
  }
  console.log('REEL2 SCENES DONE ->', A);
} finally { proc.kill('SIGKILL'); process.exit(0); }
