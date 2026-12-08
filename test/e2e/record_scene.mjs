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

async function sampleCanvas(canvas) {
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
  return { data, variance };
}

async function assertCanvasChanges(canvas, samples, interval) {
  const first = await sampleCanvas(canvas);
  let distinct = 0;
  for (let i = 1; i < samples; i++) {
    await delay(interval);
    const next = await sampleCanvas(canvas);
    if (!first.data.equals(next.data)) distinct++;
  }
  assert(distinct >= 2, `Canvas changed in only ${distinct} of ${samples - 1} samples`);
  return { distinct, variance: first.variance };
}

const [servePort, websocketPort, captureDir, verifyOnly, target = 'pendulum'] = process.argv.slice(2);
const cameraBot = target === 'camera_bot';
const trackedTopic = cameraBot ? '/world/camera_demo/dynamic_pose/info' : poseTopic;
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
    ...(!verifyOnly && { recordVideo: { dir: '/work/recordings', size: viewport } }),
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
        if (op === 'pub' && topic === 'scene') {
          armId = cameraBot
            ? message.model.find((model) => model.name === 'camera_bot')?.id
            : pendulumArmId(message);
        }
        if (capturing && armId && op === 'pub' && topic === trackedTopic) {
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
  // Set the camera before sampling so subsequent changes come from Gazebo.
  await page.mouse.move(400, 260);
  await page.mouse.down();
  await page.mouse.move(550, 260, { steps: 12 });
  await page.mouse.up();
  await page.mouse.move(400, 260);
  for (let step = 0; step < (cameraBot ? 5 : 10); step++) {
    await page.mouse.wheel(0, -100);
    await delay(50);
  }
  await delay(500);
  capturing = true;
  const { variance, distinct } = await assertCanvasChanges(canvas, 6, verifyOnly ? 400 : 2100);
  capturing = false;
  assert.equal(await ready.count(), 1, 'viewer lost scene-ready during capture');
  assert.deepEqual(sockets, [url]);
  assert.deepEqual(errors, []);
  assert(movement > (cameraBot ? 0.05 : 0.001), `${target} displacement was ${movement} m across ${samples} recorded samples`);
  const video = page.video();
  await context.close();
  if (video) await video.saveAs(`${captureDir}/demo.webm`);
  console.log(`scene-ready; canvas variance ${variance.toFixed(2)}; ${distinct} changed canvas samples; ${target} moved ${movement.toFixed(4)} m across ${samples} captured poses`);
} catch (error) {
  console.error(error);
  console.error('Browser diagnostics', { errors, sockets });
  process.exitCode = 1;
} finally {
  await browser.close();
}
