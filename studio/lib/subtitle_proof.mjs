// Subtitle proof sheet — renders every subtitle cue as it would appear
// as a caption pill (browser shaping, same path as gen_captions.mjs),
// so a human can eyeball that the Bengali text is correctly shaped.
//   node lib/subtitle_proof.mjs --cues out/subtitles-cues.json --out out/subtitle-proof.png
import { launch, sleep } from './cdp.mjs';
import { readFileSync, writeFileSync } from 'node:fs';

function arg(name, def) {
  const i = process.argv.indexOf(name);
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : def;
}
const cues = JSON.parse(readFileSync(arg('--cues'), 'utf8'));
const OUT = arg('--out', 'subtitle-proof.png');
const GREEN = '#0C3B2E', GOLD = '#C9A24B', CREAM = '#F7F1E3';
const rows = cues.map((c, i) => {
  const words = c.words.map(w => `<span class="w${w.g ? ' g' : ''}">${w.t}</span>`).join(' ');
  const t = (x) => `${String(Math.floor(x / 60)).padStart(2, '0')}:${(x % 60).toFixed(2).padStart(5, '0')}`;
  return `<div class="row"><div class="t">${i + 1}. ${t(c.start)} – ${t(c.end)}</div><div class="pill">${words}</div></div>`;
}).join('\n');
const html = `<!doctype html><html><head><meta charset="utf-8"><style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:'Hind Siliguri','Noto Sans Bengali',sans-serif; background:${GREEN}; color:${CREAM}; padding:36px 40px; width:1080px; }
  h1 { font-size:34px; color:${GOLD}; margin-bottom:8px; }
  .sub { font-size:22px; opacity:0.75; margin-bottom:28px; }
  .row { margin-bottom:20px; }
  .t { font-size:22px; opacity:0.7; margin-bottom:6px; font-family:monospace; }
  .pill { display:inline-block; background:rgba(0,0,0,0.55); border:1px solid rgba(201,162,75,0.4); border-radius:28px; padding:14px 26px; font-size:34px; line-height:1.4; }
  .w { display:inline-block; white-space:pre; }
  .g { color:${GOLD}; }
</style></head><body>
<h1>Bengali subtitles — proof sheet</h1>
<div class="sub">${cues.length} cues, script words + Whisper timings (never Whisper text)</div>
${rows}
</body></html>`;
writeFileSync('/tmp/subtitle-proof.html', html);
const { send, evaluate, shot, close } = await launch({ width: 1080, height: 1200, scale: 1 });
try {
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1080, height: 1200, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: 'file:///tmp/subtitle-proof.html' });
  await sleep(800);
  const h = await evaluate(`document.body.scrollHeight`);
  await send('Emulation.setDeviceMetricsOverride', { width: 1080, height: Math.min(h, 4000), deviceScaleFactor: 1, mobile: false });
  await sleep(400);
  await shot(OUT);
  console.log('PROOF', OUT, 'height', h);
} finally { close(); }
process.exit(0);
