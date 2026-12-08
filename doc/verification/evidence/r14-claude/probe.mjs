import { chromium } from 'playwright';
import fs from 'node:fs';
const [url, outDir, label, seconds = '10', warm = '12'] = process.argv.slice(2);
const init = () => {
  const P = (window.__probe = { raf: [], samples: [], ws: [], on: false });
  const og = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, attrs) {
    if (type === 'webgl' || type === 'webgl2' || type === 'experimental-webgl') attrs = Object.assign({}, attrs || {}, { preserveDrawingBuffer: true });
    return og.call(this, type, attrs);
  };
  const fnv = (u8, start) => { let h = 0x811c9dc5; for (let i = start; i < u8.length; i++) { h ^= u8[i]; h = Math.imul(h, 0x01000193) >>> 0; } return h; };
  const stripHeader = (u8, off) => {
    let i = off; const out = [];
    while (i < u8.length) {
      let tag = 0, s = 0, b; do { b = u8[i++]; tag |= (b & 127) << s; s += 7; } while (b & 128 && i < u8.length);
      const f = tag >>> 3, w = tag & 7; let st = i;
      if (w === 0) { do { b = u8[i++]; } while (b & 128 && i < u8.length); }
      else if (w === 1) i += 8; else if (w === 5) i += 4;
      else if (w === 2) { let len = 0; s = 0; do { b = u8[i++]; len |= (b & 127) << s; s += 7; } while (b & 128); i += len; }
      else return fnv(u8, off);
      if (f !== 1) { let h = 0x811c9dc5; for (let k = st; k < i; k++) { h ^= u8[k]; h = Math.imul(h, 0x01000193) >>> 0; } out.push(h); }
    }
    return out.reduce((a, x) => (Math.imul(a ^ x, 0x01000193) >>> 0), 7);
  };
  const OWS = window.WebSocket;
  window.WebSocket = function (...a) {
    const ws = new OWS(...a);
    ws.addEventListener('message', (ev) => {
      if (!P.on) return;
      const t = performance.now();
      const handle = (buf) => {
        const u8 = new Uint8Array(buf);
        let c = 0, i = 0; for (; i < Math.min(u8.length, 400) && c < 3; i++) if (u8[i] === 44) c++;
        const head = new TextDecoder().decode(u8.slice(0, i));
        const topic = head.split(',')[1] || '';
        P.ws.push({ t, n: u8.length, topic, h: c === 3 ? stripHeader(u8, i) : fnv(u8, 0) });
      };
      if (ev.data instanceof ArrayBuffer) handle(ev.data);
      else if (ev.data instanceof Blob) ev.data.arrayBuffer().then(handle);
      else P.ws.push({ t, n: String(ev.data).length, topic: String(ev.data).split(',')[1] || 'text', h: 0 });
    });
    return ws;
  };
  window.WebSocket.prototype = OWS.prototype;
  Object.assign(window.WebSocket, { CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3 });
  let c2, ctx2, prev;
  const loop = (ts) => {
    if (P.on) {
      P.raf.push(ts);
      const cv = [...document.querySelectorAll('canvas')].sort((a, b) => b.width * b.height - a.width * a.height)[0];
      if (cv && P.sample) {
        const W = Math.max(1, cv.width >> 1), H = Math.max(1, cv.height >> 1);
        if (!c2) { c2 = document.createElement('canvas'); c2.width = W; c2.height = H; ctx2 = c2.getContext('2d', { willReadFrequently: true }); }
        ctx2.drawImage(cv, 0, 0, W, H);
        const d = ctx2.getImageData(0, 0, W, H).data;
        let h = 0x811c9dc5, diff = 0, changed = 0;
        for (let i = 0; i < d.length; i += 4) {
          h ^= d[i] | (d[i + 1] << 8) | (d[i + 2] << 16); h = Math.imul(h, 0x01000193) >>> 0;
          if (prev) { const e = Math.abs(d[i] - prev[i]) + Math.abs(d[i + 1] - prev[i + 1]) + Math.abs(d[i + 2] - prev[i + 2]); diff += e; if (e > 0) changed++; }
        }
        P.samples.push({ t: ts, w: performance.now(), h, mad: prev ? diff / (d.length / 4 * 3) : 0, changed });
        prev = new Uint8ClampedArray(d);
      }
    }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
};
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ headless: false, args: ['--window-position=0,0', '--window-size=800,600', '--kiosk', '--use-gl=angle', '--use-angle=gl-egl', '--enable-gpu', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: null });
const logs = [];
page.on('console', (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on('pageerror', (e) => logs.push(`[pageerror] ${e.message}`));
await page.addInitScript(init);
await page.goto(url, { waitUntil: 'load', timeout: 60000 });
await page.waitForTimeout(Number(warm) * 1000);
const renderer = await page.evaluate(() => { const c = document.createElement('canvas').getContext('webgl'); const e = c && c.getExtension('WEBGL_debug_renderer_info'); return e ? c.getParameter(e.UNMASKED_RENDERER_WEBGL) : 'unknown'; });
await page.evaluate(() => { window.__probe.on = true; window.__probe.sample = false; });
await page.waitForTimeout(2000);
const plain = await page.evaluate(() => { const r = window.__probe.raf; const n = r.length; window.__probe.raf = []; window.__probe.ws = []; return { n, span: (r[n - 1] - r[0]) / 1000 }; });
const t0epoch = Date.now();
const t0perf = await page.evaluate(() => { window.__probe.sample = true; return performance.now(); });
fs.writeFileSync(`${outDir}/${label}-ready`, String(t0epoch));
await page.waitForTimeout(Number(seconds) * 1000);
const data = await page.evaluate(() => { window.__probe.on = false; return { raf: window.__probe.raf, samples: window.__probe.samples, ws: window.__probe.ws }; });
await page.screenshot({ path: `${outDir}/${label}-screenshot.png` });
const text = await page.evaluate(() => document.body.innerText.slice(0, 500));
fs.writeFileSync(`${outDir}/${label}-raw.json`, JSON.stringify({ url, renderer, plain_raf_fps: plain.n / plain.span, t0epoch, t0perf, text, logs: logs.slice(0, 30), ...data }));
console.log(JSON.stringify({ renderer, plain_raf_fps: plain.n / plain.span, samples: data.samples.length, ws: data.ws.length }));
await browser.close();
