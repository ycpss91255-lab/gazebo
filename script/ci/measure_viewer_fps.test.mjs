import assert from 'node:assert/strict';
import test from 'node:test';
import { chromiumGraphicsArgs, measureRates } from './measure_viewer_fps.mjs';

test('counts callbacks and matching socket frames in the same ten seconds', async () => {
  let tick;
  let receive;
  let time = 1000;
  const result = measureRates({
    now: () => time,
    requestFrame: (callback) => { tick = callback; },
    subscribe: (callback) => { receive = callback; return () => { receive = undefined; }; },
    socketUrl: 'ws://localhost:9002/',
  });
  receive('ws://localhost:9003/', 2000);
  receive('ws://localhost:9002/', 999);
  receive('ws://localhost:9002/', 1000);
  receive('ws://localhost:9002/', 10999);
  receive('ws://localhost:9002/', 11000);
  tick(1000);
  tick(10999);
  time = 11000;
  tick(11000);
  assert.deepEqual(await result, { seconds: 10, animationFrames: 2, websocketMessages: 2,
    renderFps: 0.2, websocketMessagesPerSecond: 0.2 });
  assert.equal(receive, undefined);
});

test('selects ANGLE EGL for hardware WebGL and SwiftShader for software WebGL', () => {
  assert.deepEqual(chromiumGraphicsArgs(true), ['--use-gl=angle', '--use-angle=gl-egl', '--enable-gpu']);
  assert.deepEqual(chromiumGraphicsArgs(false), ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']);
});
