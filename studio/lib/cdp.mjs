// Minimal CDP driver for headless Chromium (Node 24, global WebSocket).
// Adapted from files/produced/work/cdp.mjs (proven in the v3/v4 builds).
// Changes for the studio: Chrome profile lives on the big disk
// (STUDIO_TMP/chrome-profile), never on the 512 MB /tmp tmpfs.
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import os from 'node:os';

const STUDIO_TMP = process.env.STUDIO_TMP
  || path.join(path.dirname(new URL(import.meta.url).pathname), '..', '.tmp');
mkdirSync(STUDIO_TMP, { recursive: true });

// In-process forwarding proxy: Chrome -> 127.0.0.1:8899 -> egress proxy (auth injected)
let proxyStarted = false;
let proxyServer = null;
function startProxy() {
  if (proxyStarted) return;
  proxyStarted = true;
  const up = new URL(process.env.https_proxy);
  const auth = 'Basic ' + Buffer.from(`${decodeURIComponent(up.username)}:${decodeURIComponent(up.password)}`).toString('base64');
  const UHOST = up.hostname, UPORT = parseInt(up.port || '3128', 10);
  const server = http.createServer((req, res) => {
    const upstream = net.connect(UPORT, UHOST, () => {
      const lines = [`${req.method} ${req.url} HTTP/1.1`];
      let hasAuth = false;
      for (const [k, v] of Object.entries(req.headers)) {
        if (k.toLowerCase() === 'proxy-authorization') hasAuth = true;
        lines.push(`${k}: ${v}`);
      }
      if (!hasAuth) lines.push(`Proxy-Authorization: ${auth}`);
      upstream.write(lines.join('\r\n') + '\r\n\r\n');
      req.pipe(upstream);
    });
    upstream.pipe(res.socket);
    upstream.on('error', () => { try { res.socket.destroy(); } catch {} });
  });
  server.on('connect', (req, clientSocket, head) => {
    const upstream = net.connect(UPORT, UHOST, () => {
      upstream.write(`CONNECT ${req.url} HTTP/1.1\r\nHost: ${req.url}\r\nProxy-Authorization: ${auth}\r\nProxy-Connection: Keep-Alive\r\n\r\n`);
    });
    let buf = Buffer.alloc(0);
    const onData = (d) => {
      buf = Buffer.concat([buf, d]);
      const idx = buf.indexOf('\r\n\r\n');
      if (idx === -1) return;
      upstream.off('data', onData);
      const statusLine = buf.slice(0, buf.indexOf('\r\n')).toString();
      const rest = buf.slice(idx + 4);
      if (statusLine.includes(' 200')) {
        clientSocket.write('HTTP/1.1 200 Connection Established\r\n\r\n');
        if (rest.length) clientSocket.write(rest);
        if (head && head.length) upstream.write(head);
        upstream.pipe(clientSocket); clientSocket.pipe(upstream);
      } else { clientSocket.destroy(); upstream.destroy(); }
    };
    upstream.on('data', onData);
    upstream.on('error', () => { clientSocket.destroy(); });
    clientSocket.on('error', () => upstream.destroy());
  });
  server.listen(8899, '127.0.0.1');
  proxyServer = server;
}

const CHROME = process.env.STUDIO_CHROME
  || '/home/hatch/workspace/tools/browsers/chrome/linux-158.0.8127.107/chrome-linux64/chrome';
const PORT = 9333;

export async function launch({ width = 540, height = 960, scale = 2 } = {}) {
  startProxy();
  await new Promise(r => setTimeout(r, 300));
  const profile = path.join(STUDIO_TMP, 'chrome-profile');
  const proc = spawn(CHROME, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--hide-scrollbars',
    '--ignore-certificate-errors', `--user-data-dir=${profile}`,
    '--proxy-server=http://127.0.0.1:8899',
    `--remote-debugging-port=${PORT}`, `--window-size=${width},${height}`,
    `--force-device-scale-factor=${scale}`, 'about:blank',
  ], { stdio: 'ignore' });
  let targets = null;
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
      targets = await r.json();
      if (targets.length) break;
    } catch {}
    await new Promise(r => setTimeout(r, 500));
  }
  if (!targets || !targets.length) throw new Error('Chrome did not start (no devtools targets)');
  const page = targets.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0;
  const pending = new Map();
  const events = [];
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
    else if (msg.method) events.push(msg);
  };
  const send = (method, params = {}) => new Promise((resolve) => {
    const myId = ++id;
    pending.set(myId, resolve);
    ws.send(JSON.stringify({ id: myId, method, params }));
  });
  const evaluate = async (expr) => {
    const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 500));
    return r.result?.result?.value;
  };
  const shot = async (file, clip = null, beyond = false) => {
    const params = { format: 'png', captureBeyondViewport: beyond };
    if (clip) params.clip = clip;
    const r = await send('Page.captureScreenshot', params);
    if (!r.result?.data) throw new Error('screenshot returned no data');
    writeFileSync(file, Buffer.from(r.result.data, 'base64'));
  };
  const close = () => {
    try { ws.close(); } catch {}
    try { proc.kill(); } catch {}
    // The in-process proxy server holds the Node event loop open; without
    // this the script finishes its work but never exits (M2 bug, found live).
    try { proxyServer?.close(); } catch {}
  };
  return { proc, ws, send, evaluate, shot, events, close };
}

export const sleep = (ms) => new Promise(r => setTimeout(r, ms));
