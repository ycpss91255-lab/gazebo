"""Read Gazebo Transport messages via the Harmonic CLI's protobuf JSON output."""

import base64
import json
import subprocess
from threading import Thread

from .output_hub import Reading


def _xyz(value):
    return [value.get(axis, 0) for axis in 'xyz']


def decode(kind, msg):
    if kind in ('rgb', 'depth'):
        import numpy as np

        width, height = msg['width'], msg['height']
        encoding = msg['pixelFormatType']
        payload = base64.b64decode(msg['data'])
        if kind == 'depth':
            if encoding != 'R_FLOAT32':
                raise ValueError(f'Unsupported depth encoding {encoding}')
            return np.ndarray((height, width), '<f4', payload, strides=(msg['step'], 4))
        channels = {'RGB_INT8': 3, 'BGR_INT8': 3, 'RGBA_INT8': 4, 'BGRA_INT8': 4}
        if encoding not in channels:
            raise ValueError(f'Unsupported RGB encoding {encoding}')
        count = channels[encoding]
        frame = np.ndarray((height, width, count), 'u1', payload, strides=(msg['step'], count, 1))
        return frame[..., 2::-1] if encoding.startswith('BGR') else frame[..., :3]
    if kind == 'joint_state':
        joints = msg.get('joint', [])
        return {
            'names': [joint['name'] for joint in joints],
            'positions': [joint.get('axis1', {}).get('position', 0) for joint in joints],
            'velocities': [joint.get('axis1', {}).get('velocity', 0) for joint in joints],
            'efforts': [joint.get('axis1', {}).get('force', 0) for joint in joints],
        }
    if kind == 'imu':
        orientation = msg.get('orientation', {})
        return {
            'lin_acc': _xyz(msg.get('linearAcceleration', {})),
            'ang_vel': _xyz(msg.get('angularVelocity', {})),
            'orientation': [orientation.get('w', 0), *_xyz(orientation)],
        }

    import numpy as np

    count = msg['count']
    ranges = np.asarray(msg['ranges'], dtype=np.float32).reshape(-1, count)
    angles = msg.get('angleMin', 0) + np.arange(count) * msg.get('angleStep', 0)
    if kind == 'lidar_2d':
        row = np.nan_to_num(ranges[len(ranges) // 2], nan=msg['rangeMax'],
                            posinf=msg['rangeMax'], neginf=msg.get('rangeMin', 0))
        return {'ranges': row, 'angles': angles}
    if len(ranges) == 1:
        # Harmonic reports a NaN vertical step for single-row scans.
        vertical = [msg.get('verticalAngleMin', 0)]
    else:
        vertical = (msg.get('verticalAngleMin', 0)
                    + np.arange(len(ranges)) * msg.get('verticalAngleStep', 0))
    horizontal, vertical = np.meshgrid(angles, vertical)
    mask = np.isfinite(ranges) & (ranges > 0)
    distance = ranges[mask]
    yaw, pitch = horizontal[mask], vertical[mask]
    return np.column_stack((distance * np.cos(pitch) * np.cos(yaw),
                            distance * np.cos(pitch) * np.sin(yaw),
                            distance * np.sin(pitch)))


def stamp_ns(stamp):
    return int(stamp.get("sec", 0)) * 1_000_000_000 + int(stamp.get("nsec", 0))


def decode_reading(kind, message, step_ns=None):
    data = decode(kind, message)
    stamp = message.get("header", {}).get("stamp")
    if stamp is None:
        return data
    nanoseconds = stamp_ns(stamp)
    physics_step = None
    if step_ns is not None:
        if nanoseconds < 0 or nanoseconds % step_ns:
            raise ValueError(
                f"Sensor stamp {nanoseconds} ns is invalid for fixed max_step_size {step_ns} ns"
            )
        physics_step = nanoseconds // step_ns
    return Reading(data, nanoseconds / 1_000_000_000, physics_step, False)


class TopicSubscription:
    """Subscribe on first read, then retain only the latest packet."""

    def __init__(self, topic, env, stack):
        self.topic = topic
        self.env = env
        self.stack = stack
        self.process = None
        self.latest = None
        self.error = None

    def _receive(self):
        decoder = json.JSONDecoder()
        pending = ''
        try:
            for line in self.process.stdout:
                pending += line
                pending = pending.lstrip()
                try:
                    message, end = decoder.raw_decode(pending)
                except json.JSONDecodeError:
                    continue
                self.latest = message
                pending = pending[end:]
        except Exception as exc:
            self.error = exc

    def _close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.thread.join()
        self.process.stdout.close()

    def read(self):
        if self.process is None:
            self.process = subprocess.Popen(
                ['stdbuf', '-oL', 'gz', 'topic', '-e', '--json-output', '-t', self.topic],
                env=self.env, stdout=subprocess.PIPE, text=True,
            )
            self.thread = Thread(target=self._receive, daemon=True)
            self.stack.callback(self._close)
            self.thread.start()
        if self.error:
            raise self.error
        if self.process.poll() is not None:
            raise RuntimeError(f'Gazebo subscription closed for {self.topic}')
        return self.latest


class TopicReader(TopicSubscription):
    def __init__(self, sensor, env, stack, step_ns=None):
        super().__init__(sensor.topic, env, stack)
        self.sensor = sensor
        self.step_ns = step_ns
        self.delivered = None

    def read(self):
        message = super().read()
        if message is self.delivered:
            return None
        self.delivered = message
        return decode_reading(self.sensor.kind, message, self.step_ns)
