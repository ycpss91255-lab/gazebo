import assert from 'node:assert/strict';

export function decodeFrame(root, frame) {
  const fields = [];
  let start = 0;
  for (let i = 0; i < 3; i++) {
    const comma = frame.indexOf(44, start);
    assert(comma >= 0, 'incomplete WebSocket frame header');
    fields.push(frame.toString('utf8', start, comma));
    start = comma + 1;
  }
  const [op, topic, type] = fields;
  return { op, topic, type, message: root.lookupType(type).decode(frame.subarray(start)) };
}

export const poseTopic = '/world/pendulum/dynamic_pose/info';

export function pendulumArmId(scene) {
  const model = scene.model.find((entry) => entry.name === 'pendulum');
  const arm = model?.link.find((link) => link.name === 'arm');
  assert(arm?.id, 'missing pendulum arm in scene');
  return arm.id;
}

export function armDisplacement(first, current) {
  return Math.hypot(current.x - first.x, current.y - first.y, current.z - first.z);
}
