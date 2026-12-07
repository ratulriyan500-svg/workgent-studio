// Studio caption asset generator — generalized from v3/gen_assets.mjs.
// Reads caption definitions from a project's project.json (+ style.json for
// palette/fonts) and renders, via headless Chrome (CDP):
//   word-{line}-{i}.png  (one PNG per word, gold word in gold)
//   line-{line}.png      (whole line, for end-card/disclaimer lines)
//   boxes.json           (word geometry — the engine reads this)
//   ep.png               (episode pill, from --ep-label)
// Bengali shaping is done by the browser — never by PIL.
// Usage: node gen_captions.mjs --project <project-dir> [--out <assets-dir>]
// The CDP driver is the existing one at produced/work/cdp.mjs (absolute path).
import { launch, sleep } from '/home/hatch/workspace/goals/f-commerce-website-clients/files/produced/work/cdp.mjs';
import { writeFileSync, readFileSync, mkdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';

const argv = process.argv.slice(2);
const get = (k, d = null) => {
  const i = argv.indexOf(k);
  return i >= 0 ? argv[i + 1] : d;
};
const PROJECT = get('--project');
if (!PROJECT) { console.error('usage: node gen_captions.mjs --project <dir> [--out <dir>]'); process.exit(2); }
const OUT = get('--out', join(PROJECT, 'assets'));
mkdirSync(OUT, { recursive: true });
const proj = JSON.parse(readFileSync(join(PROJECT, 'project.json'), 'utf8'));
const stylePath = join(dirname(PROJECT), '..', 'styles', proj.style, 'style.json');
const style = existsSync(stylePath) ? JSON.parse(readFileSync(stylePath, 'utf8')) : {};
const GREEN = style.palette?.deep_green || '#0C3B2E';
const GOLD = style.palette?.gold || '#C9A24B';
const CREAM = style.palette?.cream || '#F7F1E3';
const EP_LABEL = get('--ep-label', proj.ep_label || 'DEMO DIARY — EP 1');

const { proc, send, evaluate, shot } = await launch();
const boxes = {};
async function setupPage(w, h) {
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  await send('Page.enable'); await send('Runtime.enable');
}
const css = `
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:'Hind Siliguri','Noto Sans Bengali',sans-serif; background:transparent; }
  .g { color:${GOLD}; }
  .line { width:1080px; text-align:center; color:${CREAM}; }
  .w { display:inline-block; white-space:pre; }
`;
// wait for the document to finish loading (a fixed sleep is not enough
// on a cold first navigation — #L may not exist yet when we measure)
async function waitReady(timeoutMs = 8000, sel = null) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    try {
      const ok = await evaluate(sel
        ? `(document.readyState === 'complete' && !!document.querySelector('${sel}'))`
        : `document.readyState === 'complete'`);
      if (ok) return;
    } catch {}
    await sleep(150);
  }
  throw new Error('page did not reach readyState complete' + (sel ? ` with ${sel}` : ''));
}
async function renderLine(name, cap) {
  const words = cap.words;
  const spans = words.map((wd, i) => `<span class="w${wd.g ? ' g' : ''}" data-i="${i}">${wd.t}</span>`).join(' ');
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>${css}
    .line { font-family:'${cap.font}','Noto Sans Bengali',sans-serif; font-size:${cap.size}px; font-weight:${cap.weight}; line-height:1.35; padding:0 44px; }
  </style></head><body><div class="line" id="L">${spans}</div></body></html>`;
  const path = join(OUT, `html-line-${name}.html`);
  writeFileSync(path, html);
  await setupPage(1080, 900);
  await send('Page.navigate', { url: 'file://' + path });
  await waitReady(8000, '#L');
  const m = await evaluate(`(() => {
    const L = document.getElementById('L');
    const lr = L.getBoundingClientRect();
    const ws = [...L.querySelectorAll('.w')].map(el => {
      const r = el.getBoundingClientRect();
      return { t: el.textContent, x: Math.round(r.x - lr.x), y: Math.round(r.y - lr.y), w: Math.round(r.width), h: Math.round(r.height) };
    });
    return { w: Math.ceil(lr.width), h: Math.ceil(lr.height), words: ws };
  })()`);
  await shot(join(OUT, `line-${name}.png`), { x: 0, y: 0, width: m.w, height: m.h, scale: 1 });
  for (let i = 0; i < m.words.length; i++) {
    const wd = m.words[i];
    await shot(join(OUT, `word-${name}-${i}.png`), { x: wd.x, y: wd.y, width: wd.w, height: wd.h, scale: 1 });
  }
  boxes[name] = { w: m.w, h: m.h, words: m.words };
  console.log('line', name, m.w + 'x' + m.h, m.words.length + ' words');
}
async function renderBlock(name, html, w, h, clipEl) {
  const path = join(OUT, `html-${name}.html`);
  writeFileSync(path, html);
  await setupPage(w, h);
  await send('Page.navigate', { url: 'file://' + path });
  await waitReady(8000, clipEl ? '#' + clipEl : null);
  if (clipEl) {
    const box = await evaluate(`(() => { const el = document.getElementById('${clipEl}'); const r = el.getBoundingClientRect();
      return { x: Math.max(0, Math.floor(r.x)), y: Math.max(0, Math.floor(r.y)), w: Math.ceil(r.width), h: Math.ceil(r.height) }; })()`);
    await shot(join(OUT, `${name}.png`), { x: box.x, y: box.y, width: box.w, height: box.h, scale: 1 });
  } else {
    await shot(join(OUT, `${name}.png`));
  }
  console.log('block', name);
}
const FB = (inner) => `<!doctype html><html><head><meta charset="utf-8"><style>${css}</style></head><body>${inner}</body></html>`;
try {
  for (const [name, cap] of Object.entries(proj.captions)) {
    await renderLine(name, cap);
  }
  await renderBlock('ep', FB(`<div id="b" style="display:inline-block; border:2px solid ${GOLD}; border-radius:999px; padding:12px 30px;">
    <span style="font-family:'Liberation Sans',sans-serif; font-size:34px; letter-spacing:6px; font-weight:700; color:${GOLD};">${EP_LABEL}</span></div>`), 700, 120, 'b');
  writeFileSync(join(OUT, 'boxes.json'), JSON.stringify(boxes, null, 1));
  console.log('CAPTION ASSETS DONE ->', OUT);
} catch (e) {
  console.error('GEN_CAPTIONS FAILED:', e && e.stack ? e.stack : e);
  process.exitCode = 1;
} finally { proc.kill('SIGKILL'); process.exit(process.exitCode || 0); }
