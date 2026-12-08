import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { pathToFileURL } from 'node:url';

export function measureRates({ now, requestFrame, subscribe, socketUrl }) {
  const seconds = 10;
  const start = now();
  const end = start + seconds * 1000;
  let animationFrames = 0;
  let websocketMessages = 0;
  return new Promise((resolve) => {
    const unsubscribe = subscribe((url, time) => {
      if (url === socketUrl && time >= start && time < end) websocketMessages++;
    });
    function frame(time) {
      if (time >= start && time < end) animationFrames++;
      if (now() < end) {
        requestFrame(frame);
      } else {
        unsubscribe();
        resolve({ seconds, animationFrames, websocketMessages,
          renderFps: animationFrames / seconds, websocketMessagesPerSecond: websocketMessages / seconds });
      }
    }
    requestFrame(frame);
  });
}

export function chromiumGraphicsArgs(useGpu) {
  return useGpu
    ? ['--use-gl=angle', '--use-angle=gl-egl', '--enable-gpu']
    : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
}

async function main() {
  const [url, socketUrl, movie] = process.argv.slice(2);
  assert(url && socketUrl && movie, 'Usage: measure_viewer_fps.mjs PAGE_URL WEBSOCKET_URL MOVIE.mp4 (or - for metrics only)');
  assert(process.env.DISPLAY, 'Run inside a dedicated Xvfb display');
  const { chromium } = await import('playwright');
  const args = ['--window-position=0,0', '--window-size=800,600'];
  args.push(...chromiumGraphicsArgs(process.env.VIEWER_GPU === '1'));
  const browser = await chromium.launch({ headless: false, args });
  try {
    const session = await browser.newBrowserCDPSession();
    const { gpu } = await session.send('SystemInfo.getInfo');
    const page = await browser.newPage({ viewport: null });
    await page.addInitScript(() => {
      const callbacks = new Set();
      window.subscribeToViewerSocket = (callback) => {
        callbacks.add(callback);
        return () => callbacks.delete(callback);
      };
      window.WebSocket = new Proxy(window.WebSocket, {
        construct(target, args, newTarget) {
          const socket = Reflect.construct(target, args, newTarget);
          socket.addEventListener('message', () => {
            for (const callback of callbacks) callback(socket.url, performance.now());
          });
          return socket;
        },
      });
    });
    assert((await page.goto(url))?.ok());
    const ready = page.locator('#status[data-status="scene-ready"]');
    await ready.waitFor({ state: 'attached', timeout: 45000 });
    await page.locator('#scene canvas').waitFor();
    await page.mouse.move(390, 260);
    await page.mouse.down();
    await page.mouse.move(530, 260, { steps: 12 });
    await page.mouse.up();
    await page.mouse.move(390, 260);
    for (let step = 0; step < 10; step++) await page.mouse.wheel(0, -100);
    await page.evaluate(`window.measureViewerRates = ${measureRates.toString()}`);

    const ffmpeg = movie === '-' ? null : spawn(process.env.FFMPEG || 'ffmpeg', [
      '-hide_banner', '-loglevel', 'error', '-y', '-f', 'x11grab', '-draw_mouse', '0',
      '-framerate', '60', '-video_size', '800x600', '-i', process.env.DISPLAY,
      '-t', '10', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '22',
      '-pix_fmt', 'yuv420p', '-movflags', '+faststart', movie,
    ], { stdio: 'inherit' });
    const capture = ffmpeg && once(ffmpeg, 'close');
    try {
      const [rates, [exit]] = await Promise.all([
        page.evaluate((expectedUrl) => window.measureViewerRates({
          now: () => performance.now(),
          requestFrame: (callback) => requestAnimationFrame(callback),
          subscribe: window.subscribeToViewerSocket,
          socketUrl: expectedUrl,
        }), socketUrl),
        capture ?? [0],
      ]);
      assert.equal(exit, 0, 'FFmpeg capture failed');
      assert.equal(await ready.count(), 1, 'viewer lost scene-ready during capture');
      assert(rates.animationFrames && rates.websocketMessages, 'viewer did not render and receive messages');
      const gpuPage = await browser.newPage();
      await gpuPage.goto('chrome://gpu');
      await gpuPage.waitForFunction(() => document.querySelector('info-view')?.shadowRoot?.textContent.includes('GL_RENDERER'));
      const gpuRenderer = await gpuPage.evaluate(() => {
        const table = document.querySelector('info-view').shadowRoot;
        return Array.from(table.querySelectorAll('tr'))
          .find((row) => row.textContent.includes('GL_RENDERER'))?.textContent.trim().replace(/\s+/g, ' ');
      });
      console.log(JSON.stringify({ ...rates, gpuRenderer, gpu: gpu.devices, graphics: gpu.featureStatus }, null, 2));
    } finally {
      if (ffmpeg?.exitCode === null) ffmpeg.kill();
    }
  } finally {
    await browser.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) await main();
