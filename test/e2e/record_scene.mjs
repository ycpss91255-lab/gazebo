import assert from 'node:assert/strict';
import { connect } from 'node:net';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from 'playwright';
import { PNG } from 'pngjs';
import protobuf from 'protobufjs';
import { armDisplacement, decodeFrame, pendulumArmId, poseTopic } from './pendulum.mjs';

async function waitForPort(port) {
  for (let attempt = 0; attempt < 120; attempt++) {
    const open = await new Promise((resolve) => {
      const socket = connect({ host: '127.0.0.1', port: Number(port) });
      socket.once('connect', () => { socket.end(); resolve(true); });
      socket.once('error', () => resolve(false));
    });
    if (open) return;
    await delay(500);
  }
  throw new Error(`Timed out waiting for port ${port}`);
}

async function assertRendered(canvas) {
  const { data, width, height } = PNG.sync.read(await canvas.screenshot());
  let sum = 0;
  let squared = 0;
  for (let i = 0; i < data.length; i += 4) {
    const value = (data[i] + data[i + 1] + data[i + 2]) / 3;
    sum += value;
    squared += value * value;
  }
  const count = width * height;
  const variance = squared / count - (sum / count) ** 2;
  assert(variance > 10, `Expected a rendered scene, got pixel variance ${variance}`);
  return variance;
}

const [servePort, websocketPort, captureDir] = process.argv.slice(2);
await Promise.all([waitForPort(servePort), waitForPort(websocketPort)]);
const browser = await chromium.launch({
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
const errors = [];
const sockets = [];
const url = `ws://127.0.0.1:${websocketPort}/`;
try {
  const viewport = { width: 800, height: 600 };
  const context = await browser.newContext({
    viewport,
    recordVideo: { dir: '/work/recordings', size: viewport },
  });
  const page = await context.newPage();
  let root;
  let armId;
  let capturing = false;
  let firstPosition;
  let movement = 0;
  let samples = 0;

  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('websocket', (socket) => {
    sockets.push(socket.url());
    if (socket.url() !== url) return;
    socket.on('framereceived', ({ payload }) => {
      try {
        if (!root) {
          root = protobuf.parse(payload.toString(), { keepCase: true }).root;
          return;
        }
        const { op, topic, message } = decodeFrame(root, Buffer.from(payload));
        if (op === 'pub' && topic === 'scene') armId = pendulumArmId(message);
        if (capturing && armId && op === 'pub' && topic === poseTopic) {
          const position = message.pose.find((pose) => pose.id === armId)?.position;
          if (position) {
            samples++;
            firstPosition ??= position;
            movement = Math.max(movement, armDisplacement(firstPosition, position));
          }
        }
      } catch (error) {
        errors.push(error.message);
      }
    });
  });

  const response = await page.goto(`http://127.0.0.1:${servePort}/`);
  assert(response?.ok());
  const ready = page.locator('#status[data-status="scene-ready"]');
  await ready.waitFor({ state: 'attached', timeout: 45000 });
  const canvas = page.locator('#scene canvas');
  // Look across the hinge axis and frame the pendulum before the recorded interval.
  await page.mouse.move(400, 260);
  await page.mouse.down();
  await page.mouse.move(550, 260, { steps: 12 });
  await page.mouse.up();
  await page.mouse.move(400, 260);
  for (let step = 0; step < 10; step++) {
    await page.mouse.wheel(0, -100);
    await delay(50);
  }
  await delay(500);
  const variance = await assertRendered(canvas);
  capturing = true;
  // Leave the camera fixed so the recorded changes come from the simulation.
  await delay(10500);
  capturing = false;
  assert.equal(await ready.count(), 1, 'viewer lost scene-ready during capture');
  await assertRendered(canvas);
  assert.deepEqual(sockets, [url]);
  assert.deepEqual(errors, []);
  assert(movement > 0.001, `Pendulum arm displacement was ${movement} m across ${samples} recorded samples`);
  const video = page.video();
  await context.close();
  await video.saveAs(`${captureDir}/demo.webm`);
  console.log(`scene-ready; canvas variance ${variance.toFixed(2)}; pendulum arm moved ${movement.toFixed(4)} m across ${samples} captured samples`);
} catch (error) {
  console.error(error);
  console.error('Browser diagnostics', { errors, sockets });
  process.exitCode = 1;
} finally {
  await browser.close();
}
