import assert from 'node:assert/strict';
import { once } from 'node:events';
import { readFileSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import protobuf from 'protobufjs';
import WebSocket from 'ws';
import { armDisplacement, decodeFrame, pendulumArmId, poseTopic } from './pendulum.mjs';

const [url, meshPath, connectionLimitCheck] = process.argv.slice(2);
const expectedMesh = readFileSync(meshPath);
const world = 'pendulum';
const meshUri = 'model://gz_smoke_mesh/meshes/tetrahedron.obj';

async function connect() {
  for (let attempt = 0; ; attempt++) {
    const socket = new WebSocket(url, { handshakeTimeout: 1000 });
    try {
      await new Promise((resolve, reject) => {
        socket.once('open', resolve);
        socket.on('error', reject);
      });
      return socket;
    } catch (error) {
      if (attempt === 29) throw error;
      await delay(500);
    }
  }
}

const socket = await connect();
async function expectIdleConnectionCounts() {
  const newcomer = await connect();
  try {
    const closed = once(socket, 'close', { signal: AbortSignal.timeout(5000) });
    socket.send('worlds,,,');
    const [code, reason] = await closed;
    assert.equal(code, 1008);
    assert.equal(reason.toString(), 'max_connections');

    const reply = once(newcomer, 'message', { signal: AbortSignal.timeout(5000) });
    newcomer.send('worlds,,,');
    const [frame] = await reply;
    const { op, topic, message } = decodeFrame(root, frame);
    assert.equal(op, 'pub');
    assert.equal(topic, 'worlds');
    assert.deepEqual(message.data, [world]);
    console.log('Idle newcomer counted toward the limit, active client received 1008 max_connections, and newcomer exchanged messages');
  } finally {
    newcomer.terminate();
  }
}
async function expectConnectionLimit() {
  const extra = await connect();
  const timeout = setTimeout(() => extra.terminate(), 5000);
  try {
    const closed = once(extra, 'close');
    extra.send('protos,,,');
    const [code, reason] = await closed;
    assert.equal(code, 1008);
    assert.equal(reason.toString(), 'max_connections');
    console.log('One client exchanged messages, and the next received 1008 max_connections');
  } finally {
    clearTimeout(timeout);
    extra.terminate();
  }
}

let root;
let armId;
let initialPosition;
let movement = 0;
let assetBytes = 0;
let sceneReceived = false;
const send = (...fields) => socket.send(fields.join(','));

try {
  await new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error(
      `Timed out: scene=${sceneReceived}, arm=${armId}, movement=${movement}, assetBytes=${assetBytes}`,
    )), 15000);
    const finish = (error) => {
      clearTimeout(timeout);
      if (error) reject(error);
      else resolve();
    };
    socket.once('error', finish);
    socket.once('close', (code, reason) => finish(new Error(
      `WebSocket closed before probe completed: ${code} ${reason}`,
    )));
    socket.on('message', (frame) => {
      try {
        if (!root) {
          root = protobuf.parse(frame.toString('utf8'), { keepCase: true }).root;
          assert.equal(root.lookupEnum("gz.msgs.PixelFormatType").values.RGB_INT8, 3);
          send('worlds', '', '', '');
          return;
        }
        const { op, topic, type, message } = decodeFrame(root, frame);
        if (op === 'pub' && topic === 'worlds') {
          assert.deepEqual(message.data, [world]);
          send('scene', world, '', '');
        } else if (op === 'pub' && topic === 'scene') {
          armId = pendulumArmId(message);
          const mesh = message.model.find((model) => model.name === 'gz_smoke_mesh');
          const uris = mesh?.link.flatMap((link) =>
            link.visual.map((visual) => visual.geometry?.mesh?.filename));
          assert(uris?.includes(meshUri), `missing spawned URDF mesh URI: ${uris}`);
          sceneReceived = true;
          send('sub', poseTopic, '', '');
          send('asset', '', '', meshUri);
        } else if (op === 'pub' && topic === poseTopic) {
          const position = message.pose.find((pose) => pose.id === armId)?.position;
          if (position) {
            initialPosition ??= position;
            movement = Math.max(movement, armDisplacement(initialPosition, position));
          }
        } else if (op === 'asset') {
          assert.equal(type, 'gz.msgs.Bytes');
          assert.deepEqual(Buffer.from(message.data), expectedMesh);
          assetBytes = message.data.length;
        }
        if (movement > 0.001 && assetBytes > 0) finish();
      } catch (error) {
        finish(error);
      }
    });
    send('protos', '', '', '');
  });
  console.log(`World ${world}, pendulum arm moved ${movement.toFixed(4)} m, fetched ${assetBytes} mesh bytes`);
  if (connectionLimitCheck === '--check-connection-limit') {
    await expectConnectionLimit();
    await expectIdleConnectionCounts();
  }
} finally {
  socket.terminate();
}
